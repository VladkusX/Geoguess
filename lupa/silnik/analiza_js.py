"""Rozbiór JavaScriptu: funkcje, zmienne, zapytania do API, podstrony #/…, zdarzenia, komentarze.

Python nie ma wbudowanego parsera JS, więc Lupa robi to sprytniej niż „szukaj tekstu”:
najpierw „maskuje” napisy, komentarze i wyrażenia regularne (zamienia ich wnętrze na spacje),
dzięki czemu nawiasy { } w napisach nie mylą liczenia zagnieżdżeń. Potem szuka wzorców w czystym kodzie.
"""
import re
from . import slownik

ID = r'[A-Za-z_$][\w$]*'
PRZED_REGEXEM = set('(,=:[!&|?{};+-*%<>~^') | {''}
SLOWA_PRZED_REGEXEM = {'return', 'typeof', 'case', 'do', 'else', 'in', 'of', 'new', 'delete', 'void', 'throw', 'yield', 'await'}


def maskuj(kod):
    """Zwraca (zamaskowany_kod, napisy, komentarze). Długość i nowe linie zachowane — pozycje się zgadzają."""
    out = list(kod)
    napisy, komentarze = [], []
    i, n = 0, len(kod)
    ostatni = ''          # ostatni znaczący znak kodu (do odróżnienia dzielenia od regexa)
    ostatnie_slowo = ''

    def zamaz(a, b):
        for k in range(a, b):
            if out[k] != '\n':
                out[k] = ' '

    while i < n:
        c = kod[i]
        if c == '/' and i + 1 < n and kod[i + 1] == '/':
            j = kod.find('\n', i)
            j = n if j < 0 else j
            komentarze.append((i, kod[i + 2:j]))
            zamaz(i, j)
            i = j
            continue
        if c == '/' and i + 1 < n and kod[i + 1] == '*':
            j = kod.find('*/', i + 2)
            j = n if j < 0 else j + 2
            komentarze.append((i, kod[i + 2:j - 2]))
            zamaz(i, j)
            i = j
            continue
        if c in '"\'`':
            j = i + 1
            while j < n and kod[j] != c:
                if kod[j] == '\\':
                    j += 1
                elif c != '`' and kod[j] == '\n':
                    break
                elif c == '`' and kod[j] == '$' and j + 1 < n and kod[j + 1] == '{':
                    gl, j = 1, j + 2               # ${ … } — przeskocz z liczeniem nawiasów
                    while j < n and gl:
                        if kod[j] == '{':
                            gl += 1
                        elif kod[j] == '}':
                            gl -= 1
                        elif kod[j] in '"\'':
                            q = kod[j]
                            j += 1
                            while j < n and kod[j] != q and kod[j] != '\n':
                                j += 2 if kod[j] == '\\' else 1
                        j += 1
                    continue
                j += 1
            napisy.append((i, kod[i + 1:j], c))
            zamaz(i + 1, j)
            i = j + 1
            ostatni = 'x'
            continue
        if c == '/' and (ostatni in PRZED_REGEXEM or ostatnie_slowo in SLOWA_PRZED_REGEXEM):
            j, klasa = i + 1, False
            while j < n and kod[j] != '\n':
                if kod[j] == '\\':
                    j += 2
                    continue
                if kod[j] == '[':
                    klasa = True
                elif kod[j] == ']':
                    klasa = False
                elif kod[j] == '/' and not klasa:
                    break
                j += 1
            if j < n and kod[j] == '/':
                zamaz(i + 1, j)
                i = j + 1
                while i < n and kod[i].isalpha():
                    i += 1
                ostatni = 'x'
                continue
        if not c.isspace():
            if c.isalnum() or c in '_$':
                m = re.match(r'[\w$]+', kod[i:i + 40])
                ostatnie_slowo = m.group()
                ostatni = 'x'
                i += len(ostatnie_slowo)
                continue
            ostatni, ostatnie_slowo = c, ''
        i += 1
    return ''.join(out), napisy, komentarze


class _Linie:
    """Szybka zamiana pozycji w tekście na numer linii."""

    def __init__(self, tekst):
        self.starty = [0] + [m.end() for m in re.finditer('\n', tekst)]

    def __call__(self, poz):
        lo, hi = 0, len(self.starty) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.starty[mid] <= poz:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1


def _koniec_bloku(maska, start):
    """Pozycja zamykającego } dla { na pozycji start."""
    gl = 0
    for k in range(start, len(maska)):
        ch = maska[k]
        if ch == '{':
            gl += 1
        elif ch == '}':
            gl -= 1
            if gl == 0:
                return k
    return len(maska) - 1


