"""Mapa całej aplikacji: co się uruchamia najpierw, jak części są sklejane, które adresy API woła przeglądarka
i która funkcja na serwerze na nie odpowiada. Na końcu — opis „Jak to działa” krok po kroku, po polsku.

Wykrywane wzorce (działają też dla innych Twoich apek pakowanych tak samo):
  • plik startowy Flask (app = Flask(...)) i inne aplikacje w paczce (np. dev/…/narzedzie/app.py),
  • ładowanie części przez exec() z listy nazw (KOD = ('01_…', …) → kod/01_….py),
  • sklejanie strony ze znaczników @@dołącz plik@@ (static/index.html + front/*.css|js),
  • zwykłe <script src> / <link href>, importy Pythona,
  • trasy @app.get/post/route ↔ napisy '/api/…' w JS,
  • wątki w tle, zmienne środowiskowe, numery wersji, testy (pytest / Playwright), skrypty wdrożenia.
"""
import os, re, threading
from . import projekty, analiza_py, analiza_js, analiza_inne, sekrety, pojecia

ROZSZERZENIA = {
    '.py': 'python', '.js': 'js', '.mjs': 'js', '.cjs': 'js', '.css': 'css', '.html': 'html', '.htm': 'html',
    '.sh': 'sh', '.bash': 'sh', '.json': 'json', '.webmanifest': 'json', '.yaml': 'yaml', '.yml': 'yaml', '.md': 'md',
    '.txt': 'tekst', '.service': 'ini', '.timer': 'ini', '.socket': 'ini', '.conf': 'tekst', '.ini': 'ini', '.toml': 'tekst',
    '.png': 'obraz', '.jpg': 'obraz', '.jpeg': 'obraz', '.gif': 'obraz', '.svg': 'obraz', '.webp': 'obraz', '.ico': 'obraz',
}
MAX_ANALIZA = 3_000_000
_CACHE, _CACHE_LOCK = {}, threading.Lock()
TESTOWE = re.compile(r'(^|/)(tests?|testy|spec|e2e|pw|pytest|__tests__)(/|$)|(^|/)test_[^/]*\.py$|_test\.py$|\.(spec|test)\.js$')


def jezyk(rel, poczatek=b''):
    r = rel.lower()
    for ext, j in ROZSZERZENIA.items():
        if r.endswith(ext):
            return j
    if poczatek.startswith(b'#!'):
        pierwsza = poczatek.split(b'\n', 1)[0]
        if b'python' in pierwsza:
            return 'python'
        if b'sh' in pierwsza:
            return 'sh'
    return None


def analizuj_plik(pid, rel, wersja='robocza'):
    """Analiza jednego pliku z pamięcią podręczną (liczona od nowa po zmianie pliku)."""
    p = projekty.plik_roboczy(pid, rel, wersja)
    st = os.stat(p)
    klucz = (pid, wersja, rel)
    with _CACHE_LOCK:
        c = _CACHE.get(klucz)
        if c and c[0] == (st.st_mtime_ns, st.st_size):
            return c[1]
    with open(p, 'rb') as f:
        b = f.read(MAX_ANALIZA + 1)
    j = jezyk(rel, b[:200])
    sek = sekrety.sprawdz(rel, b if projekty.czy_tekst(b) else None)
    if j == 'obraz' or not projekty.czy_tekst(b):
        w = {'jezyk': j or 'binarny', 'linie': 0, 'opis': 'Obrazek' if j == 'obraz' else 'Plik binarny (nie tekst)', 'elementy': [], 'linie_opis': {}, 'bledy': []}
    elif len(b) > MAX_ANALIZA:
        w = {'jezyk': j or 'tekst', 'linie': 0, 'opis': 'Plik za duży do rozbioru (> 3 MB)', 'elementy': [], 'linie_opis': {}, 'bledy': []}
    else:
        t = b.decode('utf-8', 'replace')
        try:
            if j == 'python':
                w = analiza_py.analizuj(t, rel)
            elif j == 'js':
                w = analiza_js.analizuj(t, rel)
            elif j == 'css':
                w = analiza_inne.analizuj_css(t, rel)
            elif j == 'html':
                w = analiza_inne.analizuj_html(t, rel)
            elif j == 'sh':
                w = analiza_inne.analizuj_sh(t, rel)
            elif j in ('json', 'yaml', 'md', 'ini'):
                w = analiza_inne.analizuj_dane(t, rel, j)
            else:
                w = {'jezyk': j or 'tekst', 'linie': t.count('\n') + 1, 'opis': '', 'elementy': [], 'linie_opis': {}, 'bledy': []}
                if t.startswith('#'):
                    w['opis'] = ' '.join(l.lstrip('# ') for l in t.split('\n')[:6] if l.startswith('#'))[:500]
        except RecursionError:
            w = {'jezyk': j, 'linie': t.count('\n') + 1, 'opis': 'Plik zbyt zagnieżdżony do rozbioru', 'elementy': [], 'linie_opis': {}, 'bledy': []}
    w['plik'], w['rozmiar'], w['sekret'] = rel, st.st_size, sek
    if w.get('elementy') and not sek:
        _wzbogac(w, b.decode('utf-8', 'replace'))
    with _CACHE_LOCK:
        _CACHE[klucz] = ((st.st_mtime_ns, st.st_size), w)
    return w


