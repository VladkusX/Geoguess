#!/usr/bin/env python3
"""Lupa — rozbieracz aplikacji. Serwer WWW (Flask): wczytuje paczki, pokazuje jak działają, pozwala zmieniać i testować.

Uruchomienie:   python3 start.py            → http://127.0.0.1:8800  (hasło wypisze się w konsoli)
Ustawienia (zmienne środowiskowe):
  LUPA_PORT=8800     port
  LUPA_HOST=127.0.0.1  adres nasłuchu (cloudflared łączy się lokalnie, więc 127.0.0.1 wystarcza)
  LUPA_HASLO=…       własne hasło (domyślnie losowe, zapisane w dane/haslo.txt)
  LUPA_DANE=…        gdzie trzymać projekty (domyślnie ./dane)
"""
import os, re, sys, json, time, hmac, hashlib, secrets, threading, http.client, urllib.parse
from flask import Flask, request, jsonify, send_from_directory, send_file, Response, abort, redirect, make_response

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from silnik import wdrozenie, projekty, struktura, uruchom, testy, wydanie, ai, pojecia, sekrety  # noqa: E402

TU = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, static_folder=None)
app.config['MAX_CONTENT_LENGTH'] = 300 * 1024 * 1024
WERSJA = '1.0'


# ================================================================== logowanie (Lupa może zmieniać kod i uruchamiać polecenia,
# więc wystawiona przez cloudflared MUSI mieć hasło)

def _sekret():
    p = os.path.join(projekty.DANE, 'sekret.bin')
    if not os.path.exists(p):
        with open(p, 'wb') as f:
            f.write(secrets.token_bytes(32))
        os.chmod(p, 0o600)
    return open(p, 'rb').read()


def _haslo():
    if os.environ.get('LUPA_HASLO'):
        return os.environ['LUPA_HASLO']
    p = os.path.join(projekty.DANE, 'haslo.txt')
    if not os.path.exists(p):
        slowa = ['lupa', 'kod', 'kafel', 'motyw', 'serwer', 'panel', 'wykres', 'klucz', 'pliki', 'test', 'widok', 'okno']
        h = '-'.join(secrets.choice(slowa) for _ in range(3)) + '-' + str(secrets.randbelow(9000) + 1000)
        with open(p, 'w') as f:
            f.write(h + '\n')
        os.chmod(p, 0o600)
    return open(p).read().strip()


SEKRET = _sekret()
_PROBY = {}


def _token(ważny_do):
    msg = str(int(ważny_do)).encode()
    return msg.decode() + '.' + hmac.new(SEKRET, msg, hashlib.sha256).hexdigest()


def _zalogowany():
    t = request.cookies.get('lupa', '')
    if '.' not in t:
        return False
    do, podpis = t.split('.', 1)
    return do.isdigit() and int(do) > time.time() and hmac.compare_digest(_token(int(do)), t)


def _ip():
    return request.headers.get('CF-Connecting-IP') or request.remote_addr or '?'


PUBLICZNE = ('/logowanie', '/zaloguj', '/static/lupa.css', '/static/ikona.svg', '/manifest.webmanifest')


@app.before_request
def straznik():
    if request.path in PUBLICZNE:
        return None
    if not _zalogowany():
        if request.path.startswith(('/api/', '/podglad/')):
            return jsonify(blad='Zaloguj się ponownie'), 401
        return redirect('/logowanie')
    # ochrona przed CSRF: zmiany tylko z naszego JS (własny nagłówek — obca strona nie może go ustawić)
    if request.path.startswith('/api/') and request.method not in ('GET', 'HEAD') and request.headers.get('X-Lupa') != '1':
        return jsonify(blad='brak nagłówka X-Lupa'), 403
    return None


@app.get('/logowanie')
def logowanie():
    return send_from_directory(os.path.join(TU, 'static'), 'logowanie.html')


@app.post('/zaloguj')
def zaloguj():
    ip = _ip()
    proby = [t for t in _PROBY.get(ip, []) if t > time.time() - 600]
    if len(proby) >= 10:
        return redirect('/logowanie?blad=limit')
    if not hmac.compare_digest((request.form.get('haslo') or '').strip().encode(), _haslo().encode()):
        _PROBY[ip] = proby + [time.time()]
        return redirect('/logowanie?blad=haslo')
    _PROBY.pop(ip, None)
    do = time.time() + 30 * 86400
    r = redirect('/')
    https = request.headers.get('X-Forwarded-Proto') == 'https' or request.is_secure
    r.set_cookie('lupa', _token(do), max_age=30 * 86400, httponly=True, samesite='Lax', secure=https)
    return r


@app.post('/wyloguj')
def wyloguj():
    r = redirect('/logowanie')
    r.delete_cookie('lupa')
    return r


