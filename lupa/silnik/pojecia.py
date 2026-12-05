"""Słowniczek pojęć „po ludzku” — z prostym przykładem z życia. Lupa dopina pasujące pojęcia do każdego fragmentu kodu.

Każde pojęcie: tytuł, wyjaśnienie zwykłym językiem i przykład. Wykrywanie — wzorzec szukany w treści fragmentu.
Dopisz własne: wystarczy nowy wpis w POJECIA i (opcjonalnie) wzorzec w WYKRYWANIE.
"""
import re

POJECIA = {
    'trasa': ('Adres API (trasa)',
              'Serwer ma „okienka” pod różnymi adresami. Gdy przeglądarka zapuka pod adres, serwer uruchamia przypisaną funkcję i odsyła odpowiedź.',
              'Jak recepcja w hotelu: „/api/version” to pytanie „która wersja?”, a funkcja pod spodem odpowiada np. {"version": "1.750"}. '
              'Możesz to sprawdzić sam — wpisz adres w przeglądarce, gdy apka działa.'),
    'dekorator': ('Dekorator (linia z @ nad funkcją)',
                  'Linia zaczynająca się od @ „przykleja” funkcji dodatkową rolę, zanim zostanie użyta.',
                  '@app.get("/api/x") nad funkcją mówi Flaskowi: „gdy ktoś wejdzie na /api/x, zawołaj tę funkcję”. Bez tej linii funkcja istnieje, ale nikt jej nie woła.'),
    'exec': ('Doklejanie kodu przez exec()',
             'Program czyta inny plik jako tekst i wykonuje go tak, jakby był wpisany w tym miejscu. Wszystkie części dzielą wspólne zmienne.',
             'Jak zszywanie zeszytu z kartek: kod/01.py, kod/02.py… zszyte w jedną całość. Dlatego funkcja z kod/08 może użyć zmiennej BASE z app.py bez importu — '
             'ale jeśli zmienisz kolejność kartek, część może sięgać po coś, czego jeszcze nie ma.'),
    'watek': ('Wątek w tle',
              'Osobna „ścieżka” programu, która działa równolegle — np. co minutę coś sprawdza, nie blokując odpowiedzi dla przeglądarki.',
              'Jak pracownik, który co 5 minut zagląda do skrzynki, podczas gdy recepcja obsługuje gości. threading.Thread(target=funkcja) zatrudnia takiego pracownika.'),
    'blokada': ('Blokada (Lock)',
                'Pilnuje, żeby dwa wątki nie zmieniały tej samej rzeczy w tej samej chwili.',
                'Jak klucz do łazienki na stacji: `with LOCK:` — wchodzi tylko ten, kto ma klucz; reszta czeka. Bez tego dwa wątki mogą zapisać plik naraz i go uszkodzić.'),
    'wyjatki': ('try / except (łapanie błędów)',
                'Kod w „try” jest próbowany; jeśli coś się wysypie, zamiast awarii wykona się „except”.',
                'try: otwórz plik → except: plik nie istnieje? to użyj wartości domyślnej. Dzięki temu brak jednego pliku nie wyłącza całego panelu.'),
    'global': ('global — zmiana wspólnej zmiennej',
               'Funkcja normalnie ma własne, lokalne zmienne. „global X” mówi: zmieniam tę wspólną X z całego pliku.',
               'Licznik odwiedzin: bez `global LICZNIK` funkcja zrobiłaby sobie nową, lokalną kopię i wspólny licznik by nie rósł.'),
    'json': ('JSON',
             'Format zapisu danych tekstem, zrozumiały i dla Pythona, i dla JavaScriptu.',
             '{"nazwa": "Diuna", "rok": 2021, "obejrzane": true} — w Pythonie to słownik, w JS obiekt. Serwer wysyła JSON, przeglądarka go czyta.'),
    'subprocess': ('Uruchamianie poleceń systemowych',
                   'Program Pythona odpala polecenie tak, jakbyś wpisał je w terminalu, i czyta wynik.',
                   'subprocess.run(["df", "-h"]) = wpisanie `df -h` w terminalu. Ostrożnie przy zmianach — to działa na prawdziwym serwerze.'),
    'pliki': ('Czytanie i zapis plików',
              'open() otwiera plik; tryb "r" — do czytania, "w" — do zapisu (stara treść znika!), "a" — dopisywanie na końcu.',
              'with open("state.json", "w") as f: json.dump(dane, f) — zapisuje stan na dysk, żeby przetrwał restart.'),
    'zapis-atomowy': ('Bezpieczny zapis (plik tymczasowy + os.replace)',
                      'Najpierw zapis do pliku .tmp, potem jedna szybka podmiana. Plik nigdy nie jest „w połowie zapisany”.',
                      'Jak przepisanie listy zakupów na czysto i dopiero potem wyrzucenie starej — gdy ktoś zabierze Ci kartkę w połowie, stara wciąż jest cała.'),
    'slownik': ('Słownik (dict)',
                'Zbiór par „klucz → wartość”. Szybko znajdziesz wartość po kluczu.',
                'ceny = {"chleb": 4.5, "mleko": 3.2}; ceny["mleko"] → 3.2. W JS ten sam pomysł to obiekt {chleb: 4.5}.'),
    'lambda': ('lambda / funkcja strzałkowa',
               'Mała funkcja zapisana w jednej linii, często przekazywana „w locie”.',
               'Python: lambda x: x * 2 · JS: x => x * 2 — obie podwajają liczbę.'),
    'regex': ('Wyrażenie regularne (regex)',
              'Wzorzec do szukania tekstu, np. „cyfry, kropka, cyfry”.',
              r're.search(r"\d+\.\d+", "wersja 1.750") znajdzie „1.750”. Wygląda jak szyfr — Lupa pokazuje, gdzie jest używany.'),
    'flask-request': ('Dane od przeglądarki (request)',
                      'request to „list” od przeglądarki: adres, parametry, wysłane dane.',
                      'Adres /api/szukaj?q=diuna → request.args.get("q") daje "diuna". Wysłany formularz/JSON → request.get_json().'),
    'jsonify': ('Odpowiedź JSON (jsonify)',
                'Zamienia dane Pythona na odpowiedź, którą przeglądarka odczyta jako JSON.',
                'return jsonify(ok=True, wolne=120) → przeglądarka dostaje {"ok": true, "wolne": 120}.'),
    'zmienna-srodowiskowa': ('Zmienna środowiskowa',
                             'Ustawienie podawane programowi z zewnątrz, przy uruchamianiu — bez zmiany kodu.',
                             'PANEL_PORT=8099 python3 app.py — ta sama apka wystartuje na porcie 8099. Lupa tak uruchamia Twoją apkę na boku do testów.'),
    # ---- przeglądarka
    'fetch': ('Zapytanie do serwera (fetch / api)',
              'Przeglądarka po cichu pyta serwer o dane i dostaje odpowiedź — bez przeładowania strony.',
              'Kafelek „Dyski” co kilka sekund woła /api/overview, dostaje liczby i przerysowuje tylko siebie.'),
    'async': ('async / await (czekanie)',
              'Niektóre rzeczy trwają (sieć, pliki). await = „poczekaj na wynik, ale nie zamrażaj strony”.',
              'const d = await api("/api/version") — strona dalej reaguje na kliknięcia, a gdy odpowiedź przyjdzie, kod idzie dalej.'),
    'zdarzenie': ('Zdarzenie (kliknięcie, klawisz…)',
                  'Kod „nasłuchuje”, aż coś się stanie, i wtedy reaguje.',
                  'przycisk.addEventListener("click", zapisz) — klik w przycisk uruchamia funkcję zapisz.'),
    'innerHTML': ('innerHTML — wstawianie HTML',
                  'Zastępuje zawartość elementu nowym HTML-em podanym jako tekst.',
                  'el.innerHTML = "<b>Gotowe</b>" — w elemencie pojawi się pogrubione „Gotowe”. Uwaga: robione zbyt często powoduje mruganie.'),
    'localStorage': ('Pamięć przeglądarki (localStorage)',
                     'Mały schowek w przeglądarce, który zostaje po zamknięciu karty. Każde urządzenie ma swój.',
                     'Wybrany motyw zapisany w localStorage — po odświeżeniu strona pamięta, że wolisz ciemny. Na telefonie osobno niż na PC.'),
    'timer': ('setTimeout / setInterval',
              'setTimeout — zrób coś raz, za chwilę. setInterval — rób co jakiś czas.',
              'setInterval(odswiez, 3000) — co 3 sekundy pobierz nowe dane. setTimeout(schowaj, 2000) — schowaj komunikat po 2 s.'),
    'dom': ('Szukanie elementów strony (DOM)',
            'Strona to drzewo elementów. querySelector znajduje element tak samo, jak selektor w CSS.',
            'document.querySelector(".btn.pri") — pierwszy przycisk z klasami btn i pri. getElementById("nav") — element z id="nav".'),
    'klasa-css-js': ('Zmiana wyglądu przez klasę',
                     'JS dodaje lub zdejmuje klasę, a CSS mówi, jak wygląda element z tą klasą.',
                     'el.classList.add("on") + w CSS: .on { color: lime } → element zrobi się zielony. JS nie musi znać kolorów.'),
    'animacja-klatka': ('requestAnimationFrame',
                        'Kod wykonywany tuż przed narysowaniem kolejnej klatki — płynne animacje.',
                        'Przesuwanie wykresu: co klatkę o kawałek, zależnie od upływu czasu (dlatego na 60 i 120 Hz wygląda tak samo).'),
    # ---- CSS
    'regula-css': ('Reguła CSS',
                   'Selektor mówi KOGO dotyczy, a wnętrze { } mówi JAK ma wyglądać.',
                   '.btn { background: #222; color: white } → wszystkie elementy z klasą btn mają ciemne tło i biały tekst.'),
    'kaskada': ('Kaskada — która reguła wygrywa',
                'Gdy kilka reguł ustawia to samo, wygrywa bardziej szczegółowa; przy remisie — ta później w pliku. !important przebija prawie wszystko.',
                '.btn { color: red } i dalej .btn { color: blue } → niebieski. #zapisz { color: green } wygra z oboma (id jest bardziej szczegółowe).'),
    'media': ('@media — wygląd zależny od ekranu',
              'Reguły w środku działają tylko, gdy warunek jest spełniony (np. wąski ekran).',
              '@media (max-width: 600px) { .side { display: none } } → na telefonie boczne menu znika, na PC zostaje.'),
    'zmienna-css': ('Zmienna CSS (--nazwa)',
                    'Wartość nazwana raz, używana w wielu miejscach przez var(--nazwa). Zmiana w jednym miejscu zmienia wszędzie.',
                    ':root { --akcent: #C5EE7A } … button { background: var(--akcent) } → zmienisz --akcent, a zmienią się wszystkie przyciski. Tak działają motywy.'),
    'flex': ('Flexbox — układ w rzędzie / kolumnie',
             'Rodzic z display:flex układa dzieci obok siebie (albo pod sobą) i dzieli między nie miejsce.',
             'Pasek z ikonką i napisem: display:flex; gap:8px; align-items:center — ikonka i tekst w jednej linii, wyśrodkowane w pionie, 8 px odstępu.'),
    'grid': ('Grid — siatka',
             'Rodzic dzieli się na kolumny i wiersze, dzieci wpadają w kratki.',
             'grid-template-columns: repeat(3, 1fr) → trzy równe kolumny kafelków; na telefonie można zmienić na 1fr (jedna kolumna).'),
    'pozycja': ('position — gdzie stoi element',
                'relative = punkt odniesienia; absolute = przyklejony do rodzica; fixed = do okna; sticky = przykleja się przy przewijaniu.',
                'Pasek na górze z position: sticky; top: 0 — przewijasz listę, a pasek zostaje widoczny.'),
    'warstwy': ('z-index — co jest na wierzchu',
                'Wyższa liczba = bliżej Ciebie. Działa dla elementów z position.',
                'Okno dialogowe z z-index: 100 przykryje menu z z-index: 10.'),
    'przejscie': ('transition — płynna zmiana',
                  'Zamiast skoku z jednej wartości na drugą — płynne przejście w podanym czasie.',
                  'button { transition: background .2s } + :hover zmieniający tło → tło zmienia się płynnie w 0,2 s zamiast mrugnąć.'),
    'pseudo': (':hover, ::before i spółka',
               ':coś = stan elementu (najechany, aktywny); ::coś = dodatkowy „sztuczny” kawałek elementu.',
               'a:hover { text-decoration: underline } — podkreślenie po najechaniu. .nowe::after { content: " ●" } — kropka dopisana po tekście, bez zmiany HTML.'),
    'animacja-css': ('@keyframes — animacja CSS',
                     'Opis klatek kluczowych (od – do), a właściwość animation ją odtwarza.',
                     '@keyframes puls { from { opacity: 1 } to { opacity: .3 } } + animation: puls 1s infinite → element pulsuje.'),
    'dolaczenie': ('Znacznik @@dołącz … @@',
                   'To nie jest HTML — to miejsce, w które serwer przed wysłaniem strony wkleja zawartość innego pliku.',
                   '<style>@@dołącz 01_styl.css@@</style> → przeglądarka dostanie <style> z całą treścią 01_styl.css w środku. Dzięki temu duży plik jest podzielony na części.'),
    # ---- powłoka
    'set-e': ('set -e (stop przy błędzie)', 'Skrypt przerywa się przy pierwszym poleceniu zakończonym błędem.',
              'Bez tego: kopiowanie się nie udało, a skrypt dalej usuwa stare pliki. Z tym: stop, nic więcej się nie dzieje.'),
    'systemd': ('systemctl / usługa systemd', 'System pilnuje, żeby program działał: startuje go przy uruchomieniu i podnosi po awarii.',
                'systemctl restart panel = wyłącz i włącz panel. Plik *.service mówi, jak go uruchomić.'),
    'dowiazanie': ('Dowiązanie (ln -s, „current”)', 'Skrót do katalogu. Przełączenie skrótu = natychmiastowa zmiana wersji.',
                   'current → releases/1.750. Wgranie 1.751 = przestawienie skrótu na releases/1.751; powrót = przestawienie z powrotem.'),
}

