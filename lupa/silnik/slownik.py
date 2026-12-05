"""Słownik wyjaśnień po polsku: właściwości CSS, selektory, typowe wywołania w Pythonie / JS / skryptach powłoki.

To tu Lupa „wie”, że `background: #222` to kolor tła, a `localStorage.setItem` to zapis w pamięci przeglądarki.
Chcesz, żeby Lupa rozumiała więcej? Dopisz parę „wzorzec → wyjaśnienie” — nic więcej nie trzeba zmieniać.
"""
import re

# ------------------------------------------------------------------ CSS: właściwości
CSS_WLASCIWOSCI = {
    'background': 'tło elementu', 'background-color': 'kolor tła', 'background-image': 'obrazek / gradient w tle',
    'background-size': 'rozmiar obrazka tła', 'background-position': 'położenie obrazka tła', 'background-repeat': 'powtarzanie obrazka tła',
    'background-clip': 'do której krawędzi sięga tło', 'backdrop-filter': 'efekt (np. rozmycie) na tym, co POD elementem',
    'color': 'kolor tekstu', 'opacity': 'przezroczystość (0 = niewidoczny, 1 = pełny)', 'filter': 'filtr graficzny (rozmycie, jasność…)',
    'font': 'czcionka (skrót: rozmiar, grubość, krój)', 'font-family': 'krój czcionki', 'font-size': 'wielkość tekstu',
    'font-weight': 'grubość tekstu (400 normalny, 600–700 pogrubiony)', 'font-style': 'kursywa / normalny', 'line-height': 'wysokość linii tekstu',
    'letter-spacing': 'odstęp między literami', 'text-align': 'wyrównanie tekstu', 'text-decoration': 'podkreślenie / przekreślenie tekstu',
    'text-transform': 'wielkie / małe litery', 'text-overflow': 'co zrobić, gdy tekst się nie mieści (np. „…”)', 'white-space': 'zawijanie tekstu',
    'word-break': 'łamanie długich słów', 'font-variant-numeric': 'wygląd cyfr (np. równa szerokość)', 'text-shadow': 'cień pod tekstem',
    'width': 'szerokość', 'height': 'wysokość', 'min-width': 'najmniejsza szerokość', 'max-width': 'największa szerokość',
    'min-height': 'najmniejsza wysokość', 'max-height': 'największa wysokość', 'aspect-ratio': 'proporcje (szerokość : wysokość)',
    'margin': 'zewnętrzny odstęp (od sąsiadów)', 'margin-top': 'odstęp z góry (na zewnątrz)', 'margin-bottom': 'odstęp z dołu (na zewnątrz)',
    'margin-left': 'odstęp z lewej (na zewnątrz)', 'margin-right': 'odstęp z prawej (na zewnątrz)', 'margin-inline': 'odstęp z boków (na zewnątrz)',
    'padding': 'wewnętrzny odstęp (od krawędzi do treści)', 'padding-top': 'wewnętrzny odstęp z góry', 'padding-bottom': 'wewnętrzny odstęp z dołu',
    'padding-left': 'wewnętrzny odstęp z lewej', 'padding-right': 'wewnętrzny odstęp z prawej', 'padding-inline': 'wewnętrzny odstęp z boków',
    'border': 'ramka (grubość, styl, kolor)', 'border-color': 'kolor ramki', 'border-width': 'grubość ramki', 'border-radius': 'zaokrąglenie rogów',
    'border-top': 'ramka u góry', 'border-bottom': 'ramka na dole', 'border-left': 'ramka z lewej', 'border-right': 'ramka z prawej',
    'outline': 'obrys (np. przy zaznaczeniu klawiaturą)', 'outline-offset': 'odsunięcie obrysu', 'box-shadow': 'cień pod / wokół elementu',
    'box-sizing': 'czy szerokość liczy się z ramką i odstępem', 'display': 'sposób wyświetlania (blok, w linii, flex, grid, ukryty)',
    'position': 'sposób pozycjonowania', 'top': 'odległość od góry', 'bottom': 'odległość od dołu', 'left': 'odległość od lewej', 'right': 'odległość od prawej',
    'inset': 'odległości od wszystkich krawędzi naraz', 'z-index': 'warstwa (wyższa liczba = bardziej na wierzchu)', 'overflow': 'co z treścią, która się nie mieści (przewijanie / ucięcie)',
    'overflow-x': 'przewijanie w poziomie', 'overflow-y': 'przewijanie w pionie', 'visibility': 'widoczność (zajmuje miejsce, nawet gdy ukryty)',
    'flex': 'jak element rośnie / kurczy się w układzie flex', 'flex-direction': 'kierunek układu flex (rząd / kolumna)', 'flex-wrap': 'zawijanie do nowej linii w flex',
    'flex-grow': 'ile wolnego miejsca zabiera', 'flex-shrink': 'czy może się kurczyć', 'flex-basis': 'rozmiar wyjściowy w flex',
    'justify-content': 'rozmieszczenie w osi głównej (np. do lewej, na środek, rozsuń)', 'align-items': 'wyrównanie dzieci w osi poprzecznej',
    'align-self': 'wyrównanie tego elementu', 'align-content': 'rozmieszczenie linii', 'gap': 'odstęp między dziećmi (flex / grid)',
    'row-gap': 'odstęp między wierszami', 'column-gap': 'odstęp między kolumnami', 'order': 'kolejność w układzie (bez zmiany HTML)',
    'grid': 'układ siatki (skrót)', 'grid-template-columns': 'kolumny siatki', 'grid-template-rows': 'wiersze siatki', 'grid-column': 'które kolumny zajmuje',
    'grid-row': 'które wiersze zajmuje', 'grid-area': 'obszar w siatce', 'place-items': 'wyrównanie dzieci (oba kierunki)', 'place-content': 'rozmieszczenie (oba kierunki)',
    'transition': 'płynne przejście przy zmianie (animacja zmian)', 'animation': 'animacja (@keyframes)', 'transform': 'przesunięcie / skala / obrót',
    'transform-origin': 'punkt, wokół którego jest obrót / skala', 'will-change': 'podpowiedź dla przeglądarki: to się będzie animować',
    'cursor': 'wygląd kursora myszy', 'pointer-events': 'czy element reaguje na mysz / dotyk', 'user-select': 'czy tekst da się zaznaczyć',
    'content': 'treść wstawiana przez ::before / ::after', 'list-style': 'wygląd punktorów listy', 'object-fit': 'jak obrazek wypełnia ramkę',
    'clip-path': 'przycięcie kształtu elementu', 'mask': 'maska (częściowe ukrycie)', 'fill': 'kolor wypełnienia (SVG)', 'stroke': 'kolor linii (SVG)',
    'stroke-width': 'grubość linii (SVG)', 'contain': 'izolacja elementu (wydajność)', 'content-visibility': 'pomijanie rysowania niewidocznych części (wydajność)',
    'scroll-behavior': 'płynne przewijanie', 'scrollbar-width': 'szerokość paska przewijania', 'touch-action': 'jakie gesty dotykowe są dozwolone',
    'accent-color': 'kolor kontrolek formularza (checkbox, suwak)', 'appearance': 'wygląd systemowy kontrolki', 'resize': 'czy można zmieniać rozmiar',
    'vertical-align': 'wyrównanie w pionie (w linii tekstu)', 'float': 'opływanie tekstem', 'clear': 'koniec opływania', 'isolation': 'nowy kontekst warstw',
    'mix-blend-mode': 'mieszanie kolorów z tłem', 'hyphens': 'dzielenie wyrazów', 'tab-size': 'szerokość tabulatora', 'caret-color': 'kolor kursora tekstowego',
}

