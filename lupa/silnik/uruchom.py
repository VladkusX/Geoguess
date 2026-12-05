"""Uruchamianie analizowanej aplikacji w „piaskownicy” (na innym porcie, z osobnym katalogiem danych) i zadania w tle.

Piaskownica oznacza: Twoja apka startuje z kopii (oryginał albo robocza), a zmienne środowiskowe typu *_DATA
wskazują na pusty katalog testowy — dzięki temu test nie nadpisze prawdziwych danych ani konfiguracji.
"""
import re, shutil, os, sys, time, json, shlex, signal, socket, threading, subprocess, http.server, functools, urllib.request
from . import projekty

_PROCESY = {}            # (pid, wersja) → {'proc' | 'httpd', 'port', 'log', 'start'}
_LOCK = threading.RLock()


def wolny_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def wykryj_konfiguracje(pid, mapa):
    """Domyślne ustawienia uruchamiania na podstawie mapy projektu."""
    ap = mapa['aplikacje'][0] if mapa['aplikacje'] else None
    if not ap:
        szkielet = next((p['plik'] for p in mapa['pliki'] if p['plik'].endswith('index.html') and p['rola'] in ('frontend', 'start')), None)
        return {'tryb': 'statyczny', 'katalog': os.path.dirname(szkielet) if szkielet else '.', 'polecenie': '', 'env': {}, 'gotowosc': '/',
                'trasy': ['/'], 'wyjasnienie': 'Brak serwera — Lupa poda pliki przez własny prosty serwer.'}
    env, wyj = {}, []
    nazwy = sorted({e['nazwa'] for e in mapa['env'] if e['aplikacja'] == ap['katalog']})
    for n in nazwy:
        N = n.upper()
        if 'PORT' in N:
            env[n] = '{port}'
            wyj.append('%s = port przydzielony przez Lupę' % n)
        elif N.endswith(('_DATA', '_DANE', '_DIR', '_HOME')) or N in ('DATA_DIR',):
            env[n] = '{dane}'
            wyj.append('%s = pusty katalog testowy (prawdziwe dane bezpieczne)' % n)
        elif 'NO_BG' in N or N.endswith('_TEST') or N == 'TESTING':
            env[n] = '1'
            wyj.append('%s = 1 (wyłącza pracę w tle / tryb testowy)' % n)
        elif N.endswith('_CONFIG') or N.endswith('_CFG'):
            env[n] = '{dane}/config.yaml'
            wyj.append('%s = plik w katalogu testowym' % n)
    if not any(v == '{port}' for v in env.values()):
        wyj.append('Apka nie czyta portu ze zmiennej — działa na swoim stałym porcie; wpisz go niżej w polu „port”.')
    startowe = _dane_startowe(pid, mapa, ap) if '{dane}' in env.values() else ''
    if startowe:
        wyj.append('przed startem Lupa skopiuje do katalogu testowego przykładowe dane z „%s” (np. plik konfiguracji)' % startowe)
    pamiec = _pamiec_powitan(pid, mapa)
    if pamiec:
        wyj.append('w testach przeglądarka ma już „odhaczone” okienka: %s' % ', '.join(pamiec))
    hashe = sorted(h for h in mapa.get('hashe', {}) if not h.endswith('/') and h.count('/') <= 2)
    return {'tryb': 'python', 'pamiec': pamiec, 'klikaj': [], 'katalog': ap['katalog'], 'polecenie': '{python} ' + os.path.basename(ap['start']), 'env': env,
            'gotowosc': '/', 'port_staly': None, 'trasy': ['/'] + ['/' + h for h in hashe][:40], 'dane_startowe': startowe,
            'wyjasnienie': '; '.join(wyj)}


_KAT_DANYCH = {'dane', 'data', 'fixtures', 'fixture', 'testdata', 'test_data', 'przyklad', 'example', 'sample'}
_KONFIGI = ('.yaml', '.yml', '.json', '.ini', '.toml', '.cfg', '.conf')


