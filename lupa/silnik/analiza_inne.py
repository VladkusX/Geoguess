"""Rozbiór CSS, HTML, skryptów powłoki i plików danych (JSON, YAML, Markdown, usługi systemd)."""
import re, json
from . import slownik, analiza_js


# ------------------------------------------------------------------ CSS

def _bez_komentarzy(css):
    kom = []

    def zast(m):
        kom.append((m.start(), m.group(1)))
        return re.sub(r'[^\n]', ' ', m.group(0))
    return re.sub(r'/\*(.*?)\*/', zast, css, flags=re.S), kom


def _deklaracje(cialo, start, linia):
    """Podział „a:b; c:d” z uwzględnieniem nawiasów i napisów (url(data:…;…))."""
    out, gl, q, poczatek = [], 0, None, 0
    for k, ch in enumerate(cialo + ';'):
        if q:
            if ch == q:
                q = None
            continue
        if ch in '"\'':
            q = ch
        elif ch == '(':
            gl += 1
        elif ch == ')':
            gl -= 1
        elif ch == ';' and gl <= 0:
            kawalek = cialo[poczatek:k]
            if ':' in kawalek and kawalek.strip():
                p, v = kawalek.split(':', 1)
                off = poczatek + len(kawalek) - len(kawalek.lstrip())
                if p.strip() and re.fullmatch(r'-?-?[\w-]+', p.strip()):
                    out.append({'prop': p.strip(), 'wartosc': v.strip(), 'linia': linia(start + off)})
            poczatek = k + 1
    return out


def analizuj_css(css, rel='', przesuniecie=0):
    czysty, kom = _bez_komentarzy(css)
    l_ = analiza_js._Linie(css)
    linia = lambda p: l_(p) + przesuniecie
    wynik = {'jezyk': 'css', 'linie': css.count('\n') + 1, 'opis': '', 'elementy': [], 'linie_opis': {}, 'bledy': [],
             'zmienne_css': {}, 'definiuje': [], 'uzywa': []}
    if kom and not css[:kom[0][0]].strip():
        wynik['opis'] = ' '.join(kom[0][1].strip(' =*-').split())[:600]
    kom_konce = {p + len(t) + 4: t for p, t in kom}
    for p, t in kom:
        if re.match(r'\s*[=\-*]{3,}', t) and p > 0:
            wynik['elementy'].append({'rodzaj': 'sekcja', 'nazwa': ' '.join(t.strip(' =*-').split())[:80], 'od': linia(p), 'do': linia(p), 'opis': 'Początek sekcji w pliku'})

    def kom_przed(poz):
        k = poz - 1
        while k >= 0 and czysty[k] in ' \t\r\n':
            k -= 1
        t = kom_konce.get(k + 1)
        return ' '.join(t.strip(' =*-').split())[:300] if t else ''

    def blok(a, b, kontekst, wyjasnienie_ctx):
        i = a
        while i < b:
            j = i
            while j < b and czysty[j] not in '{};':
                j += 1
            if j >= b:
                break
            prelude = czysty[i:j].strip()
            if czysty[j] == ';' or czysty[j] == '}':
                if prelude.startswith('@import'):
                    wynik['elementy'].append({'rodzaj': 'import', 'nazwa': prelude[:100], 'od': linia(i), 'do': linia(j), 'opis': 'Dołącza inny plik CSS'})
                i = j + 1
                continue
            koniec = analiza_js._koniec_bloku(czysty, j)
            poz_prel = i + (len(czysty[i:j]) - len(czysty[i:j].lstrip()))
            if prelude.startswith(('@media', '@supports', '@container', '@layer', '@document')):
                opis = slownik.css_media(prelude[6:]) if prelude.startswith('@media') else 'Reguły warunkowe: ' + prelude
                wynik['elementy'].append({'rodzaj': 'warunek', 'nazwa': prelude[:120], 'od': linia(poz_prel), 'do': linia(koniec), 'opis': opis})
                blok(j + 1, koniec, kontekst + [prelude], opis)
            elif prelude.startswith('@keyframes') or prelude.startswith('@-webkit-keyframes'):
                nazwa = prelude.split(None, 1)[1] if ' ' in prelude else prelude
                wynik['elementy'].append({'rodzaj': 'animacja', 'nazwa': nazwa, 'od': linia(poz_prel), 'do': linia(koniec),
                                          'opis': kom_przed(poz_prel) or 'Klatki animacji „%s” — używana przez animation: %s …' % (nazwa, nazwa)})
            elif prelude.startswith('@font-face'):
                wynik['elementy'].append({'rodzaj': 'czcionka', 'nazwa': '@font-face', 'od': linia(poz_prel), 'do': linia(koniec), 'opis': 'Definicja czcionki do pobrania'})
            else:
                dekl = _deklaracje(czysty[j + 1:koniec], j + 1, linia)
                sel = ' '.join(prelude.split())
                opis_sel = slownik.css_selektor(sel)
                for d in dekl:
                    d['opis'] = slownik.css_deklaracja(d['prop'], d['wartosc'])
                    d['kolory'] = [m.group() for m in slownik.KOLOR.finditer(d['wartosc'])][:4]
                    wynik['linie_opis'].setdefault(d['linia'], []).append('%s → %s' % (d['prop'], d['opis']))
                    if d['prop'].startswith('--'):
                        wynik['zmienne_css'].setdefault(d['prop'], []).append({'selektor': sel[:80], 'wartosc': d['wartosc'][:120], 'linia': d['linia']})
                        if d['prop'] not in wynik['definiuje']:
                            wynik['definiuje'].append(d['prop'])
                    for u in re.findall(r'var\((--[\w-]+)', d['wartosc']):
                        if u not in wynik['uzywa']:
                            wynik['uzywa'].append(u)
                co = slownik.css_podsumowanie([d['prop'] for d in dekl])
                opis = kom_przed(poz_prel)
                opis = (opis + ' — ' if opis else '') + 'Dotyczy: %s.%s' % (opis_sel, (' Zmienia: %s.' % co) if co else '')
                if kontekst:
                    opis += ' (' + wyjasnienie_ctx + ')'
                wynik['elementy'].append({'rodzaj': 'reguła', 'nazwa': sel[:120], 'od': linia(poz_prel), 'do': linia(koniec), 'opis': opis,
                                          'szczegoly': {'selektor': sel, 'deklaracje': dekl[:200], 'warunek': ' › '.join(kontekst)}})
            i = koniec + 1
    blok(0, len(czysty), [], '')
    wynik['elementy'].sort(key=lambda e: (e['od'], e['rodzaj'] != 'sekcja'))
    wynik['linie_opis'] = {k: v[:6] for k, v in wynik['linie_opis'].items()}
    return wynik


