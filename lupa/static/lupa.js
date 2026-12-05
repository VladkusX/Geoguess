/* Lupa — interfejs w przeglądarce. Jeden plik, bez bibliotek (poza edytorem CodeMirror).
   Układ: narzędzia → widoki (Start, Jak to działa, Spis, Plik, Szukaj, API, Testy, Zmiany, Wydanie, Słowniczek) → router na dole. */
'use strict';

/* ================================================================ narzędzia */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const S = {pid: null, meta: null, spis: null, pojecia: null, info: null, apiMapa: null, konf: null, plik: null, wybrany: null,
           podglad: {wersja: 'robocza', rozmiar: 'telefon', trasa: '/', wlaczony: false}, kol: 'kod', panelZakl: 'szczegoly'};
const WIDE = () => matchMedia('(min-width:1181px)').matches;
const TELEFON = () => matchMedia('(max-width:820px)').matches;

async function api(sciezka, opcje = {}) {
  const o = {headers: {'X-Lupa': '1'}, ...opcje};
  if (o.body && !(o.body instanceof FormData) && typeof o.body !== 'string') { o.body = JSON.stringify(o.body); o.headers['Content-Type'] = 'application/json'; }
  const r = await fetch(sciezka, o);
  if (r.status === 401) { location.href = '/logowanie'; throw new Error('wylogowano'); }
  const j = await r.json().catch(() => ({blad: 'błąd serwera (' + r.status + ')'}));
  if (!r.ok || j.blad) throw new Error(j.blad || ('błąd ' + r.status));
  return j;
}
function toast(t, typ = '') {
  const el = document.createElement('div'); el.className = 'toast ' + typ; el.textContent = t;
  $('#toasty').appendChild(el); setTimeout(() => el.remove(), typ === 'blad' ? 9000 : 3500);
}
const blad = e => { console.error(e); toast(e.message || String(e), 'blad'); };
function md(t) { /* malutki Markdown → HTML (dla opisów i odpowiedzi AI) */
  let h = esc(t);
  h = h.replace(/```[\w-]*\n([\s\S]*?)```/g, (_, c) => '<pre>' + c + '</pre>');
  h = h.replace(/`([^`\n]+)`/g, '<code>$1</code>').replace(/\*\*([^*\n]+)\*\*/g, '<b>$1</b>');
  h = h.replace(/^#{1,4} (.*)$/gm, '<h3>$1</h3>');
  h = h.replace(/(^|\n)((?:[-*] .*(?:\n|$))+)/g, (_, a, b) => a + '<ul>' + b.trim().split('\n').map(l => '<li>' + l.slice(2) + '</li>').join('') + '</ul>');
  return h.replace(/\n{2,}/g, '<br><br>').replace(/\n/g, '<br>');
}
const czas = t => new Date(t * 1000).toLocaleString('pl-PL', {day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit'});
const rozmiar = b => b > 1e6 ? (b / 1e6).toFixed(1) + ' MB' : b > 1e3 ? Math.round(b / 1e3) + ' kB' : b + ' B';
const IKONY = {funkcja: 'ƒ', 'funkcja-wewn': 'ƒ', metoda: 'ƒ', trasa: '⇄', klasa: 'C', sekcja: '§', 'stała': '=', zmienna: '=', 'reguła': '{}', warunek: '@',
               start: '▶', 'kod-startowy': '⚙', 'dołączenie': '⧉', animacja: '✦', skrypt: 'JS', styl: 'CSS', element: '<>', importy: '⇣', klucz: '•', 'nagłówek': '#', czcionka: 'Aa', import: '⇣'};
const RODZAJ = {funkcja: 'funkcja', 'funkcja-wewn': 'funkcja wewnętrzna', metoda: 'metoda klasy', trasa: 'adres API', klasa: 'klasa', sekcja: 'sekcja', 'stała': 'stała', zmienna: 'zmienna',
                'reguła': 'reguła CSS', warunek: 'warunek @media', start: 'blok startowy', 'kod-startowy': 'kod przy starcie', 'dołączenie': 'dołączenie pliku', animacja: 'animacja CSS',
                skrypt: 'skrypt', styl: 'style', element: 'element HTML', importy: 'importy', klucz: 'klucz', 'nagłówek': 'nagłówek'};
const ik = r => `<span class="ik-el ik-${esc(r)}" title="${esc(RODZAJ[r] || r)}">${IKONY[r] || '·'}</span>`;
const linkPliku = (rel, linia) => `#/p/${encodeURIComponent(S.pid)}/plik/${encodeURIComponent(rel)}${linia ? '?l=' + linia : ''}`;
function okno(tytul, tresc, stopka = '') {
  const tlo = document.createElement('div'); tlo.className = 'okno-tlo';
  tlo.innerHTML = `<div class="okno" role="dialog"><div class="okno-glowa"><h2 style="margin:0;flex:1">${esc(tytul)}</h2><button class="btn ikona" data-zamknij aria-label="Zamknij">✕</button></div>
    <div class="okno-tresc">${tresc}</div>${stopka ? '<div class="okno-stopka">' + stopka + '</div>' : ''}</div>`;
  const zamknij = () => { tlo.remove(); document.removeEventListener('keydown', esc_); };
  const esc_ = e => { if (e.key === 'Escape') zamknij(); };
  tlo.addEventListener('click', e => { if (e.target === tlo || e.target.closest('[data-zamknij]')) zamknij(); });
  document.addEventListener('keydown', esc_);
  document.body.appendChild(tlo); tlo.zamknij = zamknij; return tlo;
}
function lightbox(src) {
  const el = document.createElement('div'); el.className = 'lightbox'; el.innerHTML = `<img src="${esc(src)}" alt="">`;
  el.onclick = () => el.remove(); document.body.appendChild(el);
}
document.addEventListener('click', e => { const im = e.target.closest('img[data-duzy]'); if (im) lightbox(im.dataset.duzy || im.src); });

async function pojecia() { if (!S.pojecia) S.pojecia = (await api('/api/pojecia')).pojecia; return S.pojecia; }
async function zaladujProjekt(pid) {
  if (S.pid === pid && S.meta) return;
  S.pid = pid; S.meta = null; S.spis = null; S.apiMapa = null; S.konf = null;
  const p = (await api('/api/projekty')).projekty.find(x => x.id === pid);
  if (!p) throw new Error('nie ma takiego projektu');
  S.meta = p;
}

/* ================================================================ górny pasek */
function zakladki(akt) {
  const nazwa = $('#projektNazwa'), z = $('#zakladki');
  if (!S.pid) { nazwa.textContent = ''; z.innerHTML = `<a href="#/" class="${akt === 'start' ? 'on' : ''}">Projekty</a><a href="#/slowniczek" class="${akt === 'slowniczek' ? 'on' : ''}">Słowniczek</a>`; return; }
  nazwa.textContent = S.meta ? S.meta.nazwa : '';
  const p = '#/p/' + encodeURIComponent(S.pid);
  z.innerHTML = [['', 'Jak to działa', 'przeglad'], ['/spis', 'Spis treści', 'spis'], ['/plik', 'Kod', 'plik'], ['/szukaj', 'Szukaj', 'szukaj'], ['/api', 'API', 'api'],
                 ['/testy', 'Testy', 'testy'], ['/zmiany', 'Zmiany', 'zmiany'], ['/wydanie', 'Wydanie', 'wydanie'], ['#/slowniczek', 'Słowniczek', 'slowniczek']]
    .map(([h, t, k]) => `<a href="${h.startsWith('#') ? h : p + h}" class="${k === akt ? 'on' : ''}">${t}</a>`).join('');
  const on = $('a.on', z); if (on) on.scrollIntoView({block: 'nearest', inline: 'nearest'});
}

/* ================================================================ widok: projekty (start) */
async function widokStart() {
  S.pid = null; S.meta = null; zakladki('start');
  const w = $('#widok'); w.className = '';
  const [{projekty}, info] = await Promise.all([api('/api/projekty'), api('/api/info')]);
  S.info = info;
  w.innerHTML = `
  <div class="kolumna">
    <div class="karta">
      <h1>Wczytaj aplikację</h1>
      <p class="szary">Upuść paczkę <code>.tar.gz</code> / <code>.tgz</code> / <code>.zip</code> (np. <code>moja-apka-1.4.tar.gz</code>). Lupa ją rozbierze: pokaże spis modułów i funkcji, opisze, co robi każdy fragment,
      pozwoli zmienić kod, sprawdzić zmianę na podglądzie i testem Playwright, a na końcu spakuje nową wersję w tym samym układzie.</p>
      <label class="upusc" id="upusc"><input type="file" id="plikPaczki" accept=".gz,.tgz,.tar,.zip" hidden>
        <div style="font-size:30px">📦</div><b>Kliknij albo upuść paczkę tutaj</b><div class="szary maly">oryginał zostaje nietknięty — pracujesz na kopii</div></label>
      <details style="margin-top:10px"><summary class="szary">…albo wczytaj folder z dysku serwera</summary>
        <div class="rzad" style="margin-top:8px"><input id="folder" placeholder="/opt/moja-apka" style="flex:1"><button class="btn" id="wczytajFolder">Wczytaj folder</button></div></details>
    </div>
    ${!info.playwright ? `<div class="karta uwaga">⚠ ${esc(info.playwright_powod)}</div>` : ''}
    <h2 style="margin-top:6px">Projekty</h2>
    <div class="siatka">${projekty.map(p => `
      <div class="karta projekt-karta" data-pid="${esc(p.id)}">
        <b class="mono">${esc(p.nazwa)}</b><span class="szary maly">wczytano ${czas(p.utworzono)}</span>
        <div class="rzad"><a class="btn maly" href="#/p/${encodeURIComponent(p.id)}">Otwórz</a><button class="btn maly czerwony" data-usun="${esc(p.id)}">Usuń</button></div>
      </div>`).join('') || '<p class="szary">Jeszcze nic nie wczytano.</p>'}</div>
  </div>`;
  const up = $('#upusc'), inp = $('#plikPaczki');
  const wyslij = async f => {
    const fd = new FormData(); fd.append('paczka', f);
    up.innerHTML = '<b>Wczytuję i rozbieram ' + esc(f.name) + '…</b>';
    try { const r = await api('/api/projekty', {method: 'POST', body: fd}); location.hash = '#/p/' + encodeURIComponent(r.projekt.id); }
    catch (e) { blad(e); widokStart(); }
  };
  inp.onchange = () => inp.files[0] && wyslij(inp.files[0]);
  up.ondragover = e => { e.preventDefault(); up.classList.add('nad'); };
  up.ondragleave = () => up.classList.remove('nad');
  up.ondrop = e => { e.preventDefault(); up.classList.remove('nad'); if (e.dataTransfer.files[0]) wyslij(e.dataTransfer.files[0]); };
  $('#wczytajFolder').onclick = async () => {
    try { const r = await api('/api/projekty', {method: 'POST', body: {folder: $('#folder').value}}); location.hash = '#/p/' + encodeURIComponent(r.projekt.id); } catch (e) { blad(e); }
  };
  $$('[data-usun]').forEach(b => b.onclick = async e => {
    e.stopPropagation();
    if (!confirm('Usunąć projekt ' + b.dataset.usun + ' z Lupy? (Twoja paczka na dysku zostaje)')) return;
    try { await api('/api/p/' + encodeURIComponent(b.dataset.usun), {method: 'DELETE'}); widokStart(); } catch (e2) { blad(e2); }
  });
  $$('.projekt-karta').forEach(k => k.onclick = e => { if (!e.target.closest('button,a')) location.hash = '#/p/' + encodeURIComponent(k.dataset.pid); });
}

/* ================================================================ widok: jak to działa */
async function widokPrzeglad() {
  zakladki('przeglad');
  const w = $('#widok'); w.className = '';
  w.innerHTML = '<div class="ladowanie">Rozbieram aplikację… (pierwszy raz przy dużej paczce kilka sekund)</div>';
  const m = await api(`/api/p/${encodeURIComponent(S.pid)}/mapa`);
  const l = m.liczby;
  const ostrz = m.ostrzezenia;
  const ikO = {'błąd': '⛔', uwaga: '⚠', info: 'ℹ'};
  w.innerHTML = `
  <div class="kolumna">
    <div class="rzad" style="justify-content:space-between"><h1 style="margin:0">Jak działa <span class="mono">${esc(m.meta.nazwa)}</span></h1>
      <div class="rzad"><a class="btn" href="#/p/${encodeURIComponent(S.pid)}/spis">📑 Spis treści</a><a class="btn pri" href="#/p/${encodeURIComponent(S.pid)}/plik">Otwórz kod</a></div></div>
    <div class="siatka" style="grid-template-columns:repeat(auto-fill,minmax(150px,1fr))">
      <div class="kafel"><b>${l.plikow}</b><span>plików w paczce</span></div>
      <div class="kafel"><b>${l.linii.toLocaleString('pl-PL')}</b><span>linii kodu aplikacji</span></div>
      <div class="kafel"><b>${l.tras}</b><span>adresów API</span></div>
      <div class="kafel"><b>${l.watkow}</b><span>wątków w tle</span></div>
      <div class="kafel"><b>${l.testow}</b><span>testów w paczce</span></div>
      <div class="kafel"><b>${m.zmian}</b><span>Twoich zmian</span></div>
    </div>
    ${m.wersje.length ? `<div class="rzad">${m.wersje.map(v => `<span class="pigulka">${esc(v.nazwa)} = <b>${esc(v.wartosc)}</b> <span class="slaby">${esc(v.plik)}</span></span>`).join('')}</div>` : ''}
    <h2 style="margin-top:8px">Krok po kroku</h2>
    <div class="lista-kroki">${m.opowiesc.map(k => `<div class="krok"><h3>${esc(k.tytul)}</h3><div class="opis">${md(k.tekst)}</div>
      ${k.pliki.length ? `<div class="pliki-chipy">${k.pliki.slice(0, 60).map(f => `<a href="${linkPliku(f)}">${esc(f)}</a>`).join('')}${k.pliki.length > 60 ? '<span class="slaby maly">…</span>' : ''}</div>` : ''}</div>`).join('')}</div>
    <h2 style="margin-top:8px">Rodzaje plików</h2>
    <div class="rzad">${Object.entries(m.role).map(([r, n]) => `<span class="pigulka p-${esc(r)}">${esc(r)}: ${n}</span>`).join('')}</div>
    ${ostrz.length ? `<h2 style="margin-top:8px">Do sprawdzenia (${ostrz.length})</h2><div class="karta">${ostrz.slice(0, 80).map(o => `<div class="ostrz"><span class="ik">${ikO[o.poziom] || '•'}</span>
      <div>${esc(o.tekst)} ${o.plik ? `<a class="mono maly" href="${linkPliku(o.plik, o.linia)}">${esc(o.plik)}${o.linia ? ':' + o.linia : ''}</a>` : ''}</div></div>`).join('')}</div>` : ''}
  </div>`;
}

