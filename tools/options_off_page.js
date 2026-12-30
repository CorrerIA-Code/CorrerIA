// O que o tools/options_off.py faz dentro da página: ler tudo o que está à vista, achar o que tocar e virar as chaves. Usa os ajudantes do manual_shots_page.js.
(() => {
  const { seen, up, kids, gone, label, near } = window.__shots;
  const flat = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const own = (n) => [...n.childNodes].some((c) => c.nodeType === 3 && c.data.trim());
  const says = (n) => flat(n.innerText || n.textContent);
  const SWITCH = '[role=switch], input[type=checkbox], ha-switch', HEAD = 'h1, h2, h3, h4, legend, [role=heading], .more-head, .rot';
  const TAP = 'button, a[href], [role=button], [role=tab], [role=menuitem], [role=link]';
  const WINDOW = 'dialog[open], [role=dialog], [role=alertdialog], [aria-modal=true], .sheet, .modal', TOAST = '#toast, .toast, .toasts, [role=alert], [role=status]';
  const wait = (ms) => new Promise((ok) => { setTimeout(ok, ms); });
  /** O desenho do ícone, igual em qualquer tamanho: o nome do <use> ou os traços. */
  const drawing = (svg) => {
    const use = svg.querySelector('use');
    if (use) return use.getAttribute('href') || '';
    return [...svg.children].map((x) => x.getAttribute('d') || x.tagName + (x.getAttribute('r') || x.getAttribute('width') || '')).join(' ').slice(0, 90);
  };
  /** Os que casam com o seletor e estão à vista, na ordem da página, também dentro do shadow DOM. */
  const list = (root, selector) => {
    const out = [], go = (r) => { for (const n of r.querySelectorAll('*')) { if (n.matches(selector) && n.getClientRects().length && seen(n)) out.push(n); if (n.shadowRoot) go(n.shadowRoot); } };
    if (root.shadowRoot) go(root.shadowRoot);
    go(root);
    return out;
  };
  const windows = () => list(document.body, WINDOW);
  const scope = () => windows().pop() || document.body;
  const toast = () => list(document.body, TOAST).map(says).join(' | ').slice(0, 300);

  /** A linha de cada chave: o primeiro em volta dela que tem texto. */
  const rows = (root) => {
    const out = new Map();
    const all = [], go = (r) => { for (const n of r.querySelectorAll('*')) { if (n.matches(SWITCH)) all.push(n); if (n.shadowRoot) go(n.shadowRoot); } };
    go(root); // a caixinha de uma chave é transparente: quem se vê é o desenho dela
    for (const n of all) {
      let row = up(n);
      while (row && row !== root && !says(row)) row = up(row);
      if (row) out.set(row, n);
    }
    return out;
  };
  const nameOf = (n, row) => {
    const by = n.getAttribute('aria-labelledby'), named = by && n.getRootNode().getElementById(by.split(' ')[0]);
    return flat(n.getAttribute('aria-label') || (named && says(named)) || (row && (row.innerText || '').trim().split('\n')[0]) || near(n).split('\n')[0]).slice(0, 90);
  };

  /** [{t: o texto, l: o rótulo, i: o desenho, tap, head: o título de cima, sw: a chave da linha}] do que está à vista na janela de cima, ou na tela. */
  const read = () => {
    const root = scope(), marks = rows(root), out = [];
    let head = '';
    const go = (n, inText, sw, tap) => {
      if (gone(n) || n.matches(TOAST)) return;
      if (marks.has(n)) sw = nameOf(marks.get(n), n);
      const box = n.getBoundingClientRect(), shown = seen(n);
      tap = tap || n.matches(TAP);
      const one = { t: '', l: '', i: '', tap, head, sw: sw || '' };
      if (shown && !inText && own(n)) {
        const t = says(n);
        if (t && (t.length < 400 || !kids(n).some((k) => getComputedStyle(k).display === 'block'))) { one.t = t; inText = true; }
      }
      if (n.matches(HEAD) && shown && says(n)) head = one.head = says(n).slice(0, 60);
      if (shown && n.tagName === 'SELECT') one.t = [...n.options].map((o) => flat(o.textContent)).join(' · ');
      if (shown && box.width > 0) one.l = label(n).replace(/\s+/g, ' ').slice(0, 160);
      const svg = shown && [...n.children].find((k) => k.tagName === 'svg' && k.getClientRects().length);
      if (svg) one.i = drawing(svg);
      if (one.t || one.l || one.i) out.push(one);
      kids(n).forEach((k) => go(k, inText, sw, tap));
    };
    go(root, false, '', false);
    return out;
  };

  const inMenu = (n) => { for (let p = n; p; p = up(p)) if (p.matches('nav, .tabbar, .side, .sidebar') && !p.matches('.more-menu')) return !p.querySelector('[role=tab]'); return false; };
  /** O que há para tocar: o nome, a forma (as classes e o ícone) e se é uma linha do menu. */
  const targets = () => {
    const root = scope();
    window.__taps = list(root, TAP).filter((n) => !n.matches(SWITCH) && !n.disabled && n.getAttribute('aria-disabled') !== 'true');
    return window.__taps.map((n) => {
      const svg = n.querySelector('svg'), first = flat((n.innerText || '').trim().split('\n')[0]);
      return { name: (first || label(n)).slice(0, 80), all: says(n).slice(0, 200), shape: `${n.tagName} ${[...n.classList].filter((c) => !/^(on|sel|chosen|active|open|is-open|is-closed)$/.test(c)).sort().join('.')} ${n.dataset.a || n.dataset.act || ''}`,
        icon: svg ? drawing(svg).slice(0, 30) : '', out: n.tagName === 'A' && (n.target === '_blank' || /^(https?:|mailto:|tel:|blob:|data:)/.test(n.getAttribute('href') || '')) || n.hasAttribute('download'),
        open: n.getAttribute('aria-expanded') === 'true', menu: inMenu(n), tab: n.matches('[role=tab]'), pick: n.matches('[role=radio], [role=option], [aria-pressed]') || !!n.closest('[role=radiogroup], [role=listbox]') };
    });
  };
  const length = (root) => { let sum = root.textContent.length; for (const n of root.querySelectorAll('*')) if (n.shadowRoot) sum += length(n.shadowRoot); return sum; };
  const state = () => { const open = windows(); return { url: location.pathname + location.search + location.hash, windows: open.length, size: length(open[open.length - 1] || document.body), toast: toast() }; };

  // os pedidos ao servidor que ainda não voltaram: a tela mostra o de antes até lá, e o de antes não é o que sobrou
  const asking = new Set(), send = window.fetch;
  window.fetch = (...a) => {
    const one = send(...a), request = { since: Date.now() };
    asking.add(request);
    one.catch(() => 0).then(() => asking.delete(request));
    return one;
  };
  const waiting = () => [...asking].some((r) => Date.now() - r.since < 1500); // o que demora mais que isso fica esperando uma novidade
  /** Espera a tela parar de mudar; quando nada mudou desde o toque, dá mais tempo à resposta do servidor. */
  const settle = async (max = 900, before = null) => {
    let last = '';
    for (let spent = 0; spent < max || (waiting() && spent < 2500); spent += 40) {
      await wait(40);
      const s = state(), now = `${s.url} ${s.windows} ${s.size}`;
      if (now === last && !waiting() && (spent > 200 || !before || now !== `${before.url} ${before.windows} ${before.size}`)) break;
      last = now;
    }
  };
  const tap = async (i) => {
    const before = state(), n = window.__taps[i];
    if (!n || !n.isConnected) return null;
    n.click();
    await settle(900, before);
    return { before, after: state() };
  };
  /** Toca pelo nome; menu: só no menu do módulo, que um cartão pode ter o mesmo nome de uma tela. */
  const tapName = async ([name, menu]) => {
    const at = menu ? targets().findIndex((t) => t.menu && t.name === name) : -1, n = at < 0 ? window.__shots.tap(name) : window.__taps[at];
    if (!n) return false;
    n.click();
    await settle();
    return true;
  };
  const openAll = async () => {
    const all = list(scope(), 'button').filter((n) => says(n) === 'Abrir tudo');
    all.forEach((n) => n.click());
    list(scope(), 'details').forEach((n) => { n.open = true; });
    if (all.length) await settle(400);
  };
  /** Escreve no campo de procurar da tela, quando há um. */
  const searched = new Set();
  const search = async (words) => {
    const n = list(scope(), 'input').filter((x) => x.type === 'search' || /^(buscar|procurar)/i.test(label(x))).find((x) => !words || !searched.has(label(x)));
    if (!n) return false;
    searched.add(label(n));
    n.focus();
    n.value = words;
    n.dispatchEvent(new Event('input', { bubbles: true, composed: true }));
    await settle(600);
    return true;
  };
  /** Fecha a janela de cima; false quando só o Escape de verdade resolve. */
  const close = async () => {
    if (document.fullscreenElement) await document.exitFullscreen().catch(() => 0);
    for (let k = 0; k < 6; k++) {
      const top = windows().pop();
      if (!top) return true;
      const many = windows().length, all = list(top, TAP);
      const out = all.find((n) => /^(descartar|sair sem salvar|não salvar)/i.test(flat(says(n) || label(n)))) || all.find((n) => /^(fechar|cancelar|voltar|agora não|sair da tela cheia)/i.test(flat(label(n) || says(n))));
      if (!out) return false;
      out.click();
      await settle(500);
      if (windows().length >= many && k > 2) return false;
    }
    return !windows().length;
  };

  /** As chaves à vista: [{name, head, on, data, n: a ordem entre as de mesmo nome e mesmo cartão}]. */
  const switches = () => {
    const root = scope(), marks = rows(root), titles = list(root, HEAD).filter((h) => ![...marks.keys()].some((row) => row !== h && row.contains(h))), count = {};
    window.__switches = [...marks].filter(([row, n]) => seen(row) && (n.getClientRects().length || row.getClientRects().length));
    return window.__switches.map(([row, n]) => {
      const head = titles.filter((h) => !row.contains(h) && h.compareDocumentPosition(row) & 4).pop(), name = nameOf(n, row), title = head ? says(head).slice(0, 60) : '';
      const k = `${title}|${name}`;
      count[k] = (count[k] || 0) + 1;
      return { name, head: title, n: count[k], on: n.getAttribute('aria-checked') === 'true' || n.checked === true, locked: n.disabled || n.getAttribute('aria-disabled') === 'true',
        data: [n.dataset.k, ...Object.entries(n.dataset).filter(([k]) => k !== 'a' && k !== 'act').map(([, v]) => v), n.id, n.name].filter(Boolean), hint: says(row).slice(0, 300) };
    });
  };
  // o que vai para o servidor passa pelo JSON.stringify: os sim e não que mudaram de valor ao virar uma chave dizem o nome dela no código
  const sent = new Map(), real = JSON.stringify;
  let fresh = null;
  const note = (v, path, deep) => {
    if (!v || typeof v !== 'object' || deep > 6) return;
    for (const [k, x] of Object.entries(v).slice(0, 300)) {
      const at = `${path}.${k}`;
      if (typeof x === 'object' && x) note(x, at, deep + 1);
      else if (typeof x === 'boolean' || x === null) { if (sent.get(at) !== x && fresh) fresh.add(k); sent.set(at, x); }
    }
  };
  JSON.stringify = function stringify(v, ...rest) { note(v, '', 0); return real.call(this, v, ...rest); };
  let changes = [];
  const flip = async (i) => {
    const [, n] = window.__switches[i];
    fresh = new Set();
    const open = windows().length, before = toast();
    n.click();
    await settle(700);
    // desligar uma opção com coisas dela pergunta antes: «Apagar e desligar»
    const sure = windows().length > open && list(scope(), TAP).find((b) => /desligar|parar|^sim\b|continuar/i.test(says(b)));
    if (sure) { sure.click(); await settle(700); }
    changes = [...fresh];
    fresh = null;
    return toast() === before ? '' : toast();
  };
  window.__off = { search, again: () => searched.clear(), read, targets, state, settle, tap, tapName, openAll, close, switches, flip, changed: () => changes };
})();
