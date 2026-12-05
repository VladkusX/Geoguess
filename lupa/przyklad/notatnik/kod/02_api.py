# ----------------------------------------------------------------- API (adresy, które woła strona)
@app.get('/api/notatki')
def api_notatki():
    return jsonify(load_cfg()['notatki'])


@app.post('/api/notatki')
def api_dodaj():
    d = request.get_json(silent=True) or {}
    if not (d.get('tekst') or '').strip():
        return jsonify(error='pusta notatka'), 400
    return jsonify(dodaj_notatke(d['tekst'], d.get('kolor')))


@app.delete('/api/notatki/<int:nid>')
def api_usun(nid):
    with _LOCK:
        d = load_cfg()
        d['notatki'] = [n for n in d['notatki'] if n['id'] != nid]
        save_cfg(d)
    return jsonify(ok=True)


@app.get('/api/version')
def api_version():
    return jsonify(version=APP_VERSION)