def _dane_startowe(pid, mapa, ap):
    """Szuka w paczce folderu z przykładowymi danymi (zwykle przy testach), w którym leży plik konfiguracji,
    o który pyta kod apki — np. testy/dane/panel.yaml, gdy app.py czyta 'panel.yaml' z katalogu danych."""
    kod = ''
    for p in mapa['pliki']:
        if p['plik'].endswith('.py') and p.get('aplikacja') == ap['katalog'] and p.get('rola') not in ('testy', 'narzędzia'):
            try:
                kod += projekty.czytaj(pid, p['plik'])[:400000].decode('utf-8', 'replace')
            except Exception:
                pass
    kandydaci = {}
    for p in mapa['pliki']:
        rel = p['plik']
        kat, nazwa = os.path.split(rel)
        ost = os.path.basename(kat).lower()
        if not nazwa.endswith(_KONFIGI) or not (ost in _KAT_DANYCH or re.search(r'(^|[-_])(dane|data|fixtures?)($|[-_])', ost)):
            continue
        if re.search(r'''['"]%s['"]''' % re.escape(nazwa), kod):
            kandydaci[kat] = kandydaci.get(kat, 0) + 1
    if not kandydaci:
        return ''
    return max(kandydaci, key=lambda k: (kandydaci[k], os.path.basename(k).lower() in _KAT_DANYCH, -k.count('/'), k))


def _pamiec_powitan(pid, mapa):
    """Klucze localStorage typu „pushAsked”, „introSeen” — ustawione na 1 nie pokazują okienek powitalnych w testach."""
    klucze = set()
    for p in mapa['pliki']:
        if p['jezyk'] in ('js', 'html') and p.get('rola') not in ('testy', 'narzędzia'):
            try:
                t = projekty.czytaj(pid, p['plik'])[:600000].decode('utf-8', 'replace')
            except Exception:
                continue
            for k in re.findall(r'''localStorage\.getItem\(\s*['"]([\w.-]{2,40})['"]''', t):
                if re.search(r'(asked|seen|intro|welcome|onboard|tour|dismiss)', k, re.I):
                    klucze.add(k)
    return {k: '1' for k in sorted(klucze)[:10]}


def _skopiuj_startowe(zrodlo, dane, limit=50 * 1024 * 1024):
    """Kopiuje przykładowe dane do katalogu testowego — tylko pliki, których tam jeszcze nie ma (zmiany zrobione przez apkę zostają)."""
    ile = 0
    for kat, podkat, pliki in os.walk(zrodlo):
        cel = os.path.join(dane, os.path.relpath(kat, zrodlo))
        os.makedirs(cel, exist_ok=True)
        for n in pliki:
            a, b = os.path.join(kat, n), os.path.join(cel, n)
            if not os.path.exists(b) and not os.path.islink(a) and os.path.getsize(a) <= limit:
                shutil.copy2(a, b)
                ile += 1
    return ile


def _rozwin(tekst, port, dane):
    return str(tekst).replace('{port}', str(port)).replace('{dane}', dane).replace('{python}', shlex.quote(sys.executable))


def stan(pid, wersja='robocza'):
    with _LOCK:
        p = _PROCESY.get((pid, wersja))
        if not p:
            return {'dziala': False}
        zyje = p['httpd'] is not None or (p['proc'] and p['proc'].poll() is None)
        return {'dziala': zyje, 'port': p['port'], 'url': 'http://127.0.0.1:%d' % p['port'], 'start': p['start'],
                'kod_wyjscia': None if zyje or not p['proc'] else p['proc'].returncode}


def log(pid, wersja='robocza', ile=200):
    with _LOCK:
        p = _PROCESY.get((pid, wersja))
    if not p or not os.path.exists(p['log']):
        return ''
    with open(p['log'], 'rb') as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - 60000))
        return '\n'.join(f.read().decode('utf-8', 'replace').split('\n')[-ile:])


