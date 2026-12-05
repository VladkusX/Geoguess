import os, io, tarfile
import pytest
from silnik import projekty, struktura, analiza_py, analiza_js, analiza_inne, slownik, sekrety, uruchom, wydanie, pojecia


def test_import_i_pliki(projekt):
    pliki = set(projekty.pliki(projekt))
    assert {'app.py', 'kod/01_baza.py', 'static/index.html', 'front/02_widok.js'} <= pliki
    assert projekty.meta(projekt)['nazwa'].startswith('notatnik')


def test_sciezka_nie_wychodzi_poza_projekt(projekt):
    with pytest.raises(projekty.BladProjektu):
        projekty.sciezka(projekt, 'robocza', '../../../etc/passwd')


def test_mapa_rozumie_pakowanie(projekt):
    m = struktura.mapa(projekt)
    assert m['aplikacje'][0]['start'] == 'app.py'
    czesci = m['czesci'][0]
    assert czesci['pliki'] == ['kod/01_baza.py', 'kod/02_api.py', 'kod/03_strona.py']
    sk = m['sklejanie'][0]
    assert [c['sciezka'] for c in sk['czesci']] == ['front/01_styl.css', 'front/02_karty.css', 'front/01_api.js', 'front/02_widok.js']
    assert sk.get('sklejacz', {}).get('funkcja') == '_front_html'
    sciezki = {t['sciezka'] for t in m['trasy']}
    assert {'/api/notatki', '/api/version', '/'} <= sciezki
    notatki = [t for t in m['trasy'] if t['sciezka'] == '/api/notatki' and 'POST' in t['metody']][0]
    assert any(u['plik'] == 'front/02_widok.js' for u in notatki['uzywane_przez'])
    assert any(e['nazwa'] == 'NOTATNIK_DATA' for e in m['env'])


def test_opisy_funkcji_po_ludzku(projekt):
    a = struktura.analizuj_plik(projekt, 'kod/01_baza.py')
    el = {e['nazwa']: e for e in a['elementy']}
    assert 'Wczytuje plik' in el['load_cfg']['opis']
    assert el['MAX_NOTATEK']['szczegoly']['edycja']['stare'] == '200'
    assert 'load_cfg' in el['dodaj_notatke']['szczegoly']['wola']
    assert 'get' not in el['dodaj_notatke']['szczegoly']['wola']          # metody (d.get…) to nie „wołane funkcje”


def test_css_opis_i_deklaracje(projekt):
    a = struktura.analizuj_plik(projekt, 'front/01_styl.css')
    body = next(e for e in a['elementy'] if e['nazwa'] == 'body')
    tlo = next(d for d in body['szczegoly']['deklaracje'] if d['prop'] == 'background')
    assert tlo['wartosc'] == 'var(--tlo)' and 'tło' in tlo['opis']
    media = next(e for e in a['elementy'] if e['rodzaj'] == 'warunek')
    assert '600' in media['opis']


def test_selektor_po_ludzku():
    o = slownik.css_selektor('.karta .usun:hover')
    assert 'usun' in o and 'karta' in o


def test_js_maskowanie_nie_myli_napisow():
    kod = "const a = '{ nie blok }'; function f(x) { return `${x}}`; }\n// } komentarz"
    a = analiza_js.analizuj(kod)
    f = next(e for e in a['elementy'] if e['nazwa'] == 'f')
    assert f['od'] == 1 and f['do'] == 1


def test_podmiana_wartosci_i_blok(projekt):
    projekty.podmien_wartosc(projekt, 'kod/01_baza.py', 3, 3, '200', '50', kotwica='MAX_NOTATEK')
    assert 'MAX_NOTATEK = 50' in projekty.czytaj(projekt, 'kod/01_baza.py').decode()
    linie = projekty.czytaj(projekt, 'front/01_styl.css').decode().split('\n')
    projekty.zapisz_blok(projekt, 'front/01_styl.css', 3, 3, linie[2], linie[2].replace('15px', '16px'))
    assert 'font-size:16px' in projekty.czytaj(projekt, 'front/01_styl.css').decode()
    with pytest.raises(projekty.BladProjektu):            # ktoś zmienił plik w międzyczasie → odmowa zamiast nadpisania
        projekty.zapisz_blok(projekt, 'front/01_styl.css', 3, 3, linie[2], 'x')
    zm = {z['plik']: z for z in projekty.zmiany(projekt)}
    assert set(zm) == {'kod/01_baza.py', 'front/01_styl.css'}