/* ================================================================ spis treści (widok i boczny pasek) */
async function spis() { if (!S.spis) S.spis = (await api(`/api/p/${encodeURIComponent(S.pid)}/spis`)).grupy; return S.spis; }

function htmlSpisu(grupy, {aktualny = null, filtr = '', rozwin = false} = {}) {
  const f = filtr.trim().toLowerCase();
  return grupy.map((g, gi) => {
    const moduly = g.moduly.map(m => {
      const els = m.elementy.filter(e => !f || e.n.toLowerCase().includes(f) || (e.t || '').toLowerCase().includes(f));
      const pasuje = !f || m.plik.toLowerCase().includes(f) || (m.opis || '').toLowerCase().includes(f) || els.length;
      if (!pasuje) return '';
      const otwarty = m.plik === aktualny || (f && els.length) || rozwin;
      return `<div class="spis-modul ${m.plik === aktualny ? 'on' : ''}" data-plik="${esc(m.plik)}">
        <div class="wiersz" data-idz="${esc(m.plik)}"><span class="nr">${m.nr ? m.nr + '/' + m.z : ''}</span><span class="nz" title="${esc(m.plik)}">${esc(m.plik.split('/').slice(-2).join('/'))}</span>
          ${m.elementy.length ? `<span class="slaby maly">${m.elementy.length}</span>` : ''}</div>
        ${m.opis && (otwarty || !aktualny) ? `<span class="op" title="${esc(m.opis)}">${esc(m.opis)}</span>` : ''}
        ${otwarty ? (f ? els : m.elementy).map(e => `<div class="spis-el ${e.g ? 'g' : ''}" data-idz="${esc(m.plik)}" data-linia="${e.od}" data-do="${e.do}" title="${esc(e.o || '')}">
          ${ik(e.r)}<span class="nz">${esc(e.n)}</span>${e.t ? `<span class="tr">${esc(e.t)}</span>` : ''}</div>`).join('') : ''}
      </div>`;
    }).join('');
    if (!moduly) return '';
    const otw = !g.zwiniete || f || g.moduly.some(m => m.plik === aktualny);
    return `<details class="spis-grupa" ${otw ? 'open' : ''} data-g="${gi}"><summary>${esc(g.tytul)} <span class="slaby">(${g.moduly.length})</span></summary>${moduly}</details>`;
  }).join('') || '<p class="szary" style="padding:10px">Nic nie pasuje.</p>';
}

async function widokSpis() {
  zakladki('spis');
  const w = $('#widok'); w.className = '';
  w.innerHTML = '<div class="ladowanie">Układam spis treści…</div>';
  const g = await spis();
  w.innerHTML = `<div class="kolumna"><h1>Spis treści</h1>
    <p class="szary">Moduły w kolejności, w jakiej aplikacja je naprawdę wczytuje (numer <b>8/40</b> = ósma część z czterdziestu). Rozwiń moduł, kliknij funkcję — otworzy się kod w tym miejscu.</p>
    <div class="rzad"><input id="spisFiltr" placeholder="Szukaj funkcji, adresu API, pliku…" style="flex:1"><button class="btn" id="rozwinWsz">Rozwiń wszystko</button></div>
    <div class="karta" style="padding:0" id="spisDuzy">${htmlSpisu(g)}</div></div>`;
  let rozwin = false;
  const rysuj = () => { $('#spisDuzy').innerHTML = htmlSpisu(g, {filtr: $('#spisFiltr').value, rozwin}); };
  $('#spisFiltr').oninput = rysuj;
  $('#rozwinWsz').onclick = () => { rozwin = !rozwin; $('#rozwinWsz').textContent = rozwin ? 'Zwiń' : 'Rozwiń wszystko'; rysuj(); };
  $('#spisDuzy').onclick = e => {
    const el = e.target.closest('[data-idz]'); if (!el) return;
    if (el.classList.contains('wiersz') && !el.parentElement.querySelector('.spis-el') && !$('#spisFiltr').value) {
      const m = g.flatMap(x => x.moduly).find(x => x.plik === el.dataset.idz);
      if (m && m.elementy.length) { el.parentElement.outerHTML = htmlSpisu([{tytul: '', moduly: [m]}], {aktualny: m.plik}).replace(/^<details[^>]*><summary>.*?<\/summary>/s, '').replace(/<\/details>$/, ''); return; }
    }
    location.hash = linkPliku(el.dataset.idz, el.dataset.linia);
  };
}

/* ================================================================ widok: plik (spis | kod | szczegóły / podgląd) */
let CM = null;            // edytor CodeMirror (albo zapasowe pole tekstowe)
let znaczniki = [];       // podświetlenia zakresów w edytorze

function trybEdytora(rel, jezyk) {
  return {python: 'python', js: 'javascript', css: 'css', html: 'htmlmixed', sh: 'shell', yaml: 'yaml', md: 'markdown', json: {name: 'javascript', json: true}, ini: 'properties'}[jezyk] || null;
}
function utworzEdytor(el, tekst, jezyk, tylkoOdczyt) {
  el.innerHTML = '';
  if (window.CodeMirror) {
    const cm = CodeMirror(el, {value: tekst, mode: trybEdytora('', jezyk), lineNumbers: true, styleActiveLine: true, indentUnit: jezyk === 'python' ? 4 : 2,
      tabSize: 4, lineWrapping: TELEFON(), readOnly: tylkoOdczyt, viewportMargin: 30,
      extraKeys: {'Ctrl-S': () => zapiszPlik(), 'Cmd-S': () => zapiszPlik(), 'Ctrl-F': 'findPersistent', 'Cmd-F': 'findPersistent'}});
    return {
      cm, wartosc: () => cm.getValue(), ustaw: t => { const s = cm.getScrollInfo(), k = cm.getCursor(); cm.setValue(t); cm.setCursor(k); cm.scrollTo(s.left, s.top); cm.clearHistory(); },
      linia: () => cm.getCursor().line + 1, zaznaczenie: () => { const a = cm.getCursor('from'), b = cm.getCursor('to'); return [a.line + 1, b.line + 1 - (b.ch === 0 && b.line > a.line ? 1 : 0)]; },
      idz: (od, do_) => { cm.focus(); cm.setSelection({line: od - 1, ch: 0}, {line: (do_ || od) - 1, ch: 9999}); cm.scrollIntoView({from: {line: od - 1, ch: 0}, to: {line: Math.min((do_ || od), od + 12) - 1, ch: 0}}, 80); },
      kursor: od => { cm.setCursor({line: od - 1, ch: 0}); cm.scrollIntoView({line: od - 1, ch: 0}, 120); },
      podswietl: (od, do_, klasa) => { for (let i = od - 1; i < do_ && i < cm.lineCount(); i++) cm.addLineClass(i, 'background', klasa); return () => { for (let i = od - 1; i < do_ && i < cm.lineCount(); i++) cm.removeLineClass(i, 'background', klasa); }; },
      naZmiane: fn => cm.on('change', fn), naKursor: fn => cm.on('cursorActivity', fn), odswiez: () => cm.refresh(), czyste: () => cm.isClean(), oznaczCzyste: () => cm.markClean(),
    };
  }
  const ta = document.createElement('textarea'); ta.className = 'zapas'; ta.value = tekst; ta.readOnly = tylkoOdczyt; ta.spellcheck = false; el.appendChild(ta);
  const nrLinii = () => ta.value.slice(0, ta.selectionStart).split('\n').length;
  let czysta = tekst;
  return {
    wartosc: () => ta.value, ustaw: t => { ta.value = t; czysta = t; }, linia: nrLinii,
    zaznaczenie: () => [ta.value.slice(0, ta.selectionStart).split('\n').length, ta.value.slice(0, ta.selectionEnd).split('\n').length],
    idz: (od, do_) => { const l = ta.value.split('\n'); const a = l.slice(0, od - 1).join('\n').length + (od > 1 ? 1 : 0); const b = l.slice(0, do_ || od).join('\n').length; ta.focus(); ta.setSelectionRange(a, b); ta.scrollTop = (od - 3) * 17; },
    kursor: od => { const l = ta.value.split('\n'); const a = l.slice(0, od - 1).join('\n').length + 1; ta.setSelectionRange(a, a); ta.scrollTop = (od - 3) * 17; },
    podswietl: () => () => {}, naZmiane: fn => ta.addEventListener('input', fn), naKursor: fn => { ta.addEventListener('click', fn); ta.addEventListener('keyup', fn); },
    odswiez: () => {}, czyste: () => ta.value === czysta, oznaczCzyste: () => { czysta = ta.value; },
  };
}

function pierwszyPlik(g) {
  for (const gr of g) for (const m of gr.moduly) if (m.rola === 'start') return m.plik;
  return g[0] && g[0].moduly[0] && g[0].moduly[0].plik;
}

async function widokPlik(rel, linia) {
  zakladki('plik');
  const g = await spis();
  if (!rel) { rel = pierwszyPlik(g); if (!rel) { $('#widok').innerHTML = '<p class="szary">Pusty projekt.</p>'; return; } history.replaceState(null, '', linkPliku(rel)); }
  const w = $('#widok'); w.className = 'pelny';
  if (!$('.plikwidok', w)) {
    w.innerHTML = `
    <div class="plikwidok" data-kol="${S.kol}">
      <div class="przelacznik-kol">${[['spis', '📑 Spis'], ['kod', '⌨ Kod'], ['szczegoly', 'ℹ Opis'], ['podglad', '▶ Podgląd']].map(([k, t]) => `<button data-kol="${k}">${t}</button>`).join('')}</div>
      <aside class="kol kol-spis"><div class="kol-glowa"><input class="spis-filtr" id="spisFiltrMaly" placeholder="Szukaj funkcji / pliku…"></div><div class="kol-tresc" id="spisMaly"></div></aside>
      <section class="kol kod-kol">
        <div class="okruszki" id="okruszki"></div>
        <div class="pasek-pliku" id="pasekPliku"></div>
        <div class="edytor" id="edytor"></div>
      </section>
      <aside class="kol kol-panel">
        <div class="kol-glowa"><div class="zakl-panel"><button data-pz="szczegoly">Szczegóły</button><button data-pz="podglad">Podgląd na żywo</button><button data-pz="oba" title="Opis z polami edycji na górze, podgląd pod spodem — widzisz efekt zmiany od razu">Oba</button></div>
          <span style="flex:1"></span><button class="btn ikona maly zamknij-panel" title="Schowaj" aria-label="Schowaj panel">✕</button></div>
        <div class="kol-tresc" id="panelSzczegoly"></div>
        <div id="panelPodglad" style="display:none;flex:1;min-height:0;flex-direction:column"></div>
      </aside>
    </div>`;
    $$('.przelacznik-kol button').forEach(b => b.onclick = () => ustawKolumne(b.dataset.kol));
    $$('[data-pz]').forEach(b => b.onclick = () => ustawZakladkePanelu(b.dataset.pz));
    $('.zamknij-panel').onclick = () => { if (TELEFON()) ustawKolumne('kod'); else $('.plikwidok').classList.remove('panel-otwarty'); };
    $('#spisFiltrMaly').oninput = () => rysujSpisMaly();
    $('#spisMaly').onclick = e => {
      const el = e.target.closest('[data-idz]'); if (!el) return;
      if (el.dataset.idz === S.plik?.sciezka) { wybierzZakres(+el.dataset.linia || 1, +el.dataset.do || +el.dataset.linia || 1); if (TELEFON()) ustawKolumne('kod'); history.replaceState(null, '', linkPliku(el.dataset.idz, el.dataset.linia)); }
      else location.hash = linkPliku(el.dataset.idz, el.dataset.linia);
    };
    ustawKolumne(S.kol); ustawZakladkePanelu(S.panelZakl);
  }
  if (S.plik && S.plik.sciezka === rel && S.plik.pid === S.pid) { if (linia) wybierzLinie(+linia, true); return; }
  if (S.plik && CM && !CM.czyste() && !confirm('Masz niezapisane zmiany w ' + S.plik.sciezka + '. Porzucić je?')) { history.back(); return; }
  await otworzPlik(rel, linia ? +linia : null);
}

function ustawKolumne(k) {
  S.kol = k;
  const pw = $('.plikwidok'); if (!pw) return;
  if (k === 'szczegoly' || k === 'podglad') { ustawZakladkePanelu(k); pw.dataset.kol = 'panel'; pw.classList.add('panel-otwarty'); }
  else pw.dataset.kol = k;
  $$('.przelacznik-kol button').forEach(b => b.classList.toggle('on', b.dataset.kol === k));
  if (k === 'kod' && CM) setTimeout(() => CM.odswiez(), 30);
}
function ustawZakladkePanelu(z) {
  S.panelZakl = z;
  $$('[data-pz]').forEach(b => b.classList.toggle('on', b.dataset.pz === z));
  $('#panelSzczegoly').style.display = z !== 'podglad' ? '' : 'none';
  $('#panelPodglad').style.display = z !== 'szczegoly' ? 'flex' : 'none';
  $('.kol-panel')?.classList.toggle('oba', z === 'oba');
  setTimeout(skalujPodglad, 30);
  if (z !== 'szczegoly') rysujPodglad();
  if (!WIDE()) $('.plikwidok')?.classList.add('panel-otwarty');
}

function rysujSpisMaly() {
  if (!S.spis) return;
  const el = $('#spisMaly'); if (!el) return;
  el.innerHTML = htmlSpisu(S.spis, {aktualny: S.plik?.sciezka, filtr: $('#spisFiltrMaly').value});
  const on = $('.spis-modul.on', el); if (on && !$('#spisFiltrMaly').value) on.scrollIntoView({block: 'start'});
}

