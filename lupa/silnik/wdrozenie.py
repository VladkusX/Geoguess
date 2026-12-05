"""Wgrywanie na serwer (Lupa stoi na tym samym urządzeniu co apka).

Lupa nie wymyśla własnego wdrażania: korzysta ze skryptów, które apka już ma (np. deploy/wgraj i deploy/wroc —
z kontrolą po restarcie i automatycznym powrotem). Z komentarzy w tych skryptach odczytuje, gdzie są zainstalowane
(„sudo /opt/…/bin/wgraj paczka.tar.gz”), a z ich ustawień domyślnych — gdzie leży wersja, która teraz działa.

Uprawnienia: Lupa działa jako zwykły użytkownik; skrypt wgrywania uruchamia przez „sudo -n”, na co pozwala
tylko wpis w /etc/sudoers.d (instalator Lupy: deploy/zainstaluj.sh --wgraj …). Bez tego wpisu wgranie się nie uda.
"""
import os, re, json, time, shlex, shutil, subprocess
from . import projekty

NAZWY_WGRAJ = r'(wgraj|wdroz\w*|deploy|update|upgrade|release|aktualizuj)'
NAZWY_WROC = r'(wroc|cofnij|rollback|revert|downgrade)'


def _skrypty(pid, mapa):
    """Skrypty powłoki z paczki: [(ścieżka w paczce, nazwa bez rozszerzenia, treść)]."""
    out = []
    for p in mapa['pliki']:
        rel = p['plik']
        if p['jezyk'] != 'sh' and not rel.endswith(('.sh', '.bash')):
            continue
        try:
            t = projekty.czytaj(pid, rel)[:200000].decode('utf-8', 'replace')
        except Exception:
            continue
        out.append((rel, re.sub(r'\.(sh|bash)$', '', os.path.basename(rel)), t))
    return out


def domyslne_sh(tekst):
    """Ustawienia z nagłówka skryptu: APP_ROOT=${PANEL_APP_ROOT:-/opt/x} → {'APP_ROOT': '/opt/x'} (z rozwinięciem $ZMIENNYCH)."""
    wart = {}
    for nazwa, war in re.findall(r'^\s*([A-Z_][A-Z0-9_]*)=(\S+)', tekst, re.M):
        m = re.fullmatch(r'"?\$\{[A-Z_][A-Z0-9_]*:-([^}]*)\}"?', war)
        v = m.group(1) if m else war.strip('"\'')
        if '$(' in v or '`' in v:
            continue
        v = re.sub(r'\$\{?([A-Z_][A-Z0-9_]*)\}?', lambda x: wart.get(x.group(1), x.group(0)), v)
        if '$' not in v:
            wart[nazwa] = v
    return wart


def _instalowana_sciezka(nazwa, tekst, domyslne):
    """Gdzie skrypt jest zainstalowany: z komentarza „sudo /ścieżka/nazwa …” albo <katalog>/bin/<nazwa>."""
    for linia in tekst.split('\n')[:40]:
        if not linia.lstrip().startswith('#'):
            continue
        m = re.search(r'sudo\s+(/[\w./-]*/%s)\b' % re.escape(nazwa), linia)
        if m:
            return m.group(1)
    for v in domyslne.values():
        if v.startswith('/') and os.path.isfile(os.path.join(v, 'bin', nazwa)):
            return os.path.join(v, 'bin', nazwa)
    return None


