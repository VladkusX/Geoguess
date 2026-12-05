"""Kontrola przed wydaniem (czy można wgrać jako Update) i podbicie wersji."""
import os, re, time, datetime
from . import projekty, struktura, testy


def lista_kontrolna(pid):
    """Punkty: ok / uwaga / błąd. Nic tu nie zmienia plików."""
    m = struktura.mapa(pid)
    morg = struktura.mapa(pid, 'oryginal')
    zm = projekty.zmiany(pid)
    punkty = []

    def dodaj(stan, tytul, opis='', pliki=None):
        punkty.append({'stan': stan, 'tytul': tytul, 'opis': opis, 'pliki': pliki or []})

    if not zm:
        dodaj('uwaga', 'Brak zmian', 'Kopia robocza jest identyczna z oryginałem — nie ma czego wydawać.')
    else:
        dodaj('ok', 'Zmienione pliki: %d' % len(zm), ', '.join('%s (%s)' % (z['plik'], z['stan']) for z in zm[:12]))

    do_sprawdzenia = [z['plik'] for z in zm if z['stan'] != 'usunięty' and z['plik'].endswith(('.py', '.js', '.mjs'))]
    do_sprawdzenia += [p['plik'] for p in m['pliki'] if p['rola'] in ('start', 'backend') and p['plik'] not in do_sprawdzenia and p['plik'].endswith('.py')]
    problemy = testy.sprawdz_skladnie(pid, do_sprawdzenia)
    if problemy:
        dodaj('błąd', 'Błędy składni: %d' % len(problemy), '; '.join('%s:%s %s' % (p['plik'], p['linia'], p['tekst']) for p in problemy[:8]), [p['plik'] for p in problemy])
    else:
        dodaj('ok', 'Składnia w porządku', 'Sprawdzone pliki: %d (Python: compile, JS: node --check)' % len(do_sprawdzenia))

    bledy_mapy = [o for o in m['ostrzezenia'] if o['poziom'] == 'błąd']
    if bledy_mapy:
        dodaj('błąd', 'Problemy w strukturze', '; '.join(o['tekst'] for o in bledy_mapy[:6]))

    usuniete = [z['plik'] for z in zm if z['stan'] == 'usunięty']
    if usuniete:
        dodaj('uwaga', 'Usunięte pliki: %d' % len(usuniete), 'Sprawdź, czy skrypt wgrywania (np. deploy/wgraj) ich nie wymaga: ' + ', '.join(usuniete[:10]), usuniete)

    wer_o = {(v['plik'], v['nazwa']): v['wartosc'] for v in morg['wersje']}
    for v in m['wersje']:
        stara = wer_o.get((v['plik'], v['nazwa']))
        apka_zmieniona = any(z['plik'] == v['plik'] or z['plik'].startswith(os.path.dirname(v['plik']) + '/' if '/' in v['plik'] else '') for z in zm)
        if stara and stara == v['wartosc'] and zm and apka_zmieniona:
            dodaj('uwaga', 'Wersja nie podbita: %s = %s' % (v['nazwa'], v['wartosc']), 'w %s:%d — użyj „Podbij wersję” niżej' % (v['plik'], v['linia']), [v['plik']])
        elif stara and stara != v['wartosc']:
            dodaj('ok', 'Wersja %s: %s → %s' % (v['nazwa'], stara, v['wartosc']), v['plik'])

    if m['sekrety']:
        dodaj('uwaga', 'W paczce są możliwe sekrety: %d' % len(m['sekrety']),
              'Możesz je pominąć przy eksporcie (zaznacz niżej): ' + ', '.join(s['plik'] for s in m['sekrety']), [s['plik'] for s in m['sekrety']])

    ost = ostatni_test(pid)
    ostatnia_zmiana = max([os.path.getmtime(projekty.plik_roboczy(pid, z['plik'])) for z in zm if z['stan'] != 'usunięty'] or [0])
    if not ost:
        dodaj('uwaga', 'Brak testu dymnego kopii roboczej', 'Zakładka Testy → „Test dymny” albo „Porównaj z oryginałem”.')
    elif ost['czas'] < ostatnia_zmiana:
        dodaj('uwaga', 'Test był PRZED ostatnią zmianą', 'Ostatni test: %s — puść go jeszcze raz.' % time.strftime('%d.%m %H:%M', time.localtime(ost['czas'])))
    else:
        dodaj('ok' if ost['ok'] else 'błąd', 'Test dymny po zmianach: %s' % ('bez błędów' if ost['ok'] else 'SĄ BŁĘDY'),
              time.strftime('%d.%m %H:%M', time.localtime(ost['czas'])))
    ogolny = 'błąd' if any(p['stan'] == 'błąd' for p in punkty) else ('uwaga' if any(p['stan'] == 'uwaga' for p in punkty) else 'ok')
    return {'punkty': punkty, 'stan': ogolny, 'wersje': m['wersje'], 'sekrety': [s['plik'] for s in m['sekrety']],
            'nazwa_paczki': nazwa_paczki(pid, m)}


