"""Rozbiór pliku Pythona na części: funkcje, klasy, zmienne, trasy API, wątki, zmienne środowiskowe.

Używa wbudowanego modułu `ast` (drzewo składni — Python sam mówi, co jest funkcją, a co zmienną)
i `tokenize` (żeby zebrać komentarze z numerami linii — `ast` ich nie widzi).
"""
import ast, io, re, tokenize, builtins
from . import slownik

BUILTINS = set(dir(builtins)) | {'self', 'cls', '__file__', '__name__'}
METODY_HTTP = {'get': ['GET'], 'post': ['POST'], 'put': ['PUT'], 'delete': ['DELETE'], 'patch': ['PATCH']}
SEKCJA = re.compile(r'^#\s*[-=#*]{6,}\s*(.*)$')


def _komentarze(tekst):
    """{linia: komentarz} + zbiór linii, w których komentarz stoi sam (cała linia)."""
    kom, same = {}, set()
    try:
        for tok in tokenize.generate_tokens(io.StringIO(tekst).readline):
            if tok.type == tokenize.COMMENT:
                kom[tok.start[0]] = tok.string
                if not tok.line[:tok.start[1]].strip():
                    same.add(tok.start[0])
    except (tokenize.TokenError, IndentationError, SyntaxError):
        pass
    return kom, same


def _czysty(k):
    k = k.lstrip('#').strip()
    k = re.sub(r'^[-=*#]{3,}\s*', '', k)
    return re.sub(r'\s*[-=*#]{3,}$', '', k)


def _komentarz_nad(linia, kom, same, linie):
    """Blok komentarzy stojących bezpośrednio nad linią (bez pustej linii przerwy)."""
    zebrane, l = [], linia - 1
    while l >= 1 and l in same:
        if SEKCJA.match(kom[l].strip()):
            break
        zebrane.insert(0, _czysty(kom[l]))
        l -= 1
    return ' '.join(z for z in zebrane if z)


def _podglad(tekst, wezel, n=140):
    s = ast.get_source_segment(tekst, wezel) or ''
    s = ' '.join(s.split())
    return s if len(s) <= n else s[:n] + '…'


def _nazwa_wywolania(f):
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        baza = _nazwa_wywolania(f.value)
        return (baza + '.' if baza else '') + f.attr
    return ''