CSS_WARTOSCI = [
    (r'^display$', r'^none\b', 'UKRYWA element (nie zajmuje miejsca)'),
    (r'^display$', r'^flex\b', 'układ flex — dzieci w rzędzie lub kolumnie'),
    (r'^display$', r'^grid\b', 'układ siatki (grid)'),
    (r'^display$', r'^inline-flex\b', 'flex, ale element stoi w linii tekstu'),
    (r'^display$', r'^block\b', 'blok — zajmuje całą szerokość'),
    (r'^position$', r'^fixed\b', 'przyklejony do okna (nie przewija się)'),
    (r'^position$', r'^sticky\b', 'przykleja się przy przewijaniu'),
    (r'^position$', r'^absolute\b', 'położony względem najbliższego rodzica z position'),
    (r'^position$', r'^relative\b', 'punkt odniesienia dla dzieci z position:absolute'),
    (r'^opacity$', r'^0(\.0+)?$', 'całkowicie przezroczysty (niewidoczny)'),
    (r'^visibility$', r'^hidden\b', 'niewidoczny, ale zajmuje miejsce'),
    (r'^pointer-events$', r'^none\b', 'kliknięcia „przelatują” przez element'),
    (r'^cursor$', r'^pointer\b', 'kursor-rączka (coś klikalnego)'),
    (r'^overflow', r'^hidden\b', 'nadmiar ucięty, bez przewijania'),
    (r'^overflow', r'^auto\b', 'pasek przewijania, gdy treść się nie mieści'),
    (r'^white-space$', r'^nowrap\b', 'tekst w jednej linii (bez zawijania)'),
    (r'^text-overflow$', r'^ellipsis\b', 'ucina tekst z „…” na końcu'),
    (r'^flex-direction$', r'^column\b', 'dzieci jedno pod drugim'),
    (r'^justify-content$', r'^space-between\b', 'rozsuwa dzieci do krawędzi'),
    (r'^justify-content$', r'^center\b', 'dzieci na środku'),
    (r'^align-items$', r'^center\b', 'dzieci wyśrodkowane w pionie'),
]