LITERAL = re.compile(r'''^(-?\d+(\.\d+)?|(['"])[^'"\\]{0,300}\3|True|False|true|false|None|null)$''')
KOLOR_SAM = re.compile(r'^#[0-9a-fA-F]{3,8}$')


def _typ_wartosci(v):
    if KOLOR_SAM.match(v.strip('\'"')):
        return 'kolor'
    if re.fullmatch(r'-?\d+(\.\d+)?', v):
        return 'liczba'
    if v in ('True', 'False', 'true', 'false'):
        return 'przełącznik'
    return 'napis'


def _wzbogac(w, tekst):
    """Do każdego elementu: pojęcia „po ludzku” + pola edycji (proste wartości, deklaracje CSS)."""
    linie = tekst.split('\n')

    def chodz(lista):
        for e in lista:
            fragment = '\n'.join(linie[e['od'] - 1:min(e['do'], e['od'] + 400)])
            e['pojecia'] = pojecia.dla_fragmentu(e['rodzaj'], fragment, jezyk=w.get('jezyk'))
            if not e.get('opis') or e['opis'].startswith('prawdopodobnie:'):
                ile = {}
                for nr in range(e['od'], min(e['do'], e['od'] + 400) + 1):
                    for h in w['linie_opis'].get(nr, []):
                        if not h.startswith(('💬', '⚠', 'zwraca wynik')) and '→' not in h:
                            ile[h] = ile.get(h, 0) + 1
                if ile:
                    co = sorted(ile, key=lambda h: -ile[h])[:4]
                    e['opis'] = ((e.get('opis') or '') + ' · ' if e.get('opis') else '') + 'Z kodu widać, że: ' + '; '.join(co) + '.'
                    e['opis_auto'] = True
            sz = e.get('szczegoly') or {}
            if e['rodzaj'] in ('zmienna', 'stała') and e['od'] == e['do']:
                v = (sz.get('wartosc') or '').rstrip(';').strip()
                if LITERAL.match(v) and v in linie[e['od'] - 1]:
                    sz['edycja'] = {'stare': v, 'typ': _typ_wartosci(v), 'kotwica': e['nazwa']}
            if e['rodzaj'] == 'reguła':
                for d in sz.get('deklaracje', []):
                    v = d['wartosc']
                    d['typ'] = 'kolor' if KOLOR_SAM.match(v.replace('!important', '').strip()) else ('liczba' if re.fullmatch(r'-?[\d.]+(px|rem|em|%|s|ms|vh|vw)?', v) else 'tekst')
            chodz(e.get('dzieci', []))
    chodz(w['elementy'])


# ------------------------------------------------------------------ mapa projektu

def _flask_regex(sciezka):
    """'/api/x/<int:id>' → wyrażenie dopasowujące '/api/x/123'."""
    czesci = re.split(r'(<[^>]+>)', sciezka)
    return '^' + ''.join('[^/]+' if c.startswith('<') and not c.startswith('<path:') else ('.+' if c.startswith('<path:') else re.escape(c)) for c in czesci) + '$'