# ------------------------------------------------------------------ HTML

DOLACZ = re.compile(r'@@\s*([\wąćęłńóśźżĄĆĘŁŃÓŚŹŻ-]+)\s+([^@\s]+)\s*@@')


def analizuj_html(html, rel=''):
    l_ = analiza_js._Linie(html)
    wynik = {'jezyk': 'html', 'linie': html.count('\n') + 1, 'opis': '', 'elementy': [], 'linie_opis': {}, 'bledy': [],
             'dolaczenia': [], 'skrypty': [], 'style': [], 'idki': [], 'api': [], 'hashe': [], 'definiuje': [], 'uzywa': [], 'wersje': [], 'zmienne_css': {}}
    t = re.search(r'<title>(.*?)</title>', html, re.S | re.I)
    wynik['opis'] = ('Strona „%s”. ' % t.group(1).strip() if t else '') + 'Szkielet HTML — przeglądarka czyta go od góry do dołu.'
    for m in DOLACZ.finditer(html):
        wynik['dolaczenia'].append({'znacznik': m.group(1), 'plik': m.group(2), 'linia': l_(m.start())})
        wynik['elementy'].append({'rodzaj': 'dołączenie', 'nazwa': m.group(2), 'od': l_(m.start()), 'do': l_(m.start()),
                                  'opis': 'W tym miejscu serwer wkleja treść pliku %s (znacznik „@@%s …@@”)' % (m.group(2), m.group(1)),
                                  'szczegoly': {'cel': m.group(2)}})
    for m in re.finditer(r'<script\b([^>]*)>(.*?)</script>', html, re.S | re.I):
        src = re.search(r'src=["\']([^"\']+)', m.group(1))
        od, do = l_(m.start()), l_(m.end())
        if src:
            wynik['skrypty'].append({'src': src.group(1), 'linia': od})
            zew = src.group(1).startswith(('http:', 'https:', '//'))
            wynik['elementy'].append({'rodzaj': 'skrypt', 'nazwa': src.group(1).split('/')[-1], 'od': od, 'do': do,
                                      'opis': ('Biblioteka z internetu: ' if zew else 'Skrypt z pliku: ') + src.group(1)})
            continue
        cialo = m.group(2)
        if not cialo.strip():
            continue
        start = m.start(2)
        sam_dolacz = not DOLACZ.sub('', cialo).strip()
        el = {'rodzaj': 'skrypt', 'nazwa': '<script> (%d linii)' % (do - od + 1), 'od': od, 'do': do,
              'opis': 'Skrypt składany z części (znaczniki @@…@@)' if sam_dolacz else 'Kod JavaScript wpisany w stronę'}
        if not sam_dolacz:
            pod = analiza_js.analizuj(cialo, rel, przesuniecie=l_(start) - 1)
            el['dzieci'] = [e for e in pod['elementy'] if e['rodzaj'] != 'funkcja-wewn'][:400]
            for k in ('api', 'hashe', 'definiuje', 'uzywa', 'wersje'):
                wynik[k] += pod[k]
            for k, v in pod['linie_opis'].items():
                wynik['linie_opis'][k] = v
        wynik['elementy'].append(el)
    for m in re.finditer(r'<style\b[^>]*>(.*?)</style>', html, re.S | re.I):
        od, do = l_(m.start()), l_(m.end())
        cialo = m.group(1)
        sam_dolacz = not DOLACZ.sub('', cialo).strip()
        el = {'rodzaj': 'styl', 'nazwa': '<style> (%d linii)' % (do - od + 1), 'od': od, 'do': do,
              'opis': 'Style składane z części (znaczniki @@…@@)' if sam_dolacz else 'Style CSS wpisane w stronę'}
        if not sam_dolacz:
            pod = analizuj_css(cialo, rel, przesuniecie=l_(m.start(1)) - 1)
            el['dzieci'] = pod['elementy'][:600]
            wynik['zmienne_css'] = pod['zmienne_css']
            for k, v in pod['linie_opis'].items():
                wynik['linie_opis'][k] = v
        wynik['elementy'].append(el)
    for m in re.finditer(r'<link\b[^>]*href=["\']([^"\']+)["\'][^>]*>', html, re.I):
        wynik['style'].append({'href': m.group(1), 'linia': l_(m.start())})
    for m in re.finditer(r'<(\w+)\b[^>]*\bid=["\']([^"\']+)["\']', html):
        wynik['idki'].append({'id': m.group(2), 'tag': m.group(1), 'linia': l_(m.start())})
        if len(wynik['idki']) <= 60:
            wynik['elementy'].append({'rodzaj': 'element', 'nazwa': '<%s id="%s">' % (m.group(1), m.group(2)), 'od': l_(m.start()), 'do': l_(m.start()),
                                      'opis': 'Element strony o id „%s” — JS znajdzie go przez getElementById(\'%s\') albo #%s w CSS' % (m.group(2), m.group(2), m.group(2))})
    wynik['elementy'].sort(key=lambda e: e['od'])
    return wynik