KOLOR = re.compile(r'#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|oklch|color-mix)\([^()]*(?:\([^()]*\)[^()]*)*\)')
JEDNOSTKI = {'px': 'pikseli', 'rem': '× rozmiar czcionki strony', 'em': '× rozmiar czcionki rodzica', 'vh': '% wysokości okna',
             'vw': '% szerokości okna', '%': '% rodzica', 's': 's', 'ms': 'ms'}


def css_deklaracja(prop, val):
    """Jedno zdanie o deklaracji, np. „background: #222” → „tło elementu = #222”."""
    p = prop.strip().lower()
    v = val.strip()
    if p.startswith('--'):
        return 'zmienna CSS %s = %s (używana gdzie indziej przez var(%s))' % (p, v[:80], p)
    opis = CSS_WLASCIWOSCI.get(p)
    if not opis:
        baza = re.sub(r'^-(webkit|moz|ms)-', '', p)
        opis = CSS_WLASCIWOSCI.get(baza) or CSS_WLASCIWOSCI.get(baza.split('-')[0])
        if opis and baza != p:
            opis += ' (wersja dla starszych przeglądarek)'
    opis = opis or 'właściwość „%s”' % p
    for rp, rv, txt in CSS_WARTOSCI:
        if re.search(rp, p) and re.search(rv, v, re.I):
            return '%s: %s' % (opis, txt)
    extra = ''
    if 'var(' in v:
        zm = re.findall(r'var\((--[\w-]+)', v)
        extra = ' (wartość ze zmiennej %s)' % ', '.join(dict.fromkeys(zm))
    if '!important' in v:
        extra += ' — !important: wygrywa z innymi regułami'
    return '%s = %s%s' % (opis, v[:90], extra)


def css_podsumowanie(propsy):
    """Lista właściwości → krótkie „zmienia: tło, kolor tekstu, odstępy”."""
    grupy = []
    for p in propsy:
        p = p.lower()
        if p.startswith('--'):
            g = 'zmienne CSS'
        elif p.startswith('background') or p == 'backdrop-filter':
            g = 'tło'
        elif p in ('color', 'fill', 'stroke', 'accent-color', 'caret-color'):
            g = 'kolor'
        elif p.startswith(('font', 'text', 'letter', 'line-height', 'white-space', 'word')):
            g = 'tekst'
        elif p.startswith(('margin', 'padding', 'gap', 'row-gap', 'column-gap')):
            g = 'odstępy'
        elif p.startswith(('width', 'height', 'min-', 'max-', 'aspect')):
            g = 'rozmiar'
        elif p.startswith(('border', 'outline', 'box-shadow')):
            g = 'ramka / cień'
        elif p.startswith(('display', 'flex', 'grid', 'justify', 'align', 'place', 'order')):
            g = 'układ'
        elif p in ('position', 'top', 'left', 'right', 'bottom', 'inset', 'z-index'):
            g = 'położenie'
        elif p.startswith(('transition', 'animation', 'transform', 'will-change')):
            g = 'animacja / ruch'
        elif p in ('opacity', 'visibility', 'filter'):
            g = 'widoczność'
        else:
            g = None
        if g and g not in grupy:
            grupy.append(g)
    return ', '.join(grupy)