function modulInfo(rel) {
  for (const g of S.spis || []) { const i = g.moduly.findIndex(m => m.plik === rel); if (i >= 0) return {grupa: g, modul: g.moduly[i], i}; }
  return null;
}

async function otworzPlik(rel, linia) {
  $('#edytor').innerHTML = '<div class="ladowanie">Wczytuję…</div>';
  let d;
  try { d = await api(`/api/p/${encodeURIComponent(S.pid)}/plik?sciezka=${encodeURIComponent(rel)}`); }
  catch (e) { $('#edytor').innerHTML = `<div class="ladowanie blad">${esc(e.message)}</div>`; return; }
  S.plik = {pid: S.pid, sciezka: rel, ...d};
  S.wybrany = null;
  rysujSpisMaly();
  rysujPasekPliku();
  const a = d.analiza;
  if (d.tresc === null) {
    const obraz = a.jezyk === 'obraz';
    $('#edytor').innerHTML = obraz ? `<div style="padding:20px;overflow:auto;height:100%"><img src="/api/p/${encodeURIComponent(S.pid)}/surowy?sciezka=${encodeURIComponent(rel)}" style="max-width:100%;background:#fff" data-duzy></div>`
      : `<div class="ladowanie">${esc(a.opis || 'Plik binarny — nie da się go pokazać jako tekst.')} (${rozmiar(a.rozmiar)})</div>`;
    CM = null; rysujSzczegoly(); return;
  }
  CM = utworzEdytor($('#edytor'), d.tresc, a.jezyk, !!a.zamaskowany);
  CM.naZmiane(() => rysujPasekPliku());
  let t = null;
  CM.naKursor(() => { clearTimeout(t); t = setTimeout(() => { if (!S.blokadaKursora) wybierzLinie(CM.linia(), false); }, 120); });
  if (linia) wybierzLinie(linia, true); else rysujSzczegoly();
  rysujOkruszki(linia || 1);
  if (S.panelZakl !== 'szczegoly') rysujPodglad();
}

function rysujPasekPliku() {
  const p = S.plik; if (!p) return;
  const zmienione = CM && !CM.czyste();
  const mi = modulInfo(p.sciezka);
  const pop = mi && mi.grupa.moduly[mi.i - 1], nast = mi && mi.grupa.moduly[mi.i + 1];
  $('#pasekPliku').innerHTML = `
    ${pop ? `<a class="btn maly ikona" href="${linkPliku(pop.plik)}" title="Poprzednia część: ${esc(pop.plik)}">◀</a>` : ''}
    ${nast ? `<a class="btn maly ikona" href="${linkPliku(nast.plik)}" title="Następna część: ${esc(nast.plik)}">▶</a>` : ''}
    <span class="nazwa" title="${esc(p.sciezka)}">${esc(p.sciezka)}${zmienione ? ' <span class="uwaga">●</span>' : ''}${p.zmieniony ? ' <span class="pigulka p-start">zmieniony</span>' : ''}</span>
    ${p.analiza.zamaskowany ? `<button class="btn maly czerwony" id="pokazSekret">Pokaż sekret</button>` : ''}
    <button class="btn maly ${zmienione ? 'pri' : ''}" id="zapiszBtn" ${zmienione ? '' : 'disabled'} title="Ctrl+S">💾 Zapisz</button>
    <button class="btn maly" id="menuPliku" title="Więcej">⋯</button>`;
  $('#zapiszBtn').onclick = zapiszPlik;
  $('#menuPliku').onclick = menuPliku;
  const ps = $('#pokazSekret'); if (ps) ps.onclick = async () => {
    if (!confirm('Pokazać treść sekretu na ekranie?')) return;
    const d = await api(`/api/p/${encodeURIComponent(S.pid)}/plik?sciezka=${encodeURIComponent(p.sciezka)}&pokaz=1`);
    Object.assign(S.plik, d); CM = utworzEdytor($('#edytor'), d.tresc, d.analiza.jezyk, false); rysujPasekPliku();
  };
}

function menuPliku() {
  const p = S.plik;
  const o = okno(p.sciezka, `<div class="kolumna">
    <button class="btn" data-a="roznica">Pokaż różnice względem oryginału</button>
    <button class="btn" data-a="historia">Historia zapisów (${p.historia.length})</button>
    <button class="btn" data-a="przywroc">Przywróć oryginalną treść pliku</button>
    <button class="btn" data-a="szukaj">Szukaj w pliku (Ctrl+F)</button>
    <button class="btn" data-a="nowy">Nowy plik w projekcie…</button>
    <button class="btn czerwony" data-a="usun">Usuń ten plik z kopii roboczej</button></div>`);
  o.onclick = async e => {
    const a = e.target.closest('[data-a]')?.dataset.a; if (!a) return;
    o.zamknij();
    try {
      if (a === 'roznica') pokazRoznice(p.sciezka);
      if (a === 'historia') pokazHistorie();
      if (a === 'szukaj' && CM?.cm) CM.cm.execCommand('findPersistent');
      if (a === 'przywroc' && confirm('Przywrócić oryginał? Obecna treść trafi do historii.')) { const r = await api(`/api/p/${encodeURIComponent(S.pid)}/przywroc`, {method: 'POST', body: {sciezka: p.sciezka}}); poZapisie(r, 'Przywrócono oryginał'); }
      if (a === 'nowy') { const n = prompt('Ścieżka nowego pliku (np. front/21_moje.js):'); if (n) { await api(`/api/p/${encodeURIComponent(S.pid)}/nowy-plik`, {method: 'POST', body: {sciezka: n}}); S.spis = null; await spis(); location.hash = linkPliku(n); } }
      if (a === 'usun' && confirm('Usunąć ' + p.sciezka + ' z kopii roboczej? (kopia trafi do historii)')) { await api(`/api/p/${encodeURIComponent(S.pid)}/usun-plik`, {method: 'POST', body: {sciezka: p.sciezka}}); S.spis = null; S.plik = null; location.hash = '#/p/' + encodeURIComponent(S.pid) + '/plik'; }
    } catch (e2) { blad(e2); }
  };
}

async function pokazHistorie() {
  const p = S.plik;
  const o = okno('Historia: ' + p.sciezka, p.historia.length ? p.historia.map(h => `<div class="ostrz"><span class="ik">🕘</span><div style="flex:1">${czas(h.t)}</div><button class="btn maly" data-wpis="${esc(h.wpis)}">Przywróć tę wersję</button></div>`).join('')
    : '<p class="szary">Jeszcze nic nie zapisywałeś w tym pliku.</p>');
  o.onclick = async e => {
    const b = e.target.closest('[data-wpis]'); if (!b) return;
    try { const r = await api(`/api/p/${encodeURIComponent(S.pid)}/przywroc`, {method: 'POST', body: {sciezka: p.sciezka, wpis: b.dataset.wpis}}); o.zamknij(); poZapisie(r, 'Przywrócono wersję z historii'); } catch (e2) { blad(e2); }
  };
}

function htmlRoznicy(t) {
  if (!t) return '<span class="szary">Brak różnic.</span>';
  return t.split('\n').map(l => `<span class="${l.startsWith('+++') || l.startsWith('---') || l.startsWith('@@') ? 'd-glowa' : l.startsWith('+') ? 'd-plus' : l.startsWith('-') ? 'd-minus' : ''}">${esc(l) || ' '}</span>`).join('');
}
async function pokazRoznice(rel) {
  const d = await api(`/api/p/${encodeURIComponent(S.pid)}/roznica?sciezka=${encodeURIComponent(rel)}`);
  okno('Różnice: ' + rel, `<p class="szary maly">Na czerwono — co było w oryginale, na zielono — co jest teraz.</p><div class="diff">${htmlRoznicy(d.roznica)}</div>`);
}

async function zapiszPlik() {
  if (!S.plik || !CM) return;
  try {
    const r = await api(`/api/p/${encodeURIComponent(S.pid)}/plik`, {method: 'POST', body: {sciezka: S.plik.sciezka, tresc: CM.wartosc()}});
    poZapisie(r, 'Zapisano');
  } catch (e) { blad(e); }
}

/* Wspólne po każdej zmianie (zapis pliku, zmiana wartości, edycja bloku): nowa analiza, składnia, podgląd. */
function poZapisie(r, komunikat) {
  const linia = S.wybranyLinia || (CM ? CM.linia() : 1);     // zostań przy elemencie, który właśnie edytujesz
  S.blokadaKursora = true; setTimeout(() => S.blokadaKursora = false, 300);
  S.plik.analiza = r.analiza; S.plik.zmieniony = true;
  if (CM && r.tresc !== undefined && r.tresc !== CM.wartosc()) CM.ustaw(r.tresc);
  if (CM) CM.oznaczCzyste();
  S.spis = null; spis().then(rysujSpisMaly);
  rysujPasekPliku();
  if (r.skladnia && r.skladnia.length) toast('Zapisano, ale: ' + r.skladnia.map(p => `linia ${p.linia}: ${p.tekst}`).join('\n'), 'blad');
  else toast(komunikat + (r.restart ? ' · apka zrestartowana' : ''), 'ok');
  wybierzLinie(r.linia || linia, false);
  odswiezPodglad();
}

/* ---------- okruszki: „gdzie jestem” */
function elementyNaLinii(linia) {
  const a = S.plik?.analiza; if (!a) return {sekcja: null, sciezka: []};
  let sekcja = null; const sciezka = [];
  const chodz = (lista, glebokosc) => {
    for (const e of lista) {
      if (e.rodzaj === 'sekcja') { if (e.od <= linia && glebokosc === 0) sekcja = e; continue; }
      if (e.od <= linia && e.do >= linia && !['importy'].includes(e.rodzaj)) { sciezka.push(e); if (e.dzieci) chodz(e.dzieci, glebokosc + 1); }
    }
  };
  chodz(a.elementy, 0);
  return {sekcja, sciezka};
}
function rysujOkruszki(linia) {
  const el = $('#okruszki'); if (!el || !S.plik) return;
  const mi = modulInfo(S.plik.sciezka);
  const {sekcja, sciezka} = elementyNaLinii(linia);
  const czesci = [];
  if (mi) czesci.push(`<span class="szary">${esc(mi.grupa.tytul.split(' — ')[0])}</span>`);
  czesci.push(`<span class="on mono">${esc(S.plik.sciezka.split('/').pop())}</span>${mi && mi.modul.nr ? ` <span class="pigulka">część ${mi.modul.nr}/${mi.modul.z}</span>` : ''}`);
  if (sekcja) czesci.push(`<a href="#" data-l="${sekcja.od}">§ ${esc(sekcja.nazwa.slice(0, 50))}</a>`);
  sciezka.slice(-3).forEach(e => czesci.push(`<a href="#" class="fn" data-l="${e.od}" data-d="${e.do}">${IKONY[e.rodzaj] || ''} ${esc(e.nazwa.slice(0, 60))}</a>`));
  czesci.push(`<span class="slaby">linia ${linia}</span>`);
  el.innerHTML = czesci.join('<span class="sep">›</span>');
  el.onclick = e => { const a = e.target.closest('[data-l]'); if (!a) return; e.preventDefault(); wybierzZakres(+a.dataset.l, +(a.dataset.d || a.dataset.l)); };
  el.scrollLeft = el.scrollWidth;
}

/* ---------- wybór fragmentu */
function wybierzLinie(linia, przewin) {
  const {sciezka} = elementyNaLinii(linia);
  const e = sciezka[sciezka.length - 1] || null;
  if (przewin && CM) { S.blokadaKursora = true; CM.kursor(linia); setTimeout(() => S.blokadaKursora = false, 200); }
  rysujOkruszki(linia);
  ustawWybrany(e, linia);
}
function wybierzZakres(od, do_) {
  if (CM) { S.blokadaKursora = true; CM.idz(od, do_); setTimeout(() => S.blokadaKursora = false, 250); }
  rysujOkruszki(od);
  const {sciezka} = elementyNaLinii(od);
  ustawWybrany(sciezka.filter(e => e.od === od).pop() || sciezka[sciezka.length - 1] || null, od);
}
function ustawWybrany(e, linia) {
  S.wybranyLinia = e ? e.od : linia;
  znaczniki.forEach(f => f()); znaczniki = [];
  if (e && CM) znaczniki.push(CM.podswietl(e.od, e.do, 'zakres-tlo'));
  S.wybrany = e; S.liniaKursora = linia;
  $$('#spisMaly .spis-el').forEach(x => x.classList.toggle('on', !!e && x.dataset.idz === S.plik.sciezka && +x.dataset.linia === e.od));
  rysujSzczegoly();
}