# ------------------------------------------------------------------ powłoka (bash / sh)

def analizuj_sh(tekst, rel=''):
    linie = tekst.split('\n')
    wynik = {'jezyk': 'sh', 'linie': len(linie), 'opis': '', 'elementy': [], 'linie_opis': {}, 'bledy': [], 'definiuje': [], 'uzywa': []}
    naglowek = []
    for l in linie[:25]:
        if l.startswith('#!'):
            continue
        if l.startswith('#'):
            naglowek.append(l.lstrip('# ').rstrip())
        elif l.strip():
            break
    wynik['opis'] = ' '.join(n for n in naglowek if n)[:700]
    for i, l in enumerate(linie, 1):
        m = re.match(r'^\s*(?:function\s+)?([A-Za-z_][\w-]*)\s*\(\)\s*\{?', l)
        if m and not l.strip().startswith('#'):
            od, gl, do = i, 0, i
            for j in range(i - 1, len(linie)):
                gl += linie[j].count('{') - linie[j].count('}')
                if gl <= 0 and '{' in ''.join(linie[i - 1:j + 1]):
                    do = j + 1
                    break
            nad = linie[i - 2].lstrip('# ').strip() if i > 1 and linie[i - 2].lstrip().startswith('#') else ''
            wynik['elementy'].append({'rodzaj': 'funkcja', 'nazwa': m.group(1), 'od': od, 'do': do, 'opis': nad or slownik.nazwa_po_ludzku(m.group(1))})
            wynik['definiuje'].append(m.group(1))
        m = re.match(r'^\s*(?:export\s+|readonly\s+|local\s+)?([A-Za-z_]\w*)=(.*)$', l)
        if m and not l.strip().startswith('#') and not l.startswith((' ', '\t')):
            kom = re.search(r'\s#\s*(.*)$', m.group(2))
            wynik['elementy'].append({'rodzaj': 'stała' if m.group(1).isupper() else 'zmienna', 'nazwa': m.group(1), 'od': i, 'do': i,
                                      'opis': kom.group(1) if kom else '', 'szczegoly': {'wartosc': m.group(2)[:140]}})
            wynik['definiuje'].append(m.group(1))
        txt = []
        km = re.search(r'(?:^|\s)#\s?(.*)$', l)
        if km and not l.lstrip().startswith('#!') and not l.lstrip().startswith('#'):
            txt.append('💬 ' + km.group(1))
        txt += slownik.podpowiedzi('sh', l)
        if txt:
            wynik['linie_opis'][i] = txt
    return wynik