# ------------------------------------------------------------------ CSS: selektory
PSEUDO = {
    'hover': 'po najechaniu myszą', 'focus': 'gdy ma fokus (kliknięte / Tab)', 'focus-visible': 'gdy ma fokus z klawiatury',
    'focus-within': 'gdy coś w środku ma fokus', 'active': 'w chwili wciskania', 'disabled': 'gdy wyłączony', 'checked': 'gdy zaznaczony',
    'first-child': 'pierwszy w rodzicu', 'last-child': 'ostatni w rodzicu', 'first-of-type': 'pierwszy tego typu', 'last-of-type': 'ostatni tego typu',
    'empty': 'gdy pusty', 'root': 'korzeń strony (<html>) — zwykle zmienne globalne', 'placeholder': 'podpowiedź w pustym polu',
    'before': 'dodatkowa „ozdoba” przed treścią', 'after': 'dodatkowa „ozdoba” po treści', 'selection': 'zaznaczony tekst',
    'scrollbar': 'pasek przewijania', 'visited': 'odwiedzony link', 'target': 'element wskazany w adresie (#…)',
}


def _wytnij_grupy(s):
    """Wycina :not(…) / :is(…) / :where(…) / :has(…) z zachowaniem zagnieżdżonych nawiasów → (reszta, [(nazwa, wnętrze)])."""
    grupy, out, i = [], '', 0
    while i < len(s):
        m = re.match(r':(not|is|where|has|nth-child|nth-of-type|nth-last-child)\(', s[i:])
        if m:
            gl, j = 1, i + len(m.group(0))
            while j < len(s) and gl:
                gl += {'(': 1, ')': -1}.get(s[j], 0)
                j += 1
            grupy.append((m.group(1), s[i + len(m.group(0)):j - 1]))
            i = j
            continue
        out += s[i]
        i += 1
    return out, grupy


def _zlozony(s):
    """Jeden złożony selektor (bez spacji), np. „a.btn:hover” → „<a> z klasą „btn” po najechaniu myszą”."""
    s, grupy = _wytnij_grupy(s)
    czesci = []
    tag = re.match(r'^[a-zA-Z][\w-]*|^\*', s)
    if tag:
        czesci.append('wszystko' if tag.group() == '*' else '<%s>' % tag.group())
    bez_atr = re.sub(r'\[[^\]]*\]', '', s)
    for m in re.finditer(r'#([\w-]+)', bez_atr):
        czesci.append('o id „%s”' % m.group(1))
    klasy = re.findall(r'\.([\w-]+)', bez_atr)
    if klasy:
        czesci.append(('z klasą „%s”' if len(klasy) == 1 else 'z klasami „%s”') % '”, „'.join(klasy))
    for m in re.finditer(r'\[([\w-]+)(?:([~|^$*]?=)"?([^"\]]*)"?)?\]', s):
        czesci.append('z atrybutem %s%s' % (m.group(1), '="%s"' % m.group(3) if m.group(2) else ''))
    for m in re.finditer(r'::?([\w-]+)', bez_atr):
        czesci.append(PSEUDO.get(m.group(1), ':' + m.group(1)))
    for nazwa, wnetrze in grupy:
        opis = ' lub '.join(_zlozony(x.strip()) for x in wnetrze.split(',') if x.strip()) if not nazwa.startswith('nth') else wnetrze
        czesci.append({'not': 'ale NIE: %s', 'is': '(jeden z: %s)', 'where': '(jeden z: %s)', 'has': 'który zawiera: %s'}.get(nazwa, '(%s. w kolejności)') % opis)
    if not czesci:
        return s
    if not tag and not s.startswith('*'):
        czesci.insert(0, 'elementy')
    return ' '.join(czesci)


