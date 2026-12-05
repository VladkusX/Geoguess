# ----------------------------------------------------------------- Składanie strony
_FRONT_INC = re.compile(r'^@@dołącz ([0-9A-Za-z_.-]+)@@\n', re.M)


def _front_html():
    """Szkielet static/index.html + części z front/ wstawione w miejsca „@@dołącz plik@@”."""
    with open(os.path.join(STATIC, 'index.html'), encoding='utf-8') as f:
        t = f.read()

    def part(m):
        with open(os.path.join(CODE, 'front', m.group(1)), encoding='utf-8') as f:
            return f.read() + '\n'
    return _FRONT_INC.sub(part, t)


@app.get('/')
def index():
    return Response(_front_html(), mimetype='text/html')
