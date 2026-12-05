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
- **wydanie**: lista kontrolna (składnia, podbita wersja, sekrety, świeży test), podbicie wersji i pobranie paczki
  w tym samym układzie co oryginał (ten sam katalog w środku, prawa wykonywania skryptów).

Działa na komputerze i telefonie (osobny układ z przełącznikiem Spis / Kod / Opis / Podgląd).

## Instalacja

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
