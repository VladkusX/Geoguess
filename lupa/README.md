# Lupa — rozbiera Twoją apkę na części i tłumaczy ją po ludzku

Wrzucasz paczkę (`.tar.gz` / `.zip`) albo wskazujesz folder. Lupa:

- **dzieli apkę na moduły** i pokazuje **spis treści w kolejności wczytywania** — rozumie pakowanie typu
  `app.py` + lista części `KOD = ('01_…', '02_…')` wczytywana przez `exec`, oraz stronę sklejaną ze szkieletu
  `static/index.html` i znaczników `@@dołącz plik@@`;
- przy każdej funkcji, zmiennej, regule CSS pisze **co to robi, po ludzku** („Przyjmuje… Zwraca… Po drodze: zapisuje plik”),
  a trudniejsze rzeczy (wątki, `exec`, `fetch`, `@media`, flex…) objaśnia w **„pojęciach” z prostymi przykładami**;
- pokazuje **„gdzie jestem”** (okruszki: część 17/49 › sekcja › funkcja › linia) i przyciski ◀ ▶ do poprzedniej/następnej części;
- daje **pola do zmiany wartości** (liczby, kolory, napisy, deklaracje CSS) i edycję **tylko wybranego fragmentu**;
- ma **podgląd na żywo**: uruchamia kopię apki obok (inny port, osobny katalog danych) — zmiana koloru w CSS widać od razu,
  przed zapisem; po zapisie podgląd się odświeża, a po zmianie `.py` apka sama się restartuje. Tryb **„Oba”** pokazuje
  pola edycji i podgląd jednocześnie;
- łączy **adresy API z backendu z miejscami w JS**, które je wołają; pokazuje wątki, zmienne środowiskowe, wersje, testy;
- **testy przed wydaniem**: test dymny w przeglądarce (PC + telefon, błędy JS, błędne odpowiedzi, zrzuty),
  **porównanie z oryginałem** (różnice zrzutów na czerwono, nowe/naprawione błędy) i uruchamianie testów, które już są w paczce
  (pytest, Playwright JS/Python);
- **wydanie**: lista kontrolna (składnia, podbita wersja, sekrety, świeży test), podbicie wersji, pobranie paczki
  w tym samym układzie co oryginał — albo od razu **wgranie na serwer** skryptem apki (np. `deploy/wgraj`, z automatycznym
  powrotem przy błędzie), z ochroną przed nadpisaniem nowszej wersji, która już działa.

Działa na komputerze i telefonie (osobny układ z przełącznikiem Spis / Kod / Opis / Podgląd).

## Instalacja na serwerze (obok apki, którą Lupa ma wgrywać)

Z rozpakowanej paczki Lupy na serwerze:

```bash
sudo bash deploy/zainstaluj.sh --node --wgraj /opt/panel-app/bin/wgraj --wroc /opt/panel-app/bin/wroc
sudo grep LUPA_HASLO /etc/lupa.env          # hasło do logowania
```

Instalator tworzy użytkownika systemowego `lupa`, kod kładzie w `/opt/lupa`, dane w `/var/lib/lupa`, ustawienia
w `/etc/lupa.env` i uruchamia usługę `lupa` na `127.0.0.1:8800`. Aktualizacja Lupy = to samo polecenie z nowej paczki
(dane i hasło zostają). Ścieżki po `--wgraj`/`--wroc` to skrypty wgrywania Twojej apki — Lupa sama je pokazuje
w zakładce **Wydanie → Ustawienia wgrywania** (odczytuje je z komentarzy w `deploy/wgraj` i `deploy/wroc` z paczki).

Bezpieczeństwo:
- `lupa` może przez sudo uruchomić **tylko** te dwa skrypty (wpis `/etc/sudoers.d/lupa`), a `wgraj` — tylko
  z paczką z własnego katalogu danych. Wgranie i powrót wymagają ponownego podania hasła Lupy.
- `lupa` nie jest w grupie `docker` ani nie ma innych uprawnień — kopia apki uruchomiona w podglądzie czy w teście
  nie zatrzyma prawdziwych kontenerów ani usług, a prawdziwe dane apki (np. `/opt/panel`) są poza jej zasięgiem.
- Kto zaloguje się do Lupy, ten może wgrać kod na serwer. Ustaw w Cloudflare Zero Trust politykę **Access** dla
  domeny Lupy (logowanie e-mailem) — to drugi zamek obok hasła.

Cloudflared — dopisz do konfiguracji istniejącego tunelu (przed regułą `- service: http_status:404`):

```yaml
  - hostname: lupa.twoja-domena.pl
    service: http://localhost:8800
```

## Wgrywanie (zakładka Wydanie)

