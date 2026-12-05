# ----------------------------------------------------------------- Przechowywanie notatek
_LOCK = threading.Lock()
MAX_NOTATEK = 200          # starsze niż tyle najnowszych są usuwane
DOMYSLNY_KOLOR = '#ffd966'


def load_cfg():
    """Wczytuje plik z notatkami. Gdy go nie ma — zwraca pustą listę."""
    try:
        with open(CFG_PATH, encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {'notatki': []}


def save_cfg(dane):
    """Zapisuje notatki atomowo: najpierw do pliku tymczasowego, potem podmiana."""
    tmp = CFG_PATH + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(dane, f, ensure_ascii=False, indent=1)
    os.replace(tmp, CFG_PATH)


def dodaj_notatke(tekst, kolor=None):
    with _LOCK:
        d = load_cfg()
        nowa = {'id': max([n['id'] for n in d['notatki']] or [0]) + 1, 'tekst': tekst.strip()[:2000],
                'kolor': kolor or DOMYSLNY_KOLOR}
        d['notatki'] = (d['notatki'] + [nowa])[-MAX_NOTATEK:]
        save_cfg(d)
        return nowa
