/* O que o tools/measures_every.py mede em cada tela e janela: [regra, medida, texto, a classe ou o vizinho]. */
(scale) => {
  const all = (root) => { let out = []; for (const n of root.querySelectorAll('*')) { out.push(n); if (n.shadowRoot) out = out.concat(all(n.shadowRoot)); } return out; };
  const up = (n) => n.parentElement || (n.getRootNode() && n.getRootNode().host) || null, px = (v) => Math.round(parseFloat(v) * 10) / 10 || 0;
  const own = (n) => [...n.childNodes].filter((c) => c.nodeType === 3).map((c) => c.data).join(' ').replace(/\s+/g, ' ').trim();
  const shown = (n) => { const r = n.getBoundingClientRect(), s = getComputedStyle(n); return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.opacity !== '0'; };
  const says = (n) => (n.textContent || n.getAttribute('aria-label') || '').replace(/\s+/g, ' ').trim().slice(0, 34);
  const turned = (n) => { for (let p = n, k = 0; p && k < 5; p = up(p), k++) if (!/^(none|matrix\(1, 0, 0, 1)/.test(getComputedStyle(p).transform)) return true; return false; };
  const inside = (n, what) => { for (let p = n; p; p = up(p)) if (p.matches && p.matches(what)) return p; return null; };
  // têm medida própria: a Tela cheia, o Relatório, a folha escrita, a grade da Semana (o compromisso tem a altura da hora) e a fileira que o no-clipping.js apertou
  const APART = '.full-panel, .wall-panel, .report, .rep-body, .leaf, .tg-ev, .tg-ad, [class*=choice-wrap]', BARS = 'nav, aside, [role=tablist], .poster, .ch-bar, .lnk, .cal-day';
  const out = [], add = (rule, value, n, more = '') => out.push([rule, value, says(n), more]), rows = new Map();
  for (const n of all(document)) {
    if (n.closest('svg') && n.tagName !== 'svg' || !shown(n) || inside(n, APART)) continue;
    const s = getComputedStyle(n), r = n.getBoundingClientRect(), size = px(s.fontSize);
    if (own(n).length > 1 && size && size < 24 && !scale.includes(size) && !/tabular-nums/.test(s.fontVariantNumeric) && !n.matches('.cur') && !n.style.fontSize) add('letra fora da escala', size, n, n.className);
    if (n.tagName === 'svg' && r.width < 40 && r.width % 1 && !turned(n) && !n.matches('.app-ic')) add('ícone com medida quebrada', px(r.width), up(n), n.getAttribute('class')); // o desenho do módulo acompanha a letra do nome
    if (/^(BUTTON|A)$/.test(n.tagName) && (n.innerText || '').trim().length > 1 && r.height >= 38 && r.height <= 60 && !inside(n, BARS)) {
      const plain = !px(s.borderTopWidth) && /, 0\)$|transparent/.test(s.backgroundColor), corner = px(s.borderTopLeftRadius);
      if (!plain && corner > 4 && corner !== 12) add('cantos do botão', corner, n, n.className);
      // o ícone pode ser um desenho, a cor de quem é (um círculo sem texto) ou a figura escolhida; o dia da semana e a contagem não têm
      if (!plain && /\p{L}{4}/u.test(n.innerText) && !n.querySelector('svg, img, small, [class*=emoji], [class*=avatar]') && ![...n.querySelectorAll('*')].some((c) => !c.textContent.trim())) add('botão com texto sem ícone', Math.round(r.height), n, n.className);
      if (!plain) (rows.get(up(n)) || rows.set(up(n), []).get(up(n))).push(n);
    }
    if (n.tagName === 'H1' && n.closest('header, .brand-head, .topbar, .page-head') && !n.parentElement.querySelector('svg, img, [class*=dot], [class*=tag]')) add('título da tela sem ícone', '', n, n.className);
    // o nome de uma tela, de um campo ou de um botão; o escolhido depois do «·» e o que a pessoa escreveu, na barra lateral, podem encurtar
    if ((/^(H1|H2|H3|H4|BUTTON)$/.test(n.tagName) || n.matches('.lbl, .flabel, .label')) && !inside(n, 'aside, nav')) for (const t of [n, ...n.querySelectorAll('b, span')])
      if (own(t).length > 2 && getComputedStyle(t).textOverflow === 'ellipsis' && t.scrollWidth > t.clientWidth + 1 && !/^·/.test(own(t)) && !/·/.test(t.textContent)) add('nome cortado com …', t.scrollWidth - t.clientWidth, t, n.className);
  }
  // no celular, o botão de ação sozinho na linha ocupa a largura do cartão; o Limpar de uma busca sem nada fica no meio
  if (innerWidth < 480) for (const list of rows.values()) for (const n of list) {
    const r = n.getBoundingClientRect(), box = up(n), b = box.getBoundingClientRect(), s = getComputedStyle(box), room = b.width - px(s.paddingLeft) - px(s.paddingRight);
    const alone = ![...box.children].some((c) => c !== n && shown(c) && c.getBoundingClientRect().bottom > r.top + 4 && c.getBoundingClientRect().top < r.bottom - 4);
    if (alone && s.textAlign !== 'center' && !/center/.test(s.justifyContent + s.alignItems) && px(getComputedStyle(n).fontSize) === 15 && r.height >= 48 && r.width < room - 8 && room > 150) add('botão sozinho sem a largura', `${Math.round(r.width)} de ${Math.round(room)}`, n, n.className);
  }
  const look = (n) => { const s = getComputedStyle(n), g = n.querySelector('svg'); return { altura: Math.round(n.getBoundingClientRect().height), letra: px(s.fontSize), 'ícone': g && Math.round(g.getBoundingClientRect().width) }; };
  for (const list of rows.values()) for (let i = 1; i < list.length; i++) {
    const [a, b] = [list[i - 1], list[i]], p = a.getBoundingClientRect(), q = b.getBoundingClientRect(), x = look(a), y = look(b);
    if (Math.abs(p.top - q.top) > 6 || q.left < p.right) continue;
    for (const k of Object.keys(x)) if (x[k] && y[k] && x[k] !== y[k]) add('fileira: ' + k, `${x[k]}≠${y[k]}`, a, says(b));
  }
  return out;
}
