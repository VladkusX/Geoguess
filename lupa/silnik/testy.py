"""Testy Playwright: test dymny (czy każda podstrona się otwiera bez błędów), zrzuty PC + telefon,
porównanie wyglądu oryginał ↔ robocza oraz uruchamianie testów, które są w samej paczce (pytest, Playwright JS/PY).

Playwright dla Pythona: pip install playwright && python -m playwright install chromium
"""
import os, re, sys, json, time, shutil, subprocess
from . import projekty, uruchom

ROZMIARY = {
    'pc': {'viewport': {'width': 1366, 'height': 900}},
    'telefon': {'viewport': {'width': 390, 'height': 844}, 'is_mobile': True, 'has_touch': True, 'device_scale_factor': 2},
}


def dostepny():
    try:
        import playwright.sync_api  # noqa: F401
        return True, ''
    except ImportError:
        return False, 'Brak Playwright dla Pythona. Zainstaluj: pip install playwright && python -m playwright install chromium'


def _przegladarka(p):
    sciezka = os.environ.get('LUPA_CHROMIUM')
    return p.chromium.launch(executable_path=sciezka) if sciezka else p.chromium.launch()


def _nazwa(trasa):
    return re.sub(r'[^\w-]+', '_', trasa.strip('/#') or 'start')[:60]


def _skrypt_pamieci(pamiec):
    """Wpisy localStorage ustawiane, zanim strona się załaduje (np. „okienko powitalne już widziane”)."""
    return 'try{%s}catch(e){}' % ''.join('localStorage.setItem(%s,%s);' % (json.dumps(str(k)), json.dumps(str(v))) for k, v in (pamiec or {}).items())


def _klikaj(pg, selektory, zad=None):
    """Klika elementy, które zasłaniają apkę (wybór profilu, baner cookies…) — tylko jeśli są widoczne."""
    for sel in selektory or []:
        try:
            el = pg.locator(sel).first
            if el.is_visible(timeout=300):
                el.click(timeout=2000)
                pg.wait_for_timeout(700)
        except Exception:
            pass


def test_dymny(zad, pid, wersja, trasy, katalog, rozmiary=('pc', 'telefon'), czekaj_ms=1500, konf=None):
    """Odwiedza każdą trasę w każdym rozmiarze. Zbiera błędy JS, błędy konsoli, nieudane zapytania i zrzuty."""
    konf = konf or {}
    from playwright.sync_api import sync_playwright
    st = uruchom.stan(pid, wersja)
    if not st.get('dziala'):
        raise projekty.BladProjektu('apka (%s) nie działa — najpierw ją uruchom' % wersja)
    base = st['url']
    os.makedirs(katalog, exist_ok=True)
    wyniki = []
    with sync_playwright() as p:
        b = _przegladarka(p)
        for rozm in rozmiary:
            ctx = b.new_context(**ROZMIARY[rozm])
            if konf.get('pamiec'):
                ctx.add_init_script(_skrypt_pamieci(konf['pamiec']))
            for trasa in trasy:
                pg = ctx.new_page()
                bledy, konsola, siec = [], [], []
                pg.on('pageerror', lambda e, b_=bledy: b_.append(str(e)[:400]))
                pg.on('console', lambda m, k=konsola: k.append(m.text[:300]) if m.type == 'error' else None)

                def odp(r, s=siec):
                    if r.status >= 400 and r.url.startswith(base):
                        s.append('%d %s' % (r.status, r.url[len(base):][:160]))
                pg.on('response', odp)
                pg.on('requestfailed', lambda r, s=siec: s.append('NIEUDANE %s' % r.url[:160]) if r.url.startswith(base) else None)
                t0 = time.time()
                try:
                    pg.goto(base + trasa, wait_until='load', timeout=20000)
                    pg.wait_for_timeout(czekaj_ms)
                    if konf.get('klikaj'):
                        _klikaj(pg, konf['klikaj'])
                    blad_otw = None
                except Exception as e:
                    blad_otw = str(e).split('\n')[0][:300]
                plik = '%s_%s.png' % (rozm, _nazwa(trasa))
                try:
                    pg.screenshot(path=os.path.join(katalog, plik))
                except Exception:
                    plik = None
                w = {'trasa': trasa, 'rozmiar': rozm, 'zrzut': plik, 'bledy_js': bledy, 'konsola': konsola, 'siec': siec,
                     'blad_otwarcia': blad_otw, 'czas': round(time.time() - t0, 2)}
                w['ok'] = not bledy and not blad_otw and not any(s.startswith('5') for s in siec)
                wyniki.append(w)
                zad['log'].append('%s %-8s %-28s %s' % ('✔' if w['ok'] else '✘', rozm, trasa,
                                                        '' if w['ok'] else (blad_otw or (bledy[:1] or [''])[0] or ', '.join(siec[:2]))[:160]))
                pg.close()
            ctx.close()
        b.close()
    raport = {'wersja': wersja, 'czas': time.time(), 'wyniki': wyniki, 'ok': all(w['ok'] for w in wyniki),
              'katalog': os.path.relpath(katalog, projekty.sciezka(pid))}
    with open(os.path.join(katalog, 'raport.json'), 'w', encoding='utf-8') as f:
        json.dump(raport, f, ensure_ascii=False, indent=1)
    zad['log'].append('WYNIK: %s (%d/%d bez błędów)' % ('OK' if raport['ok'] else 'BŁĄD', sum(w['ok'] for w in wyniki), len(wyniki)))
    return raport