# ================================================================== strona

@app.get('/')
def strona():
    r = make_response(send_from_directory(os.path.join(TU, 'static'), 'index.html'))
    r.headers['Cache-Control'] = 'no-cache'
    return r


@app.get('/static/<path:p>')
def statyczne(p):
    r = make_response(send_from_directory(os.path.join(TU, 'static'), p))
    r.headers['Cache-Control'] = 'no-cache'
    return r


@app.get('/manifest.webmanifest')
def manifest():
    return jsonify(name='Lupa', short_name='Lupa', start_url='/', display='standalone', background_color='#101214', theme_color='#101214',
                   icons=[{'src': '/static/ikona.svg', 'sizes': 'any', 'type': 'image/svg+xml'}])


@app.errorhandler(projekty.BladProjektu)
def blad_projektu(e):
    return jsonify(blad=str(e)), 400


@app.errorhandler(FileNotFoundError)
def brak_pliku(e):
    return jsonify(blad='nie ma takiego pliku'), 404


@app.errorhandler(Exception)
def blad_ogolny(e):
    from werkzeug.exceptions import HTTPException
    if isinstance(e, HTTPException):
        return e
    import traceback
    traceback.print_exc()
    if request.path.startswith('/api/'):
        return jsonify(blad='Błąd Lupy: %s: %s' % (type(e).__name__, e)), 500
    return 'Błąd Lupy: %s' % e, 500


def _j():
    return request.get_json(force=True, silent=True) or {}


# ================================================================== projekty

@app.get('/api/info')
def info():
    pw_ok, pw_powod = testy.dostepny()
    ai_ok, ai_powod = ai.dostepne()
    return jsonify(wersja=WERSJA, playwright=pw_ok, playwright_powod=pw_powod, ai=ai_ok, ai_powod=ai_powod, model=ai.MODEL)


@app.get('/api/projekty')
def lista_projektow():
    return jsonify(projekty=projekty.lista())


@app.post('/api/projekty')
def nowy_projekt():
    if 'paczka' in request.files:
        f = request.files['paczka']
        m = projekty.importuj(f.filename or 'paczka.tar.gz', f.read())
    else:
        folder = (_j().get('folder') or '').strip()
        if not folder:
            raise projekty.BladProjektu('wybierz plik paczki albo podaj folder')
        m = projekty.importuj(None, folder=folder)
    threading.Thread(target=_rozgrzej, args=(m['id'],), daemon=True).start()
    return jsonify(projekt=m)


def _rozgrzej(pid):
    """Po imporcie: policz mapę w tle (pierwszy raz trwa kilka sekund przy dużej paczce)."""
    try:
        mp = struktura.mapa(pid)
        m = projekty.meta(pid)
        if not m.get('uruchom'):
            m['uruchom'] = uruchom.wykryj_konfiguracje(pid, mp)
            projekty.zapisz_meta(pid, m)
        struktura.mapa(pid, 'oryginal')
    except Exception as e:
        print('rozgrzewanie %s: %s' % (pid, e), flush=True)


@app.delete('/api/p/<pid>')
def usun_projekt(pid):
    uruchom.stop(pid, 'robocza')
    uruchom.stop(pid, 'oryginal')
    projekty.usun(pid)
    return jsonify(ok=True)


@app.get('/api/p/<pid>/mapa')
def mapa(pid):
    m = struktura.mapa(pid)
    from collections import Counter
    return jsonify(meta=projekty.meta(pid), opowiesc=m['opowiesc'], aplikacje=m['aplikacje'], ostrzezenia=m['ostrzezenia'][:200],
                   wersje=m['wersje'], role=Counter(p['rola'] for p in m['pliki']), liczby={
                       'plikow': len(m['pliki']), 'tras': len(m['trasy']), 'wywolan': len(m['wywolania']), 'watkow': len(m['watki']),
                       'testow': len(m['testy']), 'linii': sum(p['linie'] for p in m['pliki'] if p['rola'] not in ('testy', 'narzędzia'))},
                   czesci=[{'lista': c['lista'], 'katalog': c['katalog'], 'ile': len(c['pliki']), 'start': c['start']} for c in m['czesci']],
                   sklejanie=[{'szkielet': s['szkielet'], 'ile': len(s['czesci']), 'sklejacz': s['sklejacz']} for s in m['sklejanie']],
                   env=m['env'], watki=m['watki'][:100], zmian=len(projekty.zmiany(pid)))