def _glebokosci(maska):
    """Tablica głębokości { } dla każdej pozycji (0 = poziom pliku)."""
    gl, out = 0, bytearray(len(maska))
    for k, ch in enumerate(maska):
        if ch == '}':
            gl = max(0, gl - 1)
        out[k] = min(gl, 255)
        if ch == '{':
            gl += 1
    return out


def _czysty_kom(t):
    t = re.sub(r'^\s*\*+|\*+\s*$', '', t.strip())
    t = re.sub(r'^[\s=\-*#]{3,}|[\s=\-*#]{3,}$', '', t)
    return ' '.join(re.sub(r'\n\s*\*?\s?', ' ', t).split())


def analizuj(kod, rel='', przesuniecie=0):
    """przesuniecie — gdy JS siedzi w <script> w HTML, numery linii przesuwamy o tyle."""
    maska, napisy, komentarze = maskuj(kod)
    linia_ = _Linie(kod)
    linia = lambda p: linia_(p) + przesuniecie
    gleb = _glebokosci(maska)
    wynik = {'jezyk': 'js', 'linie': kod.count('\n') + 1, 'opis': '', 'elementy': [], 'linie_opis': {}, 'bledy': [],
             'definiuje': [], 'uzywa': [], 'api': [], 'hashe': [], 'zdarzenia': [], 'selektory': [], 'pamiec': [], 'wersje': []}

    kom_konce = {}                      # pozycja końca komentarza → tekst (do „komentarz tuż nad funkcją”)
    for poz, t in komentarze:
        koniec = poz + len(t) + 4
        kom_konce[koniec] = t
    kom_na_linii = {}
    for poz, t in komentarze:
        kom_na_linii.setdefault(linia(poz), []).append(_czysty_kom(t))

    def komentarz_przed(poz):
        k = poz - 1
        while k >= 0 and kod[k] in ' \t\r\n':
            k -= 1
        for dl in (k + 1, k + 2):
            if dl in kom_konce and not (komentarze and dl == komentarze[0][0] + len(komentarze[0][1]) + 4 and wynik['opis']):
                return _czysty_kom(kom_konce[dl])
        return ''

    if komentarze and not kod[:komentarze[0][0]].strip():
        wynik['opis'] = _czysty_kom(komentarze[0][1])[:600]

    for poz, t in komentarze:
        tt = t.strip()
        if re.match(r'^[=\-#*]{3,}', tt) and len(_czysty_kom(tt)) > 2 and poz > 0:
            wynik['elementy'].append({'rodzaj': 'sekcja', 'nazwa': _czysty_kom(tt)[:80], 'od': linia(poz), 'do': linia(poz), 'opis': 'Początek sekcji w pliku'})

    zajete = set()
    wzorce = [
        ('funkcja', re.compile(r'\b(async\s+)?function\s*\*?\s*(' + ID + r')\s*\(')),
        ('funkcja', re.compile(r'\b(const|let|var)\s+(' + ID + r')\s*=\s*(async\s*)?(function\b[^(]*\(|\([^()]*(?:\([^()]*\)[^()]*)*\)\s*=>|' + ID + r'\s*=>)')),
        ('klasa', re.compile(r'\bclass\s+(' + ID + r')')),
    ]
    for rodzaj, wz in wzorce:
        for m in wz.finditer(maska):
            nazwa = m.group(2) if rodzaj == 'funkcja' else m.group(1)
            if m.start() in zajete:
                continue
            zajete.add(m.start())
            # ciało: pierwszy { po nagłówku (dla strzałki bez { — do końca instrukcji)
            k = m.end()
            if rodzaj == 'funkcja' and maska[m.start():m.end()].rstrip().endswith('('):
                gl = 1
                while k < len(maska) and gl:
                    gl += {'(': 1, ')': -1}.get(maska[k], 0)
                    k += 1
            while k < len(maska) and maska[k] in ' \t\r\n':
                k += 1
            if k < len(maska) and maska[k] == '{' or rodzaj == 'klasa':
                k = maska.find('{', k)
                koniec = _koniec_bloku(maska, k) if k >= 0 else m.end()
            else:
                e = re.compile(r'[;\n]').search(maska, k)
                koniec = e.start() if e else len(maska) - 1
            naglowek = ' '.join(kod[m.start():min(m.end() + 60, len(kod))].split('{')[0].split())
            opis = komentarz_przed(m.start()) or slownik.nazwa_po_ludzku(nazwa)
            el = {'rodzaj': rodzaj if gleb[m.start()] == 0 else ('funkcja-wewn' if rodzaj == 'funkcja' else rodzaj), 'nazwa': nazwa,
                  'od': linia(m.start()), 'do': linia(koniec), 'opis': opis,
                  'szczegoly': {'podpis': naglowek[:160], 'poziom': gleb[m.start()], 'poz': (m.start(), koniec)}}
            wynik['elementy'].append(el)
            if gleb[m.start()] == 0:
                wynik['definiuje'].append(nazwa)

    for m in re.finditer(r'\b(const|let|var)\s+(' + ID + r'(?:\s*,\s*' + ID + r')*)\s*=', maska):   # zmienne z poziomu pliku
        if gleb[m.start()] != 0 or m.start() in zajete:
            continue
        nazwa = m.group(2).split(',')[0].strip()
        koniec = m.end()
        gl = 0
        while koniec < len(maska):
            ch = maska[koniec]
            if ch in '([{':
                gl += 1
            elif ch in ')]}':
                gl -= 1
                if gl < 0:
                    break
            elif gl == 0 and ch in ';\n':
                break
            koniec += 1
        wartosc = ' '.join(kod[m.end():koniec].split())
        opis = komentarz_przed(m.start())
        kl = kom_na_linii.get(linia(m.start()))
        if not opis and kl and len(kl) == 1:
            opis = kl[0]
        wynik['elementy'].append({'rodzaj': 'stała' if nazwa.isupper() or m.group(1) == 'const' and nazwa[:1].isupper() else 'zmienna',
                                  'nazwa': nazwa, 'od': linia(m.start()), 'do': linia(koniec), 'opis': opis,
                                  'szczegoly': {'wartosc': wartosc[:140] + ('…' if len(wartosc) > 140 else ''), 'deklaracja': m.group(1)}})
        wynik['definiuje'].append(nazwa)
        wv = re.match(r'[\'"`]([\d.]+[\w.-]*)[\'"`]', wartosc)
        if wv and re.search(r'VERSION|WERSJA', nazwa, re.I):
            wynik['wersje'].append({'nazwa': nazwa, 'wartosc': wv.group(1), 'linia': linia(m.start())})

    funkcje = sorted([e for e in wynik['elementy'] if e['rodzaj'] in ('funkcja', 'funkcja-wewn')], key=lambda e: e['szczegoly']['poz'][0])

    def w_funkcji(poz):
        naj = None
        for f in funkcje:
            a, b = f['szczegoly']['poz']
            if a <= poz <= b:
                naj = f['nazwa']
            elif a > poz:
                break
        return naj

    for poz, txt, q in napisy:           # napisy: API, #/podstrony, zdarzenia, selektory, localStorage
        przed = maska[max(0, poz - 40):poz]
        if '/api/' in txt[:12] or txt.startswith('/api'):
            wynik['api'].append({'sciezka': txt[:200], 'linia': linia(poz), 'funkcja': w_funkcji(poz), 'szablon': q == '`'})
        elif re.match(r'^#/[\w/-]*$', txt):
            wynik['hashe'].append({'hash': txt, 'linia': linia(poz)})
        if re.search(r'addEventListener\(\s*$', przed):
            wynik['zdarzenia'].append({'zdarzenie': txt, 'linia': linia(poz), 'funkcja': w_funkcji(poz)})
        elif re.search(r'(querySelector(All)?|getElementById|closest|matches)\(\s*$', przed):
            wynik['selektory'].append({'selektor': txt[:120], 'linia': linia(poz)})
        elif re.search(r'localStorage\.(get|set|remove)Item\(\s*$', przed):
            wynik['pamiec'].append({'klucz': txt[:80], 'linia': linia(poz)})

    wynik['uzywa'] = sorted(set(re.findall(r'(?<![\w$.])(' + ID + r')\s*\(', maska)) - set(wynik['definiuje']))
    wynik['elementy'].sort(key=lambda e: (e['od'], e['rodzaj'] != 'sekcja'))
    for e in wynik['elementy']:
        e.get('szczegoly', {}).pop('poz', None)

    linie_kodu = kod.split('\n')
    linie_maski = maska.split('\n')
    for i, l in enumerate(linie_kodu):
        nr = i + 1 + przesuniecie
        txt = ['💬 ' + k for k in kom_na_linii.get(nr, []) if k][:3]
        txt += slownik.podpowiedzi('js', l if len(l) < 4000 else l[:4000])
        if len(l) > 400:
            txt.append('⚠ długa linia (%d znaków) — wiele instrukcji naraz' % len(l))
        if txt:
            wynik['linie_opis'][nr] = txt
    return wynik