def wykryj(pid, mapa):
    """Proponowane ustawienia wgrywania na podstawie skryptów z paczki."""
    konf = {'wgraj': '', 'wroc': '', 'obecna': '', 'skrypt_wgraj': '', 'skrypt_wroc': ''}
    wyj = []
    skrypty = _skrypty(pid, mapa)
    for rel, nazwa, t in skrypty:
        rodzaj = 'wgraj' if re.fullmatch(NAZWY_WGRAJ, nazwa) else ('wroc' if re.fullmatch(NAZWY_WROC, nazwa) else None)
        if not rodzaj or konf[rodzaj]:
            continue
        dom = domyslne_sh(t)
        sciezka = _instalowana_sciezka(nazwa, t, dom)
        konf['skrypt_' + rodzaj] = rel
        if sciezka:
            konf[rodzaj] = 'sudo -n %s%s' % (sciezka, ' {paczka}' if rodzaj == 'wgraj' else '')
            wyj.append('%s z paczki jest zainstalowany jako %s%s' % (rel, sciezka, '' if os.path.exists(sciezka) else ' (na tym urządzeniu go nie ma!)'))
        if not konf['obecna'] and 'current' in t:
            for v in dom.values():
                if v.startswith('/') and os.path.isdir(os.path.join(v, 'current')):
                    konf['obecna'] = os.path.join(v, 'current')
            if not konf['obecna']:
                kand = [v for k, v in dom.items() if v.startswith('/') and 'ROOT' in k]
                if kand:
                    konf['obecna'] = os.path.join(kand[0], 'current')
    if konf['obecna']:
        wyj.append('działająca wersja: %s' % konf['obecna'])
    if not konf['wgraj']:
        wyj.append('nie znalazłem skryptu wgrywania — wpisz polecenie ręcznie ({paczka} = ścieżka do gotowej paczki)')
    konf['wyjasnienie'] = '; '.join(wyj)
    return konf


def _wersja_z_tekstu(t, nazwa):
    m = re.search(r'^\s*(?:const\s+|let\s+|var\s+)?%s\s*=\s*[\'"]([^\'"]+)[\'"]' % re.escape(nazwa), t, re.M)
    return m.group(1) if m else None


def glowna_wersja(mapa):
    """Stała wersji apki: z pliku startowego głównej apki, a jak tam nie ma — pierwsza znaleziona."""
    start = mapa['aplikacje'][0]['start'] if mapa['aplikacje'] else None
    w = [v for v in mapa['wersje'] if v['plik'] == start] or [v for v in mapa['wersje'] if v['plik'].endswith('.py')] or mapa['wersje']
    return w[0] if w else None


def wersja_w_katalogu(katalog, wer):
    """Wersja zainstalowana na serwerze — ta sama stała w tym samym pliku."""
    if not katalog or not wer:
        return None
    try:
        with open(os.path.join(katalog, wer['plik']), encoding='utf-8', errors='replace') as f:
            return _wersja_z_tekstu(f.read(), wer['nazwa'])
    except OSError:
        return None


def porownaj_wersje(a, b):
    """-1 / 0 / 1 — po liczbach (1.749 < 1.750, 1.9 < 1.10 nie ma sensu przy wersjach z zerami, więc liczby całe po kropce)."""
    if a == b:
        return 0
    ta = [int(x) for x in re.findall(r'\d+', a or '')]
    tb = [int(x) for x in re.findall(r'\d+', b or '')]
    return (ta > tb) - (ta < tb)


def sudo_dozwolone(polecenie, przykladowa_paczka=''):
    """Czy „sudo -n …” przejdzie bez hasła — sudo -n -l <program> <argumenty> (z przykładową ścieżką paczki,
    bo wpis w sudoers pozwala tylko na paczki z katalogu danych Lupy)."""
    cz = shlex.split((polecenie or '').replace('{paczka}', shlex.quote(przykladowa_paczka or '/x.tar.gz')))
    if len(cz) < 3 or cz[0] != 'sudo':
        return None
    reszta = [c for c in cz[1:] if c not in ('-n', '--non-interactive')]
    if not reszta or not shutil.which('sudo'):
        return False
    try:
        return subprocess.run(['sudo', '-n', '-l'] + reszta, capture_output=True, timeout=8).returncode == 0
    except Exception:
        return False