@app.get('/api/p/<pid>/spis')
def spis(pid):
    """Spis treści: moduły w kolejności ładowania (części backendu, części strony), z funkcjami w środku."""
    m = struktura.mapa(pid)
    po = {p['plik']: p for p in m['pliki']}
    uzyte, grupy = set(), []

    def modul(rel, nr=None, z=None):
        p = po.get(rel)
        if not p:
            return None
        uzyte.add(rel)
        el = []
        if p['rola'] not in ('testy', 'narzędzia', 'grafika', 'sekret') and p['jezyk'] not in (None, 'obraz', 'binarny'):
            try:
                a = struktura.analizuj_plik(pid, rel)
                for e in a['elementy']:
                    if e['rodzaj'] in ('funkcja', 'trasa', 'klasa', 'sekcja', 'animacja', 'warunek', 'start', 'skrypt', 'styl', 'nagłówek'):
                        el.append({'r': e['rodzaj'], 'n': e['nazwa'][:90], 'od': e['od'], 'do': e['do'],
                                   'o': (e.get('opis') or '')[:140], 't': ((e.get('szczegoly') or {}).get('trasy') or [{}])[0].get('sciezka')})
                        for d in (e.get('dzieci') or []) if e['rodzaj'] in ('skrypt', 'styl', 'klasa') else []:
                            if d['rodzaj'] in ('funkcja', 'metoda', 'sekcja', 'klasa'):
                                el.append({'r': d['rodzaj'], 'n': d['nazwa'][:90], 'od': d['od'], 'do': d['do'], 'o': (d.get('opis') or '')[:140], 'g': 1})
            except OSError:
                pass
        return {'plik': rel, 'opis': p['opis'], 'jezyk': p['jezyk'], 'rola': p['rola'], 'linie': p['linie'], 'nr': nr, 'z': z,
                'elementy': el[:600], 'sekret': bool(p['sekret'])}

    for ap in m['aplikacje']:
        kat = ap['katalog']
        nalezy = lambda r: kat == '.' or r.startswith(kat + '/')
        moduly = [modul(ap['start'])]
        for c in m['czesci']:
            if c['start'] == ap['start']:
                moduly += [modul(f, i + 1, len(c['pliki'])) for i, f in enumerate(c['pliki'])]
        grupy.append({'tytul': ('Backend — ' if kat == '.' else 'Backend (%s) — ' % ap['nazwa']) + 'start i części w kolejności ładowania', 'moduly': [x for x in moduly if x]})
        for s in m['sklejanie']:
            if nalezy(s['szkielet']):
                lst = [modul(s['szkielet'])] + [modul(c['sciezka'], i + 1, len(s['czesci'])) for i, c in enumerate(s['czesci']) if c['sciezka']]
                grupy.append({'tytul': 'Strona (%s) — części w kolejności sklejania' % s['szkielet'], 'moduly': [x for x in lst if x]})
        reszta = [modul(p['plik']) for p in m['pliki'] if p['plik'] not in uzyte and nalezy(p['plik']) and p['aplikacja'] == kat and p['rola'] in ('backend', 'frontend', 'start')]
        if [x for x in reszta if x]:
            grupy.append({'tytul': 'Pozostałe pliki aplikacji' + ('' if kat == '.' else ' (%s)' % ap['nazwa']), 'moduly': [x for x in reszta if x]})
    for rola, tytul in (('backend', 'Backend — inne'), ('frontend', 'Frontend — inne'), ('wdrożenie', 'Wdrożenie (instalacja, wgrywanie, powrót)'), ('skrypty', 'Skrypty'),
                        ('dane', 'Dane i konfiguracja'), ('dokumentacja', 'Dokumentacja'), ('sekret', 'Sekrety (ukryte)'), ('grafika', 'Grafika'),
                        ('narzędzia', 'Narzędzia deweloperskie'), ('testy', 'Testy')):
        lst = [modul(p['plik']) for p in m['pliki'] if p['plik'] not in uzyte and p['rola'] == rola]
        if lst:
            grupy.append({'tytul': tytul, 'moduly': [x for x in lst if x], 'zwiniete': rola in ('testy', 'narzędzia', 'grafika')})
    return jsonify(grupy=grupy)


@app.get('/api/p/<pid>/plik')
def plik(pid):
    rel = request.args['sciezka']
    wersja = request.args.get('wersja', 'robocza')
    a = struktura.analizuj_plik(pid, rel, wersja)
    b = projekty.czytaj(pid, rel, wersja)
    tekst = None
    if a['jezyk'] not in ('obraz', 'binarny') and projekty.czy_tekst(b):
        tekst = b.decode('utf-8', 'replace')
        if a.get('sekret') and request.args.get('pokaz') != '1':
            tekst = sekrety.zamaskuj(tekst)
            a = dict(a, zamaskowany=True)
    return jsonify(analiza=a, tresc=tekst, notatki=[n for n in projekty.notatki(pid) if n['plik'] == rel],
                   zmieniony=any(z['plik'] == rel for z in projekty.zmiany_pliku(pid, rel)), historia=projekty.historia(pid, rel)[:30])