# ------------------------------------------------------------------ dane i dokumenty

def analizuj_dane(tekst, rel, jezyk):
    linie = tekst.split('\n')
    wynik = {'jezyk': jezyk, 'linie': len(linie), 'opis': '', 'elementy': [], 'linie_opis': {}, 'bledy': [], 'definiuje': [], 'uzywa': []}
    if jezyk == 'json':
        try:
            d = json.loads(tekst)
            if isinstance(d, dict):
                wynik['opis'] = 'Dane JSON — słownik z kluczami: ' + ', '.join(list(d)[:25])
                for k in list(d)[:200]:
                    m = re.search(r'^\s*"%s"\s*:' % re.escape(k), tekst, re.M)
                    nr = tekst[:m.start()].count('\n') + 1 if m else 1
                    v = d[k]
                    wynik['elementy'].append({'rodzaj': 'klucz', 'nazwa': k, 'od': nr, 'do': nr,
                                              'opis': type(v).__name__.replace('dict', 'słownik').replace('list', 'lista').replace('str', 'napis'),
                                              'szczegoly': {'wartosc': json.dumps(v, ensure_ascii=False)[:140]}})
            elif isinstance(d, list):
                wynik['opis'] = 'Dane JSON — lista (%d elementów)' % len(d)
        except ValueError as e:
            wynik['bledy'].append({'linia': getattr(e, 'lineno', 1), 'tekst': 'Błędny JSON: %s' % e})
    elif jezyk == 'yaml':
        wynik['opis'] = 'Konfiguracja YAML'
        for i, l in enumerate(linie, 1):
            m = re.match(r'^([\w.-]+)\s*:', l)
            if m:
                wynik['elementy'].append({'rodzaj': 'klucz', 'nazwa': m.group(1), 'od': i, 'do': i, 'opis': ''})
    elif jezyk == 'md':
        for i, l in enumerate(linie, 1):
            m = re.match(r'^(#{1,4})\s+(.*)', l)
            if m:
                wynik['elementy'].append({'rodzaj': 'nagłówek', 'nazwa': m.group(2)[:100], 'od': i, 'do': i, 'opis': 'Poziom %d' % len(m.group(1))})
        wynik['opis'] = next((l.lstrip('# ') for l in linie if l.strip()), '')[:300]
    elif jezyk == 'ini':
        opis = {'Unit': 'opis usługi i zależności', 'Service': 'jak uruchomić program (polecenie, użytkownik, restart)',
                'Timer': 'kiedy uruchamiać (harmonogram)', 'Install': 'kiedy włączać przy starcie systemu'}
        for i, l in enumerate(linie, 1):
            m = re.match(r'^\[(\w+)\]', l)
            if m:
                wynik['elementy'].append({'rodzaj': 'sekcja', 'nazwa': '[%s]' % m.group(1), 'od': i, 'do': i, 'opis': opis.get(m.group(1), '')})
            m = re.match(r'^(ExecStart|OnCalendar|OnUnitActiveSec|User|WorkingDirectory|Restart|Description)=(.*)', l)
            if m:
                wynik['linie_opis'][i] = ['%s = %s' % (m.group(1), m.group(2)[:120])]
                if m.group(1) == 'Description':
                    wynik['opis'] = 'Usługa systemd: ' + m.group(2)
    return wynik