def _dopasuj_api(front, trasy):
    """Napis z JS ('/api/lib/' + id, `/api/x/${a}?b=1`) → pasujące trasy serwera."""
    s = front.split('?')[0].split('#')[0]
    s = re.sub(r'\$\{[^}]*\}', 'X', s)
    out = []
    for t in trasy:
        rx = t['_rx']
        if re.match(rx, s) or re.match(rx, s.rstrip('/')):
            out.append(t)
        elif s.endswith('/') or not front.split('?')[0].endswith(s):
            if t['sciezka'].startswith(s) and len(s) > 5:
                out.append(t)
    if not out and len(s) > 5:            # napis to początek adresu, doklejany dalej w kodzie ('/api/lib/' + x)
        out = [t for t in trasy if t['sciezka'].startswith(s) and s.endswith('/')]
    return out


def _rola(rel, j, aplikacje, startowe):
    if rel in startowe:
        return 'start'
    if TESTOWE.search(rel):
        return 'testy'
    if re.search(r'(^|/)(deploy|systemd)(/|$)|\.(service|timer|socket)$|gunicorn\.conf\.py$|(^|/)install\.sh$|Dockerfile$', rel):
        return 'wdrożenie'
    if j == 'md' or rel.lower().endswith(('.txt', 'license', 'readme')):
        return 'dokumentacja'
    if j == 'obraz':
        return 'grafika'
    if j in ('js', 'css', 'html'):
        return 'frontend'
    if j == 'python':
        return 'backend'
    if j in ('sh',):
        return 'skrypty'
    return 'dane'