@app.get('/api/p/<pid>/surowy')
def surowy(pid):
    p = projekty.plik_roboczy(pid, request.args['sciezka'], request.args.get('wersja', 'robocza'))
    if sekrety.sprawdz(request.args['sciezka']):
        abort(403)
    return send_file(p)


def _po_zapisie(pid, rel):
    """Wspólna odpowiedź po każdej zmianie: nowa analiza, kontrola składni, czy restartować podgląd."""
    a = struktura.analizuj_plik(pid, rel)
    problemy = testy.sprawdz_skladnie(pid, [rel])
    restart = False
    if rel.endswith('.py') and uruchom.stan(pid, 'robocza').get('dziala') and not problemy:
        try:
            uruchom.start(pid, 'robocza')
            restart = True
        except projekty.BladProjektu as e:
            problemy.append({'plik': rel, 'linia': 1, 'tekst': 'apka nie wstała po zmianie: %s' % str(e)[:600]})
    return {'analiza': a, 'skladnia': problemy, 'restart': restart, 'tresc': projekty.czytaj(pid, rel).decode('utf-8', 'replace')}


@app.post('/api/p/<pid>/plik')
def zapisz_plik(pid):
    d = _j()
    projekty.zapisz(pid, d['sciezka'], d['tresc'])
    return jsonify(ok=True, **_po_zapisie(pid, d['sciezka']))


@app.post('/api/p/<pid>/wartosc')
def zmien_wartosc(pid):
    d = _j()
    r = projekty.podmien_wartosc(pid, d['sciezka'], d['od'], d.get('do'), d['stare'], d['nowe'], d.get('kotwica'))
    return jsonify(ok=True, linia=r['linia'], **_po_zapisie(pid, d['sciezka']))


@app.post('/api/p/<pid>/blok')
def zapisz_blok(pid):
    d = _j()
    r = projekty.zapisz_blok(pid, d['sciezka'], d['od'], d['do'], d['stary'], d['nowy'])
    return jsonify(ok=True, **r, **_po_zapisie(pid, d['sciezka']))


@app.post('/api/p/<pid>/przywroc')
def przywroc(pid):
    d = _j()
    projekty.przywroc(pid, d['sciezka'], d.get('wpis'))
    return jsonify(ok=True, **_po_zapisie(pid, d['sciezka']))


@app.post('/api/p/<pid>/nowy-plik')
def nowy_plik(pid):
    d = _j()
    projekty.nowy_plik(pid, d['sciezka'], d.get('tresc', ''))
    return jsonify(ok=True)


@app.post('/api/p/<pid>/usun-plik')
def usun_plik(pid):
    projekty.usun_plik(pid, _j()['sciezka'])
    return jsonify(ok=True)


@app.get('/api/p/<pid>/zmiany')
def zmiany(pid):
    return jsonify(zmiany=projekty.zmiany(pid))


@app.get('/api/p/<pid>/roznica')
def roznica(pid):
    return jsonify(roznica=projekty.roznica(pid, request.args['sciezka']))


@app.get('/api/p/<pid>/szukaj')
def szukaj(pid):
    return jsonify(**struktura.szukaj(pid, request.args.get('q', '')))


@app.get('/api/p/<pid>/zmienne')
def zmienne(pid):
    return jsonify(zmienne=struktura.zmienne(pid))


@app.get('/api/p/<pid>/api')
def api_mapa(pid):
    m = struktura.mapa(pid)
    return jsonify(trasy=m['trasy'], wywolania=m['wywolania'], aplikacje=m['aplikacje'])


@app.post('/api/p/<pid>/notatka')
def notatka(pid):
    return jsonify(id=projekty.zapisz_notatke(pid, _j()))


@app.get('/api/pojecia')
def lista_pojec():
    return jsonify(pojecia=pojecia.wszystkie())


@app.post('/api/p/<pid>/ai')
def wyjasnij_ai(pid):
    d = _j()
    rel, od, do = d['sciezka'], int(d['od']), int(d['do'])
    if do - od > 400:
        raise projekty.BladProjektu('zaznacz mniej niż 400 linii')
    a = struktura.analizuj_plik(pid, rel)
    if a.get('sekret'):
        raise projekty.BladProjektu('ten plik wygląda na sekret — nie wysyłam go do AI')
    linie = projekty.czytaj(pid, rel).decode('utf-8', 'replace').split('\n')
    kod = '\n'.join(linie[od - 1:do])
    otacza = [e for e in a['elementy'] if e['od'] <= od and e['do'] >= do and e['rodzaj'] not in ('sekcja',)]
    kontekst = 'Opis pliku: %s\n' % (a.get('opis') or '')[:500]
    if otacza:
        kontekst += 'Fragment leży w: %s %s — %s\n' % (otacza[-1]['rodzaj'], otacza[-1]['nazwa'], (otacza[-1].get('opis') or '')[:300])
    return jsonify(**ai.wyjasnij(pid, rel, od, do, kod, kontekst))


