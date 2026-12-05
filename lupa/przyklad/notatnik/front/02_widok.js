/* ===== Lista notatek i formularz */
const lista = document.getElementById('lista');
const esc = s => s.replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

async function rysuj() {
  const notatki = await api('/api/notatki');
  lista.innerHTML = notatki.length ? notatki.map(n => `<div class="karta" style="background:${esc(n.kolor)}">
    <button class="usun" data-id="${n.id}" title="Usuń">×</button>${esc(n.tekst)}</div>`).join('')
    : '<p class="pusto">Brak notatek — dodaj pierwszą.</p>';
}

document.getElementById('nowa').addEventListener('submit', async e => {
  e.preventDefault();
  const pole = document.getElementById('tekst');
  if (!pole.value.trim()) return;
  await api('/api/notatki', {method: 'POST', body: {tekst: pole.value, kolor: document.getElementById('kolor').value}});
  pole.value = '';
  rysuj();
});

lista.addEventListener('click', async e => {
  const b = e.target.closest('.usun'); if (!b) return;
  await api('/api/notatki/' + b.dataset.id, {method: 'DELETE'});
  rysuj();
});

api('/api/version').then(v => document.getElementById('wersja').textContent = 'v' + v.version);
rysuj();
