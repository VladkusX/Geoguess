"""Wykrywanie sekretów (klucze, tokeny, hasła) — żeby nie wysłać ich przypadkiem w paczce ani nie pokazać na ekranie."""
import re

NAZWY = re.compile(r'(^|/)(\.env(\.\w+)?|.*\.(key|pem|p12|pfx|keystore)|id_(rsa|ed25519|ecdsa)|.*credentials.*\.json|.*secret.*|.*token.*\.(txt|json)|\.netrc|\.htpasswd)$', re.I)
TRESC = [
    (re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----'), 'klucz prywatny'),
    (re.compile(r'\bsk-ant-[\w-]{20,}'), 'klucz API Anthropic'),
    (re.compile(r'\bgh[pousr]_[A-Za-z0-9]{30,}'), 'token GitHuba'),
    (re.compile(r'\bAKIA[0-9A-Z]{16}\b'), 'klucz AWS'),
    (re.compile(r'\bxox[baprs]-[\w-]{10,}'), 'token Slacka'),
    (re.compile(r'(?i)\b(api[_-]?key|apikey|token|secret|passw(or)?d|hasło|haslo)\b["\']?\s*[:=]\s*["\'][^"\'\s]{12,}["\']'), 'wpisane hasło / klucz'),
    (re.compile(r'(?i)[?&](api_?key|token|X-Plex-Token)=[A-Za-z0-9_-]{16,}'), 'klucz w adresie URL'),
]


def sprawdz(rel, tresc_bajty=None):
    """Zwraca listę powodów (pusta = nic podejrzanego). Treść sprawdzana tylko do 2 MB."""
    powody = []
    if NAZWY.search(rel):
        powody.append('nazwa pliku wygląda na sekret')
    if tresc_bajty is not None and len(tresc_bajty) < 2_000_000:
        t = tresc_bajty.decode('utf-8', 'replace')
        for wz, opis in TRESC:
            m = wz.search(t)
            if m and opis not in powody:
                # pomijamy oczywiste przykłady / zmienne środowiskowe
                frag = m.group(0)
                if re.search(r'(?i)example|przyk|xxx|\$\{|os\.environ|getenv|<|your', frag):
                    continue
                powody.append(opis + ' (linia %d)' % (t[:m.start()].count('\n') + 1))
    return powody


def zamaskuj(tekst):
    """Treść pliku z sekretem do pokazania: zostaw kształt, ukryj znaki."""
    out = []
    for l in tekst.split('\n'):
        out.append(re.sub(r'[A-Za-z0-9+/=_-]', '•', l) if l.strip() else l)
    return '\n'.join(out)