# ================================================================== uruchamianie i testy

def _konf(pid):
    m = projekty.meta(pid)
    if not m.get('uruchom'):
        m['uruchom'] = uruchom.wykryj_konfiguracje(pid, struktura.mapa(pid))
        projekty.zapisz_meta(pid, m)
    return m['uruchom']


@app.route('/api/p/<pid>/uruchom/konf', methods=['GET', 'POST'])
def konf(pid):
    if request.method == 'POST':
        d = _j()
        m = projekty.meta(pid)
        m['uruchom'] = uruchom.wykryj_konfiguracje(pid, struktura.mapa(pid)) if d.get('od_nowa') else d['konf']
        projekty.zapisz_meta(pid, m)
    return jsonify(konf=_konf(pid), stan={w: uruchom.stan(pid, w) for w in ('robocza', 'oryginal')},
                   testy=struktura.mapa(pid)['testy'], playwright=testy.dostepny()[0])


@app.post('/api/p/<pid>/uruchom/start')
def start(pid):
    return jsonify(stan=uruchom.start(pid, _j().get('wersja', 'robocza'), _konf(pid)))


@app.post('/api/p/<pid>/uruchom/stop')
def stop(pid):
    uruchom.stop(pid, _j().get('wersja', 'robocza'))
    return jsonify(ok=True)


@app.get('/api/p/<pid>/uruchom/log')
def log(pid):
    w = request.args.get('wersja', 'robocza')
    return jsonify(log=uruchom.log(pid, w), stan=uruchom.stan(pid, w))


def _katalog_testu(pid, typ):
    k = projekty.sciezka(pid, 'testy', time.strftime('%Y%m%d-%H%M%S') + '_' + typ)
    os.makedirs(k, exist_ok=True)
    return k


@app.post('/api/p/<pid>/test/dymny')
def test_dymny(pid):
    ok, powod = testy.dostepny()
    if not ok:
        raise projekty.BladProjektu(powod)
    d = _j()
    konf_ = _konf(pid)
    wersja = d.get('wersja', 'robocza')
    trasy = d.get('trasy') or konf_.get('trasy') or ['/']
    rozm = d.get('rozmiary') or ['pc', 'telefon']
    kat = _katalog_testu(pid, 'dymny')

    def praca(zad):
        if not uruchom.stan(pid, wersja).get('dziala'):
            zad['log'].append('— uruchamiam %s …' % wersja)
            uruchom.start(pid, wersja, konf_)
        return testy.test_dymny(zad, pid, wersja, trasy, kat, rozm, konf=konf_)
    return jsonify(zadanie=uruchom.zadanie('test dymny', praca)['id'])


@app.post('/api/p/<pid>/test/porownaj')
def test_porownaj(pid):
    ok, powod = testy.dostepny()
    if not ok:
        raise projekty.BladProjektu(powod)
    d = _j()
    konf_ = _konf(pid)
    trasy = d.get('trasy') or konf_.get('trasy') or ['/']
    kat = _katalog_testu(pid, 'porownanie')
    bylo = uruchom.stan(pid, 'robocza').get('dziala')

    def praca(zad):
        try:
            return testy.porownanie(zad, pid, trasy, konf_, kat, d.get('rozmiary') or ['pc', 'telefon'])
        finally:
            if bylo:
                uruchom.start(pid, 'robocza', konf_)
    return jsonify(zadanie=uruchom.zadanie('porównanie', praca)['id'])


@app.post('/api/p/<pid>/test/projektu')
def test_projektu(pid):
    lista = _j().get('testy') or []
    if not lista:
        raise projekty.BladProjektu('zaznacz testy do uruchomienia')
    return jsonify(zadanie=uruchom.zadanie('testy projektu', testy.testy_projektu, pid, lista, _konf(pid))['id'])


@app.get('/api/zadanie/<zid>')
def zadanie(zid):
    z = uruchom.pobierz_zadanie(zid, int(request.args.get('od', 0)))
    if not z:
        abort(404)
    return jsonify(z)