/* ---------- panel „Szczegóły”: po ludzku + pola zmian */
async function rysujSzczegoly() {
  const el = $('#panelSzczegoly'); if (!el || !S.plik) return;
  const a = S.plik.analiza, e = S.wybrany, linia = S.liniaKursora || 1;
  const pj = await pojecia();
  const kart = klucze => (klucze || []).filter(k => pj[k]).map(k => `<details class="pojecie"><summary>${esc(pj[k].tytul)}</summary><div>${esc(pj[k].po_ludzku)}<div class="przyklad"><b>Przykład:</b> ${esc(pj[k].przyklad)}</div></div></details>`).join('');
  const podp = (a.linie_opis || {})[linia] || [];
  const notatki = (S.plik.notatki || []).filter(n => n.od <= (e ? e.do : linia) && n.do >= (e ? e.od : linia));
  let h = '';
  if (!e) {
    h += `<div class="sekcja-p"><h4>Ten plik</h4><div class="el-tytul"><span class="nz">${esc(S.plik.sciezka)}</span></div>
      <div class="opis" style="margin-top:6px">${md(a.opis || 'Brak opisu w nagłówku pliku.')}</div>
      <div class="szary maly" style="margin-top:6px">${esc(a.jezyk || '')} · ${a.linie} linii · ${rozmiar(a.rozmiar)} · ${a.elementy.length} części</div>
      ${a.sekret && a.sekret.length ? `<p class="blad">⚠ Możliwy sekret: ${esc(a.sekret.join('; '))}</p>` : ''}
      ${a.bledy && a.bledy.length ? a.bledy.map(b => `<p class="blad">⛔ ${esc(b.tekst)} (linia ${b.linia})</p>`).join('') : ''}</div>`;
    h += `<div class="sekcja-p"><p class="szary maly">Kliknij funkcję w spisie albo postaw kursor w kodzie — tu pojawi się wyjaśnienie, pojęcia z przykładami i pola do zmiany wartości.</p></div>`;
  } else {
    const sz = e.szczegoly || {};
    h += `<div class="sekcja-p"><div class="el-tytul">${ik(e.rodzaj)}<span class="nz">${esc(e.nazwa)}</span><span class="pigulka">${esc(RODZAJ[e.rodzaj] || e.rodzaj)}</span>
      <a href="#" class="maly" id="zaznaczEl">linie ${e.od}${e.do !== e.od ? '–' + e.do : ''}</a></div>
      <div class="opis" style="margin-top:8px">${md(e.opis || 'Brak opisu w kodzie. Kliknij „Wyjaśnij (AI)” albo dodaj własną notatkę.')}</div>
      ${e.opis_auto ? '<div class="slaby maly" style="margin-top:4px">(opis złożony automatycznie z tego, co robią linie w środku)</div>' : ''}
      ${sz.w_skrocie && !(e.opis || '').includes(sz.w_skrocie) ? `<div class="opis szary" style="margin-top:6px"><b>W skrócie (z kodu):</b> ${esc(sz.w_skrocie)}</div>` : ''}
      ${sz.podpis ? `<div class="mono maly szary" style="margin-top:6px;word-break:break-all">${esc(sz.podpis)}</div>` : ''}
      ${(sz.trasy || []).map(t => `<div style="margin-top:8px"><span class="pigulka p-frontend">${esc(t.metody.join('/'))}</span> <code>${esc(t.sciezka)}</code>
        ${t.metody.includes('GET') && !t.sciezka.includes('<') ? ` <a href="/podglad/${encodeURIComponent(S.pid)}/robocza${esc(t.sciezka)}" target="_blank" class="maly">otwórz ↗</a>` : ''}</div>`).join('')}
      <div id="uzyciaTrasy"></div>
      ${kart(e.pojecia)}</div>`;
    h += htmlPolEdycji(e);
    if (sz.wola && sz.wola.length) h += `<div class="sekcja-p"><h4>Woła inne funkcje</h4><div class="chipy">${sz.wola.slice(0, 40).map(n => `<a data-szukaj="${esc(n)}">${esc(n)}</a>`).join('')}</div></div>`;
    const glob = (sz.globalne || []).filter(n => !(sz.wola || []).includes(n));
    if (glob.length) h += `<div class="sekcja-p"><h4>Korzysta ze wspólnych nazw</h4><p class="slaby maly" style="margin:0 0 4px">Zmienne/funkcje zdefiniowane gdzie indziej (np. w innej części). Kliknij — pokażę skąd są.</p><div class="chipy">${glob.slice(0, 40).map(n => `<a data-szukaj="${esc(n)}">${esc(n)}</a>`).join('')}</div></div>`;
    if (['funkcja', 'trasa', 'klasa', 'stała', 'zmienna', 'metoda'].includes(e.rodzaj) || (e.rodzaj === 'reguła')) h += `<div class="sekcja-p"><button class="btn maly" data-szukaj="${esc(e.rodzaj === 'reguła' ? (e.nazwa.match(/\.[\w-]+/) || [e.nazwa])[0] : e.nazwa)}">🔎 Gdzie jeszcze występuje</button></div>`;
  }
  if (podp.length) h += `<div class="sekcja-p"><h4>Linia ${linia}</h4><ul class="podp">${podp.map(p => `<li>${esc(p)}</li>`).join('')}</ul></div>`;
  h += `<div class="sekcja-p"><h4>Twoje notatki</h4>${notatki.map(n => `<div class="notatka"><b>linie ${n.od}–${n.do}:</b> ${esc(n.tekst)} <a href="#" data-usun-not="${esc(n.id)}" class="maly">usuń</a></div>`).join('') || '<span class="slaby maly">Brak. Zaznacz linie w kodzie i dodaj własne wyjaśnienie.</span>'}
    <div class="rzad" style="margin-top:8px"><button class="btn maly" id="dodajNotatke">📝 Notatka do zaznaczenia</button>
    <button class="btn maly" id="wyjasnijAI" title="${esc(S.info?.ai ? 'Model: ' + S.info.model : S.info?.ai_powod || '')}">🤖 Wyjaśnij (AI)</button></div><div id="aiOdp"></div></div>`;
  el.innerHTML = h;
  podepnijSzczegoly(e);
}