def porownaj_zrzuty(a, b, cel):
    """Różnica pikseli dwóch zrzutów → (procent zmienionych, plik z zaznaczeniem na czerwono)."""
    from PIL import Image, ImageChops
    ia, ib = Image.open(a).convert('RGB'), Image.open(b).convert('RGB')
    if ia.size != ib.size:
        ib = ib.resize(ia.size)
    roz = ImageChops.difference(ia, ib).convert('L').point(lambda v: 255 if v > 24 else 0)
    zmienione = roz.histogram()[255]
    proc = 100.0 * zmienione / (ia.size[0] * ia.size[1])
    if zmienione:
        tlo = Image.blend(ib, Image.new('RGB', ib.size, (0, 0, 0)), 0.55)
        czerwony = Image.new('RGB', ib.size, (255, 40, 60))
        tlo.paste(czerwony, mask=roz)
        tlo.save(cel)
    return round(proc, 3), os.path.basename(cel) if zmienione else None


def porownanie(zad, pid, trasy, konf, katalog, rozmiary=('pc', 'telefon')):
    """Oryginał i robocza uruchamiane PO KOLEI (działa też z apką na stałym porcie), potem różnice zrzutów."""
    raporty = {}
    for wersja in ('oryginal', 'robocza'):
        zad['log'].append('— uruchamiam %s …' % wersja)
        uruchom.start(pid, wersja, konf)
        try:
            raporty[wersja] = test_dymny(zad, pid, wersja, trasy, os.path.join(katalog, wersja), rozmiary, konf=konf)
        finally:
            uruchom.stop(pid, wersja)
    pary = []
    for wo in raporty['oryginal']['wyniki']:
        wr = next((x for x in raporty['robocza']['wyniki'] if x['trasa'] == wo['trasa'] and x['rozmiar'] == wo['rozmiar']), None)
        if not wr or not wo['zrzut'] or not wr['zrzut']:
            continue
        proc, plik = porownaj_zrzuty(os.path.join(katalog, 'oryginal', wo['zrzut']), os.path.join(katalog, 'robocza', wr['zrzut']),
                                     os.path.join(katalog, 'roznica_' + wo['zrzut']))
        pary.append({'trasa': wo['trasa'], 'rozmiar': wo['rozmiar'], 'procent': proc, 'oryginal': 'oryginal/' + wo['zrzut'],
                     'robocza': 'robocza/' + wr['zrzut'], 'roznica': plik, 'nowe_bledy': [e for e in wr['bledy_js'] if e not in wo['bledy_js']],
                     'naprawione_bledy': [e for e in wo['bledy_js'] if e not in wr['bledy_js']]})
        zad['log'].append('%-8s %-28s zmiana %.2f%%%s' % (wo['rozmiar'], wo['trasa'], proc, '  ⚠ nowe błędy JS' if pary[-1]['nowe_bledy'] else ''))
    wynik = {'czas': time.time(), 'pary': pary, 'katalog': os.path.relpath(katalog, projekty.sciezka(pid)),
             'ok': raporty['robocza']['ok'] and not any(p['nowe_bledy'] for p in pary)}
    with open(os.path.join(katalog, 'porownanie.json'), 'w', encoding='utf-8') as f:
        json.dump(wynik, f, ensure_ascii=False, indent=1)
    return wynik