def css_selektor(sel):
    """Selektor po ludzku. Ostatni człon to cel, wcześniejsze to „wewnątrz czego” (od najbliższego)."""
    out = []
    kawalki = [k.strip() for k in re.split(r',(?![^()]*\))', sel) if k.strip()]
    for kawalek in kawalki[:3]:
        kawalek_bez, _ = _wytnij_grupy(kawalek)
        tokeny = []
        gl, biez = 0, ''
        for ch in kawalek:                          # podział po spacjach / > + ~ poza nawiasami
            gl += {'(': 1, ')': -1, '[': 1, ']': -1}.get(ch, 0)
            if gl == 0 and (ch.isspace() or ch in '>+~'):
                if biez:
                    tokeny.append(biez)
                    biez = ''
                if ch in '>+~':
                    tokeny.append(ch)
            else:
                biez += ch
        if biez:
            tokeny.append(biez)
        zlozone, rel = [], []
        for t in tokeny:
            if t in '>+~':
                rel.append((len(zlozone), t))
            else:
                zlozone.append(_zlozony(t))
        if not zlozone:
            continue
        txt = zlozone[-1]
        bezposr = rel and rel[-1][0] == len(zlozone) - 1 and rel[-1][1] == '>'
        kontekst = list(reversed(zlozone[:-1]))
        if kontekst:
            txt += (' — bezpośrednio w: ' if bezposr else ' — wewnątrz: ') + kontekst[0]
            if len(kontekst) > 1:
                txt += ', a to w: ' + ' → '.join(kontekst[1:])
        out.append(txt)
    wynik = ' ORAZ '.join(out)
    if len(kawalki) > 3:
        wynik += ' (i %d innych)' % (len(kawalki) - 3)
    return wynik


def css_media(prelude):
    p = prelude.strip()
    txt = []
    for m in re.finditer(r'(max|min)-width\s*:\s*([\d.]+)(px|em|rem)', p):
        txt.append(('ekrany węższe niż %s%s' if m.group(1) == 'max' else 'ekrany szersze niż %s%s') % (m.group(2), m.group(3)))
    if 'prefers-reduced-motion' in p:
        txt.append('gdy użytkownik wybrał „ogranicz ruch” w systemie')
    if 'prefers-color-scheme: dark' in p.replace('  ', ' '):
        txt.append('gdy system ma ciemny motyw')
    if 'hover: none' in p or 'pointer: coarse' in p or 'pointer:coarse' in p or 'hover:none' in p:
        txt.append('urządzenia dotykowe (telefon, tablet)')
    if 'orientation: landscape' in p or 'orientation:landscape' in p:
        txt.append('ekran poziomo')
    if 'print' in p:
        txt.append('wydruk')
    return 'Reguły w środku działają tylko: ' + ', '.join(txt) if txt else 'Reguły warunkowe: ' + p


# ------------------------------------------------------------------ podpowiedzi do linii (Python / JS / powłoka)
PY_WZORCE = [
    (r'@app\.(get|post|put|delete|patch|route)\(', 'adres API: ta funkcja odpowiada przeglądarce pod tym adresem'),
    (r'\bjsonify\(', 'odpowiedź w formacie JSON dla przeglądarki'),
    (r'\brequest\.args\.get\(', 'czyta parametr z adresu (…?nazwa=wartość)'),
    (r'\brequest\.(get_json|json)\b', 'czyta dane wysłane przez przeglądarkę (JSON)'),
    (r'\brequest\.form\b', 'czyta dane z formularza'),
    (r'\babort\(\s*(\d+)', 'przerywa z błędem HTTP'),
    (r'\bthreading\.Thread\(', 'uruchamia osobny wątek (praca w tle)'),
    (r'\bwith\s+[A-Z_]*LOCK\b|\bwith\s+_?\w*lock\w*\s*:', 'blokada: tylko jeden wątek naraz wykonuje ten fragment'),
    (r'\bsubprocess\.(run|Popen|check_output|call)\(', 'uruchamia polecenie systemowe (jak w terminalu)'),
    (r'\burllib\.request\.urlopen\(|\brequests\.(get|post)\(', 'pobiera / wysyła dane przez sieć (HTTP)'),
    (r'\bjson\.load\(', 'wczytuje dane z pliku JSON'), (r'\bjson\.loads\(', 'zamienia tekst JSON na dane Pythona'),
    (r'\bjson\.dump\(', 'zapisuje dane do pliku JSON'), (r'\bjson\.dumps\(', 'zamienia dane na tekst JSON'),
    (r'\bos\.replace\(', 'podmienia plik w jednym kroku (bez ryzyka połowicznego zapisu)'),
    (r'\bos\.makedirs\(', 'tworzy katalog (z nadrzędnymi)'), (r'\bos\.remove\(|\bos\.unlink\(', 'USUWA plik'),
    (r'\bshutil\.rmtree\(', 'USUWA cały katalog z zawartością'), (r'\bos\.environ\b|\bos\.getenv\(', 'czyta zmienną środowiskową (ustawienie z zewnątrz)'),
    (r'\bopen\([^)]*[\'"]w', 'otwiera plik do ZAPISU'), (r'\bopen\(', 'otwiera plik'),
    (r'\btime\.sleep\(', 'czeka (pauza)'), (r'\btime\.time\(\)', 'bieżący czas (sekundy od 1970)'),
    (r'\bexcept\s+Exception\b', 'łapie każdy błąd, żeby program działał dalej'), (r'^\s*try:', 'próba — błąd w środku nie wywali programu'),
    (r'\bre\.(search|match|findall|sub|compile)\(', 'wyrażenie regularne (szukanie wzorca w tekście)'),
    (r'\bexec\(', 'wykonuje kod wczytany z innego pliku'), (r'\bglobal\s+\w', 'zmienia zmienną wspólną dla całego pliku'),
    (r'^\s*return\b', 'zwraca wynik i kończy funkcję'), (r'\bprint\(', 'wypisuje tekst do dziennika (journalctl / konsola)'),
    (r'\bdeque\(', 'kolejka o stałej długości (stare wpisy same wypadają)'), (r'\bsqlite3\.connect\(', 'otwiera bazę SQLite'),
    (r'\bdatetime\.', 'data / godzina'), (r'\byaml\.safe_load\(', 'wczytuje plik YAML (konfiguracja)'),
    (r'^\s*if __name__ == [\'"]__main__[\'"]', 'uruchamiane tylko przy starcie pliku bezpośrednio (python3 plik.py)'),
    (r'\bapp\.run\(', 'start wbudowanego serwera (tryb testowy)'), (r'\bFlask\(__name__', 'tworzy aplikację Flask (serwer WWW)'),
]

