"""Wgrywanie na „serwer” udawany w katalogu tymczasowym — tymi samymi skryptami, które apka ma w paczce."""
import os, shutil, subprocess
import pytest
from silnik import projekty, struktura, wdrozenie, wydanie


@pytest.fixture
def serwer(tmp_path, monkeypatch, projekt):
    """/opt/notatnik w miniaturze: bin/wgraj, bin/wroc, releases/1.0, current → 1.0."""
    root = tmp_path / 'opt-notatnik'
    (root / 'bin').mkdir(parents=True)
    for s in ('wgraj', 'wroc'):
        shutil.copy(projekty.plik_roboczy(projekt, 'deploy/' + s), root / 'bin' / s)
    shutil.copytree(projekty.sciezka(projekt, 'oryginal'), root / 'releases' / '1.0')
    os.symlink(root / 'releases' / '1.0', root / 'current')
    monkeypatch.setenv('NOTATNIK_APP_ROOT', str(root))
    monkeypatch.setenv('NOTATNIK_SYSTEMCTL', 'true')        # bez prawdziwego restartu usługi
    monkeypatch.setenv('NOTATNIK_CHECK', 'true')
    return root


def test_wykrywa_skrypty_z_paczki(projekt):
    k = wdrozenie.wykryj(projekt, struktura.mapa(projekt))
    assert k['wgraj'] == 'sudo -n /opt/notatnik/bin/wgraj {paczka}'
    assert k['wroc'] == 'sudo -n /opt/notatnik/bin/wroc'
    assert k['obecna'] == '/opt/notatnik/current'
    assert k['skrypt_wgraj'] == 'deploy/wgraj'


def test_domyslne_sh():
    d = wdrozenie.domyslne_sh('APP_ROOT=${X_ROOT:-/opt/x}\nREL=$APP_ROOT/releases\nPY=${X_PY:-$APP_ROOT/venv/bin/python}\nT=$(date)\n')
    assert d == {'APP_ROOT': '/opt/x', 'REL': '/opt/x/releases', 'PY': '/opt/x/venv/bin/python'}


def test_porownanie_wersji():
    assert wdrozenie.porownaj_wersje('1.750', '1.749') == 1
    assert wdrozenie.porownaj_wersje('1.9', '1.10') == -1
    assert wdrozenie.porownaj_wersje('2.0', '2.0') == 0


def test_wgranie_powrot_i_nowa_baza(projekt, serwer):
    k = {'wgraj': 'bash %s/bin/wgraj {paczka}' % serwer, 'wroc': 'bash %s/bin/wroc' % serwer, 'obecna': str(serwer / 'current')}
    st = wdrozenie.stan(projekt, k, struktura.mapa(projekt), struktura.mapa(projekt, 'oryginal'))
    assert st['serwer'] == '1.0' and st['polecenie_jest']
    assert any('ten sam numer' in u['tekst'] for u in st['uwagi'])     # nie podbita → ostrzeżenie

    wydanie.podbij(projekt, 'app.py', 'APP_VERSION', '1.1')
    nazwa, dane = projekty.eksportuj(projekt, wydanie.nazwa_paczki(projekt))
    assert nazwa == 'notatnik-1.1.tar.gz'
    paczka = os.path.join(projekty.sciezka(projekt, 'testy'), nazwa)
    open(paczka, 'wb').write(dane)

    zad = {'log': []}
    w = wdrozenie.wgraj(zad, projekt, k, paczka, '1.1')
    assert w['ok'], zad['log']
    assert os.path.realpath(serwer / 'current').endswith('releases/1.1')
    st = wdrozenie.stan(projekt, k, struktura.mapa(projekt), struktura.mapa(projekt, 'oryginal'))
    assert st['serwer'] == '1.1'

    zad = {'log': []}
    assert wdrozenie.wroc(zad, projekt, k)['ok'], zad['log']
    assert os.path.realpath(serwer / 'current').endswith('releases/1.0')
    assert [h['rodzaj'] for h in wdrozenie.historia(projekt)] == ['powrót', 'wgranie']

    projekty.nowa_baza(projekt, nazwa)
    assert wdrozenie.glowna_wersja(struktura.mapa(projekt, 'oryginal'))['wartosc'] == '1.1'
    assert projekty.zmiany(projekt) == []


def test_nieudana_kontrola_wraca(projekt, serwer, monkeypatch):
    monkeypatch.setenv('NOTATNIK_CHECK', 'false')
    k = {'wgraj': 'bash %s/bin/wgraj {paczka}' % serwer, 'wroc': '', 'obecna': str(serwer / 'current')}
    wydanie.podbij(projekt, 'app.py', 'APP_VERSION', '1.2')
    _, dane = projekty.eksportuj(projekt)
    paczka = os.path.join(projekty.sciezka(projekt, 'testy'), 'p.tar.gz')
    open(paczka, 'wb').write(dane)
    w = wdrozenie.wgraj({'log': []}, projekt, k, paczka, '1.2')
    assert not w['ok']
    assert os.path.realpath(serwer / 'current').endswith('releases/1.0')


def test_wgranie_wymaga_hasla(projekt, monkeypatch):
    monkeypatch.setenv('LUPA_HASLO', 'tajne-haslo-testowe')
    import start
    c = start.app.test_client()
    c.post('/zaloguj', data={'haslo': 'tajne-haslo-testowe'})
    r = c.post('/api/p/%s/wdrozenie/wgraj' % projekt, json={'haslo': 'zle'}, headers={'X-Lupa': '1'})
    assert r.status_code == 400 and 'hasło' in r.get_json()['blad']
    r = c.post('/api/p/%s/wdrozenie/wgraj' % projekt, json={'haslo': 'tajne-haslo-testowe'})
    assert r.status_code == 403                                           # bez nagłówka X-Lupa (ochrona przed CSRF)


def test_ostrzega_gdy_na_serwerze_nowsza(projekt, serwer):
    """Np. w międzyczasie wgrano wersję z innej rozmowy — Lupa nie pozwoli jej po cichu nadpisać."""
    nowa = serwer / 'releases' / '1.5'
    shutil.copytree(serwer / 'releases' / '1.0', nowa)
    app = nowa / 'app.py'
    app.write_text(app.read_text().replace("APP_VERSION = '1.0'", "APP_VERSION = '1.5'"))
    os.remove(serwer / 'current')
    os.symlink(nowa, serwer / 'current')
    k = {'wgraj': 'bash %s/bin/wgraj {paczka}' % serwer, 'wroc': '', 'obecna': str(serwer / 'current')}
    st = wdrozenie.stan(projekt, k, struktura.mapa(projekt), struktura.mapa(projekt, 'oryginal'))
    assert st['serwer'] == '1.5'
    assert any(u['stan'] == 'błąd' and 'NOWSZA' in u['tekst'] for u in st['uwagi'])
