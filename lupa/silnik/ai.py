"""Opcjonalne: „Wyjaśnij zaznaczony kod” przez Claude API (po polsku, dla początkującego).

Wymaga: pip install anthropic  oraz logowania `ant auth login` albo zmiennej ANTHROPIC_API_KEY.
Bez tego Lupa działa normalnie — po prostu przycisk AI pokaże, jak to włączyć.
Odpowiedzi są zapamiętywane (ten sam fragment = bez ponownego kosztu).
"""
import os, json, hashlib, threading
from . import projekty

MODEL = os.environ.get('LUPA_MODEL', 'claude-opus-5-5')
_LOCK = threading.Lock()

SYSTEM = """Jesteś cierpliwym nauczycielem programowania. Użytkownik uczy się, jak działa jego własna aplikacja
(Python/Flask na serwerze, HTML/CSS/JavaScript w przeglądarce), i nie jest zawodowym programistą.
Wyjaśniaj po polsku, prosto i konkretnie. Odwołuj się do numerów linii („linie 4–6: …”).
Najpierw jedno zdanie: co ten fragment robi jako całość. Potem po kolei grupy linii. Na końcu, jeśli to ważne:
na co uważać przy zmianie tego fragmentu (co może się zepsuć). Bez lania wody, bez powtarzania kodu w całości.
Używaj Markdown (krótkie listy, `kod` w backtickach)."""


def dostepne():
    try:
        import anthropic  # noqa: F401
    except ImportError:
        return False, 'Zainstaluj bibliotekę: pip install anthropic — potem zaloguj się: ant auth login (albo ustaw ANTHROPIC_API_KEY).'
    return True, ''


def wyjasnij(pid, rel, od, do, kod, kontekst):
    ok, powod = dostepne()
    if not ok:
        raise projekty.BladProjektu(powod)
    klucz = hashlib.sha1(('%s|%s|%s' % (MODEL, rel, kod)).encode()).hexdigest()
    plik_cache = projekty.sciezka(pid, 'ai_cache.json')
    with _LOCK:
        cache = json.load(open(plik_cache, encoding='utf-8')) if os.path.exists(plik_cache) else {}
    if klucz in cache:
        return dict(cache[klucz], z_pamieci=True)

    import anthropic
    numerowany = '\n'.join('%5d  %s' % (od + i, l) for i, l in enumerate(kod.split('\n')))
    tresc = ('Plik: %s\n%s\n\nFragment (linie %d–%d):\n```\n%s\n```' % (rel, kontekst, od, do, numerowany))
    client = anthropic.Anthropic()
    try:
        r = client.beta.messages.create(
            model=MODEL, max_tokens=16000, system=SYSTEM,
            output_config={'effort': 'low'},
            betas=['server-side-fallback-2026-07-01'], fallbacks='default',     # gdy model odmówi — API samo spróbuje innego
            messages=[{'role': 'user', 'content': tresc}],
        )
    except anthropic.AuthenticationError:
        raise projekty.BladProjektu('Brak logowania do Claude API: uruchom `ant auth login` albo ustaw ANTHROPIC_API_KEY.')
    except anthropic.RateLimitError:
        raise projekty.BladProjektu('Limit zapytań Claude API — spróbuj za chwilę.')
    except anthropic.APIStatusError as e:
        raise projekty.BladProjektu('Claude API: błąd %s — %s' % (e.status_code, str(e)[:200]))
    except anthropic.APIConnectionError:
        raise projekty.BladProjektu('Brak połączenia z Claude API.')
    if r.stop_reason == 'refusal':
        raise projekty.BladProjektu('Model odmówił wyjaśnienia tego fragmentu.')
    tekst = '\n'.join(b.text for b in r.content if b.type == 'text').strip()
    wynik = {'tekst': tekst, 'model': r.model}
    with _LOCK:
        cache = json.load(open(plik_cache, encoding='utf-8')) if os.path.exists(plik_cache) else {}
        cache[klucz] = wynik
        json.dump(cache, open(plik_cache, 'w', encoding='utf-8'), ensure_ascii=False)
    return wynik
