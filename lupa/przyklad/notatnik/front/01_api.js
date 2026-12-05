/* ===== Rozmowa z serwerem */
async function api(sciezka, opcje = {}) {
  const r = await fetch(sciezka, {method: opcje.method || 'GET', headers: {'Content-Type': 'application/json'},
    body: opcje.body ? JSON.stringify(opcje.body) : undefined});
  if (!r.ok) throw new Error((await r.json()).error || r.status);
  return r.json();
}