WYKRYWANIE = [
    ('dekorator', r'^\s*@\w'), ('exec', r'\bexec\('), ('watek', r'\bThread\('), ('blokada', r'\bLock\(\)|\bwith\s+\w*(LOCK|lock)\w*\s*:'),
    ('wyjatki', r'^\s*try:'), ('global', r'^\s*global\s'), ('json', r'\bjson\.(load|dump)s?\(|\bJSON\.(parse|stringify)\('),
    ('subprocess', r'\bsubprocess\.'), ('zapis-atomowy', r'\bos\.replace\('), ('pliki', r'\bopen\('), ('regex', r'\bre\.(search|match|sub|findall|compile)\('),
    ('flask-request', r'\brequest\.(args|get_json|json|form)\b'), ('jsonify', r'\bjsonify\('), ('zmienna-srodowiskowa', r'\bos\.(environ|getenv)\b'),
    ('lambda', r'\blambda\b|=>'), ('fetch', r'\bfetch\(|\bapi\(\s*[`\'"]/'), ('async', r'\bawait\b'), ('zdarzenie', r'addEventListener\(|\.on(click|input|change)\s*='),
    ('innerHTML', r'\.innerHTML\s*='), ('localStorage', r'\blocalStorage\.'), ('timer', r'\bset(Timeout|Interval)\('),
    ('dom', r'\bquerySelector(All)?\(|getElementById\('), ('klasa-css-js', r'\.classList\.'), ('animacja-klatka', r'requestAnimationFrame\('),
    ('kaskada', r'!important'), ('zmienna-css', r'var\(--|^\s*--[\w-]+\s*:'), ('flex', r'display\s*:\s*(inline-)?flex'), ('grid', r'display\s*:\s*grid|grid-template'),
    ('pozycja', r'position\s*:\s*(absolute|fixed|sticky)'), ('warstwy', r'z-index\s*:'), ('przejscie', r'\btransition\s*:'),
    ('pseudo', r':hover|::?(before|after)\b'), ('dolaczenie', r'@@\w+\s'), ('set-e', r'^\s*set\s+-\w*e'), ('systemd', r'\bsystemctl\b'),
    ('dowiazanie', r'\bln\s+-\w*s'),
]
_WZ = [(k, re.compile(w, re.M)) for k, w in WYKRYWANIE]


