/* O editor de um quadro e a prévia. */
import { action, handle, api, askFor } from "../api/server.js";
import { rdClosedApps } from "../components/fields.js";
import { $, ic } from "../components/icons.js";
import { toSee } from "../components/news-badge.js";
import { bqAttr, searchField, nothingFound } from "../components/search.js";
import { CR_RECURRINGS, NO_STYLE, ownItems } from "../components/window.js";
import { reportToPanel, saidVisit, panelVisit } from "../core/panel-messages.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { hdr, foldAllB, label, setNoFold, rowTitle } from "../core/theme.js";
import { attrs, classes, draw, html, keyedRow, keyedRows, nothing, chunks, renderInto, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { BLOCK_IDS, BLOCKS_Q, IC_MODEL, SUB_RECURRING, blockOf, recurringSample, icList, modelOf, subList } from "./boards.js";
import { withBlocks } from "./find-things.js";
import { pageCard, scoreboardNowCard, photoUrl } from "./home.js";
import { copiesOf, photosSource } from "./photos-source.js";
import { deleteFooter, confirms } from "./settings-data.js";

/* A Prévia da janela do quadro. A lista como a janela está agora (editorList, a mesma que o Salvar grava) vai para o POST
   /api/quadro/previa, que devolve a página sem gravar; o cartão é o dos Gráficos. Cada mudança pede de novo, PREVIEW_MS depois; a
   resposta de um pedido que já mudou fica de fora. O que só a Tela cheia da CronologIA desenha mostra a frase do que é (SUB_RECURRING), sem
   pedir. */
const PREVIEW_MS = 300;
// Com a janela aberta e sem mudança, a Prévia pede de novo de tempos em tempos (os sensores e os apps mudam com o tempo)
const LIVE_PREVIEW_MS = window.CORRERIA_PREVIA_VIVA || 30000;
let livePreview = 0;
const limitsOf = ready => (S.e.quadro.limites || {})[ready] || [];  // os quadros que avisam a partir de um número
export const editorList = qd => ({ nome: String(qd.nome || '').trim(), ...(qd.pronta ? { pronta: qd.pronta } : {}),
  sensores: qd.pronta && qd.modo !== 'escolher' ? [] : qd.sensores.map(s => ({ id: s.id, ...(s.nome ? { nome: s.nome } : {}) })),
  ...(NO_STYLE.includes(qd.pronta) ? {} : { estilo: qd.estilo, colunas: qd.colunas }),  // o servidor guarda só o que não é o de início
  ...(qd.pronta === 'placar' && qd.tamanho === 'compacto' ? { tamanho: 'compacto' } : {}),
  ...(qd.pronta === 'fotos' ? { album: String(qd.album || '').trim(), ...(qd.origem ? { origem: qd.origem } : {}), ...copiesOf(qd) } : {}),
  ...(limitsOf(qd.pronta).length ? { limites: Object.fromEntries(Object.entries(qd.limites || {}).filter(([, v]) => String(v).trim()).map(([k, v]) => [k, Number(v)])) } : {}),
  ...(!!qd.visita === visitDisappears({ pronta: qd.pronta }) ? {} : { some_visita: !!qd.visita }) });  // Só o que não é o de início
export function setBoardLimit(k, v) {  // Em branco, vale o da tabela
  S.qd.limites = { ...S.qd.limites, [k]: v };
  if (S.qdVer) { schedulePreview(); renderPreview(); }
}
export const visitDisappears = l => typeof l.some_visita === 'boolean' ? l.some_visita : ((S.e.quadro || {}).some_visita || []).includes(l.pronta);
let previewWait = null;
export function schedulePreview() {
  const qd = S.qd;
  if (!qd || CR_RECURRINGS.includes(qd.pronta)) return;
  const itemList = editorList(qd), sig = JSON.stringify(itemList), P = S.qdPrev && S.qdPrev.de === qd ? S.qdPrev : null;
  if (P && P.sig === sig) return;
  S.qdPrev = { ...(P || {}), de: qd, sig, lendo: true };
  clearTimeout(previewWait);
  previewWait = setTimeout(async () => {
    let r;
    try { r = toSee(await api.post('quadro/previa', { lista: itemList })); } catch (err) { r = { erro: err.message }; }
    if (!S.qdPrev || S.qdPrev.de !== S.qd || S.qdPrev.sig !== sig) return;  // mudou de novo (ou fechou): vale o pedido seguinte
    // Exemplo, a página montada com a casa inventada (nada na casa para esse quadro ainda)
    S.qdPrev = { de: qd, sig, pagina: r.pagina || null, exemplo: !!r.exemplo, vazio: r.vazio || '', erro: r.erro || '' };
    renderPreview();
    clearTimeout(livePreview);
    livePreview = setTimeout(() => { if (S.qdVer && S.qd === qd && S.qdPrev && S.qdPrev.de === qd && S.qdPrev.sig === sig) { S.qdPrev.sig = ''; schedulePreview(); } }, LIVE_PREVIEW_MS);
  }, P ? PREVIEW_MS : 0);
}
function previewCard(p) {
  setNoFold(true);
  try { return p.placar ? scoreboardNowCard(p) : pageCard(p); } finally { setNoFold(false); }
}
function previewBody() {
  const qd = S.qd, P = S.qdPrev && S.qdPrev.de === qd ? S.qdPrev : null;
  const nothingVal = (b, sentence) => { setNoFold(true); try { return html`<section class="card now-page board-preview-nothing">${hdr(icList(qd), qd.nome || 'Novo quadro')}<p class="board-preview-phrase">${b ? html`<b>${b}</b>` : ''}<span>${sentence}</span></p></section>`; } finally { setNoFold(false); } };
  if (CR_RECURRINGS.includes(qd.pronta)) return html`<p class="board-preview-example">${ic('info', 'ic-s')}<span>Exemplo. ${SUB_RECURRING[qd.pronta]}</span></p>${previewCard(recurringSample(qd))}`;
  if (!P || (!P.pagina && !P.vazio && !P.erro)) return html`<p class="empty-text">Abrindo…</p>`;
  if (P.erro) return html`<p class="empty-text board-preview-error">${P.erro}</p>`;
  if (!P.pagina) return nothingVal(P.vazio, qd.pronta ? subList(qd) : 'Os sensores que você escolher.');
  // O exemplo sem o aviso em cima; o corpo leva a classe .example (previewSample)
  return previewCard(P.pagina);
}
const previewSample = () => !!(S.qd && !CR_RECURRINGS.includes(S.qd.pronta) && S.qdPrev && S.qdPrev.de === S.qd && S.qdPrev.exemplo && S.qdPrev.pagina && !S.qdPrev.erro);
const previewReading = () => !!(S.qdPrev && S.qdPrev.de === S.qd && S.qdPrev.lendo && (S.qdPrev.pagina || S.qdPrev.vazio));
export function renderPreview() {
  const box = document.getElementById('qd-previa-corpo');
  if (!box || !S.qd) return;
  // a tela não pula: no celular, com a Prévia lá em cima, fora da vista, o que muda de altura nela vai para a rolagem, e o campo que a pessoa está
  // vendo fica no mesmo lugar (a janela tem o overflow-anchor: none, então só esta conta vale)
  const dlg = box.closest('.window'), before = box.offsetHeight, above = !!dlg && box.getBoundingClientRect().top < dlg.getBoundingClientRect().top;
  draw(previewBody(), box);
  box.classList.toggle('reading', previewReading());
  box.classList.toggle('example', previewSample());
  if (above && box.offsetHeight !== before) dlg.scrollTop += box.offsetHeight - before;
}
// A janelinha da Prévia, por cima do editor (o corpo é inert: só para ver; o Tab e o toque passam por ele), com Como mostrar, Colunas e Tamanho; o
// olho de cada opção de O que mostrar abre (e escolhe a opção), o X, o Esc, o Voltar e o toque fora fecham
const peekBoard = (v, name) => html`<button type="button" class="bt-icon board-view-ic" data-a="qd-ver" data-v="${v}" aria-label="Prévia de ${name}" title="Prévia">${ic('eye', 'ic-s')}</button>`;
export const previewWindow = () => html`<div class="board-view-backdrop" id="qd-ver" data-a="qd-ver-fora"><div class="board-view-box" role="dialog" aria-modal="true" aria-labelledby="qd-ver-t" tabindex="-1">
      <div class="window-header"><span class="rot-ic">${ic('eye')}</span><h2 id="qd-ver-t">Prévia</h2>${foldAllB('.fold-field', '#qd-ver .board-view-box', { inHeader: true })}<button class="bt-icon" data-a="qd-ver-fechar" tabindex="-1" aria-label="Fechar">${ic('x')}</button></div>
      ${boardVisuals(S.qd, 'qd-ver-')}
      <div class="form-field" id="qd-ver-previa" data-sem-valor>${rowTitle('eye', 'Prévia')}
      <div class="board-preview" id="qd-previa"><div class="board-preview-body" id="qd-previa-corpo" inert ${classes({ reading: previewReading(), example: previewSample() })} ${renderInto(previewBody())}></div></div></div></div></div>`;
/* Como mostrar, Colunas e Tamanho, no editor (p = 'qd-') e na janelinha da Prévia (p = 'qd-ver-'); os dois mudam o mesmo quadro */
function boardVisuals(qd, p) {
  const ready = qd.pronta || '';
  return html`${NO_STYLE.includes(ready) ? '' : html`<div class="form-field" id="${p}style">${rowTitle('layers', 'Como mostrar')}
          <div class="chips-time${ownItems().includes(ready) ? ' three-cols' : ''}" role="radiogroup" aria-label="Como mostrar">${[...(ownItems().includes(ready) ? [['proprio', 'Próprio', 'sparkles']] : []), ['linhas', 'Linhas', 'list-checks'], ['cartoes', 'Cartões', 'colunas']].map(([v, t, i]) => html`<button role="radio" aria-checked="${qd.estilo === v}" class="chip${qd.estilo === v ? ' on' : ''}" data-a="qd-estilo" data-v="${v}">${ic(i, 'ic-s')}${t}</button>`)}</div></div>
        ${qd.estilo === 'proprio' && ready !== 'ar' ? '' : html`<div class="form-field" id="${p}columns">${rowTitle('colunas', 'Colunas')}
          <div class="chips-time three-cols" role="radiogroup" aria-label="Colunas">${[1, 2, 3].map(n => html`<button role="radio" aria-checked="${qd.colunas === n}" class="chip${qd.colunas === n ? ' on' : ''}" data-a="qd-colunas" data-v="${n}">${ic('colunas', 'ic-s')}${n}</button>`)}</div></div>`}`}
        ${ready === 'placar' ? html`<div class="form-field" id="${p}size">${rowTitle('layers', 'Tamanho')}
          <div class="chips-time" role="radiogroup" aria-label="Tamanho">${[['conforto', 'Confortável', 'list-checks'], ['compacto', 'Compacto', 'colunas']].map(([v, t, i]) => html`<button role="radio" aria-checked="${(qd.tamanho || 'conforto') === v}" class="chip${(qd.tamanho || 'conforto') === v ? ' on' : ''}" data-a="qd-tamanho" data-v="${v}">${ic(i, 'ic-s')}${t}</button>`)}</div>
          <span class="tip-text">O compacto cabe num quadro menor.</span></div>` : ''}`;
}
/* Em O que mostrar, os quadros prontos em grupos, pelo app de onde vêm (sem app, os da casa), que fecham pelo nome como os do Adicionar etapa, com a
   busca no alto. Escolhido um, a lista fecha (S.qd.lista) e o resto da janela aparece; o olho escolhe e deixa a lista aberta. */
const QD_GROUPS = [['Casa', 'casa'], ['Agenda', 'calendar-days'], ['Dinheiro', 'wallet'], ['Compras', 'cart'], ['Lazer', 'clapperboard']];
const APP_GROUP = { cronologia: 'Agenda', resolvia: 'Agenda', memoria: 'Agenda', gerencia: 'Dinheiro', economia: 'Compras', inventario: 'Compras', odisseia: 'Lazer' };
function boardChoice(qd, freeList) {
  const F = rdClosedApps(), can = m => m.disponivel !== false;
  const op = (v, iconName, name, sub, ok, search) => html`<div class="board-pr-op" ${attrs(search)}><button role="radio" aria-checked="${(qd.pronta || '') === v}" class="btn out rounds-ready${(qd.pronta || '') === v ? ' on' : ''}" data-resultado data-a="qd-modelo" data-v="${v}" ?disabled=${!ok}>${ic(iconName, 'ic-s')}<span>${name}<small>${sub}</small></span></button>${ok ? peekBoard(v, name) : ''}</div>`;
  const group = ([g, iconName]) => {
    const ms = freeList.filter(m => (APP_GROUP[m.app] || 'Casa') === g), k = 'qd:' + g, closed = F.has(k);
    return !ms.length ? '' : html`<div class="rounds-app${closed ? ' is-closed' : ''}" data-bq-group="modelos">
          <button type="button" class="rounds-app-h" data-a="rd-app-dobra" tabindex="-1" data-v="${k}" aria-expanded="${!closed}"><span class="rounds-app-ic">${ic(iconName, 'ic-s')}</span><b>${g}</b><small>${ms.length}</small><span class="fold-arrow" aria-hidden="true">${ic('chev', 'ic-s')}</span></button>
          <div class="rounds-app-list board-ready">${[...ms.filter(can), ...ms.filter(m => !can(m))].map(m => op(m.tipo, IC_MODEL[m.tipo] || 'gauge', m.nome, can(m) ? m.sub : m.porque || 'Ligue a opção CorrerIA no módulo.', can(m), bqAttr('modelos', g, m.nome, m.sub)))}</div></div>`;
  };
  return html`<div class="form-field" id="qd-pronto">${rowTitle('sparkles', 'O que mostrar')}
        ${searchField('modelos', 'Procurar quadro pronto', foldAllB('.rounds-app-h', '#qd-pronto'))}
        <div class="board-choice" role="radiogroup" aria-label="O que mostrar" data-results>
          <div class="board-ready">${op('', 'gauge', 'Meus sensores', 'Os sensores que você escolher.', true, bqAttr('modelos', 'Meus sensores', 'Os sensores que você escolher.'))}</div>
          ${QD_GROUPS.map(group)}</div></div>`;
}
// O editor de uma lista do Quadro, na janela
export function boardEditor(e) {
  const Q = e.quadro, qd = S.qd, blocks = withBlocks(e);
  if (S.qdVer) schedulePreview();  // só com a janelinha da Prévia aberta
    const model = modelOf(qd.pronta);
    const ready = qd.pronta || '', auto = ready && ready !== 'placar' && !model && qd.modo !== 'escolher', ceiling = ready ? Q.max_pronta : Q.max_sensores;
    // No Novo quadro, primeiro o que mostrar: um quadro pronto (os que ainda não estão no quadro) ou Meus sensores
    const freeList = (Q.modelos || []).filter(m => !m.fora && !(Q.escondidos || []).includes(m.tipo) && !Q.listas.some(l => l.pronta === m.tipo));  // Fora, o InventarIA: por fazer sem os números
    const choice = !qd.id && freeList.length ? boardChoice(qd, freeList) : '';
    const findings = (S.qdAchados || []).filter(s => !qd.sensores.some(x => x.id === s.id));
    const itemList = xs => html`<ul class="board-picker">${keyedRows(xs.map((s, i) => keyedRow(s.id, html`<li data-ordem="${i}"><span class="board-n"><b>${s.nome || s.rotulo || s.id}</b><small>${[s.valor, s.area].filter(Boolean).join(' · ') || s.id}</small></span>
            ${auto ? '' : html`${xs.length > 1 ? handle('qds', s.nome || s.rotulo || s.id) : ''}
            <button class="bt-icon" data-a="qd-tirar" data-v="${i}" aria-label="Tirar">${ic('x')}</button>`}</li>`)))}</ul>`;
    const autoList = S.qdAuto || [];
    return html`<div class="board-editor" id="qd-editor">
        <div class="board-fields">
        ${/* O de um quadro da pessoa; o de um pronto é fixo */ ''}${ready ? '' : html`<div class="form-field">${label('qd-nome', 'gauge', 'Nome do quadro')}<input id="qd-nome" class="inp" maxlength="200" aria-required="true" aria-invalid=${qd.falta ? 'true' : nothing} autocomplete="off" .value=${valorVivo(qd.nome)}></div>`}
        ${choice}${choice && qd.lista ? '' : html`<div class="form-field board-view-line"><button class="btn out" data-a="qd-ver">${ic('eye', 'ic-s')}Ver prévia</button></div>`}
        ${ready === 'fotos' ? photosSource(qd) : ''}
        ${limitsOf(ready).map(f => html`<div class="form-field">${label('board-lim-' + f.k, 'gauge', f.nome)}<input id="board-lim-${f.k}" class="inp" type="text" inputmode="numeric" data-digitos data-qd-limit="${f.k}" maxlength="4" autocomplete="off" placeholder="${f.valor}" .value=${valorVivo((qd.limites || {})[f.k] ?? '')}></div>`)}
        ${blocks ? html`<div class="form-field" id="qd-onde">${rowTitle('colunas', 'Bloco na Tela cheia')}
          <div class="sub-op"><div class="sub-box"><div class="board-grid" role="radiogroup" aria-label="Bloco na Tela cheia">${[['cima', 'Em cima'], ['meio', 'No meio'], ['baixo', 'Embaixo']].map(([r, rn]) => html`<span class="board-grid-l">${rn}</span>
            <div class="chips-time three-cols">${['esq', 'meio', 'dir'].map((c, k) => { const b = `${c}_${r}`, on = blockOf(qd.bloco) === b; return html`<button role="radio" aria-checked="${on}" class="chip${on ? ' on' : ''}" data-a="qd-bloco" data-v="${b}" aria-label="${BLOCKS_Q.find(x => x[0] === b)[1]}">${ic('lugar_' + b, 'ic-s')}${['Esquerda', 'Meio', 'Direita'][k]}</button>`; })}</div>`)}</div></div></div></div>` : ''}
        ${boardVisuals(qd, 'qd-')}
        ${blocks && e.visita && e.visita.pode && e.visita.ligada ? html`<div class="line-sw" id="qd-visita"><div>${rowTitle('eye-off', 'Esconder com visita')}<span>O quadro sai do painel enquanto há visita em casa.</span></div>
          <button class="sw${qd.visita ? ' on' : ''}" data-a="qd-visita" role="switch" aria-checked="${!!qd.visita}" aria-label="Esconder com visita"></button></div>` : ''}
        ${ready === 'placar' || ready === 'tempo' || CR_RECURRINGS.includes(ready) || model ? '' : html`${ready ? html`<div class="form-field" id="qd-modo">${rowTitle('layers', 'Sensores')}
          <div class="chips-time" role="radiogroup" aria-label="Sensores">${[['auto', 'Automático'], ['escolher', 'Escolher']].map(([m, t]) => html`<button role="radio" aria-checked="${(m === 'auto') === !!auto}" class="chip${(m === 'auto') === !!auto ? ' on' : ''}" data-a="qd-modo" data-v="${m}">${ic(m === 'auto' ? 'zap' : 'check', 'ic-s')}${t}</button>`)}</div>
          ${auto ? html`<span class="tip-text">${autoList.length ? 'Os aparelhos da Energia do Home Assistant:' : 'Todos os sensores de potência (a Energia do Home Assistant não tem aparelhos com potência).'}</span>${autoList.length ? itemList(autoList) : ''}` : ''}</div>` : ''}
        ${auto ? '' : html`<div class="form-field">${rowTitle('layers', `Sensores${qd.sensores.length ? ` (${qd.sensores.length})` : ''}`)}
          ${qd.sensores.length ? itemList(qd.sensores) : html`<p class="empty-text">Nenhum sensor.</p>`}</div>
        ${qd.sensores.length < ceiling ? html`<div class="form-field">${label('qd-busca', 'plus', 'Adicionar sensor')}<input id="qd-busca" class="inp" maxlength="80" autocomplete="off" placeholder="Nome, cômodo ou sensor" .value=${valorVivo(S.qdBusca || '')}>
          ${findings.length > 12 ? html`<p class="tip-text">Aparecem 12 de ${findings.length === 40 ? 'muitos' : findings.length}. Escreva mais do nome para achar o seu.</p>` : ''}<div class="board-findings" id="qd-achados">${chunks(findings.slice(0, 12).map(s => html`<button class="btn out rounds-ready" data-a="qd-por" data-v="${s.id}">${ic('plus', 'ic-s')}<span>${s.nome}<small>${[s.valor, s.area].filter(Boolean).join(' · ')}</small></span></button>`)) || (!S.qdAchados || S.qdAchados.length ? '' : S.qdBusca ? html`<div class="bq-empty">${nothingFound('sensores')}</div>` : html`<p class="empty-text">Nenhum sensor no Home Assistant.</p>`)}</div></div>` : ''}`}`}
        </div></div>
      <div class="window-footer" id="qd-acoes">${S.confirma === 'qd-fim' ? confirms('qd-apagar', 'Apagar este quadro?', 'trash', 'Apagar')
  : html`<div class="data-actions${qd.id && (!ready || model) ? ' footer-delete' : qd.id ? '' : ' two-cols other-footer'}">${qd.id && (!ready || model) ? deleteFooter('qd-fim', 'Apagar quadro') : ''}${qd.id ? '' : html`<button class="btn out other" data-a="qd-outro">${ic('plus', 'ic-s')}Adicionar e abrir outro</button>`}<button class="btn pri" data-a="qd-salvar">${qd.id ? html`${ic('check', 'ic-s')}Salvar` : html`${ic('plus', 'ic-s')}Adicionar`}</button></div>`}</div>`;
}

// Só o que mudou; o servidor aplica na lista de agora (a lista inteira apagava o quadro criado noutra tela)
export const changeBoard = (m, msg) => action('config', { quadro_mudar: m }, msg);
let boardWait = null;
export function fetchSensors(q) {
  clearTimeout(boardWait);
  boardWait = setTimeout(async () => {
    try {
      const pot = S.qd && S.qd.pronta && S.qd.pronta !== 'placar' && S.qd.pronta !== 'tempo' && !CR_RECURRINGS.includes(S.qd.pronta);
      const r = await askFor('quadro/sensores?q=' + encodeURIComponent(q || '') + (pot ? '&tipo=potencia' : ''));
      if (!S.qd || (S.qdBusca || '') !== (q || '')) return;
      S.qdAchados = r.sensores || [];
      if (r.automatico) S.qdAuto = r.automatico;
      const box = $('#qd-achados') || (r.automatico && $('#qd-editor'));
      if (box) { const focus = document.activeElement && document.activeElement.id === 'qd-busca'; render(); if (focus) { const b = $('#qd-busca'); if (b) { b.focus(); b.setSelectionRange(b.value.length, b.value.length); } } }
    } catch (err) { toast(err.message); }
  }, 250);
}
/* As páginas vêm do servidor a cada 20 s, e a de agora vai para o painel da CronologIA, trocando no tempo escolhido: {quadro: {titulo,
   linhas, n, de}} (null tira o cartão) ou, quando ela diz {painel: "pronto", blocos: 2}, os dois blocos de uma vez ({blocos: {esquerda,
   meio}}; null: o quadro desligado). As setas do painel passam de lista ({painel: "quadro", bloco, passo}), e o Placar ({placar: true})
   só entra quando ela tem um para mostrar ({painel: "placar", tem}). */
// Os nove blocos só com a CronologIA que diz {blocos: 9} (blocos9; os fixos dela, A seguir, Depois, Tarefas do dia e a folha, entram só quando ela
// diz que têm o que mostrar, tem); com uma de antes ({blocos: 2}), o de baixo da esquerda e o do meio
const zeros = v => Object.fromEntries(BLOCK_IDS.map(b => [b, v]));
export const QD = { paginas: [], ligado: false, i: zeros(0), seg: zeros(60), pede: null, troca: {}, blocos2: false, blocos9: false, placar: true, fotos: false, legenda: false, tem: {} };
// O Acontecendo agora só com a CronologIA dizendo que há algo (tem.agora; uma de antes não diz, e o bloco ficaria vazio)
const ofBlock = b => QD.paginas.filter(p => blockOf(p.bloco) === b && (!p.placar || (QD.blocos2 && QD.placar)) && (!p.fotos || (QD.blocos9 && QD.fotos && FT.agora)) && (!p.nasa || (QD.blocos9 && QD.legenda && NASA.ready === p.nasa.id))
  && (!p.fixo || (QD.blocos9 && (p.fixo === 'agora' ? QD.tem.agora === true : QD.tem[p.fixo] !== false))));
/* O quadro Fotos. O servidor diz os códigos das cópias (GET /api/fotos) quando elas mudam (o v da página); aqui elas são embaralhadas como um
   baralho: nenhuma volta antes de todas passarem. A próxima fica carregada antes da vez dela, e uma que não abre é pulada: o painel nunca mostra um
   quadro vazio. */
const FT = { v: '', ids: [], monte: [], agora: '', prox: '', busca: 0, lendo: false };
const shuffle = xs => { for (let i = xs.length - 1; i > 0; i--) { const k = Math.floor(Math.random() * (i + 1)); [xs[i], xs[k]] = [xs[k], xs[i]]; } return xs; };
function drawPhoto() {
  if (!FT.monte.length) {
    FT.monte = shuffle(FT.ids.slice());
    if (FT.monte.length > 1 && FT.monte[FT.monte.length - 1] === FT.agora) FT.monte.unshift(FT.monte.pop());  // a mesma, não duas vezes seguidas
  }
  return FT.monte.pop() || '';
}
function preparePhoto() {
  clearTimeout(FT.espera);
  const id = drawPhoto(), n = ++FT.busca;
  if (!id) return;
  const im = new Image();
  im.onload = () => {
    if (n !== FT.busca) return;
    if (FT.agora) { FT.prox = id; return; }
    FT.agora = id; sendBoard(); preparePhoto();
  };
  im.onerror = () => { if (n === FT.busca && S.cheia) FT.espera = setTimeout(preparePhoto, 5000); };
  im.src = photoUrl(id);
}
async function readPhotoList(v) {
  if (FT.v === v || FT.lendo) return;
  FT.lendo = true;
  try {
    const r = await askFor('fotos'), has = new Set(r.ids), before = new Set(FT.ids);
    FT.monte = shuffle(FT.monte.filter(i => has.has(i)).concat(r.ids.filter(i => !before.has(i))));  // as novas entram na volta de agora
    FT.v = r.v; FT.ids = r.ids;
    if (!has.has(FT.agora)) FT.agora = '';
    if (!has.has(FT.prox)) FT.prox = '';
    if (!FT.agora || !FT.prox) preparePhoto();
  } catch { /* a próxima leitura do quadro tenta de novo */ }
  FT.lendo = false;
}
/* A Foto da NASA do dia só entra na roda depois de carregada, e só num painel que mostra o nome de quem fez. */
const NASA = { ready: '', asked: '' };
function loadNasa(id) {
  if (NASA.asked === id) return;
  NASA.asked = id;
  const im = new Image();
  im.onload = () => { if (NASA.asked === id) { NASA.ready = id; sendBoard(); } };
  im.onerror = () => { if (NASA.asked === id) NASA.asked = ''; };  // a próxima leitura do quadro tenta de novo
  im.src = photoUrl(id);
}
// a vez de um bloco mudou (o tempo ou as setas): se caiu nas Fotos, entra a próxima
function becameBlock(b) {
  const ps = ofBlock(b), p = ps[((QD.i[b] % ps.length) + ps.length) % ps.length];
  if (p && p.fotos && FT.prox) { FT.agora = FT.prox; FT.prox = ''; preparePhoto(); }
  sendBoard();
}
function pageOf(b) {
  const ps = ofBlock(b);
  if (!ps.length) return null;
  const k = ((QD.i[b] % ps.length) + ps.length) % ps.length, p = ps[k];
  if (p.fotos) return { titulo: p.titulo, foto: photoUrl(FT.agora), n: k + 1, de: ps.length };
  if (p.nasa) return { titulo: p.titulo, foto: photoUrl(p.nasa.id), legenda: { titulo: p.nasa.titulo, texto: p.nasa.texto, credito: p.nasa.credito }, n: k + 1, de: ps.length };
  return { titulo: p.titulo, ...(p.fixo ? { fixo: p.fixo } : p.placar ? { placar: true, ...(p.tamanho === 'compacto' ? { tamanho: 'compacto' } : {}) } : { linhas: p.linhas }), ...(p.tempo ? { tempo: p.tempo } : {}), n: k + 1, de: ps.length,
    ...(p.estilo ? { estilo: p.estilo, ic: p.ic, ...(p.vis ? { vis: p.vis } : {}) } : {}), ...(p.colunas ? { colunas: p.colunas } : {}) };  // O desenho próprio (vis). O modo e as colunas, para a CronologIA
}
export function sendBoard() {
  const q = $('#wall-panel');
  if (!S.cheia || !q || !q.contentWindow) return;
  let msg;
  if (QD.blocos9) msg = { blocos: QD.ligado ? Object.fromEntries(BLOCK_IDS.map(b => [b, pageOf(b)])) : null };
  else if (QD.blocos2) msg = { blocos: QD.ligado ? { esquerda: pageOf('esq_baixo'), meio: pageOf('meio_baixo') } : null };
  else {  // sem os blocos do painel: só o da esquerda, sem o Placar
    const p = QD.ligado ? pageOf('esq_baixo') : null;
    msg = { quadro: p && !p.placar ? p : null };
  }
  try { q.contentWindow.postMessage(msg, location.origin); } catch { /* fechou */ }
}
export async function requestBoard() {
  if (!S.cheia) return;
  try {
    const r = await askFor('quadro');
    QD.ligado = !!r.ligado; QD.paginas = r.ligado ? r.paginas || [] : [];
    const ft = QD.paginas.find(p => p.fotos);
    if (ft && QD.fotos) readPhotoList(ft.fotos.v);
    const np = QD.paginas.find(p => p.nasa);
    if (np && QD.legenda) loadNasa(np.nasa.id);
    if (S.e.visita) S.e.visita.agora = !!r.visita;
    if (panelVisit() !== saidVisit) reportToPanel();  // Outra tela tocou, ou deu meia-noite
    const sec = Object.fromEntries(BLOCK_IDS.map(b => [b, (r.trocas || {})[b] || 60]));
    if (BLOCK_IDS.some(b => sec[b] !== QD.seg[b])) { QD.seg = sec; armBoard(); }
  } catch { /* fica o de antes */ }
  sendBoard();
}
function armBlock(b) {
  clearInterval(QD.troca[b]);
  QD.troca[b] = S.cheia ? setInterval(() => { QD.i[b] += 1; becameBlock(b); }, QD.seg[b] * 1000) : null;
}
function armBoard() { BLOCK_IDS.forEach(armBlock); }
export function passBoard(b, step) {  // as setas ‹ › do painel: a lista de antes ou a próxima, e o tempo conta de novo
  b = blockOf(b);  // uma CronologIA de antes diz esquerda ou meio
  if (![1, -1].includes(step)) return;
  QD.i[b] += step;
  becameBlock(b); armBlock(b);
}
export function boardInFullScreen(on) {
  clearInterval(QD.pede); Object.values(QD.troca).forEach(clearInterval);
  QD.pede = null; QD.troca = {}; QD.i = zeros(0);
  if (!on) { QD.blocos2 = false; QD.blocos9 = false; QD.fotos = false; QD.legenda = false; QD.tem = {}; clearTimeout(FT.espera); return; }
  QD.pede = setInterval(requestBoard, 20000);
  armBoard(); requestBoard();
}