def mapa(pid, wersja='robocza'):
    """Pełna mapa projektu (liczona przy każdym wywołaniu, ale pliki z pamięci podręcznej)."""
    wszystkie = projekty.pliki(pid, wersja)
    analizy = {}
    for rel in wszystkie:
        try:
            analizy[rel] = analizuj_plik(pid, rel, wersja)
        except OSError:
            pass

    # 1) aplikacje: pliki Pythona tworzące serwer WWW
    startowe, aplikacje = [], []
    for rel, a in analizy.items():
        if a.get('jezyk') != 'python' or TESTOWE.search(rel):
            continue
        tekst_flask = any(e['rodzaj'] in ('zmienna', 'stała') and 'Flask' in (e.get('szczegoly', {}).get('rodzaj_wartosci') or '') for e in a['elementy'])
        if tekst_flask or (a.get('trasy') and any(e['rodzaj'] == 'start' for e in a['elementy'])):
            startowe.append(rel)
    startowe.sort(key=lambda r: (r.count('/'), r))
    for s in startowe:
        root = os.path.dirname(s)
        aplikacje.append({'start': s, 'katalog': root or '.', 'nazwa': (root.split('/')[-1] if root else 'główna aplikacja')})

    def aplikacja_pliku(rel):
        """Najgłębiej położona aplikacja, w której katalogu leży plik."""
        naj, dl = None, -1
        for ap in aplikacje:
            k = ap['katalog']
            d = 0 if k == '.' else (len(k) if rel.startswith(k + '/') else -1)
            if d > dl:
                naj, dl = ap, d
        return naj

    # 2) role plików i krótkie opisy
    pliki_info = []
    for rel in wszystkie:
        a = analizy.get(rel) or {}
        j = a.get('jezyk')
        ap = aplikacja_pliku(rel)
        rola = _rola(rel, j, aplikacje, startowe)
        w_zagniezdzonej = ap and ap['katalog'] != '.' and rola in ('backend', 'frontend')
        if rel.startswith(('dev/', 'tools/', 'narzedzia/')) and rola != 'start' and not w_zagniezdzonej and rola not in ('testy', 'dokumentacja'):
            rola = 'narzędzia'
        if a.get('sekret'):
            rola = 'sekret'
        pliki_info.append({'plik': rel, 'jezyk': j, 'rola': rola, 'aplikacja': ap['katalog'] if ap else None,
                           'opis': (a.get('opis') or '').split('\n')[0][:220], 'linie': a.get('linie', 0), 'rozmiar': a.get('rozmiar', 0),
                           'elementow': len(a.get('elementy', [])), 'bledy': len(a.get('bledy', [])), 'sekret': a.get('sekret') or []})

    # 3) ładowanie części przez exec(): lista nazw → pliki
    czesci = []
    for s in startowe:
        a = analizy[s]
        if not a.get('exec'):
            continue
        root = os.path.dirname(s)
        for lst in a.get('listy_napisow', []):
            for kat in sorted({os.path.dirname(r) for r in wszystkie}):
                if root and not (kat == root or kat.startswith(root + '/')):
                    continue
                trafione = [w for w in lst['wartosci'] if (kat + '/' if kat else '') + w + '.py' in analizy or (kat + '/' if kat else '') + w in analizy]
                if len(trafione) >= max(2, len(lst['wartosci']) * 0.6):
                    czesci.append({'start': s, 'lista': lst['nazwa'], 'linia': lst['linia'], 'katalog': kat,
                                   'pliki': [(kat + '/' if kat else '') + (w if w.endswith('.py') else w + '.py') for w in lst['wartosci']]})
                    break

    # 4) sklejanie strony: @@dołącz plik@@
    sklejanie = []
    for rel, a in analizy.items():
        if a.get('jezyk') != 'html' or not a.get('dolaczenia'):
            continue
        baza = rel.split('/')[0] if '/' in rel else ''
        kandydaci = {}
        for r in wszystkie:
            kandydaci.setdefault(r.split('/')[-1], []).append(r)
        lista = []
        for d in a['dolaczenia']:
            mozliwe = kandydaci.get(d['plik'], [])
            ap = aplikacja_pliku(rel)
            mozliwe.sort(key=lambda r: (not (ap and (ap['katalog'] == '.' or r.startswith(ap['katalog'] + '/'))), r.count('/')))
            lista.append(dict(d, sciezka=mozliwe[0] if mozliwe else None))
        znacznik = a['dolaczenia'][0]['znacznik']
        kto = None
        role = {p['plik']: p['rola'] for p in pliki_info}
        kolejnosc = sorted((r for r, a2 in analizy.items() if a2.get('jezyk') == 'python'),
                           key=lambda r: (role.get(r) in ('testy', 'narzędzia'), r.count('/'), r))
        for r2 in kolejnosc:
            a2 = analizy[r2]
            try:
                t = projekty.czytaj(pid, r2, wersja).decode('utf-8', 'replace')
            except OSError:
                continue
            m = re.search(r'@@' + re.escape(znacznik), t)
            if not m:
                continue
            nr = t[:m.start()].count('\n') + 1
            fn = next((e['nazwa'] for e in a2['elementy'] if e['rodzaj'] in ('funkcja', 'trasa') and e['od'] <= nr <= e['do']), None)
            if not fn:          # wzorzec zapisany w zmiennej (np. _FRONT_INC = re.compile(…)) → funkcja, która jej używa
                zm = next((e['nazwa'] for e in a2['elementy'] if e['rodzaj'] in ('zmienna', 'stała') and e['od'] <= nr <= e['do']), None)
                uzywa = next((e for e in a2['elementy'] if zm and e['rodzaj'] in ('funkcja', 'trasa') and zm in e['szczegoly'].get('globalne', [])), None)
                if uzywa:
                    fn, nr = uzywa['nazwa'], uzywa['od']
            kto = {'plik': r2, 'linia': nr, 'funkcja': fn}
            break
        sklejanie.append({'szkielet': rel, 'czesci': lista, 'sklejacz': kto, 'brakujace': [x['plik'] for x in lista if not x['sciezka']]})

    # 5) trasy i API
    trasy, wywolania, watki, env, wersje, hashe = [], [], [], [], [], {}
    po_nazwie = {p['plik']: p for p in pliki_info}
    for rel, a in analizy.items():
        info = po_nazwie[rel]
        if info['rola'] in ('testy', 'narzędzia'):
            continue
        for t in a.get('trasy', []):
            trasy.append(dict(t, plik=rel, _rx=_flask_regex(t['sciezka']), aplikacja=info['aplikacja']))
        for w in a.get('api', []):
            wywolania.append(dict(w, plik=rel, aplikacja=info['aplikacja']))
        for w in a.get('watki', []):
            watki.append(dict(w, plik=rel))
        for e in a.get('env', []):
            env.append(dict(e, plik=rel, aplikacja=info['aplikacja']))
        for v in a.get('wersje', []):
            wersje.append(dict(v, plik=rel))
        for h in a.get('hashe', []):
            hashe.setdefault(h['hash'], []).append({'plik': rel, 'linia': h['linia']})
    for w in wywolania:
        kand = [t for t in trasy if t['aplikacja'] == w['aplikacja']] or trasy
        traf = _dopasuj_api(w['sciezka'], kand)
        w['trasy'] = [{'sciezka': t['sciezka'], 'metody': t['metody'], 'plik': t['plik'], 'funkcja': t['funkcja'], 'linia': t['linia']} for t in traf[:5]]
    uzyte = set()
    for w in wywolania:
        for t in w['trasy']:
            uzyte.add((t['plik'], t['funkcja']))
    for t in trasy:
        t['uzywane_przez'] = [{'plik': w['plik'], 'linia': w['linia'], 'funkcja': w['funkcja']} for w in wywolania
                              if any(x['plik'] == t['plik'] and x['funkcja'] == t['funkcja'] for x in w['trasy'])][:30]
        t.pop('_rx', None)

    # 6) testy
    testy = []
    for rel, a in analizy.items():
        j = a.get('jezyk')
        nazwa = rel.split('/')[-1]
        if j == 'python' and re.match(r'test_.*\.py$|.*_test\.py$', nazwa):
            testy.append({'plik': rel, 'rodzaj': 'pytest'})
        elif j == 'js' and TESTOWE.search(rel) and nazwa not in ('mock.js',):
            try:
                t = projekty.czytaj(pid, rel, wersja)[:4000].decode('utf-8', 'replace')
            except OSError:
                continue
            if 'playwright' in t:
                testy.append({'plik': rel, 'rodzaj': 'playwright-js', 'opis': (a.get('opis') or '')[:160],
                              'narzedzie': '@narzedzie' in t, 'stary': '@stary' in t})
        elif j == 'python' and TESTOWE.search(rel):
            try:
                t = projekty.czytaj(pid, rel, wersja)[:4000].decode('utf-8', 'replace')
            except OSError:
                continue
            if 'playwright' in t:
                testy.append({'plik': rel, 'rodzaj': 'playwright-py'})

    m = {'pliki': pliki_info, 'aplikacje': aplikacje, 'czesci': czesci, 'sklejanie': sklejanie, 'trasy': trasy,
         'wywolania': wywolania, 'watki': watki, 'env': env, 'wersje': wersje, 'hashe': hashe, 'testy': testy,
         'sekrety': [p for p in pliki_info if p['sekret']]}
    m['opowiesc'] = opowiesc(m)
    m['ostrzezenia'] = ostrzezenia(m, analizy)
    return m


