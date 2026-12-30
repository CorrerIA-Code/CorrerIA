// O que o tools/manual_shots.py faz dentro da página: achar pelo nome o que tocar, o título e o cartão. Atravessa o shadow DOM dos três apps em Lit.
(() => {
  const kids = (n) => [...(n.shadowRoot ? n.shadowRoot.children : []), ...(n.tagName === 'SLOT' ? n.assignedElements() : []), ...n.children];
  const up = (n) => n.assignedSlot || n.parentElement || n.getRootNode().host || null;
  const seen = (n) => { const c = getComputedStyle(n), r = n.getBoundingClientRect(); return c.visibility !== 'hidden' && c.opacity !== '0' && r.width > 0 && r.height > 0; };
  const gone = (n) => ['STYLE', 'SCRIPT', 'svg', 'NOSCRIPT'].includes(n.tagName) || getComputedStyle(n).display === 'none';
  /** O que passa no teste, na ordem da página; a caixinha de uma chave é transparente, e quem se vê é o desenho dela. */
  const every = (test) => {
    const out = new Set();
    const go = (n) => {
      if (gone(n)) return;
      if (test(n)) out.add(n);
      kids(n).forEach(go);
    };
    go(document.body);
    return [...out];
  };
  const all = (test) => every((n) => test(n) && seen(n));
  const text = (n) => (n.innerText || n.textContent || '').trim().replace(/[ \t\u00a0]+/g, ' ');
  const label = (n) => (n.getAttribute('aria-label') || n.getAttribute('title') || n.getAttribute('placeholder') || '').trim();
  const at = (x, y) => { let e = document.elementFromPoint(x, y); while (e && e.shadowRoot) { const d = e.shadowRoot.elementFromPoint(x, y); if (!d || d === e) break; e = d; } return e; };
  const inside = (n, box) => { for (; n; n = up(n)) if (n === box) return true; return false; };
  // o que está por cima ganha: uma janela aberta tem, embaixo, botões com o mesmo nome
  const top = (list) => {
    const hit = list.find((n) => { const r = n.getBoundingClientRect(), e = at(r.x + r.width / 2, r.y + r.height / 2); return e && (inside(e, n) || inside(n, e)); });
    return hit || list[list.length - 1] || null;
  };
  const TAP = 'button, a, summary, label, [role=button], [role=tab], [role=switch], [role=option], [role=menuitem], [role=radio], [role=link], input';
  const HEAD = 'h1, h2, h3, h4, summary, legend, [role=heading], [class*=title], [class*=heading]';
  const pick = (list, t) => {
    const first = (n) => text(n).split('\n')[0].trim(), flat = (n) => text(n).replace(/\s+/g, ' ');
    for (const ok of [(n) => flat(n) === t, (n) => first(n) === t, (n) => label(n) === t, (n) => flat(n).startsWith(t), (n) => label(n).startsWith(t), (n) => flat(n).includes(t)]) {
      const found = list.filter(ok);
      if (found.length) return top(found);
    }
    return null;
  };
  const own = (n) => [...n.childNodes].some((x) => x.nodeType === 3 && x.data.trim());
  const tap = (t) => pick(all((n) => n.matches(TAP)), t) || pick(all(own), t);
  const title = (t) => pick(all((n) => n.matches(HEAD)), t) || pick(all(own), t);
  const field = (t) => {
    const ins = all((n) => n.matches('input, textarea, [contenteditable=true]'));
    return ins.find((n) => label(n).startsWith(t) || (n.labels && [...n.labels].some((l) => text(l).startsWith(t)))) || null;
  };
  // o cartão é o primeiro em volta do título que tem os cantos redondos e um fundo ou uma borda só dele
  const card = (t) => {
    for (let n = title(t); n; n = up(n)) {
      const c = getComputedStyle(n), r = n.getBoundingClientRect();
      const box = parseFloat(c.borderTopLeftRadius) >= 8 && (c.backgroundColor !== 'rgba(0, 0, 0, 0)' || parseFloat(c.borderTopWidth) > 0 || c.boxShadow !== 'none');
      if (box && r.width >= 300) return n;
    }
    return null;
  };
  // o nome de uma chave: o rótulo dela ou o texto da linha em volta
  const near = (n) => { for (let i = 0, p = n; p && i < 5; i++, p = up(p)) { const s = label(p) || text(p); if (s) return s; } return ''; };
  const toggle = (name) => {
    const [t, k] = name.split('#');
    const sw = every((n) => n.matches('[role=switch], input[type=checkbox], ha-switch'));
    const n = sw.filter((x) => near(x).startsWith(t))[(k || 1) - 1] || null;
    if (!n) return null;
    const on = n.getAttribute('aria-checked') === 'true' || n.checked === true;
    return on ? 'on' : n;
  };
  const outline = () => {
    const out = [];
    const go = (n) => {
      if (gone(n)) return;
      const head = /^H[1-6]$/.test(n.tagName), tab = n.getAttribute('role') === 'tab', sw = n.getAttribute('role') === 'switch' || n.type === 'checkbox';
      if (head || tab || sw || n.matches('button, a, summary, input, textarea')) {
        const t = (sw ? near(n).split('\n')[0] : (text(n) || label(n))).replace(/\s+/g, ' ').slice(0, 70);
        const on = n.getAttribute('aria-checked') === 'true' || n.checked;
        if (t) out.push(head ? '\n' + n.tagName + ' ' + t + ' ' : tab ? '{' + (n.getAttribute('aria-selected') === 'true' ? '*' : '') + t + '}' : sw ? (on ? '(+)' : '(-)') + t : '[' + t + ']');
        if (!head) return;
      }
      kids(n).forEach(go);
    };
    go(all((n) => n.matches('dialog, [role=dialog], [aria-modal=true]')).pop() || document.body);
    return out.join(' ');
  };
  // o que aparece por cima: o «Ir para o começo», quando a tela rola, o aviso do que acabou de mudar e o de que os dados são de exemplo
  const over = (n) => n.matches('#toast, .toast, .toasts, #banner, .example') || (label(n) === 'Ir para o começo' && ['fixed', 'sticky', 'absolute'].includes(getComputedStyle(n).position));
  const clean = () => all(over).forEach((n) => { n.style.display = 'none'; });
  window.__shots = { clean, tap, title, field, card, toggle, outline, seen, up, kids, gone, label, near };
})();