def _opis_zmiennej(nazwa, wartosc, tekst):
    """Domysł, czym jest zmienna, na podstawie wartości."""
    if isinstance(wartosc, ast.Call):
        n = _nazwa_wywolania(wartosc.func)
        if n.endswith(('Lock', 'RLock')):
            return 'blokada wątków — pilnuje, żeby dwa wątki nie zmieniały czegoś naraz'
        if n.endswith('Event'):
            return 'sygnał między wątkami'
        if n in ('os.path.join', 'os.path.abspath', 'os.path.dirname', 'os.path.realpath'):
            return 'ścieżka do pliku / katalogu'
        if n in ('os.environ.get', 'os.getenv'):
            arg = wartosc.args[0].value if wartosc.args and isinstance(wartosc.args[0], ast.Constant) else '?'
            return 'ustawienie ze zmiennej środowiskowej %s' % arg
        if n == 'Flask':
            return 'aplikacja Flask — serwer WWW, do którego dopinane są trasy (@app.get…)'
        if n.endswith('compile') and n.startswith('re'):
            return 'wzorzec tekstu (wyrażenie regularne)'
        if n.endswith('deque'):
            return 'kolejka o stałej długości (historia, najstarsze wypadają)'
        if n.endswith('ThreadPoolExecutor'):
            return 'pula wątków do równoległej pracy'
        if n.endswith('local'):
            return 'dane osobne dla każdego wątku'
        return 'wynik wywołania %s(…)' % n
    if isinstance(wartosc, ast.Dict):
        return 'słownik (pary klucz → wartość)' + (' — stan / pamięć podręczna' if nazwa.isupper() and not wartosc.keys else '')
    if isinstance(wartosc, (ast.List, ast.Tuple)):
        napisy = [e for e in wartosc.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
        if napisy and len(napisy) == len(wartosc.elts):
            return 'lista napisów (%d)' % len(napisy)
        return 'lista (%d elementów)' % len(wartosc.elts)
    if isinstance(wartosc, ast.Set):
        return 'zbiór'
    if isinstance(wartosc, ast.Constant):
        v = wartosc.value
        if isinstance(v, bool):
            return 'przełącznik tak/nie'
        if isinstance(v, (int, float)):
            return 'liczba — ustawienie' if nazwa.isupper() else 'liczba'
        if isinstance(v, str):
            if 'VERSION' in nazwa.upper() or 'WERSJA' in nazwa.upper():
                return 'numer wersji aplikacji'
            if re.fullmatch(r'\d{4}-\d\d-\d\d', v):
                return 'data'
            return 'napis — stała' if nazwa.isupper() else 'napis'
    if isinstance(wartosc, ast.Lambda):
        return 'mała funkcja (lambda)'
    return ''


def _trasy(dekoratory):
    out = []
    for d in dekoratory:
        if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.args and isinstance(d.args[0], ast.Constant) \
                and isinstance(d.args[0].value, str) and d.args[0].value.startswith('/'):
            attr = d.func.attr
            if attr in METODY_HTTP:
                met = METODY_HTTP[attr]
            elif attr == 'route':
                met = ['GET']
                for kw in d.keywords:
                    if kw.arg == 'methods' and isinstance(kw.value, (ast.List, ast.Tuple)):
                        met = [e.value for e in kw.value.elts if isinstance(e, ast.Constant)]
            else:
                continue
            out.append({'metody': met, 'sciezka': d.args[0].value, 'obiekt': _nazwa_wywolania(d.func.value)})
    return out


class _Zbieracz(ast.NodeVisitor):
    """Chodzi po całym drzewie i zbiera: wywołania, użyte nazwy, wątki, zmienne środowiskowe, exec."""

    def __init__(self):
        self.wolane, self.nazwy, self.watki, self.env, self.exec_ = set(), set(), [], [], []

    def visit_Call(self, n):
        nm = _nazwa_wywolania(n.func)
        if isinstance(n.func, ast.Name):
            self.wolane.add(nm)                 # zwykła funkcja: nazwa(…)
        elif nm and '.' in nm:
            self.wolane.add(nm)                 # moduł.funkcja(…) — do wykrywania wątków, env itp.
        if nm.endswith('Thread'):
            for kw in n.keywords:
                if kw.arg == 'target':
                    self.watki.append({'linia': n.lineno, 'cel': _nazwa_wywolania(kw.value) or ast.unparse(kw.value)[:60],
                                       'nazwa': next((k.value.value for k in n.keywords if k.arg == 'name' and isinstance(k.value, ast.Constant)), None)})
        if nm in ('os.environ.get', 'os.getenv', 'environ.get') and n.args and isinstance(n.args[0], ast.Constant):
            self.env.append({'nazwa': n.args[0].value, 'linia': n.lineno,
                             'domyslnie': ast.unparse(n.args[1])[:60] if len(n.args) > 1 else None})
        if nm in ('exec', 'compile'):
            self.exec_.append(n.lineno)
        self.generic_visit(n)

    def visit_Subscript(self, n):
        if _nazwa_wywolania(n.value) == 'os.environ' and isinstance(n.slice, ast.Constant):
            self.env.append({'nazwa': n.slice.value, 'linia': n.lineno, 'domyslnie': None})
        self.generic_visit(n)

    def visit_Name(self, n):
        if isinstance(n.ctx, ast.Load):
            self.nazwy.add(n.id)


EFEKTY = [
    (r'\bopen\([^)]*[\'"][wa]', 'zapisuje plik'), (r'\bjson\.dump\(', 'zapisuje dane do pliku JSON'), (r'\bos\.(remove|unlink)\(|shutil\.rmtree\(', 'USUWA pliki'),
    (r'\bsubprocess\.|os\.system\(', 'uruchamia polecenia systemowe'), (r'urlopen\(|requests\.(get|post)|_http\(', 'łączy się przez sieć'),
    (r'\bThread\(', 'uruchamia wątek w tle'), (r'\bnotify\(|send_alert\(', 'wysyła powiadomienie'), (r'\balog\(', 'zapisuje wpis w dzienniku automatów'),
    (r'\btime\.sleep\(', 'czeka (pauzy)'), (r'\bwhile True\b', 'kręci się w pętli bez końca'), (r'\bwith\s+\w*(LOCK|lock)', 'używa blokady (jeden wątek naraz)'),
    (r'\brequest\.(args|get_json|json|form)', 'czyta dane od przeglądarki'), (r'\babort\(', 'może przerwać z błędem HTTP'), (r'\bsqlite3|\.execute\(', 'korzysta z bazy danych'),
]


def _zwraca(w):
    """Co funkcja zwraca — po ludzku, z węzłów return."""
    typy = []
    for n in ast.walk(w):
        if n is not w and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        if not isinstance(n, ast.Return):
            continue
        v = n.value
        if v is None or (isinstance(v, ast.Constant) and v.value is None):
            t = 'nic (None)'
        elif isinstance(v, ast.Dict):
            klucze = [k.value for k in v.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)]
            t = 'słownik' + (' (%s)' % ', '.join(klucze[:6]) + ('…' if len(klucze) > 6 else '') if klucze else '')
        elif isinstance(v, ast.Call) and _nazwa_wywolania(v.func) == 'jsonify':
            klucze = [k.arg for k in v.keywords if k.arg] or ['dane']
            t = 'odpowiedź JSON dla przeglądarki (%s)' % ', '.join(klucze[:6])
        elif isinstance(v, ast.Tuple) and v.elts and isinstance(v.elts[0], ast.Call) and _nazwa_wywolania(v.elts[0].func) == 'jsonify':
            kod = next((e.value for e in v.elts[1:] if isinstance(e, ast.Constant) and isinstance(e.value, int)), None)
            t = 'odpowiedź JSON z kodem %s (zwykle błąd)' % kod if kod else 'odpowiedź JSON'
        elif isinstance(v, (ast.List, ast.ListComp)):
            t = 'listę'
        elif isinstance(v, ast.Constant) and isinstance(v.value, bool):
            t = 'tak/nie (True/False)'
        elif isinstance(v, ast.Compare) or (isinstance(v, ast.UnaryOp) and isinstance(v.op, ast.Not)) or isinstance(v, ast.BoolOp):
            t = 'tak/nie (wynik sprawdzenia)'
        elif isinstance(v, (ast.JoinedStr,)) or (isinstance(v, ast.Constant) and isinstance(v.value, str)):
            t = 'tekst'
        elif isinstance(v, ast.Constant) and isinstance(v.value, (int, float)):
            t = 'liczbę'
        elif isinstance(v, ast.Name):
            t = 'wartość „%s”' % v.id
        elif isinstance(v, ast.Call):
            t = 'wynik %s(…)' % (_nazwa_wywolania(v.func) or 'wywołania')
        else:
            t = 'wynik obliczenia'
        if t not in typy:
            typy.append(t)
    return typy