# ------------------------------------------------------------------ „Jak to działa” po polsku

def opowiesc(m):
    kroki = []
    glowna = m['aplikacje'][0] if m['aplikacje'] else None
    wdroz = [p['plik'] for p in m['pliki'] if p['rola'] == 'wdrożenie']
    if glowna:
        s = glowna['start']
        txt = 'Serwer startuje od pliku **%s**.' % s
        if any(p['plik'].endswith('gunicorn.conf.py') for p in m['pliki']):
            txt += ' Na serwerze uruchamia go **gunicorn** (konfiguracja: gunicorn.conf.py) — importuje plik jak moduł. Lokalnie/testowo: `python3 %s` (wtedy działa blok `if __name__ == "__main__"`).' % s.split('/')[-1]
        kroki.append({'tytul': 'Start', 'tekst': txt, 'pliki': [s]})
        env = sorted({e['nazwa'] for e in m['env'] if e['aplikacja'] == glowna['katalog']})
        if env:
            kroki.append({'tytul': 'Ustawienia z zewnątrz', 'tekst': 'Program czyta zmienne środowiskowe: %s. Tak bez zmiany kodu ustawia się np. port albo katalog danych (Lupa używa tego przy testach).' % ', '.join('`%s`' % e for e in env[:14]), 'pliki': []})
    for c in m['czesci']:
        kroki.append({'tytul': 'Doklejanie części backendu',
                      'tekst': 'W %s jest lista **%s** (linia %d) z %d nazwami. Program po kolei wczytuje pliki z katalogu **%s/** i wykonuje je przez `exec()` we WSPÓLNEJ przestrzeni nazw — dlatego funkcja z części 03 widzi zmienne z części 01 bez żadnego importu. Kolejność ma znaczenie: późniejsza część może używać tego, co zdefiniowały wcześniejsze.'
                      % (c['start'], c['lista'], c['linia'], len(c['pliki']), c['katalog'] or '.'), 'pliki': c['pliki'][:60]})
    if m['trasy']:
        kroki.append({'tytul': 'Adresy API',
                      'tekst': 'Funkcje oznaczone `@app.get(…)` / `@app.post(…)` to „okienka” serwera — %d adresów. Gdy przeglądarka poprosi o adres, Flask woła odpowiednią funkcję, a ta zwraca dane (zwykle JSON). Pełna lista z powiązaniami: zakładka **API**.' % len(m['trasy']), 'pliki': []})
    if m['watki']:
        kroki.append({'tytul': 'Praca w tle',
                      'tekst': 'Niezależnie od zapytań działają wątki w tle (%d miejsc uruchamiających `threading.Thread`), np.: %s. Robią rzeczy cyklicznie (sprawdzanie, import, alarmy).' % (len(m['watki']), ', '.join(sorted({'`%s`' % w['cel'] for w in m['watki']})[:8])), 'pliki': sorted({w['plik'] for w in m['watki']})[:20]})
    for s in m['sklejanie']:
        kto = s['sklejacz']
        t = 'Strona to szkielet **%s** z %d znacznikami `@@…@@`. ' % (s['szkielet'], len(s['czesci']))
        if kto:
            t += 'Przy wejściu na stronę funkcja **%s** (%s, linia %d) wkleja w te miejsca treść plików i wysyła przeglądarce JEDEN złożony plik. ' % (kto['funkcja'] or '?', kto['plik'], kto['linia'])
        t += 'Kolejność ma znaczenie: późniejszy CSS nadpisuje wcześniejszy, a cały JS trafia do jednego wspólnego `<script>` (funkcje z różnych plików widzą się nawzajem).'
        if s['brakujace']:
            t += ' ⚠ Brakuje plików: ' + ', '.join(s['brakujace'])
        kroki.append({'tytul': 'Składanie strony', 'tekst': t, 'pliki': [s['szkielet']] + [c['sciezka'] for c in s['czesci'] if c['sciezka']][:80]})
    if m['wywolania']:
        hashe = sorted(m['hashe'])
        kroki.append({'tytul': 'Przeglądarka',
                      'tekst': 'Kod JS rysuje widoki (podstrony %s) i pobiera dane z serwera: %d miejsc w kodzie z adresem `/api/…`. Kliknięcie → funkcja JS → zapytanie → trasa na serwerze → odpowiedź → JS przerysowuje fragment strony.'
                      % ((', '.join('`%s`' % h for h in hashe[:12]) + ('…' if len(hashe) > 12 else '')) if hashe else 'wg adresu #/…', len(m['wywolania'])), 'pliki': []})
    for ap in m['aplikacje'][1:]:
        kroki.append({'tytul': 'Druga aplikacja w paczce', 'tekst': 'W **%s/** jest osobna aplikacja (start: %s) — ma własne trasy i stronę.' % (ap['katalog'], ap['start']), 'pliki': [ap['start']]})
    if wdroz:
        kroki.append({'tytul': 'Wdrożenie', 'tekst': 'Pliki wdrożenia (instalacja, wgrywanie nowej wersji, powrót, sprawdzenie po restarcie): ' + ', '.join('`%s`' % w for w in wdroz[:10]), 'pliki': wdroz[:20]})
    if m['testy']:
        kroki.append({'tytul': 'Testy', 'tekst': 'W paczce są testy: %d (pytest: %d, Playwright: %d). Lupa może je uruchomić w zakładce **Testy**.' % (
            len(m['testy']), sum(t['rodzaj'] == 'pytest' for t in m['testy']), sum(t['rodzaj'].startswith('playwright') for t in m['testy'])), 'pliki': []})
    if not kroki:
        kroki.append({'tytul': 'Brak serwera', 'tekst': 'Nie znalazłem pliku startowego serwera (Flask). Jeśli to zwykła strona — Lupa poda ją przez własny serwer plików w zakładce Testy.', 'pliki': []})
    return kroki