def testy_projektu(zad, pid, lista, konf):
    """Uruchamia wybrane testy z paczki na działającej kopii roboczej. Werdykt: kod wyjścia + „WYNIK: OK/BŁĄD” + PAGEERR."""
    root = projekty.sciezka(pid, 'robocza')
    st = uruchom.stan(pid, 'robocza')
    if not st.get('dziala'):
        zad['log'].append('— uruchamiam kopię roboczą …')
        st = uruchom.start(pid, 'robocza', konf)
    env = dict(os.environ, PORT=str(st['port']), BASE_URL=st['url'], LUPA_URL=st['url'], PYTHONUNBUFFERED='1',
               LUPA_KOD=projekty.sciezka(pid, 'robocza', konf.get('katalog') or '.'))
    node_moduly = [d for d in ('/opt/node-tools/node_modules', '/usr/lib/node_modules', '/usr/local/lib/node_modules') if os.path.isdir(d)]
    if node_moduly:
        env['NODE_PATH'] = os.pathsep.join(node_moduly + [env.get('NODE_PATH', '')]).strip(os.pathsep)
    wyniki = []
    for t in lista:
        rel, rodzaj = t['plik'], t['rodzaj']
        sciezka = projekty.plik_roboczy(pid, rel)
        katalog = os.path.dirname(sciezka)
        if rodzaj == 'pytest':
            cmd = [sys.executable, '-m', 'pytest', '-q', '-x', '--no-header', '-p', 'no:cacheprovider', sciezka]
        elif rodzaj == 'playwright-js':
            cmd = ['node', sciezka]
        else:
            cmd = [sys.executable, sciezka]
        zad['log'].append('▶ %s' % rel)
        t0 = time.time()
        try:
            r = subprocess.run(cmd, cwd=katalog, env=env, capture_output=True, text=True, timeout=int(t.get('limit') or 300))
            wyj, kod = (r.stdout + r.stderr)[-20000:], r.returncode
        except subprocess.TimeoutExpired as e:
            wyj, kod = ((e.stdout or b'').decode('utf-8', 'replace') if isinstance(e.stdout, bytes) else (e.stdout or '')) + '\n[przekroczony limit czasu]', -1
        except FileNotFoundError as e:
            wyj, kod = 'Nie da się uruchomić: %s' % e, -2
        ok = kod == 0 and 'WYNIK: BŁĄD' not in wyj and 'PAGEERR' not in wyj
        if 'WYNIK: OK' in wyj and kod == 0:
            ok = True
        wyniki.append({'plik': rel, 'rodzaj': rodzaj, 'ok': ok, 'kod': kod, 'czas': round(time.time() - t0, 1), 'wyjscie': wyj})
        for l in [l for l in wyj.split('\n') if re.search(r'WYNIK|BŁĄD|Error|FAILED|passed|failed|PAGEERR', l)][-6:]:
            zad['log'].append('   ' + l[:220])
        zad['log'].append('%s %s (%.1f s)' % ('✔' if ok else '✘', rel, time.time() - t0))
    return {'wyniki': wyniki, 'ok': all(w['ok'] for w in wyniki), 'czas': time.time()}


def sprawdz_skladnie(pid, pliki_rel):
    """Python: compile(); JS: node --check (jeśli jest node). Zwraca listę problemów."""
    problemy = []
    node = shutil.which('node')
    for rel in pliki_rel:
        p = projekty.plik_roboczy(pid, rel)
        if rel.endswith('.py') or _shebang_py(p):
            try:
                compile(open(p, encoding='utf-8').read(), rel, 'exec')
            except SyntaxError as e:
                problemy.append({'plik': rel, 'linia': e.lineno, 'tekst': 'Python: %s' % e.msg})
            except UnicodeDecodeError:
                pass
        elif rel.endswith(('.js', '.mjs', '.cjs')) and node:
            r = subprocess.run([node, '--check', p], capture_output=True, text=True, timeout=30)
            if r.returncode:
                m = re.search(r':(\d+)\n', r.stderr)
                linia = next((l for l in r.stderr.split('\n') if 'Error' in l), r.stderr.strip()[:200])
                problemy.append({'plik': rel, 'linia': int(m.group(1)) if m else 1, 'tekst': 'JS: %s' % linia[:200]})
    return problemy


def _shebang_py(p):
    try:
        with open(p, 'rb') as f:
            h = f.readline(200)
            return h.startswith(b'#!') and b'python' in h
    except OSError:
        return False