@app.get('/api/p/<pid>/testy/wyniki')
def wyniki_testow(pid):
    root = projekty.sciezka(pid, 'testy')
    out = []
    for k in sorted(os.listdir(root), reverse=True)[:30]:
        for plik_ in ('porownanie.json', 'raport.json', 'robocza/raport.json', 'oryginal/raport.json'):
            p = os.path.join(root, k, plik_)
            if os.path.exists(p):
                try:
                    r = json.load(open(p, encoding='utf-8'))
                except ValueError:
                    continue
                out.append({'katalog': k, 'typ': 'porównanie' if plik_ == 'porownanie.json' else 'test dymny', 'raport': r})
                break
    return jsonify(wyniki=out)


@app.get('/api/p/<pid>/testy/plik/<path:p>')
def plik_testu(pid, p):
    return send_file(projekty.sciezka(pid, 'testy', p))


# ================================================================== wydanie

@app.get('/api/p/<pid>/wydanie')
def wydanie_stan(pid):
    return jsonify(**wydanie.lista_kontrolna(pid))


@app.post('/api/p/<pid>/wydanie/podbij')
def podbij(pid):
    d = _j()
    return jsonify(**wydanie.podbij(pid, d['plik'], d['nazwa'], d.get('nowa'), d.get('wpis')))


@app.get('/api/p/<pid>/eksport')
def eksport(pid):
    pomin = [x for x in request.args.get('pomin', '').split('\n') if x]
    nazwa, dane = projekty.eksportuj(pid, wydanie.nazwa_paczki(pid), pomin)
    return Response(dane, mimetype='application/gzip', headers={'Content-Disposition': "attachment; filename*=UTF-8''" + urllib.parse.quote(nazwa)})


# ================================================================== wgrywanie na serwer (Lupa na tym samym urządzeniu co apka)

def _konf_wdrozenia(pid):
    m = projekty.meta(pid)
    if not m.get('wdrozenie'):
        m['wdrozenie'] = wdrozenie.wykryj(pid, struktura.mapa(pid))
        projekty.zapisz_meta(pid, m)
    return m['wdrozenie']


def _potwierdz_haslem(d):
    """Wgranie / powrót zmienia działającą apkę — wymagamy hasła jeszcze raz (z tym samym limitem prób co logowanie)."""
    ip = _ip()
    proby = [t for t in _PROBY.get(ip, []) if t > time.time() - 600]
    if len(proby) >= 10:
        raise projekty.BladProjektu('za dużo prób — odczekaj 10 minut')
    if not hmac.compare_digest((d.get('haslo') or '').strip().encode(), _haslo().encode()):
        _PROBY[ip] = proby + [time.time()]
        raise projekty.BladProjektu('złe hasło')


@app.get('/api/p/<pid>/wdrozenie')
def wdrozenie_info(pid):
    k = _konf_wdrozenia(pid)
    st = wdrozenie.stan(pid, k, struktura.mapa(pid), struktura.mapa(pid, 'oryginal'))
    return jsonify(konf=k, stan=st, historia=wdrozenie.historia(pid), nazwa_paczki=wydanie.nazwa_paczki(pid))


@app.post('/api/p/<pid>/wdrozenie/konf')
def wdrozenie_konf(pid):
    d = _j()
    m = projekty.meta(pid)
    if d.get('od_nowa'):
        m['wdrozenie'] = wdrozenie.wykryj(pid, struktura.mapa(pid))
    else:
        k = dict(m.get('wdrozenie') or {})
        for pole in ('wgraj', 'wroc', 'obecna'):
            if pole in d.get('konf', {}):
                k[pole] = str(d['konf'][pole]).strip()
        m['wdrozenie'] = k
    projekty.zapisz_meta(pid, m)
    return jsonify(konf=m['wdrozenie'])


