"""Test API notatnika (pytest). Lupa ustawia BASE_URL na adres uruchomionej kopii."""
import os, json, urllib.request

BASE = os.environ.get('BASE_URL', 'http://127.0.0.1:8090')


def _get(p):
    with urllib.request.urlopen(BASE + p, timeout=5) as r:
        return json.load(r)


def test_wersja():
    assert _get('/api/version')['version']


def test_dodaj_i_lista():
    req = urllib.request.Request(BASE + '/api/notatki', data=json.dumps({'tekst': 'z testu'}).encode(),
                                 headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(req, timeout=5) as r:
        nowa = json.load(r)
    assert any(n['id'] == nowa['id'] for n in _get('/api/notatki'))