def test_historia_i_przywracanie(projekt):
    stare = projekty.czytaj(projekt, 'app.py')
    projekty.zapisz(projekt, 'app.py', stare.decode().replace("APP_VERSION = '1.0'", "APP_VERSION = '1.1'"))
    h = projekty.historia(projekt, 'app.py')
    assert h
    projekty.przywroc(projekt, 'app.py', h[0]['wpis'])
    assert projekty.czytaj(projekt, 'app.py') == stare


def test_sekrety():
    assert sekrety.sprawdz('config/admin.key', b'cokolwiek')
    assert sekrety.sprawdz('x.py', b"KEY = 'sk-ant-api03-" + b'a' * 40 + b"'")
    assert not sekrety.sprawdz('x.py', b"print('hello')")


def test_pojecia_dla_fragmentu():
    p = pojecia.dla_fragmentu('trasa', "@app.get('/x')\ndef f():\n    return jsonify(a=1)", jezyk='python')
    assert p[0] == 'trasa' and 'jsonify' in p
    assert 'dekorator' not in pojecia.dla_fragmentu('warunek', '@media (max-width:600px){}', jezyk='css')


def test_konfiguracja_uruchamiania(projekt):
    k = uruchom.wykryj_konfiguracje(projekt, struktura.mapa(projekt))
    assert k['env'].get('NOTATNIK_DATA') == '{dane}' and k['env'].get('NOTATNIK_PORT') == '{port}'
    assert k['dane_startowe'] == 'testy/dane'


def test_eksport_zachowuje_uklad(projekt):
    nazwa, dane = projekty.eksportuj(projekt)
    with tarfile.open(fileobj=io.BytesIO(dane)) as t:
        nazwy = t.getnames()
    assert 'notatnik/app.py' in nazwy and 'notatnik/front/02_widok.js' in nazwy


def test_wydanie_podbija_wersje(projekt):
    assert wydanie.nastepna('1.0') == '1.1'
    wydanie.podbij(projekt, 'app.py', 'APP_VERSION', '1.1')
    assert "APP_VERSION = '1.1'" in projekty.czytaj(projekt, 'app.py').decode()
    lk = wydanie.lista_kontrolna(projekt)
    assert isinstance(lk, dict)


def test_uruchomienie_i_test_dymny(projekt, tmp_path):
    """Pełna ścieżka: start apki w piaskownicy → dane startowe skopiowane → test w przeglądarce → testy z paczki."""
    from silnik import testy
    ok, _ = testy.dostepny()
    if not ok:
        pytest.skip('brak Playwright/Chromium')
    k = uruchom.wykryj_konfiguracje(projekt, struktura.mapa(projekt))
    k['trasy'] = ['/']
    uruchom.start(projekt, 'robocza', k)
    try:
        zad = {'log': []}
        r = testy.test_dymny(zad, projekt, 'robocza', ['/'], str(tmp_path), ('pc', 'telefon'), konf=k)
        assert r['ok'], zad['log']
        assert os.path.exists(os.path.join(str(tmp_path), 'telefon_start.png'))
        dane = projekty.sciezka(projekt, 'piaskownica', 'robocza', 'notatnik.json')
        assert os.path.exists(dane)                              # dane startowe trafiły do katalogu testowego
        w = testy.testy_projektu({'log': []}, projekt, [{'plik': 'testy/test_api.py', 'rodzaj': 'pytest'}], k)
        assert w['ok']
    finally:
        uruchom.stop(projekt, 'robocza')