JS_WZORCE = [
    (r'\bfetch\(', 'zapytanie do serwera (sieć)'), (r'\bapi\(\s*[`\'"]', 'zapytanie do API panelu'),
    (r'addEventListener\(\s*[\'"]click', 'reaguje na kliknięcie'), (r'addEventListener\(\s*[\'"]keydown', 'reaguje na klawisz'),
    (r'addEventListener\(\s*[\'"](pointer|touch|mouse)', 'reaguje na mysz / dotyk'), (r'addEventListener\(\s*[\'"]resize', 'reaguje na zmianę rozmiaru okna'),
    (r'addEventListener\(\s*[\'"]scroll', 'reaguje na przewijanie'), (r'addEventListener\(\s*[\'"]visibilitychange', 'reaguje na schowanie / pokazanie karty'),
    (r'addEventListener\(\s*[\'"]hashchange', 'reaguje na zmianę adresu #/…'), (r'addEventListener\(', 'reaguje na zdarzenie'),
    (r'\.onclick\s*=', 'reaguje na kliknięcie'), (r'\.innerHTML\s*=', 'wstawia HTML do strony (przebudowa fragmentu)'),
    (r'\.textContent\s*=|\.innerText\s*=', 'zmienia tekst na stronie'), (r'\.classList\.add\(', 'dodaje klasę CSS (zmiana wyglądu)'),
    (r'\.classList\.remove\(', 'usuwa klasę CSS'), (r'\.classList\.toggle\(', 'przełącza klasę CSS'),
    (r'\.style\.setProperty\(\s*[\'"]--', 'ustawia zmienną CSS z poziomu JS'), (r'\.style\.\w+\s*=', 'zmienia styl elementu bezpośrednio'),
    (r'\blocalStorage\.setItem\(', 'zapisuje w pamięci przeglądarki (zostaje po zamknięciu)'), (r'\blocalStorage\.getItem\(', 'czyta z pamięci przeglądarki'),
    (r'\bsetTimeout\(', 'wykona coś za chwilę (opóźnienie)'), (r'\bsetInterval\(', 'powtarza coś co jakiś czas'),
    (r'\brequestAnimationFrame\(', 'kod do następnej klatki animacji'), (r'\bquerySelectorAll\(', 'szuka wielu elementów na stronie'),
    (r'\bquerySelector\(|\bgetElementById\(', 'szuka elementu na stronie'), (r'\bdocument\.createElement\(', 'tworzy nowy element strony'),
    (r'\blocation\.hash\b', 'adres podstrony (#/…)'), (r'\bconsole\.(log|warn|error)\(', 'wypisuje do konsoli przeglądarki (F12)'),
    (r'\bnew Promise\(|\bawait\b', 'czeka na wynik (asynchronicznie)'), (r'\bmatchMedia\(', 'sprawdza warunek ekranu (jak @media w CSS)'),
    (r'\bnavigator\.serviceWorker\b', 'service worker (aplikacja offline / powiadomienia)'), (r'\bNotification\b', 'powiadomienia systemowe'),
    (r'\bJSON\.parse\(', 'zamienia tekst JSON na dane'), (r'\bJSON\.stringify\(', 'zamienia dane na tekst JSON'),
    (r'\.animate\(', 'animacja elementu (Web Animations)'), (r'^\s*return\b', 'zwraca wynik i kończy funkcję'),
]