@app.post('/api/p/<pid>/wdrozenie/wgraj')
def wdrozenie_wgraj(pid):
    d = _j()
    _potwierdz_haslem(d)
    k = _konf_wdrozenia(pid)
    if not k.get('wgraj'):
        raise projekty.BladProjektu('brak polecenia wgrywania w ustawieniach')
    st = wdrozenie.stan(pid, k, struktura.mapa(pid), struktura.mapa(pid, 'oryginal'))
    blokady = [u['tekst'] for u in st['uwagi'] if u['stan'] == 'błąd']
    lk = wydanie.lista_kontrolna(pid)
    blokady += [p['tytul'] for p in lk['punkty'] if p['stan'] == 'błąd']
    if blokady and not d.get('mimo_to'):
        raise projekty.BladProjektu('wstrzymane: ' + '; '.join(blokady))
    nazwa, dane = projekty.eksportuj(pid, wydanie.nazwa_paczki(pid), d.get('pomin') or [])
    kat = projekty.sciezka(pid, 'wydania')
    os.makedirs(kat, exist_ok=True)
    paczka = os.path.join(kat, nazwa)
    with open(paczka, 'wb') as f:
        f.write(dane)
    os.chmod(paczka, 0o644)
    wersja = st['robocza']

    def praca(zad):
        zad['log'].append('Paczka: %s (%d KB)' % (paczka, len(dane) // 1024))
        return wdrozenie.wgraj(zad, pid, k, paczka, wersja)
    return jsonify(zadanie=uruchom.zadanie('wgranie ' + (wersja or nazwa), praca)['id'])


@app.post('/api/p/<pid>/wdrozenie/wroc')
def wdrozenie_wroc(pid):
    d = _j()
    _potwierdz_haslem(d)
    k = _konf_wdrozenia(pid)
    if not k.get('wroc'):
        raise projekty.BladProjektu('brak polecenia powrotu w ustawieniach')
    do = (d.get('do') or '').strip() or None
    if do and not re.fullmatch(r'[\w.-]{1,40}', do):
        raise projekty.BladProjektu('zła wersja')
    return jsonify(zadanie=uruchom.zadanie('powrót', lambda zad: wdrozenie.wroc(zad, pid, k, do))['id'])


@app.post('/api/p/<pid>/wdrozenie/nowa-baza')
def wdrozenie_nowa_baza(pid):
    nazwa = wydanie.nazwa_paczki(pid)
    for w in ('oryginal', 'robocza'):
        uruchom.stop(pid, w)
    projekty.nowa_baza(pid, nazwa)                 # ustawienia uruchamiania i wgrywania zostają
    return jsonify(ok=True, nazwa=nazwa)


@app.post('/api/p/<pid>/wdrozenie/import-z-serwera')
def wdrozenie_import(pid):
    k = _konf_wdrozenia(pid)
    kat = os.path.realpath(k.get('obecna') or '')
    if not k.get('obecna') or not os.path.isdir(kat):
        raise projekty.BladProjektu('nie widzę działającej wersji (ustaw „katalog działającej wersji”)')
    st = wdrozenie.stan(pid, k, struktura.mapa(pid), struktura.mapa(pid, 'oryginal'))
    stara = projekty.meta(pid)
    nazwa = stara['nazwa']
    if st['oryginal'] and st['serwer'] and st['oryginal'] in nazwa:
        nazwa = nazwa.replace(st['oryginal'], st['serwer'])
    else:
        nazwa = 'serwer-' + os.path.basename(kat) + '.tar.gz'
    nowy = projekty.importuj(nazwa, folder=kat)
    su = stara.get('uklad') or {}                                  # paczka z niego ma mieć taki sam układ jak dotychczasowe
    nowy['uklad'] = dict(nowy['uklad'], prefiks=su.get('prefiks', ''), format=su.get('format', 'tar.gz'))
    nowy['nazwa'] = nazwa
    nowy['wdrozenie'] = k
    projekty.zapisz_meta(nowy['id'], nowy)
    return jsonify(projekt=nowy)


# ================================================================== podgląd na żywo: apka przez Lupę (działa też przez cloudflared / z telefonu)

SHIM = '''<script>/* Lupa: podgląd — adresy zaczynające się od „/” kierowane przez /podglad/… */(function(){var P=%s;
function fx(u){try{if(typeof u==='string'&&u.charAt(0)==='/'&&u.charAt(1)!=='/'&&u.indexOf(P)!==0)return P+u;if(typeof u==='string'&&u.indexOf(location.origin+'/')===0&&u.indexOf(location.origin+P)!==0)return location.origin+P+u.slice(location.origin.length)}catch(e){}return u}
var F=window.fetch;window.fetch=function(i,o){if(typeof i==='string')i=fx(i);else if(i&&i.url&&typeof Request!=='undefined'){var n=fx(i.url);if(n!==i.url)i=new Request(n,i)}return F.call(this,i,o)};
var O=XMLHttpRequest.prototype.open;XMLHttpRequest.prototype.open=function(){arguments[1]=fx(arguments[1]);return O.apply(this,arguments)};
if(window.EventSource){var E=window.EventSource;window.EventSource=function(u,c){return new E(fx(u),c)};window.EventSource.prototype=E.prototype}
if(window.WebSocket){var W=window.WebSocket;window.WebSocket=function(u,p){if(typeof u==='string'&&u.charAt(0)==='/')u=(location.protocol==='https:'?'wss://':'ws://')+location.host+fx(u);return p?new W(u,p):new W(u)};window.WebSocket.prototype=W.prototype}
if(navigator.serviceWorker){try{navigator.serviceWorker.register=function(){return Promise.reject(new Error('Lupa: service worker wyłączony w podglądzie'))}}catch(e){}}
var wo=window.open;window.open=function(u,a,b){return wo.call(window,fx(u),a,b)};
document.addEventListener('click',function(e){var a=e.target&&e.target.closest&&e.target.closest('a[href]');if(a){var h=a.getAttribute('href');var n=fx(h);if(n!==h)a.setAttribute('href',n)}},true);
})();</script>'''
POMIJANE = {'content-encoding', 'transfer-encoding', 'content-length', 'connection', 'keep-alive', 'x-frame-options', 'content-security-policy', 'strict-transport-security'}


@app.route('/podglad/<pid>/<wersja>/', defaults={'reszta': ''}, methods=['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'HEAD'])
@app.route('/podglad/<pid>/<wersja>/<path:reszta>', methods=['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'HEAD'])
def podglad(pid, wersja, reszta):
    if wersja not in ('robocza', 'oryginal'):
        abort(404)
    st = uruchom.stan(pid, wersja)
    if not st.get('dziala'):
        return Response('<body style="font:16px system-ui;background:#111;color:#ccc;padding:30px">Apka (%s) nie działa. '
                        'Kliknij „Uruchom” w Lupie.</body>' % wersja, mimetype='text/html', status=503)
    prefiks = '/podglad/%s/%s' % (pid, wersja)
    sciezka = '/' + reszta + ('?' + request.query_string.decode() if request.query_string else '')
    naglowki = {k: v for k, v in request.headers if k.lower() not in ('host', 'cookie', 'content-length', 'accept-encoding', 'x-lupa', 'origin', 'referer')}
    naglowki['Host'] = '127.0.0.1:%d' % st['port']
    # Apki często odrzucają POST bez nagłówka Origin (ochrona przed CSRF) — podajemy adres apki, jakby pytała ona sama
    cel = 'http://127.0.0.1:%d' % st['port']
    if request.headers.get('Origin') or request.method not in ('GET', 'HEAD', 'OPTIONS'):
        naglowki['Origin'] = cel
    if request.headers.get('Referer'):
        naglowki['Referer'] = cel + '/'
    ciastka = '; '.join('%s=%s' % (k, v) for k, v in request.cookies.items() if k != 'lupa')
    if ciastka:
        naglowki['Cookie'] = ciastka
    polacz = http.client.HTTPConnection('127.0.0.1', st['port'], timeout=60)
    try:
        polacz.request(request.method, sciezka, body=request.get_data() or None, headers=naglowki)
        odp = polacz.getresponse()
    except OSError as e:
        return Response('Podgląd: apka nie odpowiada (%s)' % e, status=502)
    typ = odp.getheader('Content-Type', '')
    nag_out = []
    for k, v in odp.getheaders():
        kl = k.lower()
        if kl in POMIJANE:
            continue
        if kl == 'location' and v.startswith('/'):
            v = prefiks + v
        if kl == 'set-cookie':
            v = re.sub(r'(?i)path=/', 'Path=%s/' % prefiks, v)
        nag_out.append((k, v))
    if 'text/event-stream' in typ:
        def strumien():
            try:
                while True:
                    k = odp.read1(4096) if hasattr(odp, 'read1') else odp.read(1024)
                    if not k:
                        break
                    yield k
            finally:
                polacz.close()
        return Response(strumien(), status=odp.status, headers=nag_out)
    tresc = odp.read()
    polacz.close()
    if 'text/html' in typ:
        t = tresc.decode('utf-8', 'replace')
        t = re.sub(r'''(\s(?:src|href|action)=["'])/(?!/)''', r'\1' + prefiks + '/', t)
        shim = SHIM % json.dumps(prefiks)
        m = re.search(r'<head[^>]*>', t, re.I)
        t = t[:m.end()] + shim + t[m.end():] if m else shim + t
        tresc = t.encode('utf-8')
    elif 'text/css' in typ:
        tresc = re.sub(rb'''url\((["']?)/(?!/)''', lambda m_: b'url(' + m_.group(1) + prefiks.encode() + b'/', tresc)
    r = Response(tresc, status=odp.status, headers=nag_out)
    r.headers['Cache-Control'] = 'no-store'
    return r


# ================================================================== start

if __name__ == '__main__':
    host = os.environ.get('LUPA_HOST', '127.0.0.1')
    port = int(os.environ.get('LUPA_PORT', 8800))
    print('=' * 64)
    print(' Lupa %s  →  http://%s:%d' % (WERSJA, host, port))
    print(' Hasło: %s   (zmiana: plik %s albo LUPA_HASLO)' % (_haslo(), os.path.join(projekty.DANE, 'haslo.txt')))
    print(' Dane:  %s' % projekty.DANE)
    print('=' * 64, flush=True)
    import atexit
    atexit.register(uruchom.stop_wszystkie)
    app.run(host=host, port=port, threaded=True)