def ostatni_test(pid):
    """Najnowszy raport testu dymnego / porównania kopii roboczej."""
    root = projekty.sciezka(pid, 'testy')
    naj = None
    for d, _, pliki in os.walk(root):
        for p in pliki:
            if p in ('raport.json', 'porownanie.json') and (p == 'porownanie.json' or os.path.basename(d) in ('robocza',) or 'dymny' in d):
                import json
                try:
                    r = json.load(open(os.path.join(d, p), encoding='utf-8'))
                except ValueError:
                    continue
                if r.get('wersja', 'robocza') == 'robocza' and (not naj or r['czas'] > naj['czas']):
                    naj = r
    return naj


def nazwa_paczki(pid, m=None):
    """moja-apka-1.4.tar.gz + wersja 1.5 → moja-apka-1.5.tar.gz."""
    meta = projekty.meta(pid)
    nazwa = meta['nazwa']
    m = m or struktura.mapa(pid)
    morg = struktura.mapa(pid, 'oryginal')
    for v in m['wersje']:
        stara = next((x['wartosc'] for x in morg['wersje'] if x['plik'] == v['plik'] and x['nazwa'] == v['nazwa']), None)
        if stara and stara != v['wartosc'] and stara in nazwa:
            return nazwa.replace(stara, v['wartosc'])
    if not re.search(r'\.(tar\.gz|tgz|zip)$', nazwa):
        nazwa += '.tar.gz'
    return nazwa


def nastepna(w):
    """1.750 → 1.751, 0.60 → 0.61, 2.3.9 → 2.3.10 (ostatni człon +1, z zachowaniem zer wiodących)."""
    m = re.match(r'^(.*?)(\d+)([^\d]*)$', w)
    if not m:
        return w
    n = str(int(m.group(2)) + 1).zfill(len(m.group(2)))
    return m.group(1) + n + m.group(3)


def podbij(pid, plik, nazwa, nowa=None, wpis=None):
    """Podmienia stałą wersji. Jeśli obok jest *_DATE i lista CHANGELOG w formacie ('wer', 'data', 'opis') — też je uzupełnia."""
    t = projekty.czytaj(pid, plik).decode('utf-8')
    m = re.search(r'^(\s*(?:const\s+|let\s+|var\s+)?' + re.escape(nazwa) + r'\s*=\s*)([\'"])([^\'"]+)\2', t, re.M)
    if not m:
        raise projekty.BladProjektu('nie znalazłem %s w %s' % (nazwa, plik))
    stara = m.group(3)
    nowa = nowa or nastepna(stara)
    t = t[:m.start(3)] + nowa + t[m.end(3):]
    dzis = datetime.date.today().isoformat()
    zrobione = ['%s: %s → %s' % (nazwa, stara, nowa)]
    md = re.search(r'^(\w*_DATE\s*=\s*)([\'"])\d{4}-\d\d-\d\d\2', t, re.M)
    if md and abs(md.start() - m.start()) < 400:
        t = t[:md.start()] + md.group(1) + md.group(2) + dzis + md.group(2) + t[md.end():]
        zrobione.append('data → ' + dzis)
    mc = re.search(r'^\w*CHANGELOG\w*\s*=\s*\[\s*\n(\s*)\(\s*([\'"])' + re.escape(stara) + r'\2\s*,\s*([\'"])\d{4}-\d\d-\d\d\3\s*,', t, re.M)
    if mc and wpis:
        wcięcie = mc.group(1)
        linia = "%s('%s', '%s', %s),\n" % (wcięcie, nowa, dzis, repr(wpis.strip()))
        poz = t.index('\n', mc.start()) + 1
        t = t[:poz] + linia + t[poz:]
        zrobione.append('nowy wpis w liście zmian')
    projekty.zapisz(pid, plik, t)
    return {'stara': stara, 'nowa': nowa, 'zrobione': zrobione}
