#!/usr/bin/env python3
"""Notatnik — mała apka przykładowa dla Lupy. Pakowana tak jak większe projekty:
app.py wczytuje po kolei części z kod/, a strona składa się ze szkieletu static/index.html i kawałków z front/."""
import os, re, json, threading
from flask import Flask, jsonify, request, Response

APP_VERSION = '1.0'
CODE = os.path.dirname(os.path.realpath(__file__))
# dane (notatki) — NOTATNIK_DATA pozwala trzymać je poza katalogiem z kodem (Lupa podaje tu katalog testowy)
BASE = os.path.abspath(os.environ.get('NOTATNIK_DATA') or CODE)
CFG_PATH = os.path.join(BASE, 'notatnik.json')
STATIC = os.path.join(CODE, 'static')

app = Flask(__name__, static_folder=None)

# Części backendu — wczytywane po kolei do jednej wspólnej przestrzeni nazw (każda widzi to, co zdefiniowały poprzednie).
KOD = (
    '01_baza',
    '02_api',
    '03_strona',
)
for _k in KOD:
    _p = os.path.join(CODE, 'kod', _k + '.py')
    with open(_p, encoding='utf-8') as _f:
        _c = compile(_f.read(), _p, 'exec')
    exec(_c, globals())
del _k, _p, _c

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=int(os.environ.get('NOTATNIK_PORT', 8090)), threaded=True)