def ostrzezenia(m, analizy):
    out = []
    for p in m['pliki']:
        a = analizy.get(p['plik']) or {}
        for b in a.get('bledy', []):
            out.append({'poziom': 'błąd', 'tekst': '%s (linia %s)' % (b['tekst'], b['linia']), 'plik': p['plik'], 'linia': b['linia']})
    for s in m['sekrety']:
        out.append({'poziom': 'uwaga', 'tekst': 'Możliwy sekret: ' + '; '.join(s['sekret']), 'plik': s['plik']})
    for s in m['sklejanie']:
        for b in s['brakujace']:
            out.append({'poziom': 'błąd', 'tekst': 'Szkielet %s dołącza %s, a takiego pliku nie ma' % (s['szkielet'], b), 'plik': s['szkielet']})
    for c in m['czesci']:
        for f in c['pliki']:
            if not any(p['plik'] == f for p in m['pliki']):
                out.append({'poziom': 'błąd', 'tekst': 'Lista %s wymienia %s, a takiego pliku nie ma' % (c['lista'], f), 'plik': c['start']})
    bez = [w for w in m['wywolania'] if not w['trasy'] and not w.get('szablon') and len(w['sciezka']) > 5]
    for w in bez[:40]:
        out.append({'poziom': 'info', 'tekst': 'JS woła %s — nie znalazłem trasy na serwerze (może adres składany dynamicznie)' % w['sciezka'][:80], 'plik': w['plik'], 'linia': w['linia']})
    return out


