"""Testy silnika Lupy. Każdy przebieg dostaje własny, pusty katalog danych (LUPA_DANE)."""
import io, os, sys, tarfile, tempfile
import pytest

KATALOG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ['LUPA_DANE'] = tempfile.mkdtemp(prefix='lupa-testy-')
sys.path.insert(0, KATALOG)
PRZYKLAD = os.path.join(KATALOG, 'przyklad', 'notatnik')


def paczka_przykladu():
    """Paczka .tar.gz z apki przykładowej — tak samo spakowana jak prawdziwe projekty (katalog w środku)."""
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode='w:gz') as t:
        t.add(PRZYKLAD, arcname='notatnik', filter=lambda i: None if '__pycache__' in i.name else i)
    return b.getvalue()


@pytest.fixture
def projekt():
    from silnik import projekty
    m = projekty.importuj('notatnik-1.0.tar.gz', paczka_przykladu())
    yield m['id']
    projekty.usun(m['id'])