SH_WZORCE = [
    (r'^\s*set\s+-[a-z]*e', 'zatrzymaj skrypt przy pierwszym błędzie'), (r'\bsystemctl\s+(restart|start|stop|enable|daemon-reload)', 'zarządza usługą systemową (systemd)'),
    (r'\brm\s+-[a-z]*r', 'USUWA katalog z zawartością'), (r'\brm\s', 'usuwa plik'), (r'\bmv\s', 'przenosi / zmienia nazwę'),
    (r'\bcp\s', 'kopiuje'), (r'\bln\s+-s', 'tworzy dowiązanie (skrót)'), (r'\bchmod\b', 'zmienia prawa dostępu'), (r'\bchown\b', 'zmienia właściciela plików'),
    (r'\btar\s', 'pakuje / rozpakowuje archiwum'), (r'\bcurl\b|\bwget\b', 'pobiera z sieci'), (r'\bdocker\b', 'polecenie Dockera (kontenery)'),
    (r'\bgrep\b', 'szuka tekstu'), (r'\bsed\b', 'podmienia tekst'), (r'\bpython3?\b', 'uruchamia Pythona'), (r'\bexit\s+\d', 'kończy skrypt z kodem wyjścia'),
    (r'^\s*if\s', 'warunek'), (r'^\s*for\s', 'pętla'), (r'\bmkdir\b', 'tworzy katalog'), (r'\bapt(-get)?\s+install', 'instaluje pakiety systemowe'),
    (r'\bjournalctl\b', 'czyta dziennik systemowy'), (r'\bcrontab\b', 'harmonogram zadań (cron)'),
]

_SKOMPILOWANE = {}


def podpowiedzi(jezyk, linia):
    """Lista krótkich wyjaśnień dla jednej linii kodu (bez duplikatów)."""
    tab = {'python': PY_WZORCE, 'js': JS_WZORCE, 'sh': SH_WZORCE}.get(jezyk)
    if not tab or len(linia) > 4000:
        return []
    if jezyk not in _SKOMPILOWANE:
        _SKOMPILOWANE[jezyk] = [(re.compile(w), t) for w, t in tab]
    out = []
    for w, t in _SKOMPILOWANE[jezyk]:
        if w.search(linia) and t not in out:
            if t == 'otwiera plik' and 'otwiera plik do ZAPISU' in out:
                continue
            if t == 'reaguje na zdarzenie' and any(o.startswith('reaguje na') for o in out):
                continue
            if t == 'szuka elementu na stronie' and 'szuka wielu elementów na stronie' in out:
                continue
            out.append(t)
        if len(out) >= 4:
            break
    return out


def nazwa_po_ludzku(nazwa):
    """Zgadywanie celu po nazwie, gdy w kodzie brak opisu (ostrożnie — tylko oczywiste przypadki)."""
    n = nazwa.lower().strip('_')
    for k, t in (('tick', 'pętla wykonywana cyklicznie w tle'), ('loop', 'pętla w tle'), ('load', 'wczytywanie'), ('save', 'zapisywanie'),
                 ('render', 'rysowanie widoku'), ('draw', 'rysowanie'), ('init', 'przygotowanie / start'), ('notify', 'powiadomienie'),
                 ('cfg', 'konfiguracja'), ('fmt', 'formatowanie tekstu'), ('parse', 'rozbiór tekstu na dane'), ('check', 'sprawdzanie'),
                 ('get', 'pobieranie danych'), ('set', 'ustawianie'), ('open', 'otwieranie'), ('close', 'zamykanie'), ('toast', 'krótki komunikat na ekranie'),
                 ('modal', 'okno dialogowe'), ('view', 'widok (zakładka)')):
        if n.startswith(k) or n.endswith(k) or ('_' + k) in n:
            return 'prawdopodobnie: ' + t + ' (zgadnięte z nazwy)'
    return ''