# ------------------------------------------------------------------ szukanie symbolu

def szukaj(pid, nazwa, limit=400):
    """Gdzie zdefiniowano i gdzie użyto nazwy (zmienna, funkcja, klasa CSS, zmienna CSS)."""
    nazwa = nazwa.strip()
    if not nazwa:
        return {'definicje': [], 'uzycia': []}
    definicje, uzycia = [], []
    if nazwa.startswith('--') or nazwa.startswith('.'):
        wz = re.compile(re.escape(nazwa) + r'(?![\w-])')
    else:
        wz = re.compile(r'(?<![\w$])' + re.escape(nazwa) + r'(?![\w$])')
    for rel in projekty.pliki(pid):
        try:
            a = analizuj_plik(pid, rel)
        except OSError:
            continue
        if a.get('jezyk') in (None, 'obraz', 'binarny') or a.get('sekret'):
            continue

        def chodz(el):
            for e in el:
                if e.get('nazwa') == nazwa or (nazwa.startswith('.') and e['rodzaj'] == 'reguła' and nazwa in e['nazwa']):
                    definicje.append({'plik': rel, 'linia': e['od'], 'do': e['do'], 'rodzaj': e['rodzaj'], 'opis': e.get('opis', '')[:200]})
                chodz(e.get('dzieci', []))
        chodz(a.get('elementy', []))
        for zm, lst in (a.get('zmienne_css') or {}).items():
            if zm == nazwa:
                for x in lst:
                    definicje.append({'plik': rel, 'linia': x['linia'], 'do': x['linia'], 'rodzaj': 'zmienna CSS', 'opis': '%s = %s' % (x['selektor'], x['wartosc'])})
        if len(uzycia) < limit:
            try:
                t = projekty.czytaj(pid, rel).decode('utf-8', 'replace')
            except OSError:
                continue
            if nazwa not in t:
                continue
            for i, l in enumerate(t.split('\n'), 1):
                if wz.search(l):
                    m = wz.search(l)
                    s = max(0, m.start() - 80)
                    uzycia.append({'plik': rel, 'linia': i, 'tekst': ('…' if s else '') + l[s:m.end() + 100]})
                    if len(uzycia) >= limit:
                        break
    defs = {(d['plik'], d['linia']) for d in definicje}
    uzycia = [u for u in uzycia if (u['plik'], u['linia']) not in defs]
    return {'definicje': definicje, 'uzycia': uzycia}


def zmienne(pid):
    """Wszystkie zmienne / stałe z poziomu plików + zmienne CSS (do zakładki „Zmienne”)."""
    out = []
    for rel in projekty.pliki(pid):
        try:
            a = analizuj_plik(pid, rel)
        except OSError:
            continue
        if a.get('sekret'):
            continue
        for e in a.get('elementy', []):
            if e['rodzaj'] in ('zmienna', 'stała'):
                out.append({'plik': rel, 'linia': e['od'], 'nazwa': e['nazwa'], 'rodzaj': e['rodzaj'], 'jezyk': a['jezyk'],
                            'wartosc': (e.get('szczegoly') or {}).get('wartosc', ''), 'opis': e.get('opis', '')})
        for zm, lst in (a.get('zmienne_css') or {}).items():
            x = lst[0]
            out.append({'plik': rel, 'linia': x['linia'], 'nazwa': zm, 'rodzaj': 'zmienna CSS', 'jezyk': 'css',
                        'wartosc': x['wartosc'] + (' (+%d innych wartości)' % (len(lst) - 1) if len(lst) > 1 else ''), 'opis': 'w ' + x['selektor']})
    return out