def start(pid, wersja='robocza', konf=None, czekaj=40):
    """Start apki. Zwraca stan; przy błędzie startu — wyjątek z końcówką dziennika."""
    stop(pid, wersja)
    m = projekty.meta(pid)
    konf = konf or m.get('uruchom')
    if not konf:
        raise projekty.BladProjektu('brak konfiguracji uruchamiania — otwórz zakładkę Testy')
    katalog = projekty.sciezka(pid, wersja, konf.get('katalog') or '.')
    dane = projekty.sciezka(pid, 'piaskownica', wersja)
    os.makedirs(dane, exist_ok=True)
    skopiowane = 0
    if konf.get('dane_startowe'):
        zrodlo = projekty.sciezka(pid, wersja, konf['dane_startowe'])
        if os.path.isdir(zrodlo):
            skopiowane = _skopiuj_startowe(zrodlo, dane)
    port = int(konf.get('port_staly') or 0) or wolny_port()
    plik_log = projekty.sciezka(pid, 'piaskownica', wersja + '.log')
    if konf.get('tryb') == 'statyczny':
        handler = functools.partial(_CichyHandler, directory=katalog)
        httpd = http.server.ThreadingHTTPServer(('127.0.0.1', port), handler)
        threading.Thread(target=httpd.serve_forever, daemon=True, name='lupa-static').start()
        with _LOCK:
            _PROCESY[(pid, wersja)] = {'proc': None, 'httpd': httpd, 'port': port, 'log': plik_log, 'start': time.time()}
        open(plik_log, 'w').write('Serwer plików Lupy: %s\n' % katalog)
        return stan(pid, wersja)
    env = dict(os.environ)
    for k, v in (konf.get('env') or {}).items():
        env[k] = _rozwin(v, port, dane)
    env.setdefault('PYTHONUNBUFFERED', '1')
    polecenie = _rozwin(konf.get('polecenie') or '', port, dane)
    if not polecenie.strip():
        raise projekty.BladProjektu('puste polecenie startu')
    f = open(plik_log, 'w')
    f.write('$ %s\n(katalog: %s)\n' % (polecenie, katalog))
    if konf.get('dane_startowe'):
        f.write('(dane startowe z %s: skopiowano %d nowych plików do katalogu testowego)\n' % (konf['dane_startowe'], skopiowane))
    f.flush()
    proc = subprocess.Popen(polecenie, shell=True, cwd=katalog, env=env, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)
    with _LOCK:
        _PROCESY[(pid, wersja)] = {'proc': proc, 'httpd': None, 'port': port, 'log': plik_log, 'start': time.time()}
    url = 'http://127.0.0.1:%d%s' % (port, konf.get('gotowosc') or '/')
    t0 = time.time()
    while time.time() - t0 < czekaj:
        if proc.poll() is not None:
            raise projekty.BladProjektu('apka zakończyła się zaraz po starcie (kod %s):\n%s' % (proc.returncode, log(pid, wersja, 30)))
        try:
            urllib.request.urlopen(url, timeout=2)
            return stan(pid, wersja)
        except urllib.error.HTTPError:
            return stan(pid, wersja)             # odpowiada (nawet 404/500) = żyje
        except Exception:
            time.sleep(0.3)
    stop(pid, wersja)
    raise projekty.BladProjektu('apka nie odpowiedziała w %d s pod %s:\n%s' % (czekaj, url, log(pid, wersja, 30)))


def stop(pid, wersja='robocza'):
    with _LOCK:
        p = _PROCESY.pop((pid, wersja), None)
    if not p:
        return
    if p['httpd']:
        p['httpd'].shutdown()
        p['httpd'].server_close()
        return
    proc = p['proc']
    if proc.poll() is None:
        try:
            os.killpg(proc.pid, signal.SIGTERM)          # cała grupa procesów (apka + jej dzieci), nic poza nią
            proc.wait(5)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass


def stop_wszystkie():
    for k in list(_PROCESY):
        stop(*k)


class _CichyHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


# ------------------------------------------------------------------ zadania w tle (testy trwają długo)

_ZADANIA = {}


def zadanie(nazwa, fn, *args, **kw):
    """Uruchamia fn(zad, …) w wątku. zad['log'] — lista linii, zad['wynik'] — wynik końcowy."""
    zid = 'z%d' % (time.time() * 1000)
    zad = {'id': zid, 'nazwa': nazwa, 'stan': 'trwa', 'log': [], 'wynik': None, 'start': time.time(), 'koniec': None}
    _ZADANIA[zid] = zad

    def biegnij():
        try:
            zad['wynik'] = fn(zad, *args, **kw)
            zad['stan'] = 'gotowe'
        except Exception as e:
            zad['log'].append('BŁĄD: %s' % e)
            zad['stan'] = 'błąd'
        zad['koniec'] = time.time()
    threading.Thread(target=biegnij, daemon=True, name='lupa-' + nazwa).start()
    for stare in sorted(_ZADANIA)[:-30]:
        _ZADANIA.pop(stare, None)
    return zad


def pobierz_zadanie(zid, od=0):
    z = _ZADANIA.get(zid)
    if not z:
        return None
    return dict(z, log=z['log'][od:], log_dl=len(z['log']))