TYLKO = {'dekorator': 'python', 'exec': 'python', 'global': 'python', 'wyjatki': 'python', 'set-e': 'sh', 'systemd': 'sh', 'dowiazanie': 'sh',
         'lambda': 'python js html', 'kaskada': 'css html', 'flex': 'css html', 'grid': 'css html', 'pozycja': 'css html', 'warstwy': 'css html',
         'przejscie': 'css html', 'pseudo': 'css html', 'zmienna-css': 'css html js', 'dolaczenie': 'html'}


def dla_fragmentu(rodzaj, tekst, limit=4, jezyk=None):
    """Klucze pojęć pasujące do fragmentu kodu (najpierw te wynikające z rodzaju elementu)."""
    out = []
    pierwsze = {'trasa': 'trasa', 'reguła': 'regula-css', 'warunek': 'media', 'animacja': 'animacja-css', 'dołączenie': 'dolaczenie'}.get(rodzaj)
    if pierwsze:
        out.append(pierwsze)
    probka = tekst[:20000]
    for k, wz in _WZ:
        if jezyk and k in TYLKO and jezyk not in TYLKO[k].split():
            continue
        if k not in out and wz.search(probka):
            out.append(k)
        if len(out) >= limit:
            break
    return out


def wszystkie():
    return {k: {'tytul': t, 'po_ludzku': p, 'przyklad': e} for k, (t, p, e) in POJECIA.items()}
