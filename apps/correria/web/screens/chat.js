/* A Conversa. */
import { MAX_ATTACHMENTS } from "../api/chat.js";
import { modelRows } from "../components/ai-card.js";
import { $, TABS, stored, stash, ic } from "../components/icons.js";
import { WAS_MISSING, cardAgain, together, newOnesName, newB } from "../components/news-badge.js";
import { googleLine } from "../components/quota.js";
import { VOICE_PT, voiceKey } from "../components/voice.js";
import { nBehind, nBehindB } from "../core/navigation.js";
import { pinned } from "../core/panel-messages.js";
import { render } from "../core/render.js";
import { S, lateral } from "../core/state.js";
import { hdr, foldAllBt, setNoFold } from "../core/theme.js";
import { site } from "../shared/ai-usage.js";
import { html, intercalar, live, nothing, chunks, valorVivo } from "../shared/lit.js";
import { addButton, findButton, panelHdr } from "./add-menu.js";
import { earlierButton } from "./chat-pages.js";
import { YT, speakButton2, priButton, noAnswerer } from "./full-screen.js";
import { govButtons } from "./gov-emails.js";
import { icApp } from "./home.js";
import { eyebrowApp, screenTitle } from "./more.js";
import { progConversation } from "./program.js";
import { RADIO_PANEL, hasRadio, isRadioOpen, radioNotice } from "./radio.js";
import { roundRange, roundsOn } from "./rounds-ask.js";
import { dataNotice, pendingItems } from "./settings.js";
import { SPOTIFY_PANEL, isSpotifyOpen, spotifyReady } from "./spotify-place.js";
import { ytCan } from "./youtube.js";