def _w_skrocie(w, zrodlo):
    """Jedno–dwa zdania „z kodu”: co przyjmuje, co zwraca, co robi po drodze."""
    args = [a.arg for a in w.args.posonlyargs + w.args.args + w.args.kwonlyargs if a.arg not in ('self', 'cls')]
    zd = []
    if args:
        zd.append('Przyjmuje: %s.' % ', '.join(args))
    else:
        zd.append('Nie potrzebuje danych wejściowych.')
    zw = _zwraca(w)
    if zw:
        zd.append('Zwraca: %s.' % ' albo '.join(zw[:3]))
    efekty = [t for wz, t in EFEKTY if re.search(wz, zrodlo)]
    if efekty:
        zd.append('Po drodze: %s.' % ', '.join(efekty[:4]))
    return ' '.join(zd)


def _funkcja(w, tekst, kom, same, linie, rodzaj='funkcja'):
    od = min([w.lineno] + [d.lineno for d in w.decorator_list])
    doc = ast.get_docstring(w) or ''
    trasy = _trasy(w.decorator_list)
    z = _Zbieracz()
    for s in w.body:
        z.visit(s)
    lokalne = {a.arg for a in w.args.args + w.args.kwonlyargs + w.args.posonlyargs}
    if w.args.vararg:
        lokalne.add(w.args.vararg.arg)
    if w.args.kwarg:
        lokalne.add(w.args.kwarg.arg)
    for n in ast.walk(w):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            lokalne.add(n.id)
    argumenty = ast.unparse(w.args)
    opis = doc.strip().split('\n\n')[0].replace('\n', ' ') if doc else _komentarz_nad(od, kom, same, linie)
    if not opis and trasy:
        t = trasy[0]
        opis = 'Odpowiada na zapytanie %s %s (wysyła je przeglądarka albo inny program).' % ('/'.join(t['metody']), t['sciezka'])
    zrodlo = '\n'.join(linie[od - 1:w.end_lineno])
    skrot = _w_skrocie(w, zrodlo)
    if not opis:
        zgad = slownik.nazwa_po_ludzku(w.name)
        opis = (zgad + '. ' if zgad else '') + skrot
    return {
        'rodzaj': 'trasa' if trasy else rodzaj, 'nazwa': w.name, 'od': od, 'do': w.end_lineno, 'opis': opis,
        'szczegoly': {
            'podpis': '%s%s(%s)' % ('async ' if isinstance(w, ast.AsyncFunctionDef) else '', w.name, argumenty),
            'docstring': doc, 'trasy': trasy, 'dekoratory': [ast.unparse(d)[:100] for d in w.decorator_list],
            'wola': sorted(x for x in z.wolane if '.' not in x and x not in BUILTINS)[:80],
            'globalne': sorted(z.nazwy - lokalne - BUILTINS)[:120],
            'watki': z.watki, 'env': z.env, 'w_skrocie': skrot,
        },
    }