def stan(pid, konf, mapa, mapa_org):
    wer = glowna_wersja(mapa)
    wer_o = glowna_wersja(mapa_org)
    obecna = os.path.realpath(konf['obecna']) if konf.get('obecna') and os.path.exists(konf['obecna']) else None
    s = {'robocza': wer and wer['wartosc'], 'oryginal': wer_o and wer_o['wartosc'], 'stala': wer and '%s (%s)' % (wer['nazwa'], wer['plik']),
         'serwer': wersja_w_katalogu(obecna, wer or wer_o), 'katalog_serwera': obecna, 'uwagi': []}
    cz = [c for c in shlex.split(konf.get('wgraj') or '') if c not in ('sudo', 'bash', 'sh', 'env') and not c.startswith('-') and '{' not in c and '=' not in c]
    prog = cz[0] if cz else None
    s['polecenie_jest'] = bool(prog and (os.path.exists(prog) or (not prog.startswith('/') and shutil.which(prog))))
    s['sudo'] = sudo_dozwolone(konf.get('wgraj'), projekty.sciezka(pid, 'wydania', 'sprawdzenie.tar.gz'))

    def uw(poziom, tekst):
        s['uwagi'].append({'stan': poziom, 'tekst': tekst})
    if not konf.get('wgraj'):
        uw('błąd', 'Brak polecenia wgrywania — uzupełnij ustawienia niżej.')
    elif not s['polecenie_jest']:
        uw('błąd', 'Na tym urządzeniu nie ma %s — Lupa musi stać na tym samym serwerze co apka.' % prog)
    elif s['sudo'] is False:
        uw('błąd', 'Lupa nie ma pozwolenia na sudo dla tego polecenia — uruchom instalator Lupy z opcją --wgraj (patrz README).')
    if s['serwer'] and s['oryginal']:
        r = porownaj_wersje(s['serwer'], s['oryginal'])
        if r > 0:
            uw('błąd', 'Na serwerze działa NOWSZA wersja (%s) niż ta, od której zaczynałeś (%s). Wgranie jej zastąpi — '
                       'np. zmiany wgrane w międzyczasie z innej rozmowy przepadną. Lepiej: zaimportuj wersję z serwera i nanieś zmiany na nią.' % (s['serwer'], s['oryginal']))
        elif r < 0:
            uw('uwaga', 'Na serwerze działa starsza wersja (%s) niż Twój oryginał (%s).' % (s['serwer'], s['oryginal']))
        else:
            uw('ok', 'Na serwerze działa ta sama wersja, od której zaczynałeś (%s).' % s['serwer'])
    elif konf.get('obecna') and not obecna:
        uw('uwaga', 'Nie widzę działającej wersji w %s.' % konf['obecna'])
    if s['robocza'] and s['serwer'] and s['robocza'] == s['serwer']:
        uw('uwaga', 'Twoja wersja ma ten sam numer co działająca (%s) — podbij wersję, żeby dało się je odróżnić.' % s['robocza'])
    return s


def historia(pid):
    try:
        with open(projekty.sciezka(pid, 'wdrozenia.json'), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _dopisz_historie(pid, wpis):
    h = [wpis] + historia(pid)
    p = projekty.sciezka(pid, 'wdrozenia.json')
    with open(p + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(h[:50], f, ensure_ascii=False, indent=1)
    os.replace(p + '.tmp', p)


def _wykonaj(zad, polecenie, limit=900):
    zad['log'].append('$ ' + polecenie)
    proc = subprocess.Popen(polecenie, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                            text=True, errors='replace', start_new_session=True)
    t0 = time.time()
    for linia in proc.stdout:
        zad['log'].append(linia.rstrip('\n'))
        if time.time() - t0 > limit:
            proc.kill()
            zad['log'].append('(przerwane — trwało dłużej niż %d s)' % limit)
            break
    return proc.wait()


def wgraj(zad, pid, konf, paczka, wersja):
    """Uruchamia skrypt wgrywania z gotową paczką. Skrypt sam sprawdza nową wersję i w razie czego wraca do poprzedniej."""
    rc = _wykonaj(zad, konf['wgraj'].replace('{paczka}', shlex.quote(paczka)))
    ok = rc == 0
    zad['log'].append('WYNIK: %s' % ('OK — nowa wersja działa' if ok else 'BŁĄD (kod %d) — skrypt powinien był wrócić do poprzedniej wersji' % rc))
    wpis = {'czas': time.time(), 'rodzaj': 'wgranie', 'wersja': wersja, 'ok': ok, 'kod': rc, 'paczka': os.path.basename(paczka),
            'log': zad['log'][-60:]}
    _dopisz_historie(pid, wpis)
    return wpis


def wroc(zad, pid, konf, do_wersji=None):
    pol = konf['wroc'] + (' ' + shlex.quote(do_wersji) if do_wersji else '')
    rc = _wykonaj(zad, pol)
    wpis = {'czas': time.time(), 'rodzaj': 'powrót', 'wersja': do_wersji or '(poprzednia)', 'ok': rc == 0, 'kod': rc, 'log': zad['log'][-60:]}
    zad['log'].append('WYNIK: %s' % ('OK' if rc == 0 else 'BŁĄD (kod %d)' % rc))
    _dopisz_historie(pid, wpis)
    return wpis
