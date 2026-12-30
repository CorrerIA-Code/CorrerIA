/* OdisseIA 0.91.0: o que já vi no Disney+, na
   HBO Max, no Globoplay e na Apple TV, que não têm um arquivo para baixar. A pessoa cola isto no Console do site do streaming, com a
   conta dela já aberta, e baixa uma planilha para o Importar o que já vi.

   O que ele faz: olha as respostas que a própria página já recebe e guarda o nome, a temporada, o episódio e o dia do que está marcado
   como visto. O que ele não faz: não pede nem lê senha, cookie ou chave, não faz pedido nenhum e não manda nada para lugar nenhum. Os
   nomes ficam nesta aba até a pessoa fechar a janela. Só JavaScript do navegador, sem innerHTML (as páginas proíbem). */
(() => {
  'use strict';
  const ME = '__odisseiaJaVi', STORES = 'odisseia-ja-vi';
  if (window[ME]) { window[ME].shows(); return; }

  // ------------------------------------------------------------ o que é um visto
  const object = (v) => !!v && typeof v === 'object' && !Array.isArray(v);
  const sentence = (v) => typeof v === 'string' && v.trim() && v.length < 200 && !/^https?:|^urn:/.test(v) ? v.replace(/\s+/g, ' ').trim() : '';
  const integer = (v) => { const n = typeof v === 'string' && /^\d{1,4}$/.test(v) ? +v : v; return Number.isInteger(n) && n > 0 && n < 5000 ? n : 0; };
  const grab = (o, keys, le) => { for (const k of keys) { const v = le(o[k]); if (v) return v; } return le(undefined) || ''; };

  const WHERE = ['attributes', 'visuals', 'viewingHistory', 'userState', 'progress', 'playState', 'watchState', 'personalization', 'playhead'];
  const WATCHED = ['completed', 'fullyWatched', 'fully_watched', 'isWatched', 'watched', 'isCompleted', 'isFullyWatched', 'hasBeenWatched'];
  const STARTED = ['viewed', 'started', 'isInProgress'];
  const PERCENT = ['progressPercentage', 'percentWatched', 'percentageWatched', 'watchedPercentage', 'percentComplete', 'completionPercentage', 'progressPercent'];
  const POSITION = ['watchedProgress', 'milliseconds_watched', 'millisecondsWatched', 'watchedMilliseconds', 'playheadPosition', 'resumePosition', 'resumeTime'];
  const DIMENSION = ['duration', 'runtime', 'durationMs', 'runtimeMs', 'runtimeMillis', 'durationInMilliseconds', 'videoDuration'];
  const WHEN = ['lastReportedTimestamp', 'lastWatchedAt', 'lastWatchedDate', 'lastWatched', 'watchedAt', 'watched_at', 'lastPlayedAt', 'lastPlayed', 'lastViewedAt', 'viewedAt', 'lastStartedTimestamp'];
  const IDS = ['pid', 'id', 'contentId', 'videoId', 'video_id', 'entityId', 'adamId'];
  const SERIES_ITEM = ['seriesTitle', 'showTitle', 'seriesName', 'showName', 'programTitle', 'parentTitle', 'grandparentTitle'];
  const NAME = ['title', 'name', 'headline', 'fullTitle', 'titleText'];
  const OUT_MARK = /trailer|clip|extra|bonus|promo|preview|teaser|excerpt|live|channel|event/i;

  /** O dia no horário de quem vê: de um texto ISO, de segundos ou de milésimos. */
  function day(v) {
    const d = typeof v === 'number' ? new Date(v < 1e11 ? v * 1000 : v) : typeof v === 'string' && /^\d{4}-\d\d-\d\d/.test(v) ? new Date(v.length === 10 ? `${v}T12:00:00` : v) : null;
    if (!d || isNaN(d) || d.getFullYear() < 2007 || d > Date.now() + 864e5) return '';
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  }
  /** O objeto e as partes dele em que os serviços guardam o nome e o andamento, até dois degraus. */
  function parts(o) {
    const l = [o];
    for (const k of WHERE) if (object(o[k])) { l.push(o[k]); for (const j of WHERE) if (object(o[k][j])) l.push(o[k][j]); }
    return l;
  }
  /** {visto, dia} de um objeto que diz se foi visto, ou null. */
  function brand(ps) {
    const one = (ks, le) => { for (const p of ps) { const v = grab(p, ks, le); if (v !== '') return v; } return ''; };
    const yes = (v) => v === true || '', num = (v) => typeof v === 'number' && isFinite(v) && v >= 0 ? v : '';
    let pct = one(PERCENT, num);
    if (pct !== '' && pct > 0 && pct <= 1 && !Number.isInteger(pct)) pct *= 100;
    let pos = one(POSITION, num);
    const vh = ps.find((p) => p.position != null && (p.viewed != null || p.completed != null));
    if (pos === '' && vh) pos = num(vh.position);
    const size = one(DIMENSION, num);
    if (pct === '' && pos && size) { let r = pos / size; if (r > 20) r /= 1000; if (r <= 1.05) pct = r * 100; }
    const seen = one(WATCHED, yes) === true || (pct !== '' && pct >= 90);
    if (!seen && !(pct > 0) && !(pos > 0) && one(STARTED, yes) !== true) return null;
    return { visto: seen, dia: one(WHEN, day) };
  }
  /** O nome de um título que pode vir escrito, num objeto {headline, name…} ou numa lista de textos por idioma. */
  const nameOf = (v) => sentence(v) || (object(v) ? grab(v, [...NAME, 'full', 'default', 'content'], (x) => sentence(x) || (object(x) ? sentence(x.name) || sentence(x.headline) || sentence(x.title) : '')) : '');

  /** {nome, tipo, temp, nep, ep} do que o objeto descreve, ou null. */
  function title(ps, included) {
    const one = (ks, le) => { for (const p of ps) { const v = grab(p, ks, le); if (v) return v; } return ''; };
    const o = ps[0], kinds = ['videoType', 'contentType', 'kind', 'type', 'programType'].map((k) => ps.map((p) => p[k]).filter((v) => typeof v === 'string').join(' ')).join(' ');
    const parent = ps.map((p) => ['show', 'series', 'program', 'parentShow'].map((k) => p[k]).find(object) || (object(p.title) && p.title.headline ? p.title : null)).find(Boolean);
    const rel = object(o.relationships) && ['show', 'series'].map((k) => o.relationships[k]).find((r) => object(r) && object(r.data));
    const temp = one(['seasonNumber', 'season_number', 'relatedSeasonNumber'], integer) || one(['season'], (v) => integer(object(v) ? v.number || v.seasonNumber : v));
    const nep = one(['episodeNumber', 'episode_number', 'relatedEpisodeNumber'], integer);
    const movie = /movie|film/i.test(kinds) || (parent && /movie|film/i.test(String(parent.type || parent.kind || '')));
    if (!movie && OUT_MARK.test(kinds) && !/episode/i.test(kinds)) return null;
    const own = one(NAME, (v) => v === parent ? '' : nameOf(v)), series = one(SERIES_ITEM, sentence) || (parent && nameOf(parent)) || (rel && included[rel.data.id]) || '';
    const chapter = one(['episodeTitle', 'episodeName'], nameOf);
    if (movie) return own || series ? { nome: (parent && series) || own, tipo: 'Filme' } : null;
    if (series && (nep || temp || (own && own !== series))) return { nome: series, tipo: 'Série', temp, nep, ep: chapter || (own !== series ? own : '') };
    if (own && (nep || chapter)) return chapter ? { nome: own, tipo: 'Série', temp, nep, ep: chapter } : null;  // o nome do episódio sem o da série não acha nada
    return own ? { nome: own, tipo: /series|show/i.test(kinds) ? 'Série' : '' } : null;
  }

  // ------------------------------------------------------------ o que foi achado
  const items = new Map(), names = new Map(), brands = new Map(), shapes = new Map();
  let choosing = false, duration = 0;
  const key = (t) => [t.nome, t.temp || '', t.nep || '', t.nep ? '' : t.ep || ''].join('|').toLowerCase();
  function stashes(t, m) {
    const k = key(t), was = items.get(k);
    if (!was) items.set(k, { nome: t.nome, tipo: t.tipo || '', temp: t.temp || '', nep: t.nep || '', ep: t.ep || '', dia: m.dia || '', visto: !!m.visto, on: !!m.visto });
    else {
      if (m.visto && !was.visto) was.on = was.visto = true;
      if (m.dia > was.dia) was.dia = m.dia;
      for (const c of ['tipo', 'temp', 'nep', 'ep']) if (!was[c] && t[c]) was[c] = t[c];
    }
    clearTimeout(duration);
    duration = setTimeout(() => { saves(); paint(); }, 120);
  }
  /** Uma resposta inteira. O nome e o andamento podem vir em objetos separados, ligados pelo id (o Disney+ faz assim). */
  function look(json) {
    if (!json || typeof json !== 'object') return;
    const queue = [json], included = {};
    let nos = 0, has = false;
    if (Array.isArray(json.included)) for (const x of json.included) if (object(x) && x.id && object(x.attributes)) included[x.id] = nameOf(x.attributes.name) || nameOf(x.attributes.title);
    while (queue.length && nos++ < 200000) {
      const o = queue.pop();
      if (Array.isArray(o)) { for (const x of o) if (x && typeof x === 'object') queue.push(x); continue; }
      const ps = parts(o), m = brand(ps), t = title(ps, included);
      const ids = ps.flatMap((p) => IDS.map((k) => p[k])).filter((v) => typeof v === 'string' && v.length > 3);
      if (m && t) stashes(t, m);
      else if (t) for (const i of ids) { names.set(i, t); if (brands.has(i)) stashes(t, brands.get(i)); }
      else if (m) for (const i of ids) { brands.set(i, m); if (names.has(i)) stashes(names.get(i), m); }
      has = has || !!m;
      for (const k in o) {
        const v = o[k];
        if (!v || typeof v !== 'object') continue;
        // {"entityStates": {"<id>": {…}}}: o id é o nome do campo
        if (k.length > 12 && /\d/.test(k) && object(v)) { const x = brand(parts(v)); if (x) { brands.set(k, x); if (names.has(k)) stashes(names.get(k), x); } }
        queue.push(v);
      }
    }
    if (names.size > 20000) names.clear();
    if (has || !items.size) { const n = shapes.size; shape(json); if (!n && shapes.size) { clearTimeout(duration); duration = setTimeout(paint, 120); } }  // o botão do relato
  }
  /** O relato para conserto: só os nomes dos campos e se são texto, número ou sim/não. Nenhum valor. */
  function shape(json) {
    const queue = [[json, '']];
    let nos = 0;
    while (queue.length && nos++ < 20000 && shapes.size < 3000) {
      const [o, c] = queue.shift();
      if (Array.isArray(o)) { for (const x of o.slice(0, 5)) if (x && typeof x === 'object') queue.push([x, `${c}[]`]); continue; }
      for (const k of Object.keys(o).slice(0, 200)) {
        const v = o[k], p = `${c}.${/^[A-Za-z_$][A-Za-z_$]{0,39}$/.test(k) ? k : '*'}`;
        if (v && typeof v === 'object') queue.push([v, p]); else if (v != null) shapes.set(p, { string: 'texto', number: 'número', boolean: 'sim ou não' }[typeof v] || '?');
      }
    }
  }

  // ------------------------------------------------------------ as respostas da página
  const native = { parse: JSON.parse, json: Response.prototype.json, open: XMLHttpRequest.prototype.open };
  const waits = [];
  let isReading = false, alive = true;
  const after = (j) => { if (!alive || !j || typeof j !== 'object') return; waits.push(j); if (!isReading) { isReading = true; setTimeout(advances, 30); } };
  function advances() {
    const j = waits.shift();
    try { look(j); } catch { /* uma resposta esquisita não para a página */ }
    if (waits.length) setTimeout(advances, 0); else isReading = false;
  }
  JSON.parse = function parse(...a) { const v = native.parse.apply(this, a); after(v); return v; };
  Response.prototype.json = function json(...a) { const p = native.json.apply(this, a); p.then(after, () => {}); return p; };
  XMLHttpRequest.prototype.open = function open(...a) {
    this.addEventListener('load', () => { try { if (this.responseType === 'json') after(this.response); } catch { /* a página desistiu do pedido */ } });
    return native.open.apply(this, a);
  };
  function release() { alive = false; JSON.parse = native.parse; Response.prototype.json = native.json; XMLHttpRequest.prototype.open = native.open; }
  function saves() { try { sessionStorage.setItem(STORES, JSON.stringify([...items])); } catch { /* cheio ou proibido: fica só na memória */ } }

  // ------------------------------------------------------------ escolher uma fileira na página
  const cleaned = (s) => sentence(s).replace(/\s*[.,·|-]?\s*(?:selecion[ea]|clique|toque|pressione|select|click|press)\b.*$/i, '').replace(/^(?:assistir|continuar assistindo|continue watching|watch|play|imagem de|poster de|capa de)[:\s]+/i, '').trim();
  function nameOfCard(c) {
    const img = c.querySelector('img[alt]'), h = c.querySelector('h1,h2,h3,h4,h5,h6,[class*="title" i],[class*="titulo" i]');
    const label = c.getAttribute('aria-label') || (c.querySelector('[aria-label]') || { getAttribute: () => '' }).getAttribute('aria-label');
    return [h && h.textContent, img && img.alt, label, c.getAttribute('title')].map(cleaned).filter((x) => x.length > 1 && x.length < 120)[0] || '';
  }
  /** Os cartões da fileira do lugar tocado: sobe até um elemento com três ou mais filhos que têm nome. */
  function lane(target) {
    for (let e = target, n = 0; e && e !== document.body && n < 14; e = e.parentElement, n++) {
      const l = [...e.children].map((c) => nameOfCard(c)).filter(Boolean);
      if (l.length > 2 && new Set(l).size > 2) return [...new Set(l)];
    }
    const one = target.closest('a,button,li,[role="link"],[role="button"],article'), s = one && nameOfCard(one);
    return s ? [s] : [];
  }
  function didPlay(ev) {
    if (!choosing || ev.composedPath().includes(home)) return;
    ev.preventDefault(); ev.stopImmediatePropagation();
    if (ev.type !== 'click') return;
    const l = lane(ev.target);
    choosing = false;
    for (const name of l) stashes({ nome: name, tipo: '' }, { visto: true, dia: '' });
    messageLeft = l.length ? `${l.length} ${l.length === 1 ? 'título entrou' : 'títulos entraram'}. Desmarque o que você não viu.` : 'Não achei títulos nesse lugar. Toque na capa de um título.';
    paint();
  }
  const TAPS = ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click'];
  TAPS.forEach((t) => window.addEventListener(t, didPlay, true));

  // ------------------------------------------------------------ a janelinha
  const home = document.createElement('div'), root = home.attachShadow({ mode: 'open' }), sheet = new CSSStyleSheet();
  let messageLeft = '';
  sheet.replaceSync(`:host{all:initial;position:fixed;right:16px;bottom:16px;z-index:2147483647;width:min(380px,calc(100vw - 32px));font:400 15px/1.4 system-ui,sans-serif;color:#f3f2f7}
    *{box-sizing:border-box} .j{display:flex;flex-direction:column;gap:14px;max-height:min(640px,calc(100vh - 32px));padding:18px;border:1px solid #3a3750;border-radius:18px;background:#17151f;box-shadow:0 12px 40px rgba(0,0,0,.5)}
    h2{margin:0;font-size:20px;line-height:1.2} p{margin:0;color:#c5c2d3} ul{list-style:none;margin:0;padding:0;overflow:auto;min-height:0;overscroll-behavior:contain}
    label{display:flex;gap:12px;align-items:center;padding:9px 2px;cursor:pointer} li+li{border-top:1px solid #2b2839} label span{min-width:0;overflow-wrap:anywhere} small{display:block;color:#a5a1b8;font-size:13px}
    input{appearance:none;flex:none;width:26px;height:26px;margin:0;border:2px solid #6d688a;border-radius:50%;cursor:pointer} input:checked{border-color:#b69cff;background:radial-gradient(circle,#b69cff 0 48%,transparent 52%)}
    .b{display:grid;gap:8px} button{min-height:50px;padding:0 16px;border:1.5px solid #6d688a;border-radius:12px;background:none;color:inherit;font:500 15px/1.2 system-ui,sans-serif;cursor:pointer}
    button.p{border-color:#1a7f37;background:#1a7f37;color:#fff;font-weight:600} button:disabled{opacity:.5;cursor:default} :focus-visible{outline:2px solid #b69cff;outline-offset:2px} [hidden]{display:none!important}`);
  root.adoptedStyleSheets = [sheet];
  const el = (tag, text, more) => { const e = Object.assign(document.createElement(tag), more); if (text) e.textContent = text; return e; };
  const bt = (text, does, className) => el('button', text, { type: 'button', className: className || '', onclick: does });
  function paint() {
    if (!alive) return;
    const l = [...items.values()], n = l.filter((x) => x.on).length, focus = root.activeElement && root.activeElement.dataset.k, top = root.querySelector('ul') ? root.querySelector('ul').scrollTop : 0;
    const j = el('div', '', { className: 'j' });
    j.setAttribute('role', 'dialog'); j.setAttribute('aria-label', 'OdisseIA: o que já vi');
    j.append(el('h2', 'OdisseIA: o que já vi'));
    j.append(el('p', choosing ? 'Toque na capa de um título. Os outros da mesma fileira entram junto.' : messageLeft || (l.length ? 'Abra mais séries e filmes para a lista crescer. Os começados vêm sem marca.' : 'Abra no site as séries e os filmes que você já viu. Eles entram aqui sozinhos.')));
    if (l.length) {
      const ul = el('ul');
      for (const [k, x] of items) {
        const li = el('li'), lb = el('label'), c = el('input', '', { type: 'checkbox', checked: x.on, onchange: () => { x.on = c.checked; saves(); paint(); } }), s = el('span', x.nome);
        c.dataset.k = k;
        const where = [x.temp || x.nep ? `${x.temp ? `T${x.temp}` : ''}${x.nep ? `E${x.nep}` : ''}` : x.ep, x.dia && x.dia.split('-').reverse().join('/'), x.visto ? '' : 'começado'].filter(Boolean).join(' · ');
        if (where) s.append(el('small', where));
        lb.append(c, s); li.append(lb); ul.append(li);
      }
      j.append(ul);
    }
    const b = el('div', '', { className: 'b' });
    if (l.length) { const g = bt(n ? `Baixar a lista (${n})` : 'Baixar a lista', lowers, 'p'); g.disabled = !n; b.append(g); }
    b.append(bt(choosing ? 'Cancelar' : 'Escolher uma fileira da página', () => { choosing = !choosing; messageLeft = ''; paint(); }));
    if (!l.length && shapes.size) b.append(bt('Não entrou nada? Baixar o relato', accountText));
    b.append(bt('Fechar', closes));
    j.append(b);
    root.replaceChildren(j);
    const ul = j.querySelector('ul');
    if (ul) ul.scrollTop = top;
    if (focus) { const f = [...root.querySelectorAll('input')].find((x) => x.dataset.k === focus); if (f) f.focus({ preventScroll: true }); }
  }
  function goesDown(name, kind, text) {
    const a = el('a', '', { href: URL.createObjectURL(new Blob([text], { type: kind })), download: name });
    root.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  }
  const service = () => location.hostname.replace(/^(?:www|play|tv)\./, '').split('.')[0].replace(/[^a-z0-9]/gi, '') || 'streaming';
  function lowers() {
    // o nome que começa com = + - @ ganha um espaço: o Excel leria uma conta
    const c = (v) => { const s = String(v == null ? '' : v); return `"${(/^[=+\-@]/.test(s) ? ` ${s}` : s).replace(/"/g, '""')}"`; };
    const ls = [...items.values()].filter((x) => x.on).map((x) => [x.nome, x.tipo, x.temp, x.nep, x.ep, x.dia].map(c).join(','));
    goesDown(`ja-vi-${service()}.csv`, 'text/csv', `\ufeff${['Título', 'Tipo', 'Temporada', 'Número do episódio', 'Episódio', 'Data'].map(c).join(',')}\r\n${ls.join('\r\n')}\r\n`);
    messageLeft = 'Baixado. No OdisseIA, toque em Escolher arquivo.';
    paint();
  }
  function accountText() {
    goesDown(`relato-${service()}.json`, 'application/json', JSON.stringify({ site: service(), titulos: items.size, campos: Object.fromEntries(shapes) }, null, 1));
    messageLeft = 'Baixado. O relato só tem os nomes dos campos, sem nenhum título.';
    paint();
  }
  function closes() {
    release();
    TAPS.forEach((t) => window.removeEventListener(t, didPlay, true));
    try { sessionStorage.removeItem(STORES); } catch { /* nada guardado */ }
    clearTimeout(duration);
    home.remove();
    delete window[ME];
  }
  window[ME] = { shows: () => { if (!home.isConnected) document.documentElement.append(home); paint(); } };

  try { for (const [k, x] of native.parse(sessionStorage.getItem(STORES) || '[]')) items.set(k, x); } catch { /* começa vazia */ }
  // o que a página trouxe pronto, antes de colar isto
  for (const s of document.querySelectorAll('script[type="application/json"]')) { try { after(native.parse(s.textContent)); } catch { /* não é JSON */ } }
  window[ME].shows();
})();