/* ---------- Conversar com a IA: a mesma ponte do WhatsApp, pela tela (texto, foto ou PDF; vai para o app do assunto) */
// quatro sinais que ninguém digita, no lugar das marcas do *negrito* e do _itálico_, e o endereço de uma planilha ou de um documento da casa
const [BOLD, BOLD_END, ITALIC, ITALIC_END] = '\uE000\uE001\uE002\uE003';
const MARKS_OR_DOC = /([\uE000-\uE003]|https:\/\/docs\.google\.com\/(?:spreadsheets|document)\/d\/[\w-]+\/edit(?:#gid=\d+)?)/;
function formatLine(text) {  // um dentro do outro: *o total _de hoje_ é 10*
  const marked = together(text).replace(/[\uE000-\uE003]/g, '').replace(/\*([^*\n]+)\*/g, `${BOLD}$1${BOLD_END}`).replace(/(^|\s)_([^_\n]+)_(?=\s|$|[.,!?])/g, `$1${ITALIC}$2${ITALIC_END}`);
  const levels = [{ parts: [] }], open = mark => levels.push({ mark, parts: [] });
  const close = () => { const { mark, parts } = levels.pop(); levels.at(-1).parts.push(mark === BOLD ? html`<b>${parts}</b>` : html`<i>${parts}</i>`); return mark; };
  marked.split(MARKS_OR_DOC).forEach((piece, i) => {
    if (piece === BOLD || piece === ITALIC) open(piece);
    else if (piece === BOLD_END || piece === ITALIC_END) {
      const ends = piece === BOLD_END ? BOLD : ITALIC, inside = [];
      for (let mark = close(); mark !== ends; mark = close()) inside.unshift(mark);  // o que abriu dentro e só fecha depois: segue aberto
      inside.forEach(open);
    } else if (piece) levels.at(-1).parts.push(i % 2 ? site(piece, 'Abrir no Google') : piece);  // com o nome no lugar do endereço
  });
  return levels[0].parts;
}
export function formatIt(t) {  // o jeito do WhatsApp (*negrito*, _itálico_, listas com "- ") em HTML
  return chunks(String(t || '').split(/\n{2,}/).map(pair => {
    const ls = pair.split('\n');
    if (ls.every(l => /^\s*[-•]\s+/.test(l))) return html`<ul>${ls.map(l => html`<li>${formatLine(l.replace(/^\s*[-•]\s+/, ''))}</li>`)}</ul>`;
    return html`<p>${intercalar(ls.map(formatLine), html`<br>`)}</p>`;
  }));
}
// As perguntas de cada app; à vista ficam 6, uma de cada app por vez, e em Editar perguntas mais 20 modelos: só perguntas que valem em qualquer
// casa, sem valores, compromissos, itens ou cômodos inventados
const SUGGESTIONS = {
  gerencia: ['Quanto gastei este mês?', 'O que vence esta semana?', 'Qual é o meu patrimônio hoje?', 'Quais contas faltam pagar este mês?', 'Quanto sobrou este mês?', 'Quanto rende a carteira por mês?'],
  cronologia: ['O que tem na agenda amanhã?', 'Quais remédios faltam hoje?', 'Quem está ganhando o placar?', 'O que tenho esta semana?', 'Quais rotinas estão atrasadas?'],
  resolvia: ['Quais tarefas vencem hoje?', 'Por onde eu começo hoje?', 'Quais tarefas estão sem prazo?', 'O que está atrasado?', 'Quantas tarefas eu tenho?'],
  inventario: ['Quanto valem os itens de cada cômodo?', 'Quais itens estão sem foto?', 'Quais cômodos valem mais?', 'Quantos itens tem cada categoria?', 'Quanto vale a casa toda?'],
  odisseia: ['O que a casa está vendo?', 'Que episódios saem esta semana?', 'O que está em alta para ver?', 'Onde assistir o que está na lista?'],
  memoria: ['O que eu anotei esta semana?', 'O que abre agora?', 'Qual foi a última coisa que eu anotei?', 'Quais blocos são meus?'],
  economia: ['Onde a compra fica mais barata?', 'Tem cupom bom agora?', 'O que está acabando?', 'Quanto vai dar a compra da lista?'],
  casa: ['Quais luzes estão acesas?', 'O que ficou ligado?', 'Tem alguma porta ou janela aberta?', 'Qual é a temperatura da casa?'],
};
const GENERAL_ONES = ['Resume o meu dia', 'O que eu tenho para fazer hoje?', 'O que vence nos próximos dias, em todos os módulos?',
  'Faz uma análise da casa: como estamos?', 'O que piorou neste mês?'];  // As análises (os indicadores da casa)
function appsQuestions(e) {
  const ids = e.apps.map(a => a.app).concat(e.casa && e.casa.ligado && e.casa.disponivel ? ['casa'] : []);
  const queues = ids.map(id => (SUGGESTIONS[id] || []).slice()).filter(f => f.length), out = [];
  while (queues.some(f => f.length)) for (const f of queues) if (f.length) out.push(f.shift());  // uma de cada app por vez
  return ids.length ? [...new Set(out.concat(GENERAL_ONES))] : [];
}
/* Perguntas prontas: as dos apps ligados até a pessoa editar (Editar perguntas, guardadas no aparelho em correria-perguntas); na conversa vazia
   ficam à vista, e o ✨ ao lado da caixa abre as mesmas a qualquer momento */
const QUESTION_UI = 'correria-perguntas', SCAM = 'É golpe?';  // A de conferir uma mensagem suspeita
const HOW = 'Como faço para receber os avisos no celular?';  // «Como faço para…?», pelo manual
export function questions(e) {
  const everyOne = appsQuestions(e), g = everyOne.length ? [SCAM] : [], pad = everyOne.slice(0, 6).concat(g), modelList = g.concat(everyOne.length ? [HOW] : [], everyOne.slice(6, 26));
  try {
    const v = JSON.parse(localStorage.getItem(QUESTION_UI) || 'null');
    if (Array.isArray(v)) return { lista: v.filter(x => typeof x === 'string' && x.trim()), pad, modelos: modelList };
  } catch { /* sem o armazenamento do aparelho: as dos apps */ }
  return { lista: pad, pad, modelos: modelList };
}
export function storeAsked(itemList) {
  try { if (itemList == null) localStorage.removeItem(QUESTION_UI); else localStorage.setItem(QUESTION_UI, JSON.stringify(itemList)); } catch { /* modo privado */ }
}
export function newQuestion() {
  const ed = S.ch.editando, t = ed && (ed.rascunho || '').trim();
  if (!t) return;
  ed.lista.push(t); ed.rascunho = ''; render();
  const inp = $('#ch-ed-txt'); if (inp) inp.focus();
}
// Em Editar perguntas, Perguntas prontas e Mais perguntas fecham num toque no título, com a seta no canto (o aparelho lembra, em
// correria-perguntas); de início, as duas abertas
function editClosed() {
  try { const o = JSON.parse(stored('correria-perguntas') || '{}'); return o && typeof o === 'object' ? o : {}; } catch { return {}; }
}
export function editFoldAll(k) {
  const o = editClosed();
  o[k] = !o[k];
  stash('correria-perguntas', JSON.stringify(o));
}
const editHeader = (k, iconName, title, closed) => html`<button type="button" class="ch-ed-h ch-ed-fold${k === 'mais' ? ' ch-ed-more' : ''}" data-a="ch-ed-dobra" tabindex="-1" data-v="${k}" aria-expanded="${!closed}">${ic(iconName, 'ic-s')}<span>${title}</span><span class="fold-arrow" aria-hidden="true">${ic('chev', 'ic-s')}</span></button>`;
function questionsBlock(e) {
  const ed = S.ch.editando;
  const F = editClosed();
  if (ed) return html`<div class="ch-ed">${foldAllBt('.ch-ed-fold', '.ch-ed')}${editHeader('prontas', 'pencil', `Perguntas prontas (${ed.lista.length})`, F.prontas)}
        ${F.prontas ? '' : html`${ed.lista.map((q, i) => html`<div class="ch-ed-line"><textarea id="ch-ed-q-${i}" class="ch-ed-txt" data-ed-i="${i}" rows="${Math.min(4, Math.max(1, Math.ceil(q.length / 32)))}" maxlength="120" enterkeyhint="done" data-size="off" aria-label="Mudar “${q}”" .value=${valorVivo(q)}></textarea><button class="ch-ed-x" data-a="ch-ed-tirar" data-v="${i}" aria-label="Tirar “${q}”" title="Tirar">${ic('x', 'ic-s')}</button></div>`)}
        <div class="ch-ed-new"><input id="ch-ed-txt" class="inp" maxlength="120" placeholder="Nova pergunta" aria-label="Nova pergunta" enterkeyhint="done" .value=${valorVivo(ed.rascunho || '')}>
          <button class="btn new-button" data-a="ch-ed-add">${ic('plus', 'ic-s')}Adicionar</button></div>`}
        ${((more) => more.length ? html`${editHeader('mais', 'sparkles', `Mais perguntas (${more.length})`, F.mais)}
          ${F.mais ? '' : more.map(q => html`<button class="ch-ed-line ch-ed-template" data-a="ch-ed-por" data-v="${q}" aria-label="Pôr “${q}”"><span>${q}</span><span class="ch-ed-more-ic">${ic('plus', 'ic-s')}</span></button>`)}` : '')(
        questions(e).modelos.filter(q => !ed.lista.includes(q)))}
        <div class="ch-ed-bts"><button class="btn out" data-a="ch-ed-padrao">${ic('rotate-ccw', 'ic-s')}Padrão</button><button class="btn pri" data-a="ch-ed-pronto">${ic('check', 'ic-s')}Pronto</button></div></div>`;
  const { lista: itemList } = questions(e);
  return html`${itemList.length ? html`<div class="ch-sug">${itemList.map(t => html`<button class="chip" data-a="ch-sug" data-v="${t}">${ic('sparkles', 'ic-s')}${t}</button>`)}</div>` : ''}
      <button class="ch-ed-open" data-a="ch-ed-abrir">${ic('pencil', 'ic-s')}Editar perguntas</button>`;
}
// a casa nova. O passo certo é a IA, que sem ela ninguém responde; depois, o primeiro app
const noAIAtAll = e => !((e.ias || {}).lista || []).length && !(e.ia || {}).simulada;
/* As telas que a resposta diz, cada uma com o Abrir. A do CorrerIA abre aqui mesmo (o open-path.js, igual em todos os apps, abre a tela, a aba e o
   cartão e mostra o lugar); a de outro app, pelo /ir/… dele */
export const playChat = (a, v) => {
  const b = document.createElement('button');
  b.hidden = true; b.dataset.a = a;
  if (v != null) b.dataset.v = v;
  document.body.appendChild(b); b.click(); b.remove();
};
const SCREENS_OPEN = [['tela-agora', 'Gráficos'], ['tela-rondas', 'Rondas'], ['tela-encomendas', 'Encomendas'], ['pw-open', 'Páginas vigiadas'], ['tp-open', 'Assuntos acompanhados'], ['tela-alexa', 'Alexa'], ['tela-radio', 'Rádio'], ['tela-programar', 'Programar'], ['tela-celular', 'Do celular'], ['tela-relatorio', 'Relatório'],
  ['tela-ano', 'O ano da casa'], ['tela-quadros', 'Quadros'], ['opcoes', 'Configurações'], ['sobre', 'Sobre']];
export const screenMap = () => ({
  telas: SCREENS_OPEN, abas: TABS.map(([k, n]) => [k, n]), config: 'opcoes',
  abre: async (screen, tab) => {
    if (tab) { S.aba = tab; stash('correria-aba', tab); }
    if (screen === 'opcoes' && S.tela === 'opcoes') { S.busca = {}; render(); } else playChat(screen);  // a busca de antes esconderia o lugar
  },
  raiz: () => document, fora: '#sidebar, #nav, #toast, .tab-row-wrap, .meter-bar, .ch-msg', cor: 'var(--accent)',
});
window.abreCaminho.mapa = screenMap;  // o teste abre cada caminho do manual
export const pathOf = t => { try { return t.split('/').map(decodeURIComponent).filter(Boolean).slice(0, 8); } catch { return []; } };  // um endereço quebrado
function answerScreens(m) {
  return chunks((m.telas || []).filter(t => Array.isArray(t.caminho) && (t.href ? /^\/app\/[a-z0-9_]+\/ir\/[^"<>\s]+$/.test(t.href) : window.abreCaminho.sabe(t.caminho, screenMap()))).map(t => {
    const cam = t.caminho.map(String), bt = html`${ic('chev', 'ic-s')}Abrir`;
    return html`<div class="ch-screen"><span class="rot-ic">${ic(icApp(t.app))}</span><span class="ch-screen-t"><b>${cam[cam.length - 1]}</b><small>${[t.nome, ...cam.slice(0, -1)].join(' › ')}</small></span>${t.href
      ? html`<a class="btn out" data-a="abrir-app" href="${t.href}" target="_top">${bt}</a>` : html`<button class="btn out" data-a="abre-caminho" data-v="${cam.map(encodeURIComponent).join('/')}">${bt}</button>`}</div>`;
  }));
}
function beginning(e) {
  const steps = html`<ol class="instructions"><li>Abra o módulo.</li><li>Vá em <b>Mais › Configurações › Integrações</b>.</li><li>Ligue o <b>CorrerIA</b>.</li></ol>`;
  setNoFold(true);
  try {
    return html`<section class="card intro" id="comeco">${hdr('flag', 'Vamos começar')}${noAIAtAll(e)
      ? html`<p class="lead">Escolha a IA que vai responder aqui.</p><div class="intro-acts"><button class="btn pri" data-a="ir-ia">${ic('sparkles', 'ic-s')}Escolher a IA</button></div>`
      : html`<p class="lead">Ligue um módulo para perguntar e pedir por aqui:</p>${steps}`}</section>`;
  } finally { setNoFold(false); }
}
export function conversation(e) {
  const c = S.ch, M = c.msgs;
  let body;
  if (M === null) body = html`<p class="empty-text">Abrindo…</p>`;
  else if (!M.length && !c.enviando && WAS_MISSING.conversa) body = cardAgain('conversa');
  else if (!M.length && !c.enviando) {
    // Os passos para ligar um app (o botão Configurações abria as do próprio CorrerIA, onde não há o que ligar). Sem IA ou sem app, o
    // «Vamos começar»
    if (!e.apps.length || noAIAtAll(e)) body = beginning(e);
    else {
      body = html`<div class="ch-empty"><p>Pergunte ou peça algo aos módulos${e.apps.some(a => (a.anexos || []).length) ? ', ou mande uma foto ou um PDF' : e.apps.some(a => (a.guarda || []).length) ? ', ou mande uma foto' : ''}.</p>
          ${questionsBlock(e)}</div>`;
    }
  } else {
    // Uma etapa de ronda leva o link do app dela (m.abrir: {texto, href}, sempre /app/<slug>…)
    const openApp = m => m.abrir && /^\/app\/[a-z0-9_]+([/?][^"<>\s]*)?$/.test(m.abrir.href || '')
      ? html`<a class="btn out ch-open" data-a="abrir-app" href="${m.abrir.href}" target="_top">${ic('link', 'ic-s')}${m.abrir.texto || 'Abrir'}</a>` : '';
    // A última, para o que vem embaixo dela: o e-mail do governo que chega depois não esconde o Sim de uma mudança que espera
    const end = M.map(m => !m.gov).lastIndexOf(true);
    // A mudança que espera o sim (a última mensagem): o Sim e o Não para tocar, embaixo. O app que leu o arquivo pode não ser o do assunto:
    // embaixo da resposta, um toque manda o mesmo arquivo a outro
    const otherApps = (m, k) => k === end && (m.outros || []).length && !c.enviando
      ? html`<div class="ch-others"><span>${ic('link', 'ic-s')}Era para outro módulo?</span>${m.outros.map(o => html`<button class="btn out" data-a="ch-para" data-app="${o.app}" data-nome="${o.nome}">${ic('chev', 'ic-s')}${o.nome}</button>`)}</div>` : '';
    // A resposta que veio da leitura de um arquivo diz qual (a miniatura, quando a tela a fez)
    const readAFile = (m, k) => {
      if (!m.arquivo) return '';
      const src = M.slice(0, k).reverse().find(x => x.papel !== 'ia' && x.anexo === m.arquivo);
      return html`<small class="ch-was-read">${src && src.mini ? html`<img class="ch-mini" src="${src.mini}" alt="" width="28" height="28" loading="lazy" decoding="async">` : ic('clip', 'ic-s')}${m.arquivo}</small>`;
    };
    // O Desfazer embaixo do «Feito!», por 10 minutos
    const undo = (m, k) => k === end && m.desfazer && !c.enviando && Date.now() - new Date(m.em).getTime() < 10 * 60 * 1000
      ? html`<div class="ch-undo"><button class="btn out" data-a="ch-desfazer">${ic('voltar', 'ic-s')}Desfazer</button></div>` : '';
    const listen = (m, k) => k === end && m.papel === 'ia' && m.texto && !m.falso && !c.enviando && VOICE_PT.tem()
      ? html`<div class="ch-listen"><button class="btn out" data-a="ch-ouvir">${VOICE_PT.qual() === voiceKey(m) ? html`${ic('x', 'ic-s')}Parar` : html`${ic('speaker', 'ic-s')}Ouvir`}</button></div>` : '';
    const yes = k => k === end && M[k].confirmar && !c.enviando
      ? html`<div class="ch-yes"><button class="btn out" data-a="ch-resp" data-v="Não">${ic('x', 'ic-s')}Não</button><button class="btn pri" data-a="ch-resp" data-v="Sim">${ic('check', 'ic-s')}Sim</button></div>` : '';
    // As fontes da busca na web do Claude direto: o nome de cada site, num link que abre fora
    const sources = m => {
      const L = (m.fontes || []).filter(x => /^https?:\/\//.test(String(x.url || '')));
      return L.length ? html`<div class="ch-sources">${L.map(x => html`<span>${ic('globe', 'ic-s')}${site(x.url, x.titulo || x.url)}</span>`)}</div>` : '';  // Uma por linha
    };
    // As miniaturas de todas as fotos da mensagem
    const minis = m => chunks((m.minis || (m.mini ? [m.mini] : [])).map(x => html`<img class="ch-mini" src="${x}" alt="" width="40" height="40" loading="lazy" decoding="async">`));
    body = chunks([earlierButton(), M.map((m, k) => html`<div class="ch-msg ${m.papel === 'ia' ? 'ai-mark' : 'from-me'}${m.ronda ? ' round' : ''}" data-gov=${m.gov || nothing}><div class="ch-bubble${m.falso ? ' fake' : ''}">${m.falso ? ic('alert', 'ic-s') : ''}${m.anexo ? html`<span class="ch-attachment">${minis(m) || ic('clip', 'ic-s')}${m.anexo}</span>` : ''}${m.texto ? (m.papel === 'ia' ? formatIt(m.texto) : html`<p>${m.texto}</p>`) : ''}</div>${answerScreens(m)}${sources(m)}${m.gov ? govButtons(m.gov) : ''}${yes(k)}${undo(m, k)}${listen(m, k)}${otherApps(m, k)}${openApp(m)}${readAFile(m, k)}${m.app ? html`<small class="ch-app">${m.app}</small>` : ''}</div>`), c.enviando ? html`<div class="ch-msg ai-mark"><div class="ch-bubble ch-thinking" aria-label="Pensando"><span></span><span></span><span></span><em id="ch-passo" .textContent=${live(c.passo || '')}></em></div></div>` : '']);
  }
  const le = e.apps.some(a => (a.anexos || []).length || (a.guarda || []).length), f = c.fala, isListening = f === 'ouvindo' || f === 'abrindo';
  const isMuted = noAnswerer(e), place = f === 'ouvindo' ? 'Ouvindo…' : f === 'abrindo' ? 'Abrindo o microfone…' : f === 'entendendo' ? 'Entendendo…' : isMuted ? 'Ligue um módulo para perguntar' : 'Sua pergunta';
  // Um botão só para o anexo (Tirar foto, Escolher fotos, Escolher arquivo), e o ✨ das perguntas prontas
  const leftSide = isListening ? html`<button class="ch-bt" data-a="ch-falar-x" aria-label="Cancelar" title="Cancelar">${ic('x')}<span class="ch-bt-n">Cancelar</span></button>`
    : le ? html`<button class="ch-bt${c.menu ? ' on' : ''}" data-a="ch-menu" aria-label="Anexar" title="Anexar" aria-expanded="${c.menu ? 'true' : 'false'}" ?disabled=${f}>${ic('clip')}<span class="ch-bt-n">Anexar</span></button>` : '';
  const rap = !isListening && M && M.length && e.apps.length && !c.anexos.length;  // Com um anexo, o Falar no lugar do ✨
  const isOpen = rap && (c.rapidas || c.editando);
  const menu = le && c.menu && !isListening ? html`<div class="ch-menu" role="menu">
        <button class="ch-op" role="menuitem" data-a="ch-camera">${ic('camera', 'ic-s')}Tirar foto</button>
        <button class="ch-op" role="menuitem" data-a="ch-galeria">${ic('image', 'ic-s')}Escolher fotos</button>
        <button class="ch-op" role="menuitem" data-a="ch-anexar">${ic('file-text', 'ic-s')}Escolher arquivo</button></div>` : '';
  const hasMsgs = !!(M && M.length) || c.enviando, notice = chunks([S.cheia ? '' : chunks([googleLine(e), modelRows(e)]), dataNotice(e)]);
  return html`<header class="header"><div class="header-l">${eyebrowApp()}<h1>${screenTitle('Conversa')}</h1></div>
        <div class="header-bts">${lateral() ? '' : html`<button class="bt-icon notice" data-a="conversas" data-novas-nome="Conversas" aria-label=${live(newOnesName('Conversas'))} title="Conversas">${ic('conversas')}${newB()}</button>
          ${M && M.length ? html`<button class="bt-icon" data-a="ch-nova" aria-label="Nova conversa" title="Nova conversa">${ic('plus')}</button>` : ''}`}
          ${e.apps.length && roundsOn(e) && !lateral() ? html`<button class="bt-icon${c.rondas || c.ronda ? ' on' : ''}${nBehind(e) ? ' notice' : ''}" data-a="rondas" aria-label="${nBehind(e) ? `Roteiros: ${nBehind(e)} ${nBehind(e) === 1 ? 'ronda atrasada' : 'rondas atrasadas'}` : 'Roteiros'}" title="Roteiros" aria-expanded="${c.rondas ? 'true' : 'false'}">${ic('ronda')}${nBehindB(nBehind(e))}</button>` : ''}
          ${findButton(e)}${fullScreenButton(e)}${addButton(e)}${lateral() || S.cheia ? '' : html`<button class="bt-icon" data-a="mais" aria-label="Mais" title="Mais">${ic('mais')}</button>`}</div></header>
      ${hasMsgs ? '' : chunks([radioNotice(), pendingItems(e), progConversation(e), notice])}
      <div class="ch-list" id="ch-lista" data-rolagem=${hasMsgs ? 'fim' : nothing}>${body}${hasMsgs ? chunks([progConversation(e), notice, radioNotice(), pendingItems(e)]) : ''}</div>
      <div class="ch-footer" data-rolagem-pe>
        ${roundRange()}
        ${isOpen ? html`<div class="ch-quick">${questionsBlock(e)}</div>` : ''}${menu}
        ${c.anexos.length ? html`<div class="ch-prevs">${c.anexos.map((x, i) => html`<div class="ch-prev">${/^data:image\//.test(x.b64 || '') ? html`<img src="${x.b64}" alt="" width="40" height="40" decoding="async">` : ic('clip', 'ic-s')}<span>${x.nome}</span><button data-a="ch-anexo-rm" data-i="${i}" aria-label="Tirar ${x.nome}">${ic('x', 'ic-s')}</button></div>`)}${c.anexos.length < MAX_ATTACHMENTS && !f ? html`<button class="ch-more" data-a="ch-mais">${ic('plus', 'ic-s')}<span>Adicionar mais</span></button>` : ''}</div>` : ''}
        <div class="ch-bar${isListening ? ' listening' : ''}">${leftSide}
          <textarea id="ch-txt" class="inp" data-main-field rows="1" data-size="off" aria-label="Sua pergunta" placeholder="${place}" enterkeyhint="${matchMedia('(hover: none) and (pointer: coarse)').matches ? 'enter' : 'send'}" ?disabled=${f || isMuted} .value=${valorVivo(c.texto)}></textarea>
          ${rap ? html`<button class="ch-bt ch-qbt${isOpen ? ' on' : ''}" data-a="ch-rapidas" aria-label="Perguntas prontas" title="Perguntas prontas" aria-expanded="${isOpen ? 'true' : 'false'}">${ic('sparkles')}<span class="ch-bt-n">Perguntas prontas</span></button>` : ''}
          ${speakButton2(e)}${priButton(e)}</div>
      </div>`;
}
/* ---------- Tela cheia: numa tela grande (1100 px ou mais, como nos outros apps), o painel da CronologIA (o A seguir, as Tarefas do dia, o placar,
   a folha do MemorIA) toma a tela e a Conversa fica à direita, sempre à mão, para pedir qualquer coisa aos apps. O painel é a própria CronologIA
   (?painel=1), num quadro que não é redesenhado com a conversa. Sai pelo mesmo botão, pelo Esc, pelo Voltar do celular ou quando a tela fica
   estreita. */
export const WIDE = window.matchMedia ? matchMedia('(min-width: 1100px)') : null;
export const canFullScreen = e => !!(e && e.painel && e.cheia && WIDE && WIDE.matches);
export function fullScreenButton(e) {
  if (!canFullScreen(e)) return '';
  // O nome ao lado do ícone (o botão só aparece com 1100 px ou mais), como o Conversar e o Falar dos outros apps no computador
  if (!S.cheia) return html`<button class="bt-icon bt-name" data-a="cheia" aria-label="Tela cheia" title="Tela cheia">${ic('maximize')}<span>Tela cheia</span></button>`;
  // Fixar (a Conversa não recolhe mais) e Recolher (só solta)
  const f = pinned(), tf = f ? 'Soltar a Conversa' : 'Fixar a Conversa aberta';
  // O YouTube no alto da Conversa, enquanto a CronologIA não tem o botão dele no alto do painel
  return html`${ytCan(e) && !YT.botaoPainel ? html`<button class="bt-icon${YT.aberto ? ' on' : ''}" data-a="yt-abrir" aria-pressed="${YT.aberto}" aria-label="YouTube" title="YouTube">${ic('youtube')}</button>` : ''}${spotifyReady(e) && !SPOTIFY_PANEL.button ? html`<button class="bt-icon" data-a="spotify-toggle" aria-pressed="${isSpotifyOpen()}" aria-label="Spotify" title="Spotify">${ic('music')}</button>` : ''}${hasRadio(e) && !RADIO_PANEL.button ? html`<button class="bt-icon" data-a="radio-panel" aria-pressed="${isRadioOpen()}" aria-label="Rádio" title="Rádio">${ic('radio')}</button>` : ''}<button class="bt-icon${f ? ' on' : ''}" data-a="conversa-fixar" aria-pressed="${f}" aria-label="${tf}" title="${tf}">${ic('pin')}</button>${f ? '' : html`<button class="bt-icon" data-a="conversa-recolher" aria-label="Recolher a Conversa" title="Recolher a Conversa">${ic('recolher')}</button>`}${panelHdr() ? '' : html`<button class="bt-icon on" data-a="cheia" aria-label="Sair da tela cheia" title="Sair da tela cheia">${ic('minimize')}</button>`}`;
}