- Lupa pokazuje trzy numery: **działa na serwerze**, **Twój oryginał** (od czego zaczynałeś) i **do wgrania**.
- Jeśli na serwerze działa **nowsza** wersja niż Twój oryginał (np. wgrana w międzyczasie z innej rozmowy),
  Lupa zatrzymuje wgranie — możesz jednym przyciskiem zaimportować wersję z serwera i nanieść zmiany na nią.
- **Wgraj jako Update** tworzy paczkę (ten sam układ co oryginał), uruchamia `wgraj` i pokazuje jego log na żywo.
  Skrypt apki sam sprawdza nową wersję po restarcie i w razie problemu wraca do poprzedniej.
- Po udanym wgraniu: **Ustaw jako nowy oryginał** — dalsze zmiany i porównania liczą się od wgranej wersji.
- **Wróć do poprzedniej wersji** uruchamia `wroc`. Historia wgrań z logami zostaje przy projekcie.

## Instalacja ręczna (np. na komputerze, bez wgrywania)

```bash
cd lupa
pip install -r requirements.txt
python -m playwright install chromium     # przeglądarka do testów
```

Edytor kodu (CodeMirror) ładuje się z internetu (cdnjs). Bez internetu Lupa używa zwykłego pola tekstowego.

## Start

```bash
python3 start.py
```

Lupa wypisze adres (domyślnie `http://127.0.0.1:8800`) i hasło. Hasło: zmienna `LUPA_HASLO` albo wygenerowane
przy pierwszym starcie i zapisane w `dane/haslo.txt`.

| Zmienna | Co robi | Domyślnie |
|---|---|---|
| `LUPA_HASLO` | hasło logowania | losowe, w `dane/haslo.txt` |
| `LUPA_PORT` / `LUPA_HOST` | gdzie nasłuchuje | `8800` / `127.0.0.1` |
| `LUPA_DANE` | katalog na projekty, historię, wyniki testów | `./dane` |
| `LUPA_CHROMIUM` | ścieżka do własnego Chromium | to z `playwright install` |
| `LUPA_MODEL` | model do „Wyjaśnij (AI)” | `claude-opus-5-5` |

### Na telefonie przez cloudflared

```bash
python3 start.py                                   # zostaw na 127.0.0.1
cloudflared tunnel --url http://localhost:8800     # szybki tunel — dostaniesz adres https://….trycloudflare.com
```

Lupa ma logowanie hasłem, ciasteczko `Secure` za HTTPS, limit prób logowania i ochronę przed CSRF.
Mimo to: Lupa uruchamia kod z wgranych paczek — **ustaw mocne `LUPA_HASLO`**, a na stałe najlepiej użyj nazwanego tunelu
z Cloudflare Access (logowanie kontem) zamiast publicznego szybkiego tunelu.

### Opcjonalnie: „Wyjaśnij (AI)”

```bash
pip install anthropic
ant auth login        # albo ustaw ANTHROPIC_API_KEY
```

Odpowiedzi są zapamiętywane (to samo pytanie drugi raz nic nie kosztuje). Bez tego reszta Lupy działa normalnie.

## Jak zacząć

1. Przeciągnij paczkę na stronę startową (albo wpisz ścieżkę folderu).
2. **Jak to działa** — opowieść o apce krok po kroku: start, części backendu, sklejanie strony, adresy API, wątki.
3. **Spis treści** — wszystkie części w kolejności wczytywania; kliknij, żeby otworzyć w edytorze.
4. W edytorze kliknij funkcję/regułę → po prawej opis, pojęcia z przykładami i pola zmiany wartości.
   **Podgląd na żywo → Uruchom** startuje kopię apki; **Oba** pokazuje pola i podgląd naraz.
5. **Testy** — test dymny i porównanie z oryginałem. W „Ustawieniach uruchamiania” możesz podać:
   dane startowe (folder z przykładową konfiguracją — Lupa sama szuka np. `testy/dane/`),
   wpisy localStorage i elementy do kliknięcia przed zrzutem (np. okno wyboru profilu, baner cookies).
6. **Zmiany** → **Wydanie** — przejrzyj różnice, podbij wersję, pobierz paczkę.

Twoja paczka zostaje nietknięta: Lupa trzyma `oryginal/` i pracuje na `robocza/`, każdy zapis trafia do historii.
Uruchomiona apka dostaje pusty katalog testowy zamiast prawdziwych danych (zmienne typu `*_DATA`, `*_PORT`).

## Przykład

`przyklad/notatnik/` to mała apka spakowana tak samo jak większe projekty (app.py + `kod/` + `front/` + `@@dołącz@@`).
Spakuj ją i wrzuć do Lupy, żeby zobaczyć wszystko na małym przykładzie:

```bash
tar czf notatnik-1.0.tar.gz -C przyklad notatnik
```

## Testy Lupy

```bash
python3 -m pytest -q testy
```
