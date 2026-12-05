"""Projekty Lupy: import paczki (tar.gz / zip / folder), kopia robocza, historia zapisów, różnice i eksport nowej paczki.

Układ jednego projektu na dysku (katalog DANE/projekty/<id>/):
    oryginal/      — paczka rozpakowana 1:1, NIGDY nie zmieniana (punkt odniesienia dla „co zmieniłem”)
    robocza/       — kopia, którą edytujesz w Lupie
    historia/      — kopia pliku sprzed każdego zapisu (żeby dało się cofnąć)
    testy/         — wyniki testów Playwright (zrzuty, raporty)
    meta.json      — nazwa, źródło, układ paczki (prefiks katalogu, prawa plików), konfiguracja uruchamiania
    notatki.json   — Twoje notatki do zakresów linii („linie 4–6: kolor tła przycisku”)
"""
import os, io, re, json, time, shutil, tarfile, zipfile, difflib, hashlib, stat

DANE = os.path.abspath(os.environ.get('LUPA_DANE') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dane'))
PROJEKTY = os.path.join(DANE, 'projekty')
os.makedirs(PROJEKTY, exist_ok=True)

# śmieci, których nie warto pokazywać ani pakować z powrotem (cache Pythona / pytesta, pliki systemowe)
SMIECI = re.compile(r'(^|/)(__pycache__|\.pytest_cache|\.mypy_cache|node_modules|\.DS_Store|Thumbs\.db)(/|$)')
MAX_PACZKA = 500 * 1024 * 1024          # 500 MB po rozpakowaniu — ochrona przed „bombą” w archiwum


class BladProjektu(Exception):
    """Błąd z komunikatem po polsku, który da się pokazać użytkownikowi."""


def _id_z_nazwy(nazwa):
    baza = re.sub(r'[^0-9A-Za-z._-]+', '-', nazwa).strip('-.') or 'projekt'
    baza = re.sub(r'\.(tar\.gz|tgz|tar|zip)$', '', baza)
    pid, n = baza, 2
    while os.path.exists(os.path.join(PROJEKTY, pid)):
        pid, n = '%s-%d' % (baza, n), n + 1
    return pid


def sciezka(pid, *czesci):
    """Bezpieczna ścieżka wewnątrz projektu — nie da się wyjść poza katalog projektu przez „../”."""
    if not re.fullmatch(r'[0-9A-Za-z._-]+', pid or ''):
        raise BladProjektu('zła nazwa projektu')
    root = os.path.join(PROJEKTY, pid)
    p = os.path.normpath(os.path.join(root, *czesci))
    if p != root and not p.startswith(root + os.sep):
        raise BladProjektu('ścieżka poza projektem')
    return p


def plik_roboczy(pid, rel, wersja='robocza'):
    if wersja not in ('robocza', 'oryginal'):
        raise BladProjektu('zła wersja')
    return sciezka(pid, wersja, rel)


# ------------------------------------------------------------------ import

def _rozpakuj_tar(dane, cel):
    """Rozpakowanie tar(.gz) z filtrem 'data' (Python 3.12+): odrzuca ścieżki absolutne, „../”, urządzenia, dowiązania na zewnątrz."""
    uklad = {'prefiks': '', 'tryby': {}, 'format': 'tar.gz'}
    with tarfile.open(fileobj=io.BytesIO(dane), mode='r:*') as t:
        czlonki = t.getmembers()
        if sum(m.size for m in czlonki if m.isfile()) > MAX_PACZKA:
            raise BladProjektu('paczka po rozpakowaniu przekracza 500 MB')
        for m in czlonki:
            if m.isfile():
                uklad['tryby'][m.name.lstrip('./')] = m.mode & 0o777
        t.extractall(cel, filter='data')
    return uklad


def _rozpakuj_zip(dane, cel):
    uklad = {'prefiks': '', 'tryby': {}, 'format': 'zip'}
    with zipfile.ZipFile(io.BytesIO(dane)) as z:
        if sum(i.file_size for i in z.infolist()) > MAX_PACZKA:
            raise BladProjektu('paczka po rozpakowaniu przekracza 500 MB')
        for i in z.infolist():
            n = os.path.normpath(i.filename)
            if n.startswith(('..', '/')) or os.path.isabs(n):
                raise BladProjektu('niebezpieczna ścieżka w zipie: ' + i.filename)
            tryb = (i.external_attr >> 16) & 0o777
            if tryb and not i.is_dir():
                uklad['tryby'][i.filename] = tryb
        z.extractall(cel)
        for nazwa, tryb in uklad['tryby'].items():
            try:
                os.chmod(os.path.join(cel, nazwa), tryb)
            except OSError:
                pass
    return uklad


def _splaszcz(cel, uklad):
    """Paczka typu „projekt-1.0/…” (jeden katalog na górze) → zapamiętaj prefiks i pracuj na zawartości."""
    wpisy = [w for w in os.listdir(cel) if not w.startswith('__MACOSX')]
    if len(wpisy) == 1 and os.path.isdir(os.path.join(cel, wpisy[0])):
        pref = wpisy[0]
        tmp = cel + '.tmp'
        os.rename(os.path.join(cel, pref), tmp)
        shutil.rmtree(cel)
        os.rename(tmp, cel)
        uklad['prefiks'] = pref
        uklad['tryby'] = {k[len(pref) + 1:]: v for k, v in uklad['tryby'].items() if k.startswith(pref + '/')}
    return uklad


def importuj(nazwa_pliku, dane=None, folder=None):
    """Nowy projekt z bajtów paczki albo z istniejącego folderu na dysku. Zwraca meta."""
    pid = _id_z_nazwy(os.path.basename(nazwa_pliku or folder or 'projekt'))
    root = os.path.join(PROJEKTY, pid)
    org = os.path.join(root, 'oryginal')
    os.makedirs(org)
    try:
        if folder:
            folder = os.path.abspath(os.path.expanduser(folder))
            if not os.path.isdir(folder):
                raise BladProjektu('nie ma takiego folderu: ' + folder)
            shutil.copytree(folder, org, dirs_exist_ok=True, symlinks=True,
                            ignore=shutil.ignore_patterns('__pycache__', '.pytest_cache', 'node_modules', '.git'))
            uklad = {'prefiks': os.path.basename(folder.rstrip('/')), 'tryby': {}, 'format': 'tar.gz'}
            for d, _, pliki in os.walk(org):
                for p in pliki:
                    full = os.path.join(d, p)
                    if not os.path.islink(full):
                        uklad['tryby'][os.path.relpath(full, org)] = os.stat(full).st_mode & 0o777
            uklad['prefiks'] = ''
        elif nazwa_pliku.lower().endswith('.zip'):
            uklad = _splaszcz(org, _rozpakuj_zip(dane, org))
        else:
            try:
                uklad = _splaszcz(org, _rozpakuj_tar(dane, org))
            except tarfile.TarError:
                raise BladProjektu('to nie jest paczka tar.gz / tgz / zip')
        shutil.copytree(org, os.path.join(root, 'robocza'), symlinks=True)
        for d in ('historia', 'testy'):
            os.makedirs(os.path.join(root, d), exist_ok=True)
        meta = {'id': pid, 'nazwa': os.path.basename(nazwa_pliku or folder), 'zrodlo': nazwa_pliku or folder,
                'utworzono': time.time(), 'uklad': uklad, 'uruchom': None}
        zapisz_meta(pid, meta)
        return meta
    except Exception:
        shutil.rmtree(root, ignore_errors=True)
        raise


def lista():
    out = []
    for pid in sorted(os.listdir(PROJEKTY)):
        try:
            out.append(meta(pid))
        except Exception:
            pass
    return sorted(out, key=lambda m: -m.get('utworzono', 0))


def meta(pid):
    with open(sciezka(pid, 'meta.json'), encoding='utf-8') as f:
        return json.load(f)


def zapisz_meta(pid, m):
    p = sciezka(pid, 'meta.json')
    with open(p + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(m, f, ensure_ascii=False, indent=1)
    os.replace(p + '.tmp', p)


def usun(pid):
    shutil.rmtree(sciezka(pid))


# ------------------------------------------------------------------ pliki

def pliki(pid, wersja='robocza'):
    """Lista plików (ścieżki względne, '/' jako separator) bez śmieci."""
    root = sciezka(pid, wersja)
    out = []
    for d, katalogi, nazwy in os.walk(root):
        katalogi[:] = sorted(k for k in katalogi if not SMIECI.search(k + '/'))
        for n in sorted(nazwy):
            rel = os.path.relpath(os.path.join(d, n), root).replace(os.sep, '/')
            if not SMIECI.search(rel):
                out.append(rel)
    return out


def czytaj(pid, rel, wersja='robocza'):
    with open(plik_roboczy(pid, rel, wersja), 'rb') as f:
        return f.read()


def czy_tekst(b):
    if b'\0' in b[:8192]:
        return False
    try:
        b[:65536].decode('utf-8')
        return True
    except UnicodeDecodeError as e:
        return e.start > 65000              # urwany znak na końcu próbki — to wciąż tekst


def zapisz(pid, rel, tekst):
    """Zapis pliku roboczego. Poprzednia treść → historia/<czas>__<ścieżka>. Zwraca nazwę wpisu historii."""
    p = plik_roboczy(pid, rel)
    wpis = None
    if os.path.exists(p):
        wpis = '%d__%s' % (time.time() * 1000, rel.replace('/', '__'))
        shutil.copy2(p, sciezka(pid, 'historia', wpis))
    else:
        os.makedirs(os.path.dirname(p), exist_ok=True)
    tryb = os.stat(p).st_mode if os.path.exists(p) else None
    with open(p + '.lupa-tmp', 'w', encoding='utf-8', newline='') as f:
        f.write(tekst)
    if tryb:
        os.chmod(p + '.lupa-tmp', stat.S_IMODE(tryb))
    os.replace(p + '.lupa-tmp', p)
    return wpis


def historia(pid, rel):
    klucz = '__' + rel.replace('/', '__')
    out = []
    for n in sorted(os.listdir(sciezka(pid, 'historia')), reverse=True):
        if n.endswith(klucz) and n.split('__', 1)[1] == rel.replace('/', '__'):
            out.append({'wpis': n, 't': int(n.split('__', 1)[0]) / 1000})
    return out


def przywroc(pid, rel, wpis=None):
    """Bez wpisu → treść z oryginału; z wpisem → treść z historii. Bieżąca wersja też trafia do historii."""
    if wpis:
        if '/' in wpis or '..' in wpis:
            raise BladProjektu('zły wpis historii')
        b = open(sciezka(pid, 'historia', wpis), 'rb').read()
    else:
        b = czytaj(pid, rel, 'oryginal')
    zapisz(pid, rel, b.decode('utf-8'))


def nowy_plik(pid, rel, tekst=''):
    rel = rel.strip().lstrip('/')
    if not rel or '..' in rel.split('/'):
        raise BladProjektu('zła ścieżka')
    if os.path.exists(plik_roboczy(pid, rel)):
        raise BladProjektu('taki plik już jest')
    zapisz(pid, rel, tekst)


def usun_plik(pid, rel):
    p = plik_roboczy(pid, rel)
    wpis = '%d__%s' % (time.time() * 1000, rel.replace('/', '__'))
    shutil.copy2(p, sciezka(pid, 'historia', wpis))
    os.remove(p)


# ------------------------------------------------------------------ zmiany

def _sha(p):
    h = hashlib.sha1()
    with open(p, 'rb') as f:
        for k in iter(lambda: f.read(1 << 20), b''):
            h.update(k)
    return h.hexdigest()


def zmiany(pid):
    """Co różni kopię roboczą od oryginału: dodane / usunięte / zmienione pliki (+ liczba linii)."""
    org, rob = set(pliki(pid, 'oryginal')), set(pliki(pid, 'robocza'))
    out = []
    for rel in sorted(org | rob):
        if rel not in org:
            out.append({'plik': rel, 'stan': 'dodany'})
        elif rel not in rob:
            out.append({'plik': rel, 'stan': 'usunięty'})
        else:
            a, b = plik_roboczy(pid, rel, 'oryginal'), plik_roboczy(pid, rel)
            if os.path.getsize(a) != os.path.getsize(b) or _sha(a) != _sha(b):
                wpis = {'plik': rel, 'stan': 'zmieniony'}
                ta, tb = open(a, 'rb').read(), open(b, 'rb').read()
                if czy_tekst(ta) and czy_tekst(tb):
                    plus = minus = 0
                    for l in difflib.unified_diff(ta.decode('utf-8', 'replace').splitlines(), tb.decode('utf-8', 'replace').splitlines(), lineterm='', n=0):
                        if l.startswith('+') and not l.startswith('+++'):
                            plus += 1
                        elif l.startswith('-') and not l.startswith('---'):
                            minus += 1
                    wpis.update(plus=plus, minus=minus)
                out.append(wpis)
    return out


def roznica(pid, rel, kontekst=3):
    def tekst(w):
        try:
            return czytaj(pid, rel, w).decode('utf-8', 'replace').splitlines()
        except FileNotFoundError:
            return []
    return '\n'.join(difflib.unified_diff(tekst('oryginal'), tekst('robocza'), 'oryginał/' + rel, 'robocza/' + rel, lineterm='', n=kontekst))


# ------------------------------------------------------------------ eksport

def eksportuj(pid, nazwa=None, pomin_sekrety=()):
    """Nowa paczka z kopii roboczej — ten sam układ co wgrana (prefiks katalogu, prawa wykonywania skryptów).
    Zwraca (nazwa_pliku, bajty)."""
    m = meta(pid)
    uklad = m.get('uklad') or {}
    pref = uklad.get('prefiks') or ''
    root = sciezka(pid, 'robocza')
    pomin = set(pomin_sekrety)
    buf = io.BytesIO()
    zip_ = uklad.get('format') == 'zip' and (nazwa or '').endswith('.zip') or (not nazwa and uklad.get('format') == 'zip')
    nazwa = nazwa or re.sub(r'(\.tar\.gz|\.tgz|\.zip)?$', '', m['nazwa']) + ('.zip' if zip_ else '.tar.gz')
    lista_plikow = [r for r in pliki(pid) if r not in pomin]
    if zip_:
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
            for rel in lista_plikow:
                z.write(os.path.join(root, rel), (pref + '/' if pref else '') + rel)
    else:
        with tarfile.open(fileobj=buf, mode='w:gz') as t:
            katalogi = set()
            for rel in lista_plikow:
                czesci = rel.split('/')[:-1]
                for i in range(1, len(czesci) + 1):
                    katalogi.add('/'.join(czesci[:i]))
            for k in sorted(katalogi):
                ti = tarfile.TarInfo((pref + '/' if pref else '') + k)
                ti.type, ti.mode, ti.mtime = tarfile.DIRTYPE, 0o755, time.time()
                t.addfile(ti)
            for rel in lista_plikow:
                full = os.path.join(root, rel)
                ti = t.gettarinfo(full, (pref + '/' if pref else '') + rel)
                ti.uid = ti.gid = 0
                ti.uname = ti.gname = 'root'
                if rel in (uklad.get('tryby') or {}):
                    ti.mode = uklad['tryby'][rel] | (ti.mode & 0o111)
                if ti.isfile():
                    with open(full, 'rb') as f:
                        t.addfile(ti, f)
                else:
                    t.addfile(ti)
    return nazwa, buf.getvalue()


# ------------------------------------------------------------------ notatki

def notatki(pid):
    p = sciezka(pid, 'notatki.json')
    if not os.path.exists(p):
        return []
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def zapisz_notatke(pid, n):
    """n = {plik, od, do, tekst, id?}. Pusty tekst = usunięcie notatki."""
    wszystkie = notatki(pid)
    nid = n.get('id') or 'n%d' % (time.time() * 1000)
    wszystkie = [x for x in wszystkie if x['id'] != nid]
    if (n.get('tekst') or '').strip():
        wszystkie.append({'id': nid, 'plik': n['plik'], 'od': int(n['od']), 'do': int(n.get('do') or n['od']),
                          'tekst': n['tekst'].strip(), 't': time.time()})
    p = sciezka(pid, 'notatki.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(wszystkie, f, ensure_ascii=False, indent=1)
    return nid


# ------------------------------------------------------------------ zmiany punktowe (pola edycji w panelu „Szczegóły”)

def podmien_wartosc(pid, rel, od, do, stare, nowe, kotwica=None):
    """Zamienia PIERWSZE wystąpienie `stare` w liniach od..do (po `kotwica`, jeśli podana — np. nazwie właściwości CSS).
    Chroni przed zmianą „nie tego miejsca”: gdy w zakresie nie ma `stare`, nic nie zapisuje."""
    tekst = czytaj(pid, rel).decode('utf-8')
    linie = tekst.split('\n')
    od, do = max(1, int(od)), min(len(linie), int(do or od))
    poczatek = sum(len(l) + 1 for l in linie[:od - 1])
    koniec = poczatek + sum(len(l) + 1 for l in linie[od - 1:do])
    fragment = tekst[poczatek:koniec]
    start = 0
    if kotwica:
        m = re.search(r'(?<![\w-])' + re.escape(kotwica) + r'\s*[:=]', fragment)
        if not m:
            raise BladProjektu('nie znalazłem „%s” w liniach %d–%d (plik zmienił się w międzyczasie?)' % (kotwica, od, do))
        start = m.end()
    i = fragment.find(stare, start)
    if i < 0:
        raise BladProjektu('w liniach %d–%d nie ma już „%s” — odśwież widok' % (od, do, stare[:60]))
    nowy = tekst[:poczatek + i] + nowe + tekst[poczatek + i + len(stare):]
    zapisz(pid, rel, nowy)
    return {'linia': od + fragment[:i].count('\n')}


def zapisz_blok(pid, rel, od, do, stary, nowy):
    """Podmienia linie od..do nowym tekstem — tylko jeśli obecna treść tych linii == `stary` (ochrona przed nadpisaniem cudzej zmiany)."""
    linie = czytaj(pid, rel).decode('utf-8').split('\n')
    od, do = int(od), int(do)
    if '\n'.join(linie[od - 1:do]) != stary:
        raise BladProjektu('ten fragment zmienił się w międzyczasie — odśwież plik i spróbuj ponownie')
    linie[od - 1:do] = nowy.split('\n')
    zapisz(pid, rel, '\n'.join(linie))
    return {'od': od, 'do': od + nowy.count('\n')}


def zmiany_pliku(pid, rel):
    """Czy jeden plik różni się od oryginału (szybciej niż pełne zmiany())."""
    a, b = plik_roboczy(pid, rel, 'oryginal'), plik_roboczy(pid, rel)
    if not os.path.exists(a):
        return [{'plik': rel, 'stan': 'dodany'}]
    if not os.path.exists(b):
        return [{'plik': rel, 'stan': 'usunięty'}]
    if os.path.getsize(a) != os.path.getsize(b) or _sha(a) != _sha(b):
        return [{'plik': rel, 'stan': 'zmieniony'}]
    return []


def nowa_baza(pid, nazwa=None):
    """Po udanym wgraniu: kopia robocza staje się nowym oryginałem (dalsze zmiany i porównania liczą się od niej).
    Stary oryginał trafia do historia/oryginal-<czas>, więc nic nie ginie."""
    org, rob = sciezka(pid, 'oryginal'), sciezka(pid, 'robocza')
    kopia = sciezka(pid, 'historia', 'oryginal-%d' % time.time())
    shutil.move(org, kopia)
    shutil.copytree(rob, org, symlinks=True, ignore=shutil.ignore_patterns('__pycache__', '.pytest_cache'))
    m = meta(pid)
    m['poprzednie_oryginaly'] = (m.get('poprzednie_oryginaly') or []) + [{'nazwa': m['nazwa'], 'kopia': os.path.basename(kopia), 't': time.time()}]
    if nazwa:
        m['nazwa'] = nazwa
    zapisz_meta(pid, m)
    return m