function htmlPolEdycji(e) {
  const sz = e.szczegoly || {};
  let h = '';
  if (sz.edycja) {
    const ed = sz.edycja, typ = ed.typ;
    const surowa = ed.stare.replace(/^['"]|['"]$/g, '');
    h += `<div class="sekcja-p"><h4>Zmień wartość</h4><div class="pole"><label>${esc(e.nazwa)}</label><div class="ludzko">teraz: <code>${esc(ed.stare)}</code></div><div class="wejscie">
      ${typ === 'kolor' ? `<input type="color" value="${esc(surowa.length === 4 ? '#' + [...surowa.slice(1)].map(c => c + c).join('') : surowa.slice(0, 7))}" data-kolor-dla="wart">` : ''}
      ${typ === 'przełącznik' ? `<select id="wart"><option ${/^(True|true)$/.test(ed.stare) ? 'selected' : ''}>${ed.stare.match(/^[A-Z]/) ? 'True' : 'true'}</option><option ${/^(False|false)$/.test(ed.stare) ? 'selected' : ''}>${ed.stare.match(/^[A-Z]/) ? 'False' : 'false'}</option></select>`
        : `<input type="${typ === 'liczba' ? 'number' : 'text'}" step="any" id="wart" value="${esc(typ === 'napis' || typ === 'kolor' ? surowa : ed.stare)}">`}
      <button class="btn maly pri" id="zmienWart">Zmień</button></div></div></div>`;
  }
  if (e.rodzaj === 'reguła' && sz.deklaracje && sz.deklaracje.length) {
    h += `<div class="sekcja-p"><h4>Wygląd — zmień wartości</h4>
      <p class="slaby maly" style="margin:0 0 4px">Przesuwaj / wpisuj — podgląd zmienia się od razu, zapis po „Enter” albo zmianie pola.</p>
      <div class="rzad"><button class="btn maly" id="pokazNaPodgladzie">🎯 Pokaż na podglądzie</button><span class="slaby maly" id="ileZnal"></span></div>
      ${sz.deklaracje.map((d, i) => {
        const kol = (d.typ === 'kolor') ? d.wartosc.replace('!important', '').trim() : null;
        return `<div class="pole"><label>${esc(d.prop)}</label><div class="ludzko">${esc(d.opis)}</div><div class="wejscie">
          ${kol ? `<input type="color" value="${esc(kol.length === 4 ? '#' + [...kol.slice(1)].map(c => c + c).join('') : kol.slice(0, 7))}" data-kolor-dla="dekl${i}">` : ''}
          <input type="text" id="dekl${i}" data-i="${i}" value="${esc(d.wartosc)}" class="dekl"></div></div>`;
      }).join('')}</div>`;
  }
  if (e.od && e.do && e.do - e.od < 400 && !S.plik.analiza.zamaskowany) h += `<div class="sekcja-p"><button class="btn maly" id="edytujBlok">✏ Edytuj tylko ten fragment (${e.do - e.od + 1} linii)</button></div>`;
  return h;
}

function podepnijSzczegoly(e) {
  const pid = encodeURIComponent(S.pid), rel = S.plik.sciezka;
  const el = $('#panelSzczegoly');
  el.onclick = async ev => {
    const s = ev.target.closest('[data-szukaj]'); if (s) { ev.preventDefault(); location.hash = `#/p/${pid}/szukaj?q=${encodeURIComponent(s.dataset.szukaj)}`; return; }
    const u = ev.target.closest('[data-usun-not]'); if (u) { ev.preventDefault(); await api(`/api/p/${pid}/notatka`, {method: 'POST', body: {id: u.dataset.usunNot, plik: rel, od: 1, tekst: ''}}); S.plik.notatki = S.plik.notatki.filter(n => n.id !== u.dataset.usunNot); rysujSzczegoly(); }
    const lk = ev.target.closest('[data-idz-l]'); if (lk) { ev.preventDefault(); location.hash = linkPliku(lk.dataset.idzP, lk.dataset.idzL); }
  };
  const ze = $('#zaznaczEl'); if (ze) ze.onclick = ev => { ev.preventDefault(); wybierzZakres(e.od, e.do); if (TELEFON()) ustawKolumne('kod'); };
  $$('[data-kolor-dla]', el).forEach(c => {
    const cel = $('#' + c.dataset.kolorDla, el);
    c.oninput = () => { cel.value = c.value; cel.dispatchEvent(new Event('input')); };
    c.onchange = () => cel.dispatchEvent(new Event('change'));
  });
  const zw = $('#zmienWart');
  if (zw) zw.onclick = async () => {
    const ed = e.szczegoly.edycja; let nowe = $('#wart').value;
    if (ed.typ === 'napis' || ed.typ === 'kolor') { const q = ed.stare[0]; nowe = q + nowe.replaceAll('\\', '\\\\').replaceAll(q, '\\' + q) + q; }
    if (ed.typ === 'liczba' && !/^-?\d+(\.\d+)?$/.test(nowe)) { toast('To nie jest liczba', 'blad'); return; }
    try { const r = await api(`/api/p/${pid}/wartosc`, {method: 'POST', body: {sciezka: rel, od: e.od, do: e.do, stare: ed.stare, nowe, kotwica: ed.kotwica}}); poZapisie(r, `${e.nazwa} = ${nowe}`); } catch (er) { blad(er); }
  };
  $$('.dekl', el).forEach(inp => {
    const d = e.szczegoly.deklaracje[+inp.dataset.i];
    inp.oninput = () => podgladZywy(e, d.prop, inp.value);
    inp.onkeydown = ev => { if (ev.key === 'Enter') inp.dispatchEvent(new Event('change')); };
    inp.onchange = async () => {
      if (inp.value === d.wartosc) return;
      try { const r = await api(`/api/p/${pid}/wartosc`, {method: 'POST', body: {sciezka: rel, od: d.linia, do: d.linia, stare: d.wartosc, nowe: inp.value, kotwica: d.prop}}); d.wartosc = inp.value; poZapisie(r, `${d.prop}: ${inp.value}`); }
      catch (er) { blad(er); }
    };
  });
  const pp = $('#pokazNaPodgladzie'); if (pp) pp.onclick = () => podswietlNaPodgladzie(e);
  const eb = $('#edytujBlok'); if (eb) eb.onclick = () => edytujBlok(e);
  $('#dodajNotatke').onclick = async () => {
    const [od, do_] = CM ? CM.zaznaczenie() : [e?.od || 1, e?.do || 1];
    const z = (od === do_ && e) ? [e.od, e.do] : [od, do_];
    const t = prompt(`Twoje wyjaśnienie dla linii ${z[0]}–${z[1]}:`); if (!t) return;
    const r = await api(`/api/p/${pid}/notatka`, {method: 'POST', body: {plik: rel, od: z[0], do: z[1], tekst: t}});
    S.plik.notatki.push({id: r.id, plik: rel, od: z[0], do: z[1], tekst: t}); rysujSzczegoly();
  };
  $('#wyjasnijAI').onclick = async () => {
    let [od, do_] = CM ? CM.zaznaczenie() : [1, 1];
    if (od === do_ && e) [od, do_] = [e.od, e.do];
    const box = $('#aiOdp'); box.innerHTML = `<p class="szary maly">Pytam AI o linie ${od}–${do_}…</p>`;
    try { const r = await api(`/api/p/${pid}/ai`, {method: 'POST', body: {sciezka: rel, od, do: do_}}); box.innerHTML = `<div class="ai-odp" style="margin-top:8px">${md(r.tekst)}</div><p class="slaby maly">${esc(r.model)}${r.z_pamieci ? ' · z pamięci (bez kosztu)' : ''}</p>`; }
    catch (er) { box.innerHTML = `<p class="blad maly">${esc(er.message)}</p>`; }
  };
  if (e && e.rodzaj === 'trasa') pokazUzyciaTrasy(e);
}

async function pokazUzyciaTrasy(e) {
  if (!S.apiMapa) S.apiMapa = await api(`/api/p/${encodeURIComponent(S.pid)}/api`);
  const t = S.apiMapa.trasy.find(x => x.plik === S.plik.sciezka && x.funkcja === e.nazwa);
  const box = $('#uzyciaTrasy'); if (!box || !t) return;
  box.innerHTML = `<div style="margin-top:8px"><h4 style="margin:0 0 4px;font-size:11.5px;color:var(--slaby);text-transform:uppercase">Kto woła ten adres</h4>${t.uzywane_przez.length ? t.uzywane_przez.map(u =>
    `<div class="maly"><a href="#" data-idz-p="${esc(u.plik)}" data-idz-l="${u.linia}">${esc(u.plik)}:${u.linia}</a> ${u.funkcja ? `<span class="slaby">w funkcji</span> <code>${esc(u.funkcja)}</code>` : ''}</div>`).join('')
    : '<span class="slaby maly">Nie znalazłem w JS — może woła go inny program albo adres jest składany dynamicznie.</span>'}</div>`;
}

function edytujBlok(e) {
  const linie = CM.wartosc().split('\n');
  const stary = linie.slice(e.od - 1, e.do).join('\n');
  const o = okno(`Edycja: ${e.nazwa} (linie ${e.od}–${e.do})`, `<p class="szary maly">Zmieniasz tylko ten fragment. Reszta pliku zostaje bez zmian.</p><div id="miniEdytor" style="height:55vh;border:1px solid var(--linia);border-radius:8px;overflow:hidden"></div>`,
    `<button class="btn" data-zamknij>Anuluj</button><button class="btn pri" id="zapiszBlokBtn">💾 Zapisz fragment</button>`);
  const mini = utworzEdytor($('#miniEdytor', o), stary, S.plik.analiza.jezyk, false);
  if (mini.cm) { mini.cm.setSize('100%', '100%'); mini.cm.setOption('firstLineNumber', e.od); setTimeout(() => mini.cm.refresh(), 50); }
  $('#zapiszBlokBtn', o).onclick = async () => {
    try { const r = await api(`/api/p/${encodeURIComponent(S.pid)}/blok`, {method: 'POST', body: {sciezka: S.plik.sciezka, od: e.od, do: e.do, stary, nowy: mini.wartosc()}}); o.zamknij(); poZapisie(Object.assign(r, {linia: e.od}), 'Zapisano fragment'); }
    catch (er) { blad(er); }
  };
}

/* ---------- podgląd na żywo */
function ramkaPodgladu() { return $('#podgladIframe'); }
async function rysujPodglad() {
  const el = $('#panelPodglad'); if (!el || !S.pid) return;
  if (!S.konf) { try { S.konf = await api(`/api/p/${encodeURIComponent(S.pid)}/uruchom/konf`); } catch (e) { blad(e); return; } }
  const k = S.konf, st = k.stan[S.podglad.wersja] || {};
  const trasy = (k.konf.trasy || ['/']);
  if (!trasy.includes(S.podglad.trasa)) S.podglad.trasa = trasy[0];
  el.innerHTML = `<div class="kol-glowa podglad-pasek">
      <select id="pgWersja" title="Która wersja"><option value="robocza">Twoja (robocza)</option><option value="oryginal">Oryginał</option></select>
      <select id="pgRozmiar"><option value="telefon">📱 Telefon</option><option value="pc">🖥 PC</option></select>
      <select id="pgTrasa" style="max-width:150px">${trasy.map(t => `<option>${esc(t)}</option>`).join('')}</select>
      <button class="btn ikona maly" id="pgOdswiez" title="Odśwież">⟳</button>
      ${st.dziala ? `<button class="btn maly${S.nagr ? ' czerwony' : ''}" id="pgNagraj" title="Kliknij w podglądzie to, co test ma klikać sam — np. wybór profilu">${S.nagr ? `■ Zakończ (${S.nagr.length})` : '⏺ Nagraj kroki'}</button>` : ''}
      ${st.dziala ? `<button class="btn maly czerwony" id="pgStop">■ Stop</button>` : `<button class="btn maly zielony" id="pgStart">▶ Uruchom</button>`}
      ${st.dziala ? `<a class="btn ikona maly" target="_blank" href="/podglad/${encodeURIComponent(S.pid)}/${S.podglad.wersja}/${S.podglad.trasa.replace(/^\//, '')}" title="Otwórz w nowej karcie">↗</a>` : ''}
    </div>
    <div class="podglad-ramka" id="pgRamka">${st.dziala ? `<iframe id="podgladIframe" title="Podgląd aplikacji"></iframe>`
      : `<div class="podglad-info"><div><p>Apka nie działa.</p><p class="maly">„Uruchom” startuje ją na boku (inny port, pusty katalog danych — prawdziwe dane bezpieczne). Ustawienia: zakładka <a href="#/p/${encodeURIComponent(S.pid)}/testy">Testy</a>.</p></div></div>`}</div>
    <div class="slaby maly" style="padding:6px 10px">Po zapisie podgląd odświeża się sam; po zmianie pliku .py apka restartuje się automatycznie.</div>`;
  $('#pgWersja').value = S.podglad.wersja; $('#pgRozmiar').value = S.podglad.rozmiar; $('#pgTrasa').value = S.podglad.trasa;
  $('#pgWersja').onchange = ev => { S.podglad.wersja = ev.target.value; rysujPodglad(); };
  $('#pgRozmiar').onchange = ev => { S.podglad.rozmiar = ev.target.value; skalujPodglad(); };
  $('#pgTrasa').onchange = ev => { S.podglad.trasa = ev.target.value; zaladujRamke(); };
  $('#pgOdswiez').onclick = () => zaladujRamke();
  const ng = $('#pgNagraj'); if (ng) ng.onclick = przelaczNagrywanie;
  const sb = $('#pgStart'); if (sb) sb.onclick = async () => {
    sb.disabled = true; sb.textContent = 'Startuję…';
    try { await api(`/api/p/${encodeURIComponent(S.pid)}/uruchom/start`, {method: 'POST', body: {wersja: S.podglad.wersja}}); S.konf = null; rysujPodglad(); } catch (e) { blad(e); sb.disabled = false; sb.textContent = '▶ Uruchom'; }
  };
  const sp = $('#pgStop'); if (sp) sp.onclick = async () => { await api(`/api/p/${encodeURIComponent(S.pid)}/uruchom/stop`, {method: 'POST', body: {wersja: S.podglad.wersja}}); S.konf = null; rysujPodglad(); };
  if (st.dziala) { zaladujRamke(); skalujPodglad(); }
}
/* ---------- nagrywanie kroków: klikasz w podglądzie, Lupa zapamiętuje to dla testów (np. wybór profilu, zamknięcie okienka) */
function selektorDla(el) {
  const cel = el.closest('button,a,[role=button],[onclick],label,summary,select,input,[data-pp],[tabindex]') || el;
  const tag = cel.tagName.toLowerCase();
  const esc_ = s => (window.CSS && CSS.escape) ? CSS.escape(s) : s;
  const cyt = s => '"' + s.replace(/\\/g, '\\\\').replace(/"/g, '\\"') + '"';
  if (cel.id && !/\d{5,}/.test(cel.id)) return '#' + esc_(cel.id);
  for (const a of cel.attributes)
    if (a.name.startsWith('data-') && a.value.length <= 40 && !/^\d{5,}$/.test(a.value)) return a.value ? `${tag}[${a.name}=${cyt(a.value)}]` : `${tag}[${a.name}]`;
  const al = cel.getAttribute('aria-label') || cel.getAttribute('title');
  if (al && al.length <= 40) return `${tag}[${cel.getAttribute('aria-label') ? 'aria-label' : 'title'}=${cyt(al)}]`;
  const t = (cel.innerText || cel.value || '').trim().replace(/\s+/g, ' ');
  if (t && t.length <= 40) return `${tag}:has-text(${cyt(t)})`;
  const kl = [...cel.classList].filter(c => !/^(on|active|open|hover|focus|lupa-)/.test(c)).slice(0, 2);
  return tag + kl.map(c => '.' + esc_(c)).join('');
}
function podepnijNagrywanie() {
  const d = dokPodgladu(); if (!d || !S.nagr || d.__lupaNagr) return;
  d.__lupaNagr = true;
  d.addEventListener('click', ev => {
    if (!S.nagr) return;
    const sel = selektorDla(ev.target);
    if (S.nagr[S.nagr.length - 1] !== sel) S.nagr.push(sel);
    const b = $('#pgNagraj'); if (b) b.textContent = `■ Zakończ (${S.nagr.length})`;
  }, true);
}
function przelaczNagrywanie() {
  if (!S.nagr) {
    if (!dokPodgladu()) { toast('Najpierw uruchom apkę w podglądzie'); return; }
    S.nagr = []; podepnijNagrywanie();
    $('#pgNagraj').textContent = '■ Zakończ (0)'; $('#pgNagraj').classList.add('czerwony');
    toast('Nagrywam: klikaj w podglądzie to, co test ma kliknąć sam (np. wybór profilu). Potem „Zakończ”.');
    return;
  }
  const kroki = S.nagr; S.nagr = null;
  $('#pgNagraj').textContent = '⏺ Nagraj kroki'; $('#pgNagraj').classList.remove('czerwony');
  if (!kroki.length) { toast('Nic nie kliknięto'); return; }
  const stare = (S.konf.konf.klikaj || []);
  const o = okno('Kroki przed testem', `<p class="szary maly">Przed każdym zrzutem test kliknie te elementy — <b>tylko jeśli są widoczne</b>, więc nie przeszkadzają, gdy okienka nie ma. Odznacz zbędne.</p>
    ${kroki.map((k, i) => `<label class="rzad maly" style="flex-wrap:nowrap;padding:3px 0"><input type="checkbox" data-krok="${i}" checked><span class="mono">${esc(k)}</span></label>`).join('')}
    ${stare.length ? `<label class="rzad maly" style="margin-top:10px"><input type="checkbox" id="zachowajStare" checked> zachowaj też wcześniejsze (${stare.length}): <span class="mono slaby">${esc(stare.join(', ')).slice(0, 120)}</span></label>` : ''}`,
    `<button class="btn" data-zamknij>Anuluj</button><button class="btn pri" id="zapiszKroki">Zapisz dla testów</button>`);
  $('#zapiszKroki', o).onclick = async () => {
    const wybrane = $$('[data-krok]:checked', o).map(x => kroki[+x.dataset.krok]);
    const zach = $('#zachowajStare', o);
    const klikaj = [...new Set([...(zach && zach.checked ? stare : []), ...wybrane])];
    try {
      await api(`/api/p/${encodeURIComponent(S.pid)}/uruchom/konf`, {method: 'POST', body: {konf: {...S.konf.konf, klikaj}}});
      o.zamknij(); S.konf = null; toast(`Zapisane — test kliknie: ${klikaj.join(', ')}`, 'ok');
    } catch (e) { blad(e); }
  };
}
function zaladujRamke() {
  const f = ramkaPodgladu(); if (!f) return;
  const t = S.podglad.trasa; const [sciezka, hash] = t.includes('#') ? [t.split('#')[0], '#' + t.split('#').slice(1).join('#')] : [t, ''];
  f.onload = () => podepnijNagrywanie();             // po przeładowaniu strony nagrywanie działa dalej
  f.src = `/podglad/${encodeURIComponent(S.pid)}/${S.podglad.wersja}${sciezka.startsWith('/') ? sciezka : '/' + sciezka}${hash}`;
}
function skalujPodglad() {
  const r = $('#pgRamka'), f = ramkaPodgladu(); if (!r || !f) return;
  const pc = S.podglad.rozmiar === 'pc', oba = S.panelZakl === 'oba';
  const [w, h] = pc ? [1366, 900] : [390, 844];
  // Telefon w całości (dopasowany do wysokości) — chyba że tryb „Oba”: wtedy pełna szerokość, a ekran apki przewija się w środku
  const sk = Math.min(1, (r.clientWidth - 2) / w, pc || oba ? 1 : (r.clientHeight - 2) / h);
  f.style.width = w + 'px'; f.style.height = (pc || oba ? Math.max(oba && !pc ? 360 : h, (r.clientHeight - 2) / sk) : h) + 'px';
  f.style.transform = `scale(${sk})`; f.style.left = Math.max(0, (r.clientWidth - w * sk) / 2) + 'px';
}
addEventListener('resize', () => skalujPodglad());
function odswiezPodglad() {
  const f = ramkaPodgladu(); if (!f) return;
  try { f.contentWindow.location.reload(); } catch (e) { zaladujRamke(); }
}
function dokPodgladu() { try { return ramkaPodgladu()?.contentDocument || null; } catch (e) { return null; } }
function podgladZywy(e, prop, wartosc) {           /* zmiana CSS widoczna od razu, jeszcze przed zapisem */
  const d = dokPodgladu(); if (!d) return;
  let st = d.getElementById('lupa-zywo'); if (!st) { st = d.createElement('style'); st.id = 'lupa-zywo'; (d.head || d.documentElement).appendChild(st); }
  const war = e.szczegoly.warunek;
  const regula = `${e.szczegoly.selektor}{${prop}:${wartosc.replace(/!important/g, '')} !important}`;
  st.textContent = war ? war.split(' › ').reduceRight((acc, w) => `${w}{${acc}}`, regula) : regula;
}
function podswietlNaPodgladzie(e) {
  const d = dokPodgladu();
  if (!d) { ustawZakladkePanelu(S.panelZakl === 'oba' ? 'oba' : 'podglad'); toast('Najpierw uruchom apkę w podglądzie'); return; }
  d.querySelectorAll('.lupa-celownik').forEach(x => x.classList.remove('lupa-celownik'));
  if (!d.getElementById('lupa-celownik-styl')) { const s = d.createElement('style'); s.id = 'lupa-celownik-styl'; s.textContent = '.lupa-celownik{outline:3px solid #ff3b6b!important;outline-offset:2px!important;box-shadow:0 0 0 9999px #0003!important}'; d.head.appendChild(s); }
  let sel = e.szczegoly.selektor, wyn = [];
  const proba = s => { try { return [...d.querySelectorAll(s)]; } catch (er) { return null; } };
  wyn = proba(sel) || proba(sel.replace(/::?(before|after|placeholder|selection|marker|-webkit-[\w-]+)/g, '').replace(/:(hover|focus|active|focus-visible|focus-within|visited)/g, '')) || [];
  if (!wyn.length) { const bez = sel.replace(/:(hover|focus|active|focus-visible|focus-within|visited)/g, '').replace(/::?(before|after)/g, ''); wyn = proba(bez) || []; }
  wyn.slice(0, 200).forEach(x => x.classList.add('lupa-celownik'));
  if (wyn[0]) wyn[0].scrollIntoView({block: 'center'});
  const ile = $('#ileZnal'); if (ile) ile.textContent = wyn.length ? `znaleziono ${wyn.length} na tej podstronie` : 'na tej podstronie nic nie pasuje (może inna zakładka / stan, np. :hover)';
  setTimeout(() => wyn.forEach(x => x.classList.remove('lupa-celownik')), 4000);
  if (!WIDE() && !TELEFON() && S.panelZakl !== 'oba') ustawZakladkePanelu('podglad');
}

/* ================================================================ widok: szukaj + zmienne */
async function widokSzukaj(q) {
  zakladki('szukaj');
  const w = $('#widok'); w.className = '';
  w.innerHTML = `<div class="kolumna"><h1>Szukaj</h1>
    <div class="rzad"><input id="szukajQ" placeholder="nazwa funkcji, zmiennej, klasy CSS (.btn) albo zmiennej CSS (--akcent)" style="flex:1" value="${esc(q || '')}"><button class="btn pri" id="szukajBtn">Szukaj</button>
      <button class="btn" id="pokazZmienne">Wszystkie zmienne i stałe</button></div>
    <div id="szukajWynik"></div></div>`;
  const idz = async () => {
    const v = $('#szukajQ').value.trim(); if (!v) return;
    history.replaceState(null, '', `#/p/${encodeURIComponent(S.pid)}/szukaj?q=${encodeURIComponent(v)}`);
    $('#szukajWynik').innerHTML = '<div class="ladowanie">Szukam…</div>';
    const r = await api(`/api/p/${encodeURIComponent(S.pid)}/szukaj?q=${encodeURIComponent(v)}`);
    $('#szukajWynik').innerHTML = `<h2>Gdzie zdefiniowane (${r.definicje.length})</h2><div class="karta" style="padding:0">${r.definicje.map(d => `
      <div class="wynik-szukania" data-p="${esc(d.plik)}" data-l="${d.linia}">${ik(d.rodzaj)} <b class="mono">${esc(d.plik)}:${d.linia}</b> <span class="pigulka">${esc(RODZAJ[d.rodzaj] || d.rodzaj)}</span><div class="szary maly">${esc(d.opis)}</div></div>`).join('') || '<p class="szary" style="padding:10px">Nie znalazłem definicji (może to nazwa z biblioteki).</p>'}</div>
      <h2 style="margin-top:12px">Gdzie używane (${r.uzycia.length}${r.uzycia.length >= 400 ? '+' : ''})</h2><div class="karta" style="padding:0">${r.uzycia.map(u => `
      <div class="wynik-szukania" data-p="${esc(u.plik)}" data-l="${u.linia}"><span class="mono maly">${esc(u.plik)}:${u.linia}</span><div class="linia-kodu">${esc(u.tekst)}</div></div>`).join('') || '<p class="szary" style="padding:10px">Nigdzie więcej.</p>'}</div>`;
  };
  $('#szukajBtn').onclick = idz; $('#szukajQ').onkeydown = e => { if (e.key === 'Enter') idz(); };
  $('#szukajWynik').onclick = e => { const x = e.target.closest('[data-p]'); if (x) location.hash = linkPliku(x.dataset.p, x.dataset.l); };
  $('#pokazZmienne').onclick = async () => {
    $('#szukajWynik').innerHTML = '<div class="ladowanie">Zbieram zmienne…</div>';
    const {zmienne} = await api(`/api/p/${encodeURIComponent(S.pid)}/zmienne`);
    const rysuj = f => {
      const fl = f.toLowerCase();
      const lst = zmienne.filter(z => !fl || (z.nazwa + ' ' + z.plik + ' ' + z.wartosc + ' ' + z.opis).toLowerCase().includes(fl));
      $('#tabZm').innerHTML = lst.slice(0, 600).map(z => `<tr data-p="${esc(z.plik)}" data-l="${z.linia}" style="cursor:pointer"><td class="mono">${esc(z.nazwa)}</td><td class="mono maly" style="word-break:break-all">${esc(z.wartosc)}</td><td class="maly">${esc(z.opis)}</td><td class="mono maly slaby">${esc(z.plik)}:${z.linia}</td></tr>`).join('')
        + (lst.length > 600 ? `<tr><td colspan="4" class="szary">…i ${lst.length - 600} więcej — zawęź filtrem</td></tr>` : '');
    };
    $('#szukajWynik').innerHTML = `<p class="szary">Zmienne i stałe z poziomu plików (Python, JS, powłoka) oraz zmienne CSS. Stałe (WIELKIMI LITERAMI) to zwykle ustawienia — dobre miejsce na zmiany.</p>
      <input id="filtrZm" placeholder="filtruj…" style="width:100%;margin-bottom:8px"><div style="overflow:auto"><table class="tabela"><thead><tr><th>Nazwa</th><th>Wartość</th><th>Opis</th><th>Gdzie</th></tr></thead><tbody id="tabZm"></tbody></table></div>`;
    $('#filtrZm').oninput = ev => rysuj(ev.target.value); rysuj('');
    $('#tabZm').onclick = ev => { const x = ev.target.closest('[data-p]'); if (x) location.hash = linkPliku(x.dataset.p, x.dataset.l); };
  };
  if (q) idz();
}

/* ================================================================ widok: API (przeglądarka ↔ serwer) */
async function widokApi() {
  zakladki('api');
  const w = $('#widok'); w.className = '';
  w.innerHTML = '<div class="ladowanie">Łączę adresy z funkcjami…</div>';
  S.apiMapa = await api(`/api/p/${encodeURIComponent(S.pid)}/api`);
  const {trasy, wywolania} = S.apiMapa;
  const bez = wywolania.filter(x => !x.trasy.length);
  w.innerHTML = `<div class="kolumna"><h1>API — jak przeglądarka rozmawia z serwerem</h1>
    <p class="szary">Każdy wiersz: adres na serwerze → funkcja, która odpowiada → miejsca w JS, które go wołają. Przykład drogi: klik w przycisk → funkcja JS → <code>api('/api/…')</code> → funkcja Pythona → JSON → JS rysuje wynik.</p>
    <input id="filtrApi" placeholder="filtruj po adresie, funkcji, pliku…">
    <div style="overflow:auto"><table class="tabela"><thead><tr><th>Metoda</th><th>Adres</th><th>Funkcja (serwer)</th><th>Wołane z (przeglądarka)</th></tr></thead><tbody id="tabApi"></tbody></table></div>
    ${bez.length ? `<h2>Wywołania bez znalezionej trasy (${bez.length})</h2><p class="szary maly">Adres składany w kodzie albo obsługiwany przez coś innego — warto sprawdzić, czy to nie literówka.</p>
      <div class="karta" style="padding:0">${bez.map(x => `<div class="wynik-szukania" data-p="${esc(x.plik)}" data-l="${x.linia}"><code>${esc(x.sciezka)}</code> <span class="mono maly slaby">${esc(x.plik)}:${x.linia}</span></div>`).join('')}</div>` : ''}</div>`;
  const rysuj = f => {
    const fl = f.toLowerCase();
    $('#tabApi').innerHTML = trasy.filter(t => !fl || (t.sciezka + t.funkcja + t.plik).toLowerCase().includes(fl)).map(t => `<tr>
      <td><span class="pigulka p-frontend">${esc(t.metody.join('/'))}</span></td><td class="mono">${esc(t.sciezka)}</td>
      <td><a href="${linkPliku(t.plik, t.linia)}" class="mono">${esc(t.funkcja)}</a><div class="slaby maly">${esc(t.plik)}:${t.linia}</div><div class="maly szary">${esc((t.opis || '').slice(0, 140))}</div></td>
      <td>${t.uzywane_przez.length ? t.uzywane_przez.slice(0, 5).map(u => `<div class="maly"><a href="${linkPliku(u.plik, u.linia)}">${esc(u.plik.split('/').pop())}:${u.linia}</a>${u.funkcja ? ' <code>' + esc(u.funkcja) + '</code>' : ''}</div>`).join('') + (t.uzywane_przez.length > 5 ? `<span class="slaby maly">+${t.uzywane_przez.length - 5}</span>` : '') : '<span class="slaby maly">—</span>'}</td></tr>`).join('');
  };
  $('#filtrApi').oninput = e => rysuj(e.target.value); rysuj('');
  w.onclick = e => { const x = e.target.closest('.wynik-szukania[data-p]'); if (x) location.hash = linkPliku(x.dataset.p, x.dataset.l); };
}

/* ================================================================ widok: testy */
let sledzone = null;
async function widokTesty() {
  zakladki('testy');
  const w = $('#widok'); w.className = ''; w.onclick = null;
  w.innerHTML = '<div class="ladowanie">Wczytuję…</div>';
  const pid = encodeURIComponent(S.pid);
  const [k, wyn] = await Promise.all([api(`/api/p/${pid}/uruchom/konf`), api(`/api/p/${pid}/testy/wyniki`)]);
  S.konf = k;
  const c = k.konf, st = k.stan;
  const testyP = k.testy.filter(t => !t.stary);
  w.innerHTML = `<div class="kolumna">
    <h1>Uruchom i przetestuj</h1>
    <p class="szary">Zanim wgrasz Update: uruchom kopię roboczą na boku, przeklikaj w podglądzie, puść <b>test dymny</b> (każda podstrona na PC i telefonie: błędy JS, błędy serwera, zrzuty) albo <b>porównanie z oryginałem</b> (co zmieniło się na ekranie, piksel po pikselu).</p>
    ${!k.playwright ? '<div class="karta uwaga">⚠ Brak Playwright dla Pythona: <code>pip install playwright && python -m playwright install chromium</code> — bez tego działa uruchamianie i podgląd, ale nie testy ze zrzutami.</div>' : ''}
    <div class="siatka" style="grid-template-columns:repeat(auto-fit,minmax(300px,1fr))">
      ${['robocza', 'oryginal'].map(v => `<div class="karta"><h3>${v === 'robocza' ? 'Twoja wersja (robocza)' : 'Oryginał z paczki'}</h3>
        <p>${st[v].dziala ? `<span class="ok">● działa</span> na porcie ${st[v].port} · <a href="/podglad/${pid}/${v}/" target="_blank">otwórz podgląd ↗</a>` : '<span class="slaby">● zatrzymana</span>'}</p>
        <div class="rzad">${st[v].dziala ? `<button class="btn czerwony" data-stop="${v}">■ Zatrzymaj</button>` : `<button class="btn zielony" data-start="${v}">▶ Uruchom</button>`}<button class="btn" data-log="${v}">Dziennik</button></div></div>`).join('')}
    </div>
    <div class="karta"><h3>Testy Playwright</h3>
      <div class="rzad"><button class="btn pri" id="tDymny" ${k.playwright ? '' : 'disabled'}>🧪 Test dymny (robocza)</button>
        <button class="btn" id="tPorownaj" ${k.playwright ? '' : 'disabled'}>🔍 Porównaj z oryginałem</button>
        <label class="rzad maly"><input type="checkbox" id="tPc" checked> PC</label><label class="rzad maly"><input type="checkbox" id="tTel" checked> telefon</label></div>
      <p class="slaby maly">Podstrony do odwiedzenia (jedna w linii) — wykryte z kodu, możesz dopisać/usunąć:</p>
      <textarea id="tTrasy" rows="4">${esc((c.trasy || ['/']).join('\n'))}</textarea>
    </div>
    <div class="karta" id="konsolaKarta" style="display:none"><h3 id="konsolaTytul">Zadanie</h3><div class="konsola" id="konsola"></div><div id="wynikZadania"></div></div>
    ${testyP.length ? `<div class="karta"><h3>Testy z paczki (${testyP.length})</h3>
      <p class="slaby maly">Testy, które były już w paczce. Lupa uruchamia kopię roboczą i ustawia <code>PORT</code> / <code>BASE_URL</code>. Werdykt: kod wyjścia + „WYNIK: OK/BŁĄD” + błędy strony (PAGEERR).</p>
      <div class="rzad"><input id="filtrTestow" placeholder="filtruj (np. allviews, pytest, 750)…" style="flex:1"><button class="btn" id="uruchomTesty">▶ Uruchom zaznaczone</button></div>
      <div id="listaTestow" style="max-height:340px;overflow:auto;margin-top:8px"></div></div>` : ''}
    <details class="karta"><summary><b>Ustawienia uruchamiania</b> <span class="slaby maly">— ${esc(c.wyjasnienie || '')}</span></summary>
      <div class="kolumna" style="margin-top:10px">
        <label>Polecenie startu <span class="slaby maly">({python} = ten sam Python co Lupa, {port} = przydzielony port, {dane} = katalog testowy)</span><input id="kPol" value="${esc(c.polecenie || '')}" style="width:100%"></label>
        <label>Katalog (w paczce)<input id="kKat" value="${esc(c.katalog || '.')}" style="width:100%"></label>
        <label>Zmienne środowiskowe (KLUCZ=wartość, jedna w linii)<textarea id="kEnv" rows="5">${esc(Object.entries(c.env || {}).map(([a, b]) => a + '=' + b).join('\n'))}</textarea></label>
        <label>Dane startowe <span class="slaby maly">(folder z paczki kopiowany do katalogu testowego przed startem — np. przykładowa konfiguracja; puste = start bez danych)</span><input id="kStart" value="${esc(c.dane_startowe || '')}" style="width:100%"></label>
        <label>Pamięć przeglądarki przed testem <span class="slaby maly">(localStorage, KLUCZ=wartość — np. „okienko już widziane”)</span><textarea id="kPam" rows="2">${esc(Object.entries(c.pamiec || {}).map(([a, b]) => a + '=' + b).join('\n'))}</textarea></label>
        <label>Kliknij przed zrzutem, jeśli widać <span class="slaby maly">(selektory CSS, jeden w linii — np. wybór profilu, baner cookies, okno powitalne)</span><textarea id="kKlik" rows="2">${esc((c.klikaj || []).join('\n'))}</textarea></label>
        <label>Stały port (puste = Lupa wybierze wolny)<input id="kPort" value="${esc(c.port_staly || '')}" inputmode="numeric"></label>
        <label>Adres sprawdzania gotowości<input id="kGot" value="${esc(c.gotowosc || '/')}"></label>
        <div class="rzad"><button class="btn pri" id="kZapisz">Zapisz ustawienia</button><button class="btn" id="kOdNowa">Wykryj od nowa</button></div>
      </div></details>
    <h2>Wyniki</h2><div id="wyniki">${wyn.wyniki.length ? '' : '<p class="szary">Jeszcze nie było testów.</p>'}</div>
  </div>`;
  const rysujTesty = f => {
    const fl = (f || '').toLowerCase();
    const lst = testyP.filter(t => !fl || (t.plik + ' ' + t.rodzaj + ' ' + (t.opis || '')).toLowerCase().includes(fl));
    $('#listaTestow').innerHTML = lst.slice(0, 300).map(t => `<label class="rzad maly" style="padding:3px 0;flex-wrap:nowrap"><input type="checkbox" data-test="${esc(t.plik)}" data-rodzaj="${esc(t.rodzaj)}">
      <span class="pigulka">${esc(t.rodzaj)}</span><span class="mono" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(t.plik)}</span>${t.narzedzie ? '<span class="slaby">(narzędzie)</span>' : ''}</label>`).join('')
      + (lst.length > 300 ? `<p class="slaby maly">…i ${lst.length - 300} więcej — zawęź filtrem</p>` : '');
  };
  if (testyP.length) { rysujTesty(''); $('#filtrTestow').oninput = e => rysujTesty(e.target.value); }
  $$('[data-start]').forEach(b => b.onclick = async () => { b.disabled = true; b.textContent = 'Startuję…'; try { await api(`/api/p/${pid}/uruchom/start`, {method: 'POST', body: {wersja: b.dataset.start}}); toast('Działa'); } catch (e) { blad(e); } widokTesty(); });
  $$('[data-stop]').forEach(b => b.onclick = async () => { await api(`/api/p/${pid}/uruchom/stop`, {method: 'POST', body: {wersja: b.dataset.stop}}); widokTesty(); });
  $$('[data-log]').forEach(b => b.onclick = async () => { const r = await api(`/api/p/${pid}/uruchom/log?wersja=${b.dataset.log}`); okno('Dziennik: ' + b.dataset.log, `<div class="konsola" style="max-height:70vh">${esc(r.log || '(pusto)')}</div>`); });
  const rozm = () => [$('#tPc').checked && 'pc', $('#tTel').checked && 'telefon'].filter(Boolean);
  const trasy = () => $('#tTrasy').value.split('\n').map(x => x.trim()).filter(Boolean);
  $('#tDymny').onclick = async () => { try { sledz((await api(`/api/p/${pid}/test/dymny`, {method: 'POST', body: {trasy: trasy(), rozmiary: rozm()}})).zadanie, 'Test dymny'); } catch (e) { blad(e); } };
  $('#tPorownaj').onclick = async () => { try { sledz((await api(`/api/p/${pid}/test/porownaj`, {method: 'POST', body: {trasy: trasy(), rozmiary: rozm()}})).zadanie, 'Porównanie z oryginałem'); } catch (e) { blad(e); } };
  const ut = $('#uruchomTesty'); if (ut) ut.onclick = async () => {
    const lista = $$('[data-test]:checked').map(x => ({plik: x.dataset.test, rodzaj: x.dataset.rodzaj}));
    try { sledz((await api(`/api/p/${pid}/test/projektu`, {method: 'POST', body: {testy: lista}})).zadanie, 'Testy z paczki'); } catch (e) { blad(e); }
  };
  const konfZFormy = () => ({...c, polecenie: $('#kPol').value, katalog: $('#kKat').value || '.', gotowosc: $('#kGot').value || '/', port_staly: $('#kPort').value ? +$('#kPort').value : null, dane_startowe: $('#kStart').value.trim(),
    klikaj: $('#kKlik').value.split('\n').map(x => x.trim()).filter(Boolean),
    pamiec: Object.fromEntries($('#kPam').value.split('\n').map(l => l.trim()).filter(l => l.includes('=')).map(l => [l.slice(0, l.indexOf('=')).trim(), l.slice(l.indexOf('=') + 1).trim()])),
    trasy: trasy(), env: Object.fromEntries($('#kEnv').value.split('\n').map(l => l.trim()).filter(l => l.includes('=')).map(l => [l.slice(0, l.indexOf('=')).trim(), l.slice(l.indexOf('=') + 1).trim()]))});
  $('#kZapisz').onclick = async () => { await api(`/api/p/${pid}/uruchom/konf`, {method: 'POST', body: {konf: konfZFormy()}}); toast('Zapisano ustawienia', 'ok'); S.konf = null; };
  $('#kOdNowa').onclick = async () => { await api(`/api/p/${pid}/uruchom/konf`, {method: 'POST', body: {od_nowa: true}}); S.konf = null; widokTesty(); };
  $('#tTrasy').onchange = async () => { await api(`/api/p/${pid}/uruchom/konf`, {method: 'POST', body: {konf: konfZFormy()}}); S.konf = null; };
  rysujWyniki(wyn.wyniki);
}

function sledz(zid, tytul) {
  const karta = $('#konsolaKarta'), kon = $('#konsola');
  karta.style.display = ''; $('#konsolaTytul').textContent = tytul + ' — trwa…'; kon.textContent = ''; $('#wynikZadania').innerHTML = '';
  karta.scrollIntoView({behavior: 'smooth', block: 'start'});
  let od = 0; clearInterval(sledzone);
  sledzone = setInterval(async () => {
    let z; try { z = await api(`/api/zadanie/${zid}?od=${od}`); } catch (e) { clearInterval(sledzone); return; }
    if (z.log.length) { kon.textContent += z.log.join('\n') + '\n'; kon.scrollTop = kon.scrollHeight; od = z.log_dl; }
    if (z.stan !== 'trwa') {
      clearInterval(sledzone);
      $('#konsolaTytul').textContent = tytul + (z.stan === 'gotowe' ? (z.wynik && z.wynik.ok ? ' — ✔ bez błędów' : ' — ✘ są problemy') : ' — błąd');
      if (z.wynik && z.wynik.wyniki && z.wynik.wyniki[0] && z.wynik.wyniki[0].wyjscie !== undefined)
        $('#wynikZadania').innerHTML = z.wynik.wyniki.map(x => `<details style="margin-top:6px"><summary>${x.ok ? '✔' : '✘'} <span class="mono">${esc(x.plik)}</span> <span class="slaby maly">${x.czas} s, kod ${x.kod}</span></summary><div class="konsola">${esc(x.wyjscie)}</div></details>`).join('');
      api(`/api/p/${encodeURIComponent(S.pid)}/testy/wyniki`).then(r => rysujWyniki(r.wyniki)).catch(() => {});
    }
  }, 900);
}

function rysujWyniki(lista) {
  const el = $('#wyniki'); if (!el || !lista.length) return;
  const pid = encodeURIComponent(S.pid);
  const img = (kat, p) => `/api/p/${pid}/testy/plik/${encodeURIComponent(kat)}/${p.split('/').map(encodeURIComponent).join('/')}`;
  el.innerHTML = lista.slice(0, 8).map((w, i) => {
    const r = w.raport;
    if (w.typ === 'porównanie') {
      const pary = [...r.pary].sort((a, b) => b.procent - a.procent);
      return `<details class="karta" ${i === 0 ? 'open' : ''} style="margin-bottom:10px"><summary><b>Porównanie</b> · ${czas(r.czas)} · ${r.ok ? '<span class="ok">bez nowych błędów</span>' : '<span class="blad">są nowe błędy</span>'} · zmienione ekrany: ${pary.filter(p => p.procent > 0.05).length}/${pary.length}</summary>
        <p class="slaby maly">Kolumny: oryginał · Twoja wersja · różnice (na czerwono). Drobne różnice mogą wynikać z animacji i zegarów.</p>
        ${pary.map(p => `<div style="margin:12px 0"><div class="rzad"><b class="mono">${esc(p.trasa)}</b><span class="pigulka">${esc(p.rozmiar)}</span><span class="${p.procent > 0.05 ? 'uwaga' : 'slaby'}">zmiana ${p.procent.toFixed(2)}%</span>
          ${p.nowe_bledy.length ? `<span class="blad maly">nowe błędy JS: ${esc(p.nowe_bledy.join(' | ').slice(0, 300))}</span>` : ''}${p.naprawione_bledy.length ? '<span class="ok maly">naprawione błędy JS</span>' : ''}</div>
          <div class="porownanie" style="margin-top:6px"><img loading="lazy" src="${img(w.katalog, p.oryginal)}" data-duzy alt="oryginał"><img loading="lazy" src="${img(w.katalog, p.robocza)}" data-duzy alt="robocza">
          ${p.roznica ? `<img loading="lazy" src="${img(w.katalog, p.roznica)}" data-duzy alt="różnica">` : '<div class="podglad-info" style="position:static;border:1px dashed var(--linia);border-radius:6px">bez zmian</div>'}</div></div>`).join('')}</details>`;
    }
    const zle = r.wyniki.filter(x => !x.ok);
    return `<details class="karta" ${i === 0 ? 'open' : ''} style="margin-bottom:10px"><summary><b>Test dymny (${esc(r.wersja)})</b> · ${czas(r.czas)} · ${r.ok ? '<span class="ok">✔ bez błędów</span>' : `<span class="blad">✘ problemy: ${zle.length}</span>`} · ${r.wyniki.length} ekranów</summary>
      ${zle.length ? `<div style="margin:8px 0">${zle.map(x => `<div class="ostrz"><span class="ik">✘</span><div><b class="mono">${esc(x.trasa)}</b> <span class="pigulka">${esc(x.rozmiar)}</span>
        ${x.blad_otwarcia ? `<div class="blad maly">${esc(x.blad_otwarcia)}</div>` : ''}${x.bledy_js.map(b => `<div class="blad maly">JS: ${esc(b)}</div>`).join('')}${x.siec.map(b => `<div class="uwaga maly">sieć: ${esc(b)}</div>`).join('')}</div></div>`).join('')}</div>` : ''}
      <div class="galeria" style="margin-top:8px">${r.wyniki.filter(x => x.zrzut).map(x => `<figure><img loading="lazy" src="${img(w.katalog, x.zrzut)}" data-duzy alt="">
        <figcaption>${x.ok ? '✔' : '✘'} <span class="mono">${esc(x.trasa)}</span> · ${esc(x.rozmiar)}${x.konsola.length ? ` · <span class="uwaga">konsola: ${x.konsola.length}</span>` : ''}</figcaption></figure>`).join('')}</div></details>`;
  }).join('');
}

/* ================================================================ widok: zmiany */
async function widokZmiany() {
  zakladki('zmiany');
  const w = $('#widok'); w.className = ''; w.onclick = null;
  const {zmiany} = await api(`/api/p/${encodeURIComponent(S.pid)}/zmiany`);
  w.innerHTML = `<div class="kolumna"><h1>Twoje zmiany</h1>
    <p class="szary">Wszystko, czym kopia robocza różni się od wczytanej paczki. Oryginał zostaje nietknięty — w każdej chwili możesz wrócić.</p>
    ${zmiany.length ? `<div class="karta" style="padding:0">${zmiany.map(z => `<div class="wynik-szukania" data-roz="${esc(z.plik)}"><span class="pigulka ${z.stan === 'dodany' ? 'p-frontend' : z.stan === 'usunięty' ? 'p-sekret' : 'p-start'}">${esc(z.stan)}</span>
      <b class="mono">${esc(z.plik)}</b> ${z.plus !== undefined ? `<span class="ok maly">+${z.plus}</span> <span class="blad maly">−${z.minus}</span>` : ''}</div><div class="roz-box" data-box="${esc(z.plik)}"></div>`).join('')}</div>`
      : '<p class="szary">Brak zmian.</p>'}</div>`;
  w.onclick = async e => {
    const x = e.target.closest('[data-roz]'); if (!x) return;
    const box = $(`[data-box="${CSS.escape(x.dataset.roz)}"]`);
    if (box.innerHTML) { box.innerHTML = ''; return; }
    const d = await api(`/api/p/${encodeURIComponent(S.pid)}/roznica?sciezka=${encodeURIComponent(x.dataset.roz)}`);
    box.innerHTML = `<div style="padding:8px 10px"><div class="rzad" style="margin-bottom:6px"><a class="btn maly" href="${linkPliku(x.dataset.roz)}">Otwórz w edytorze</a>
      <button class="btn maly czerwony" data-przywroc="${esc(x.dataset.roz)}">Przywróć oryginał</button></div><div class="diff">${htmlRoznicy(d.roznica)}</div></div>`;
    $('[data-przywroc]', box).onclick = async ev => { ev.stopPropagation(); if (!confirm('Przywrócić oryginalną treść?')) return; await api(`/api/p/${encodeURIComponent(S.pid)}/przywroc`, {method: 'POST', body: {sciezka: x.dataset.roz}}); S.plik = null; widokZmiany(); };
  };
}

/* ================================================================ widok: wydanie */
async function widokWydanie() {
  zakladki('wydanie');
  const w = $('#widok'); w.className = ''; w.onclick = null;
  w.innerHTML = '<div class="ladowanie">Sprawdzam…</div>';
  const pid = encodeURIComponent(S.pid);
  const d = await api(`/api/p/${pid}/wydanie`);
  const ik_ = {ok: '✅', uwaga: '⚠️', 'błąd': '⛔'};
  w.innerHTML = `<div class="kolumna"><h1>Wydanie — czy można wgrać jako Update?</h1>
    <div class="karta">${d.punkty.map(p => `<div class="punkt"><span class="ik">${ik_[p.stan]}</span><div><b>${esc(p.tytul)}</b><div class="szary maly">${esc(p.opis)}</div>
      ${p.pliki.length ? `<div class="pliki-chipy">${p.pliki.slice(0, 10).map(f => `<a href="${linkPliku(f)}">${esc(f)}</a>`).join('')}</div>` : ''}</div></div>`).join('')}</div>
    ${d.wersje.length ? `<div class="karta"><h3>Podbij wersję</h3><p class="szary maly">Zmienia numer wersji w kodzie. Jeśli obok jest data i lista zmian (jak <code>CHANGELOG</code> w panelu) — dopisze też datę i wpis.</p>
      ${d.wersje.map((v, i) => `<div class="rzad" style="margin:8px 0"><span class="mono" style="min-width:200px">${esc(v.nazwa)} <span class="slaby maly">${esc(v.plik)}</span></span><b>${esc(v.wartosc)}</b> →
        <input id="nw${i}" value="${esc(nastepnaWersja(v.wartosc))}" style="width:110px"><button class="btn maly" data-podbij="${i}">Podbij</button></div>`).join('')}
      <textarea id="wpisZmian" rows="2" placeholder="Opis zmian do listy zmian (opcjonalnie) — np. „Przycisk Zapisz ma zielone tło”"></textarea></div>` : ''}
    <div class="karta"><h3>Nowa paczka</h3>
      ${d.sekrety.length ? `<p class="szary maly">Możliwe sekrety — zaznacz, żeby ich NIE pakować:</p>${d.sekrety.map(s => `<label class="rzad maly"><input type="checkbox" data-pomin="${esc(s)}"> <span class="mono">${esc(s)}</span></label>`).join('')}` : ''}
      <p>Plik: <b class="mono">${esc(d.nazwa_paczki)}</b> <span class="slaby maly">(ten sam układ katalogów i prawa plików co oryginał)</span></p>
      <a class="btn ${d.stan === 'błąd' ? '' : 'pri'}" id="pobierz" href="#">⬇ Pobierz paczkę</a>
      ${d.stan === 'błąd' ? '<p class="blad maly">Są błędy — paczkę możesz pobrać, ale lepiej najpierw je poprawić.</p>' : ''}</div>
    <div class="karta" id="wdrozenie"><h3>Wgraj na serwer</h3><div class="ladowanie">Sprawdzam serwer…</div></div></div>`;
  rysujWdrozenie(d);
  $$('[data-podbij]').forEach(b => b.onclick = async () => {
    const v = d.wersje[+b.dataset.podbij];
    try { const r = await api(`/api/p/${pid}/wydanie/podbij`, {method: 'POST', body: {plik: v.plik, nazwa: v.nazwa, nowa: $('#nw' + b.dataset.podbij).value, wpis: $('#wpisZmian').value}});
      toast(r.zrobione.join(' · '), 'ok'); S.plik = null; widokWydanie(); } catch (e) { blad(e); }
  });
  $('#pobierz').onclick = e => { e.preventDefault(); const pomin = $$('[data-pomin]:checked').map(x => x.dataset.pomin).join('\n'); location.href = `/api/p/${pid}/eksport?pomin=${encodeURIComponent(pomin)}`; };
}
/* ---------- wgrywanie na serwer (Lupa stoi na tym samym urządzeniu co apka) */
async function rysujWdrozenie(lk) {
  const pid = encodeURIComponent(S.pid), el = $('#wdrozenie'); if (!el) return;
  let d; try { d = await api(`/api/p/${pid}/wdrozenie`); } catch (e) { el.innerHTML = `<h3>Wgraj na serwer</h3><p class="blad">${esc(e.message)}</p>`; return; }
  const k = d.konf, st = d.stan, ik_ = {ok: '✅', uwaga: '⚠️', 'błąd': '⛔'};
  const blokady = st.uwagi.filter(u => u.stan === 'błąd').length + (lk.stan === 'błąd' ? 1 : 0);
  const kiedy = t => new Date(t * 1000).toLocaleString('pl-PL', {day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit'});
  el.innerHTML = `<h3>Wgraj na serwer</h3>
    <p class="szary maly">Lupa uruchamia skrypt wgrywania, który apka już ma (${k.skrypt_wgraj ? `<code>${esc(k.skrypt_wgraj)}</code>` : 'brak w paczce'}): sprawdza nową wersję, przełącza, restartuje i kontroluje. Jeśli kontrola nie przejdzie — sam wraca do poprzedniej.</p>
    <div class="rzad" style="gap:18px;margin:10px 0">
      <div><div class="slaby maly">Działa na serwerze</div><b class="mono">${esc(st.serwer || '?')}</b></div>
      <div><div class="slaby maly">Twój oryginał</div><b class="mono">${esc(st.oryginal || '?')}</b></div>
      <div><div class="slaby maly">Do wgrania</div><b class="mono">${esc(st.robocza || '?')}</b></div>
      <div class="slaby maly" style="align-self:end">${esc(st.stala || '')}</div></div>
    ${st.uwagi.map(u => `<div class="punkt"><span class="ik">${ik_[u.stan]}</span><div>${esc(u.tekst)}</div></div>`).join('')}
    ${lk.stan === 'błąd' ? '<div class="punkt"><span class="ik">⛔</span><div>Lista kontrolna wyżej ma błędy.</div></div>' : ''}
    <div class="rzad" style="margin-top:12px">
      <button class="btn ${blokady ? '' : 'pri'}" id="wgrajBtn" ${k.wgraj ? '' : 'disabled'}>🚀 Wgraj jako Update</button>
      <button class="btn" id="wrocBtn" ${k.wroc ? '' : 'disabled'}>↩ Wróć do poprzedniej wersji</button>
      ${st.katalog_serwera ? '<button class="btn" id="importSerwer" title="Nowy projekt z tego, co teraz działa — przydaje się, gdy na serwerze jest nowsza wersja">⬇ Zaimportuj wersję z serwera</button>' : ''}</div>
    <div id="wdrKonsola" style="display:none;margin-top:12px"><b id="wdrTytul"></b><div class="konsola" id="wdrLog" style="max-height:50vh"></div><div id="wdrPo"></div></div>
    ${d.historia.length ? `<details style="margin-top:12px"><summary>Historia wgrań (${d.historia.length})</summary>${d.historia.map(h => `<details style="margin:6px 0"><summary>${h.ok ? '✅' : '⛔'} ${kiedy(h.czas)} — ${esc(h.rodzaj)} <b class="mono">${esc(h.wersja || '')}</b> ${h.paczka ? `<span class="slaby maly">${esc(h.paczka)}</span>` : ''}</summary><div class="konsola">${esc((h.log || []).join('\n'))}</div></details>`).join('')}</details>` : ''}
    <details style="margin-top:12px"><summary class="maly">Ustawienia wgrywania <span class="slaby">— ${esc(k.wyjasnienie || '')}</span></summary>
      <div class="kolumna" style="margin-top:10px">
        <label>Polecenie wgrania <span class="slaby maly">({paczka} = ścieżka do gotowej paczki; „sudo -n” = bez pytania o hasło, wymaga wpisu w sudoers)</span><input id="wKWgraj" value="${esc(k.wgraj || '')}" style="width:100%"></label>
        <label>Polecenie powrotu<input id="wKWroc" value="${esc(k.wroc || '')}" style="width:100%"></label>
        <label>Katalog działającej wersji <span class="slaby maly">(stąd Lupa czyta numer wersji na serwerze)</span><input id="wKObecna" value="${esc(k.obecna || '')}" style="width:100%"></label>
        <div class="rzad"><button class="btn pri" id="wKZapisz">Zapisz</button><button class="btn" id="wKOdNowa">Wykryj od nowa</button></div></div></details>`;
  const pomin = () => $$('[data-pomin]:checked').map(x => x.dataset.pomin);
  const sledzWdr = (zid, tytul, poUdanym) => {
    $('#wdrKonsola').style.display = ''; $('#wdrTytul').textContent = tytul + ' — trwa…'; $('#wdrLog').textContent = ''; $('#wdrPo').innerHTML = '';
    $('#wdrKonsola').scrollIntoView({behavior: 'smooth', block: 'start'});
    let od = 0; const t = setInterval(async () => {
      let z; try { z = await api(`/api/zadanie/${zid}?od=${od}`); } catch (e) { clearInterval(t); return; }
      if (z.log.length) { const l = $('#wdrLog'); l.textContent += z.log.join('\n') + '\n'; l.scrollTop = l.scrollHeight; od = z.log_dl; }
      if (z.stan !== 'trwa') {
        clearInterval(t); const ok = z.stan === 'gotowe' && z.wynik && z.wynik.ok;
        $('#wdrTytul').textContent = tytul + (ok ? ' — ✔ udane' : ' — ✘ nie wyszło' + (z.blad ? ': ' + z.blad : ''));
        if (ok && poUdanym) poUdanym();
      }
    }, 900);
  };
  const zapytajHaslo = (tytul, opis, przycisk, mimo) => new Promise(res => {
    const o = okno(tytul, `<p>${opis}</p><label>Hasło Lupy (potwierdzenie)<input type="password" id="potwHaslo" autocomplete="current-password" style="width:100%"></label>
      ${mimo ? `<label class="rzad maly" style="margin-top:10px"><input type="checkbox" id="mimoTo"> Wiem, że są ostrzeżenia ⛔ — wgraj mimo to</label>` : ''}`,
      `<button class="btn" data-zamknij>Anuluj</button><button class="btn pri" id="potwOk">${przycisk}</button>`);
    setTimeout(() => $('#potwHaslo', o).focus(), 50);
    const ok = () => { const h = $('#potwHaslo', o).value; const m = mimo ? $('#mimoTo', o).checked : false; o.zamknij(); res({haslo: h, mimo_to: m}); };
    $('#potwOk', o).onclick = ok; $('#potwHaslo', o).onkeydown = e => { if (e.key === 'Enter') ok(); };
  });
  $('#wgrajBtn').onclick = async () => {
    const p = await zapytajHaslo('Wgrać ' + (st.robocza || 'nową wersję') + ' na serwer?',
      `Na serwerze działa <b>${esc(st.serwer || '?')}</b>. Po wgraniu apka zrestartuje się w wersji <b>${esc(st.robocza || '?')}</b>; jeśli kontrola po restarcie nie przejdzie, skrypt sam wróci do poprzedniej.`, '🚀 Wgraj', blokady > 0);
    if (!p.haslo) return;
    try {
      const r = await api(`/api/p/${pid}/wdrozenie/wgraj`, {method: 'POST', body: {...p, pomin: pomin()}});
      sledzWdr(r.zadanie, 'Wgrywanie', () => {
        $('#wdrPo').innerHTML = `<div class="punkt"><span class="ik">✅</span><div>Wgrane. Ustawić tę wersję jako nowy punkt odniesienia (oryginał)? Dalsze zmiany i porównania będą liczone od niej.
          <div style="margin-top:6px"><button class="btn pri maly" id="nowaBaza">Ustaw jako nowy oryginał</button></div></div></div>`;
        $('#nowaBaza').onclick = async () => {
          try { const r2 = await api(`/api/p/${pid}/wdrozenie/nowa-baza`, {method: 'POST', body: {}}); toast('Nowy oryginał: ' + r2.nazwa, 'ok'); S.spis = null; S.plik = null; widokWydanie(); } catch (e) { blad(e); }
        };
      });
    } catch (e) { blad(e); }
  };
  $('#wrocBtn').onclick = async () => {
    const p = await zapytajHaslo('Wrócić do poprzedniej wersji?', 'Serwer przełączy się na wersję sprzed ostatniego wgrania i zrestartuje apkę.', '↩ Wróć', false);
    if (!p.haslo) return;
    try { sledzWdr((await api(`/api/p/${pid}/wdrozenie/wroc`, {method: 'POST', body: p})).zadanie, 'Powrót'); } catch (e) { blad(e); }
  };
  const im = $('#importSerwer'); if (im) im.onclick = async () => {
    try { const r = await api(`/api/p/${pid}/wdrozenie/import-z-serwera`, {method: 'POST', body: {}}); toast('Zaimportowano: ' + r.projekt.nazwa, 'ok'); location.hash = `#/p/${encodeURIComponent(r.projekt.id)}`; } catch (e) { blad(e); }
  };
  $('#wKZapisz').onclick = async () => { await api(`/api/p/${pid}/wdrozenie/konf`, {method: 'POST', body: {konf: {wgraj: $('#wKWgraj').value, wroc: $('#wKWroc').value, obecna: $('#wKObecna').value}}}); toast('Zapisano', 'ok'); rysujWdrozenie(lk); };
  $('#wKOdNowa').onclick = async () => { await api(`/api/p/${pid}/wdrozenie/konf`, {method: 'POST', body: {od_nowa: true}}); rysujWdrozenie(lk); };
}
function nastepnaWersja(v) { const m = v.match(/^(.*?)(\d+)(\D*)$/); return m ? m[1] + String(+m[2] + 1).padStart(m[2].length, '0') + m[3] : v; }

/* ================================================================ widok: słowniczek */
async function widokSlowniczek() {
  zakladki('slowniczek');
  const w = $('#widok'); w.className = ''; w.onclick = null;
  const pj = await pojecia();
  w.innerHTML = `<div class="kolumna"><h1>Słowniczek — pojęcia po ludzku</h1><p class="szary">Te same wyjaśnienia pojawiają się przy kodzie, w którym dane pojęcie występuje.</p>
    <input id="filtrPoj" placeholder="filtruj…"><div class="siatka" id="siatkaPoj"></div></div>`;
  const rysuj = f => { const fl = f.toLowerCase(); $('#siatkaPoj').innerHTML = Object.values(pj).filter(p => !fl || JSON.stringify(p).toLowerCase().includes(fl)).map(p => `<div class="karta"><h3 class="ok">💡 ${esc(p.tytul)}</h3><p>${esc(p.po_ludzku)}</p><div class="pojecie" style="margin:0"><div style="padding:10px"><b>Przykład:</b> ${esc(p.przyklad)}</div></div></div>`).join(''); };
  $('#filtrPoj').oninput = e => rysuj(e.target.value); rysuj('');
}

/* ================================================================ router: adres #/… → widok */
async function router() {
  const h = location.hash.slice(1) || '/';
  const [sciezka, zapytanie] = h.split('?');
  const q = new URLSearchParams(zapytanie || '');
  const cz = sciezka.split('/').filter(Boolean);
  if (!(cz[0] === 'p' && cz[2] === 'plik')) { const w = $('#widok'); w.onclick = null; }
  try {
    if (!S.info) S.info = await api('/api/info');
    if (cz[0] === 'slowniczek') return await widokSlowniczek();
    if (cz[0] !== 'p' || !cz[1]) return await widokStart();
    await zaladujProjekt(decodeURIComponent(cz[1]));
    const co = cz[2] || '';
    if (co !== 'plik') { S.plik = null; CM = null; }
    if (co === '') return await widokPrzeglad();
    if (co === 'spis') return await widokSpis();
    if (co === 'plik') return await widokPlik(cz.length > 3 ? decodeURIComponent(cz.slice(3).join('/')) : null, q.get('l'));
    if (co === 'szukaj') return await widokSzukaj(q.get('q'));
    if (co === 'api') return await widokApi();
    if (co === 'testy') return await widokTesty();
    if (co === 'zmiany') return await widokZmiany();
    if (co === 'wydanie') return await widokWydanie();
    await widokPrzeglad();
  } catch (e) { blad(e); if (!$('#widok').textContent.trim() || $('.ladowanie')) $('#widok').innerHTML = `<div class="ladowanie blad">${esc(e.message)}</div>`; }
}
addEventListener('hashchange', router);
addEventListener('beforeunload', e => { if (CM && !CM.czyste()) { e.preventDefault(); e.returnValue = ''; } });
router();