def analizuj(tekst, rel=''):
    linie = tekst.split('\n')
    wynik = {'jezyk': 'python', 'linie': len(linie), 'opis': '', 'elementy': [], 'linie_opis': {}, 'bledy': [],
             'definiuje': [], 'uzywa': [], 'trasy': [], 'watki': [], 'env': [], 'listy_napisow': [], 'exec': [], 'wersje': [], 'importy': []}
    kom, same = _komentarze(tekst)
    try:
        drzewo = ast.parse(tekst)
    except SyntaxError as e:
        wynik['bledy'].append({'linia': e.lineno or 1, 'tekst': 'Błąd składni: %s' % e.msg})
        return wynik

    doc = ast.get_docstring(drzewo)
    if doc:
        wynik['opis'] = doc.strip()
    else:
        pierwsze = []
        for l in range(1, min(len(linie), 15) + 1):
            if l in same and not linie[l - 1].startswith('#!'):
                pierwsze.append(_czysty(kom[l]))
            elif linie[l - 1].strip() and not linie[l - 1].startswith('#!'):
                break
        wynik['opis'] = ' '.join(p for p in pierwsze if p)

    for l, k in kom.items():                       # sekcje: linie typu „# ------------- Tytuł”
        m = SEKCJA.match(k.strip())
        if m and l in same and m.group(1).strip():
            wynik['elementy'].append({'rodzaj': 'sekcja', 'nazwa': m.group(1).strip(), 'od': l, 'do': l, 'opis': 'Początek sekcji w pliku'})

    importy = []
    for w in drzewo.body:
        if isinstance(w, (ast.Import, ast.ImportFrom)):
            for a in w.names:
                importy.append(((w.module + '.') if isinstance(w, ast.ImportFrom) and w.module else '') + a.name)
                wynik['definiuje'].append((a.asname or a.name).split('.')[0])
            continue
        if isinstance(w, (ast.FunctionDef, ast.AsyncFunctionDef)):
            el = _funkcja(w, tekst, kom, same, linie)
            wynik['elementy'].append(el)
            wynik['definiuje'].append(w.name)
            for t in el['szczegoly']['trasy']:
                wynik['trasy'].append(dict(t, funkcja=w.name, linia=el['od'], opis=el['opis']))
        elif isinstance(w, ast.ClassDef):
            doc_k = ast.get_docstring(w) or _komentarz_nad(w.lineno, kom, same, linie)
            metody = [_funkcja(m, tekst, kom, same, linie, 'metoda') for m in w.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
            wynik['elementy'].append({'rodzaj': 'klasa', 'nazwa': w.name, 'od': min([w.lineno] + [d.lineno for d in w.decorator_list]),
                                      'do': w.end_lineno, 'opis': (doc_k or '').split('\n\n')[0].replace('\n', ' '),
                                      'szczegoly': {'bazy': [ast.unparse(b) for b in w.bases]}, 'dzieci': metody})
            wynik['definiuje'].append(w.name)
        elif isinstance(w, (ast.Assign, ast.AnnAssign)):
            cele = w.targets if isinstance(w, ast.Assign) else [w.target]
            for c in cele:
                nazwy = [c] if isinstance(c, ast.Name) else [e for e in getattr(c, 'elts', []) if isinstance(e, ast.Name)]
                for n in nazwy:
                    wartosc = w.value
                    opis = (_czysty(kom[w.lineno]) if w.lineno in kom and w.lineno not in same else '') or _komentarz_nad(w.lineno, kom, same, linie)
                    domysl = _opis_zmiennej(n.id, wartosc, tekst) if wartosc is not None else ''
                    wynik['elementy'].append({'rodzaj': 'stała' if n.id.isupper() else 'zmienna', 'nazwa': n.id, 'od': w.lineno, 'do': w.end_lineno,
                                              'opis': opis or domysl, 'szczegoly': {'wartosc': _podglad(tekst, wartosc) if wartosc is not None else '', 'rodzaj_wartosci': domysl}})
                    wynik['definiuje'].append(n.id)
                    if isinstance(wartosc, (ast.List, ast.Tuple)) and wartosc.elts and all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in wartosc.elts):
                        wynik['listy_napisow'].append({'nazwa': n.id, 'linia': w.lineno, 'wartosci': [e.value for e in wartosc.elts]})
                    if isinstance(wartosc, ast.Constant) and isinstance(wartosc.value, str) and re.search(r'VERSION|WERSJA', n.id, re.I) \
                            and re.fullmatch(r'v?\d+(\.\d+)+[\w.-]*', wartosc.value):
                        wynik['wersje'].append({'nazwa': n.id, 'wartosc': wartosc.value, 'linia': w.lineno})
        elif isinstance(w, ast.If) and '__main__' in ast.unparse(w.test):
            wynik['elementy'].append({'rodzaj': 'start', 'nazwa': 'if __name__ == "__main__"', 'od': w.lineno, 'do': w.end_lineno,
                                      'opis': 'Wykonywane tylko, gdy ten plik uruchomisz bezpośrednio (np. python3 %s). Przy imporcie (gunicorn) — pomijane.' % (rel.split('/')[-1] or 'plik.py')})
        elif isinstance(w, (ast.For, ast.While, ast.If, ast.With, ast.Try, ast.Expr)) and not (isinstance(w, ast.Expr) and isinstance(w.value, ast.Constant)):
            z = _Zbieracz()
            z.visit(w)
            opis = _komentarz_nad(w.lineno, kom, same, linie) or (_czysty(kom[w.lineno]) if w.lineno in kom else '')
            if z.exec_:
                opis = opis or 'Wczytuje i wykonuje kod z innych plików (exec) — tak „dokleja” kolejne części programu.'
            elif z.watki:
                opis = opis or 'Uruchamia wątek w tle: %s' % ', '.join(x['cel'] for x in z.watki)
            wynik['elementy'].append({'rodzaj': 'kod-startowy', 'nazwa': _podglad(tekst, w, 60), 'od': w.lineno, 'do': w.end_lineno,
                                      'opis': opis or 'Kod wykonywany od razu przy wczytaniu pliku (nie jest funkcją).'})

    if importy:
        pierwszy = next(w for w in drzewo.body if isinstance(w, (ast.Import, ast.ImportFrom)))
        wynik['elementy'].append({'rodzaj': 'importy', 'nazwa': 'importy (%d)' % len(importy), 'od': pierwszy.lineno, 'do': pierwszy.end_lineno,
                                  'opis': 'Biblioteki, z których korzysta plik: ' + ', '.join(importy[:30]), 'szczegoly': {'lista': importy}})
    wynik['importy'] = importy

    z = _Zbieracz()
    z.visit(drzewo)
    wynik['watki'], wynik['env'], wynik['exec'] = z.watki, z.env, z.exec_
    wynik['uzywa'] = sorted(z.nazwy - set(wynik['definiuje']) - BUILTINS)
    wynik['elementy'].sort(key=lambda e: (e['od'], e['rodzaj'] != 'sekcja'))

    for i, l in enumerate(linie, 1):               # podpowiedzi do linii: komentarz na końcu + słownik wzorców
        txt = []
        if i in kom and i not in same:
            txt.append('💬 ' + _czysty(kom[i]))
        txt += slownik.podpowiedzi('python', l.split('#')[0] if i in kom else l)
        if txt:
            wynik['linie_opis'][i] = txt
    return wynik
