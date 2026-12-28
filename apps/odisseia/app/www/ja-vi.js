/* OdisseIA 0.91.0: o que já vi no Disney+, na
   HBO Max, no Globoplay e na Apple TV, que não têm um arquivo para baixar. A pessoa cola isto no Console do site do streaming, com a
   conta dela já aberta, e baixa uma planilha para o Importar o que já vi.

   O que ele faz: olha as respostas que a própria página já recebe e guarda o nome, a temporada, o episódio e o dia do que está marcado
   como visto. O que ele não faz: não pede nem lê senha, cookie ou chave, não faz pedido nenhum e não manda nada para lugar nenhum. Os
   nomes ficam nesta aba até a pessoa fechar a janela. Só JavaScript do navegador, sem innerHTML (as páginas proíbem). */
(() => {
  'use strict';
  const EU = '__odisseiaJaVi', GUARDA = 'odisseia-ja-vi';
  if (window[EU]) { window[EU].mostra(); return; }

  // ------------------------------------------------------------ o que é um visto
  const objeto = (v) => !!v && typeof v === 'object' && !Array.isArray(v);
  const frase = (v) => typeof v === 'string' && v.trim() && v.length < 200 && !/^https?:|^urn:/.test(v) ? v.replace(/\s+/g, ' ').trim() : '';
  const inteiro = (v) => { const n = typeof v === 'string' && /^\d{1,4}$/.test(v) ? +v : v; return Number.isInteger(n) && n > 0 && n < 5000 ? n : 0; };
  const pega = (o, chaves, le) => { for (const k of chaves) { const v = le(o[k]); if (v) return v; } return le(undefined) || ''; };

  const ONDE = ['attributes', 'visuals', 'viewingHistory', 'userState', 'progress', 'playState', 'watchState', 'personalization', 'playhead'];
  const VISTO = ['completed', 'fullyWatched', 'fully_watched', 'isWatched', 'watched', 'isCompleted', 'isFullyWatched', 'hasBeenWatched'];
  const COMECOU = ['viewed', 'started', 'isInProgress'];
  const PORCENTO = ['progressPercentage', 'percentWatched', 'percentageWatched', 'watchedPercentage', 'percentComplete', 'completionPercentage', 'progressPercent'];
  const POSICAO = ['watchedProgress', 'milliseconds_watched', 'millisecondsWatched', 'watchedMilliseconds', 'playheadPosition', 'resumePosition', 'resumeTime'];
  const TAMANHO = ['duration', 'runtime', 'durationMs', 'runtimeMs', 'runtimeMillis', 'durationInMilliseconds', 'videoDuration'];
  const QUANDO = ['lastReportedTimestamp', 'lastWatchedAt', 'lastWatchedDate', 'lastWatched', 'watchedAt', 'watched_at', 'lastPlayedAt', 'lastPlayed', 'lastViewedAt', 'viewedAt', 'lastStartedTimestamp'];
  const IDS = ['pid', 'id', 'contentId', 'videoId', 'video_id', 'entityId', 'adamId'];
  const SERIE = ['seriesTitle', 'showTitle', 'seriesName', 'showName', 'programTitle', 'parentTitle', 'grandparentTitle'];
  const NOME = ['title', 'name', 'headline', 'fullTitle', 'titleText'];
  const FORA = /trailer|clip|extra|bonus|promo|preview|teaser|excerpt|live|channel|event/i;

  /** O dia no horário de quem vê: de um texto ISO, de segundos ou de milésimos. */
  function dia(v) {
    const d = typeof v === 'number' ? new Date(v < 1e11 ? v * 1000 : v) : typeof v === 'string' && /^\d{4}-\d\d-\d\d/.test(v) ? new Date(v.length === 10 ? `${v}T12:00:00` : v) : null;
    if (!d || isNaN(d) || d.getFullYear() < 2007 || d > Date.now() + 864e5) return '';
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  }
  /** O objeto e as partes dele em que os serviços guardam o nome e o andamento, até dois degraus. */
  function partes(o) {
    const l = [o];
    for (const k of ONDE) if (objeto(o[k])) { l.push(o[k]); for (const j of ONDE) if (objeto(o[k][j])) l.push(o[k][j]); }
    return l;
  }
  /** {visto, dia} de um objeto que diz se foi visto, ou null. */
  function marca(ps) {
    const um = (ks, le) => { for (const p of ps) { const v = pega(p, ks, le); if (v !== '') return v; } return ''; };
    const sim = (v) => v === true || '', num = (v) => typeof v === 'number' && isFinite(v) && v >= 0 ? v : '';
    let pct = um(PORCENTO, num);
    if (pct !== '' && pct > 0 && pct <= 1 && !Number.isInteger(pct)) pct *= 100;
    let pos = um(POSICAO, num);
    const vh = ps.find((p) => p.position != null && (p.viewed != null || p.completed != null));
    if (pos === '' && vh) pos = num(vh.position);
    const tam = um(TAMANHO, num);
    if (pct === '' && pos && tam) { let r = pos / tam; if (r > 20) r /= 1000; if (r <= 1.05) pct = r * 100; }
    const visto = um(VISTO, sim) === true || (pct !== '' && pct >= 90);
    if (!visto && !(pct > 0) && !(pos > 0) && um(COMECOU, sim) !== true) return null;
    return { visto, dia: um(QUANDO, dia) };
  }
  /** O nome de um título que pode vir escrito, num objeto {headline, name…} ou numa lista de textos por idioma. */
  const nomeDe = (v) => frase(v) || (objeto(v) ? pega(v, [...NOME, 'full', 'default', 'content'], (x) => frase(x) || (objeto(x) ? frase(x.name) || frase(x.headline) || frase(x.title) : '')) : '');

  /** {nome, tipo, temp, nep, ep} do que o objeto descreve, ou null. */
  function titulo(ps, incluidos) {
    const um = (ks, le) => { for (const p of ps) { const v = pega(p, ks, le); if (v) return v; } return ''; };
    const o = ps[0], tipos = ['videoType', 'contentType', 'kind', 'type', 'programType'].map((k) => ps.map((p) => p[k]).filter((v) => typeof v === 'string').join(' ')).join(' ');
    const pai = ps.map((p) => ['show', 'series', 'program', 'parentShow'].map((k) => p[k]).find(objeto) || (objeto(p.title) && p.title.headline ? p.title : null)).find(Boolean);
    const rel = objeto(o.relationships) && ['show', 'series'].map((k) => o.relationships[k]).find((r) => objeto(r) && objeto(r.data));
    const temp = um(['seasonNumber', 'season_number', 'relatedSeasonNumber'], inteiro) || um(['season'], (v) => inteiro(objeto(v) ? v.number || v.seasonNumber : v));
    const nep = um(['episodeNumber', 'episode_number', 'relatedEpisodeNumber'], inteiro);
    const filme = /movie|film/i.test(tipos) || (pai && /movie|film/i.test(String(pai.type || pai.kind || '')));
    if (!filme && FORA.test(tipos) && !/episode/i.test(tipos)) return null;
    const proprio = um(NOME, (v) => v === pai ? '' : nomeDe(v)), serie = um(SERIE, frase) || (pai && nomeDe(pai)) || (rel && incluidos[rel.data.id]) || '';
    const capitulo = um(['episodeTitle', 'episodeName'], nomeDe);
    if (filme) return proprio || serie ? { nome: (pai && serie) || proprio, tipo: 'Filme' } : null;
    if (serie && (nep || temp || (proprio && proprio !== serie))) return { nome: serie, tipo: 'Série', temp, nep, ep: capitulo || (proprio !== serie ? proprio : '') };
    if (proprio && (nep || capitulo)) return capitulo ? { nome: proprio, tipo: 'Série', temp, nep, ep: capitulo } : null;  // o nome do episódio sem o da série não acha nada
    return proprio ? { nome: proprio, tipo: /series|show/i.test(tipos) ? 'Série' : '' } : null;
  }

  // ------------------------------------------------------------ o que foi achado
  const itens = new Map(), nomes = new Map(), marcas = new Map(), formas = new Map();
  let escolhendo = false, tempo = 0;
  const chave = (t) => [t.nome, t.temp || '', t.nep || '', t.nep ? '' : t.ep || ''].join('|').toLowerCase();
  function guarda(t, m) {
    const k = chave(t), era = itens.get(k);
    if (!era) itens.set(k, { nome: t.nome, tipo: t.tipo || '', temp: t.temp || '', nep: t.nep || '', ep: t.ep || '', dia: m.dia || '', visto: !!m.visto, on: !!m.visto });
    else {
      if (m.visto && !era.visto) era.on = era.visto = true;
      if (m.dia > era.dia) era.dia = m.dia;
      for (const c of ['tipo', 'temp', 'nep', 'ep']) if (!era[c] && t[c]) era[c] = t[c];
    }
    clearTimeout(tempo);
    tempo = setTimeout(() => { salva(); pinta(); }, 120);
  }
  /** Uma resposta inteira. O nome e o andamento podem vir em objetos separados, ligados pelo id (o Disney+ faz assim). */
  function olha(json) {
    if (!json || typeof json !== 'object') return;
    const fila = [json], incluidos = {};
    let nos = 0, tem = false;
    if (Array.isArray(json.included)) for (const x of json.included) if (objeto(x) && x.id && objeto(x.attributes)) incluidos[x.id] = nomeDe(x.attributes.name) || nomeDe(x.attributes.title);
    while (fila.length && nos++ < 200000) {
      const o = fila.pop();
      if (Array.isArray(o)) { for (const x of o) if (x && typeof x === 'object') fila.push(x); continue; }
      const ps = partes(o), m = marca(ps), t = titulo(ps, incluidos);
      const ids = ps.flatMap((p) => IDS.map((k) => p[k])).filter((v) => typeof v === 'string' && v.length > 3);
      if (m && t) guarda(t, m);
      else if (t) for (const i of ids) { nomes.set(i, t); if (marcas.has(i)) guarda(t, marcas.get(i)); }
      else if (m) for (const i of ids) { marcas.set(i, m); if (nomes.has(i)) guarda(nomes.get(i), m); }
      tem = tem || !!m;
      for (const k in o) {
        const v = o[k];
        if (!v || typeof v !== 'object') continue;
        // {"entityStates": {"<id>": {…}}}: o id é o nome do campo
        if (k.length > 12 && /\d/.test(k) && objeto(v)) { const x = marca(partes(v)); if (x) { marcas.set(k, x); if (nomes.has(k)) guarda(nomes.get(k), x); } }
        fila.push(v);
      }
    }
    if (nomes.size > 20000) nomes.clear();
    if (tem || !itens.size) { const n = formas.size; forma(json); if (!n && formas.size) { clearTimeout(tempo); tempo = setTimeout(pinta, 120); } }  // o botão do relato
  }
  /** O relato para conserto: só os nomes dos campos e se são texto, número ou sim/não. Nenhum valor. */
  function forma(json) {
    const fila = [[json, '']];
    let nos = 0;
    while (fila.length && nos++ < 20000 && formas.size < 3000) {
      const [o, c] = fila.shift();
      if (Array.isArray(o)) { for (const x of o.slice(0, 5)) if (x && typeof x === 'object') fila.push([x, `${c}[]`]); continue; }
      for (const k of Object.keys(o).slice(0, 200)) {
        const v = o[k], p = `${c}.${/^[A-Za-z_$][A-Za-z_$]{0,39}$/.test(k) ? k : '*'}`;
        if (v && typeof v === 'object') fila.push([v, p]); else if (v != null) formas.set(p, { string: 'texto', number: 'número', boolean: 'sim ou não' }[typeof v] || '?');
      }
    }
  }

  // ------------------------------------------------------------ as respostas da página
  const nativo = { parse: JSON.parse, json: Response.prototype.json, open: XMLHttpRequest.prototype.open };
  const espera = [];
  let lendo = false, vivo = true;
  const depois = (j) => { if (!vivo || !j || typeof j !== 'object') return; espera.push(j); if (!lendo) { lendo = true; setTimeout(anda, 30); } };
  function anda() {
    const j = espera.shift();
    try { olha(j); } catch (e) { /* uma resposta esquisita não para a página */ }
    if (espera.length) setTimeout(anda, 0); else lendo = false;
  }
  JSON.parse = function parse(...a) { const v = nativo.parse.apply(this, a); depois(v); return v; };
  Response.prototype.json = function json(...a) { const p = nativo.json.apply(this, a); p.then(depois, () => {}); return p; };
  XMLHttpRequest.prototype.open = function open(...a) {
    this.addEventListener('load', () => { try { if (this.responseType === 'json') depois(this.response); } catch (e) { /* a página desistiu do pedido */ } });
    return nativo.open.apply(this, a);
  };
  function solta() { vivo = false; JSON.parse = nativo.parse; Response.prototype.json = nativo.json; XMLHttpRequest.prototype.open = nativo.open; }
  function salva() { try { sessionStorage.setItem(GUARDA, JSON.stringify([...itens])); } catch (e) { /* cheio ou proibido: fica só na memória */ } }

  // ------------------------------------------------------------ escolher uma fileira na página
  const limpo = (s) => frase(s).replace(/\s*[.,·|-]?\s*(?:selecion[ea]|clique|toque|pressione|select|click|press)\b.*$/i, '').replace(/^(?:assistir|continuar assistindo|continue watching|watch|play|imagem de|poster de|capa de)[:\s]+/i, '').trim();
  function nomeDoCartao(c) {
    const img = c.querySelector('img[alt]'), h = c.querySelector('h1,h2,h3,h4,h5,h6,[class*="title" i],[class*="titulo" i]');
    const rotulo = c.getAttribute('aria-label') || (c.querySelector('[aria-label]') || { getAttribute: () => '' }).getAttribute('aria-label');
    return [h && h.textContent, img && img.alt, rotulo, c.getAttribute('title')].map(limpo).filter((x) => x.length > 1 && x.length < 120)[0] || '';
  }
  /** Os cartões da fileira do lugar tocado: sobe até um elemento com três ou mais filhos que têm nome. */
  function fileira(alvo) {
    for (let e = alvo, n = 0; e && e !== document.body && n < 14; e = e.parentElement, n++) {
      const l = [...e.children].map((c) => nomeDoCartao(c)).filter(Boolean);
      if (l.length > 2 && new Set(l).size > 2) return [...new Set(l)];
    }
    const um = alvo.closest('a,button,li,[role="link"],[role="button"],article'), s = um && nomeDoCartao(um);
    return s ? [s] : [];
  }
  function tocou(ev) {
    if (!escolhendo || ev.composedPath().includes(casa)) return;
    ev.preventDefault(); ev.stopImmediatePropagation();
    if (ev.type !== 'click') return;
    const l = fileira(ev.target);
    escolhendo = false;
    for (const nome of l) guarda({ nome, tipo: '' }, { visto: true, dia: '' });
    recado = l.length ? `${l.length} ${l.length === 1 ? 'título entrou' : 'títulos entraram'}. Desmarque o que você não viu.` : 'Não achei títulos nesse lugar. Toque na capa de um título.';
    pinta();
  }
  const TOQUES = ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click'];
  TOQUES.forEach((t) => window.addEventListener(t, tocou, true));

  // ------------------------------------------------------------ a janelinha
  const casa = document.createElement('div'), raiz = casa.attachShadow({ mode: 'open' }), folha = new CSSStyleSheet();
  let recado = '';
  folha.replaceSync(`:host{all:initial;position:fixed;right:16px;bottom:16px;z-index:2147483647;width:min(380px,calc(100vw - 32px));font:400 15px/1.4 system-ui,sans-serif;color:#f3f2f7}
    *{box-sizing:border-box} .j{display:flex;flex-direction:column;gap:14px;max-height:min(640px,calc(100vh - 32px));padding:18px;border:1px solid #3a3750;border-radius:18px;background:#17151f;box-shadow:0 12px 40px rgba(0,0,0,.5)}
    h2{margin:0;font-size:20px;line-height:1.2} p{margin:0;color:#c5c2d3} ul{list-style:none;margin:0;padding:0;overflow:auto;min-height:0;overscroll-behavior:contain}
    label{display:flex;gap:12px;align-items:center;padding:9px 2px;cursor:pointer} li+li{border-top:1px solid #2b2839} label span{min-width:0;overflow-wrap:anywhere} small{display:block;color:#a5a1b8;font-size:13px}
    input{appearance:none;flex:none;width:26px;height:26px;margin:0;border:2px solid #6d688a;border-radius:50%;cursor:pointer} input:checked{border-color:#b69cff;background:radial-gradient(circle,#b69cff 0 48%,transparent 52%)}
    .b{display:grid;gap:8px} button{min-height:50px;padding:0 16px;border:1.5px solid #6d688a;border-radius:12px;background:none;color:inherit;font:500 15px/1.2 system-ui,sans-serif;cursor:pointer}
    button.p{border-color:#1a7f37;background:#1a7f37;color:#fff;font-weight:600} button:disabled{opacity:.5;cursor:default} :focus-visible{outline:2px solid #b69cff;outline-offset:2px} [hidden]{display:none!important}`);
  raiz.adoptedStyleSheets = [folha];
  const el = (tag, texto, mais) => { const e = Object.assign(document.createElement(tag), mais); if (texto) e.textContent = texto; return e; };
  const bt = (texto, faz, classe) => el('button', texto, { type: 'button', className: classe || '', onclick: faz });
  function pinta() {
    if (!vivo) return;
    const l = [...itens.values()], n = l.filter((x) => x.on).length, foco = raiz.activeElement && raiz.activeElement.dataset.k, topo = raiz.querySelector('ul') ? raiz.querySelector('ul').scrollTop : 0;
    const j = el('div', '', { className: 'j' });
    j.setAttribute('role', 'dialog'); j.setAttribute('aria-label', 'OdisseIA: o que já vi');
    j.append(el('h2', 'OdisseIA: o que já vi'));
    j.append(el('p', escolhendo ? 'Toque na capa de um título. Os outros da mesma fileira entram junto.' : recado || (l.length ? 'Abra mais séries e filmes para a lista crescer. Os começados vêm sem marca.' : 'Abra no site as séries e os filmes que você já viu. Eles entram aqui sozinhos.')));
    if (l.length) {
      const ul = el('ul');
      for (const [k, x] of itens) {
        const li = el('li'), lb = el('label'), c = el('input', '', { type: 'checkbox', checked: x.on, onchange: () => { x.on = c.checked; salva(); pinta(); } }), s = el('span', x.nome);
        c.dataset.k = k;
        const onde = [x.temp || x.nep ? `${x.temp ? `T${x.temp}` : ''}${x.nep ? `E${x.nep}` : ''}` : x.ep, x.dia && x.dia.split('-').reverse().join('/'), x.visto ? '' : 'começado'].filter(Boolean).join(' · ');
        if (onde) s.append(el('small', onde));
        lb.append(c, s); li.append(lb); ul.append(li);
      }
      j.append(ul);
    }
    const b = el('div', '', { className: 'b' });
    if (l.length) { const g = bt(n ? `Baixar a lista (${n})` : 'Baixar a lista', baixa, 'p'); g.disabled = !n; b.append(g); }
    b.append(bt(escolhendo ? 'Cancelar' : 'Escolher uma fileira da página', () => { escolhendo = !escolhendo; recado = ''; pinta(); }));
    if (!l.length && formas.size) b.append(bt('Não entrou nada? Baixar o relato', relato));
    b.append(bt('Fechar', fecha));
    j.append(b);
    raiz.replaceChildren(j);
    const ul = j.querySelector('ul');
    if (ul) ul.scrollTop = topo;
    if (foco) { const f = [...raiz.querySelectorAll('input')].find((x) => x.dataset.k === foco); if (f) f.focus({ preventScroll: true }); }
  }
  function desce(nome, tipo, texto) {
    const a = el('a', '', { href: URL.createObjectURL(new Blob([texto], { type: tipo })), download: nome });
    raiz.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  }
  const servico = () => location.hostname.replace(/^(?:www|play|tv)\./, '').split('.')[0].replace(/[^a-z0-9]/gi, '') || 'streaming';
  function baixa() {
    // o nome que começa com = + - @ ganha um espaço: o Excel leria uma conta
    const c = (v) => { const s = String(v == null ? '' : v); return `"${(/^[=+\-@]/.test(s) ? ` ${s}` : s).replace(/"/g, '""')}"`; };
    const ls = [...itens.values()].filter((x) => x.on).map((x) => [x.nome, x.tipo, x.temp, x.nep, x.ep, x.dia].map(c).join(','));
    desce(`ja-vi-${servico()}.csv`, 'text/csv', `\ufeff${['Título', 'Tipo', 'Temporada', 'Número do episódio', 'Episódio', 'Data'].map(c).join(',')}\r\n${ls.join('\r\n')}\r\n`);
    recado = 'Baixado. No OdisseIA, toque em Escolher arquivo.';
    pinta();
  }
  function relato() {
    desce(`relato-${servico()}.json`, 'application/json', JSON.stringify({ site: servico(), titulos: itens.size, campos: Object.fromEntries(formas) }, null, 1));
    recado = 'Baixado. O relato só tem os nomes dos campos, sem nenhum título.';
    pinta();
  }
  function fecha() {
    solta();
    TOQUES.forEach((t) => window.removeEventListener(t, tocou, true));
    try { sessionStorage.removeItem(GUARDA); } catch (e) { /* nada guardado */ }
    clearTimeout(tempo);
    casa.remove();
    delete window[EU];
  }
  window[EU] = { mostra: () => { if (!casa.isConnected) document.documentElement.append(casa); pinta(); } };

  try { for (const [k, x] of nativo.parse(sessionStorage.getItem(GUARDA) || '[]')) itens.set(k, x); } catch (e) { /* começa vazia */ }
  // o que a página trouxe pronto, antes de colar isto
  for (const s of document.querySelectorAll('script[type="application/json"]')) { try { depois(nativo.parse(s.textContent)); } catch (e) { /* não é JSON */ } }
  window[EU].mostra();
})();
