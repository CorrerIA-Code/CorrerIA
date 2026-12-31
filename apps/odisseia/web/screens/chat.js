/* A Conversa. */
import { stashes } from "../components/fields.js";
import { stash, ic } from "../components/icons.js";
import { speakConversation } from "../components/voice.js";
import { renderDialogWindow } from "../components/window.js";
import { checkRev } from "../core/changes.js";
import { openSheet, goTo } from "../core/navigation.js";
import { render } from "../core/render.js";
import { TABS, OFFLINE, S, api, readJSON } from "../core/state.js";
import { enabled } from "../helpers/format.js";
import { html, chunks, excerpts, valorVivo } from "../shared/lit.js";
import { TEXT } from "../shared/text-sizes.js";
import { toast } from "../shared/toast.js";
import { MISSING, missingHtml, wasMissing } from "./home.js";
import { MORE, newsActive } from "./more.js";
import { libraryOn } from "./prices.js";

/* ---------- a IA. A Conversa (a IA do Home Assistant com as ferramentas daqui: lê na hora, muda depois do Sim), o Falar (o microfone vira texto e
   vai para a Conversa), Escolher fotos (a IA vê a foto), a Memória da IA (a mesma de todos os apps) e o Uso da IA. Tudo só com Usar IA ligado e uma
   IA no Home Assistant. */
export const iaOn = () => !!(S.e && S.e.ajustes.ia && S.ia && S.ia.pronta);
export const speechOn = () => iaOn() && !!(S.ia.fala && S.ia.fala.pronta);
export const onCellphone = () => { try { return matchMedia('(hover: none) and (pointer: coarse)').matches; } catch { return false; } };
export function loadIA(newItem) {
  MISSING.delete('ia');
  return api.get('ia' + (newItem ? '?novo=1' : '')).then(r => { S.ia = r; render(); }).catch(err => {
    if (err.semRede) wasMissing('ia', err, loadIA);  // A conexão volta, e a IA também
    S.ia = { ligada: S.e && S.e.ajustes.ia, pronta: false, motivo: err.semRede ? err.message : 'Não consegui ver a IA do Home Assistant. Toque em Verificar de novo.', entidades: [],
      fala: err.semRede ? { motivo: err.message, fora: true } : {} };  // fora: não se sabe; os passos de instalar não ajudam
    render();
  });
}
// a Conversa: o texto da IA com *negrito* e as listas com "- "
function md(t) {
  const blocks = [];  // o parágrafo ou os itens de uma lista
  let itemList = null;
  const neg = s => excerpts(s, /\*([^*\n]+)\*/g, (m) => html`<b>${m[1]}</b>`);
  for (const l of String(t || '').split('\n')) {
    const m = /^\s*[-•]\s+(.*)$/.exec(l);
    if (m) { if (!itemList) blocks.push(itemList = []); itemList.push(html`<li>${neg(m[1])}</li>`); continue; }
    itemList = null;
    if (l.trim()) blocks.push(html`<p>${neg(l)}</p>`);
  }
  return blocks.map(b => Array.isArray(b) ? html`<ul>${b}</ul>` : b);
}
/* as perguntas prontas: 6 à vista e, em Editar perguntas, as Mais perguntas (20 modelos; um toque põe), guardadas no aparelho
   (odisseia-perguntas). Todas gerais, que valem em qualquer casa: nada de títulos, pessoas ou categorias inventadas (o pedido com o
   detalhe é o que a pessoa escreve). */
// Cada uma com os tipos de que ela fala: some quando a casa não tem nenhum deles; sem tipo, vale sempre
const WATCHING = ['filme', 'serie'], RELEASED = [...WATCHING, 'jogo'];
const QUESTIONS = [['O que tem de novo para ver?', WATCHING], ['Em que episódio paramos?', ['serie']], ['O que sai esta semana?', RELEASED], ['Me sugere um filme da nossa lista', ['filme']],
  ['Quais jogos vão sair?', ['jogo']], ['O que está em alta para ver?', WATCHING],
  ['O que a casa viu este mês?', WATCHING], ['Quais séries estão em andamento?', ['serie']], ['O que tem em Quero ver?', WATCHING], ['Quais jogos estão em Quero jogar?', ['jogo']],
  ['Onde assistir o que está na lista?', WATCHING], ['Me sugere uma série para começar', ['serie']], ['Me sugere um jogo da nossa lista', ['jogo']], ['Quais coleções estão pela metade?', ['filme', 'jogo']],
  ['Qual série está mais perto do fim?', ['serie']], ['O que a casa viu por último?', WATCHING], ['Como faço para importar o que já vi?', WATCHING], ['Quais estreias valem a pena?', RELEASED],
  ['Quais séries vão ter episódio novo?', ['serie']], ['O que está nos cinemas agora?', ['filme']], ['Quais são os mais bem avaliados para ver?', WATCHING], ['Me sugere algo para ver em família', WATCHING],
  ['Quantos títulos a casa já concluiu?'], ['Quais títulos estão sem categoria?'], ['O que cada pessoa está vendo?', WATCHING], ['O que da lista está em algum streaming?', WATCHING],
  ['O que estou lendo?', ['livro']], ['Me sugere um livro da nossa lista', ['livro']], ['Quantas páginas li este mês?', ['livro']]];
export const QUESTION_UI = 'odisseia-perguntas';
const QUESTION_PEOPLE = 'O que cada pessoa está vendo?';
const QUESTIONS_COMPLETED = ['O que a casa viu este mês?', 'O que a casa viu por último?', 'Quantos títulos a casa já concluiu?', 'Como faço para importar o que já vi?', 'Quais coleções estão pela metade?'];
export function questions() {
  // Sem guardar o que foi concluído, as perguntas do que a casa já viu também saem; sem o Marcar quem vê, a de cada pessoa
  const kinds = enabled(), v = readJSON(QUESTION_UI, null);
  const every = QUESTIONS.filter(([q, of]) => (!of || of.some(k => kinds.includes(k))) && (stashes() || !QUESTIONS_COMPLETED.includes(q)) && (S.e.ajustes.quem || q !== QUESTION_PEOPLE)).map(([q]) => q);
  const pad = every.slice(0, 6), modelList = every.slice(6);
  return { lista: Array.isArray(v) ? v.filter(x => typeof x === 'string' && x.trim()) : pad, pad, modelos: modelList };
}
// em Editar perguntas, as Perguntas prontas e as Mais perguntas fecham num toque no título (o aparelho lembra)
const editHeader = (k, iconName, title, closed) => html`<button type="button" class="question-h" data-a="perg-dobra" data-v="${k}" aria-expanded="${!closed}">${ic(iconName, 'ic-s')}<span>${title}</span>${ic('chev', 'ic-s arrow')}</button>`;
function questionsBlock() {
  const ed = S.ch.editando, F = readJSON('odisseia-perguntas-fechadas', {});
  if (ed) {
    const more = questions().modelos.filter(q => !ed.lista.includes(q));
    return html`<div class="question-ed">${editHeader('prontas', 'pencil', `Perguntas prontas (${ed.lista.length})`, F.prontas)}
        ${F.prontas ? '' : html`${ed.lista.map((q, i) => html`<div class="question-line"><textarea class="question-txt" data-ed-i="${i}" rows="1" maxlength="120" data-size="off" aria-label="Mudar “${q}”" .value=${valorVivo(q)}></textarea><button class="question-x" data-a="perg-tirar" data-v="${i}" aria-label="Tirar “${q}”" title="Tirar">${ic('x', 'ic-s')}</button></div>`)}
        <div class="question-new"><textarea id="perg-nova" class="inp one-line" rows="1" maxlength="120" placeholder="Nova pergunta" aria-label="Nova pergunta" .value=${valorVivo(ed.rascunho || '')}></textarea><button class="btn new-button" data-a="perg-add">${ic('plus', 'ic-s')}Adicionar</button></div>`}
        ${more.length ? html`${editHeader('mais', 'sparkles', `Mais perguntas (${more.length})`, F.mais)}
          ${F.mais ? '' : more.map(q => html`<button class="question-line question-template" data-a="perg-por" data-v="${q}" aria-label="Pôr “${q}”"><span>${q}</span>${ic('plus', 'ic-s')}</button>`)}` : ''}
        <div class="actions two-cols"><button class="btn out" data-a="perg-padrao">${ic('rotate-ccw', 'ic-s')}Padrão</button><button class="btn pri" data-a="perg-pronto">${ic('check', 'ic-s')}Pronto</button></div></div>`;
  }
  const { lista: itemList } = questions();
  return html`${itemList.length ? html`<div class="conv-ideas">${itemList.map(t => html`<button class="btn" data-a="conv-ideia" data-v="${t}">${ic('sparkles', 'ic-s')}${t}</button>`)}</div>` : ''}
      <button class="question-open" data-a="perg-editar">${ic('pencil', 'ic-s')}Editar perguntas</button>`;
}
// as perguntas prontas por cima da caixa (o ✨) e o Editar perguntas ocupam uma entrada no histórico: o Voltar fecha
export function openQuestions(o) {
  const already = S.ch.rapidas || S.ch.editando;
  Object.assign(S.ch, o);
  if (!already && (S.ch.rapidas || S.ch.editando)) history.pushState(Object.assign({}, history.state, { painel: 1 }), '');
  renderDialogWindow();
}
export function closeQuestions() {
  if (!(S.ch.rapidas || S.ch.editando)) return;
  if (history.state && history.state.painel) history.back();
  else { S.ch.rapidas = false; S.ch.editando = null; renderDialogWindow(); }
}
// o app do Home Assistant no Android perde o que se escolhe com multiple: lá, uma de cada vez (o Adicionar mais põe a próxima)
export const haAndroid = () => /Home Assistant\//.test(navigator.userAgent) && /Android/.test(navigator.userAgent);
// As telas que a resposta diz, cada uma com o Abrir (o open-path.js, igual em todos os apps, abre a tela, a aba e o cartão e mostra o lugar)
export const screenMap = () => ({
  telas: MORE.filter(([k]) => (k !== 'pesquisas' || newsActive()) && (k !== 'biblioteca' || libraryOn())).map(([k, , , n]) => [k, n]), abas: TABS, config: 'config',
  abre: (screen, tab) => {
    if (S.folha) { S.folha = null; S.folhas = []; history.replaceState({ t: S.tela }, ''); }
    if (tab && tab !== S.aba) { S.aba = tab; S.conf = ''; stash('odisseia-aba', tab); }
    if (screen === S.tela) render(); else goTo(screen);
  },
  raiz: () => document, fora: '#sidebar, #nav, #window, #toast, .tab-row-wrap', cor: 'var(--accent)' });
window.abreCaminho.mapa = screenMap;  // o teste abre cada caminho do manual
const answerScreens = m => chunks((m.caminhos || []).filter(c => window.abreCaminho.sabe(c, screenMap())).map(c => html`<div class="msg-screen"><span class="rot-ic">${ic('map-pin')}</span>
      <span class="msg-screen-t"><b>${c[c.length - 1]}</b><small>${c.slice(0, -1).join(' › ')}</small></span><button class="btn out" data-a="abre-caminho" data-v="${c.map(encodeURIComponent).join('/')}">${ic('chev', 'ic-s')}Abrir</button></div>`));
export function conversationSheet() {
  const c = S.conv || { mensagens: [], pendente: null }, ch = S.ch, msgs = c.mensagens;
  const bubble = (m, i) => {
    const last = i === msgs.length - 1;
    if (m.papel === 'eu') return html`<div class="msg from-me">${m.minis && m.minis.length > 1 ? html`<div class="msg-minis">${m.minis.map(x => html`<img class="msg-mini" src="${x}" alt="Foto" width="72" height="72" loading="lazy" decoding="async">`)}</div>`
      : m.mini ? html`<img class="msg-mini" src="${m.mini}" alt="Foto" width="96" height="96" loading="lazy" decoding="async">` : m.foto ? html`<span class="msg-photo">${ic('image', 'ic-s')}${m.fotos > 1 ? `${m.fotos} fotos` : 'Foto'}</span>` : ''}${m.texto ? html`<div class="msg-t">${excerpts(m.texto, /\n/g, () => html`<br>`)}</div>` : ''}</div>`;
    return html`<div class="msg ai-mark${m.erro ? ' error' : ''}"><div class="msg-t">${md(m.texto)}</div>${m.sim && last && c.pendente ? html`<div class="actions two-cols msg-yes">
          <button class="btn out" data-a="conv-sim" data-v="0">${ic('x', 'ic-s')}Não</button><button class="btn pri" data-a="conv-sim" data-v="1">${ic('check', 'ic-s')}Sim</button></div>`
      : m.decidido ? html`<p class="msg-dec">${m.decidido === 'sim' ? 'Você confirmou.' : 'Você disse não.'}</p>` : ''}${answerScreens(m)}</div>`;
  };
  const body = !S.conv && MISSING.has('conversa') ? missingHtml('conversa') : !msgs.length && !ch.enviando
    ? html`<div class="conv-empty"><p class="lead">Pergunte sobre a lista da casa, peça para pôr ou marcar um título, ou mande a foto de um pôster.</p>
          ${questionsBlock()}</div>`
    : html`<div class="conv-top">${c.antes ? html`<button class="btn thin" data-a="conv-antes" ?disabled=${ch.enviando}>${ic('clock', 'ic-s')}Mensagens anteriores</button>` : ''}<button class="btn thin" data-a="conv-nova" ?disabled=${ch.enviando}>${ic('plus', 'ic-s')}Nova conversa</button></div>
        <div class="msgs" aria-live="polite">${msgs.map(bubble)}${ch.enviando ? html`<div class="msg ai-mark thinking"><span class="points"><i></i><i></i><i></i></span>Pensando…</div>` : ''}</div>`;
  const f = ch.fala, isListening = f === 'ouvindo' || f === 'abrindo';
  const empty = !ch.texto.trim() && !ch.anexos.length;
  // Com foto e a caixa vazia, o Falar ao lado do Enviar; o que se fala vai junto com as fotos
  const together = ch.anexos.length && !ch.texto.trim() && speechOn() && !isListening && f !== 'entendendo'
    ? html`<button class="conv-bt conv-speak-2" data-a="conv-falar" aria-label="Falar: junto com as fotos" ?disabled=${ch.enviando}>${ic('mic')}<span class="cb-n">Falar</span></button>` : '';
  const pri = f === 'entendendo' ? html`<button class="conv-bt pri" disabled aria-label="Entendendo">${ic('hourglass')}<span class="cb-n">Entendendo</span></button>`
    : isListening ? html`<button class="conv-bt pri recording-now" id="conv-pri" data-a="conv-falar" aria-label="Pronto: enviar o que falei" ?disabled=${f === 'abrindo'}>${ic('check')}<span class="cb-n">Pronto</span></button>`
    : empty && speechOn() ? html`<button class="conv-bt" id="conv-pri" data-a="conv-falar" aria-label="Falar" ?disabled=${ch.enviando}>${ic('mic')}<span class="cb-n">Falar</span></button>`
    : html`<button class="conv-bt pri" id="conv-pri" data-a="conv-enviar" aria-label="Enviar" ?disabled=${ch.enviando || empty}>${ic('send')}<span class="cb-n">Enviar</span></button>`;
  const rap = msgs.length && !ch.anexos.length && (ch.rapidas || ch.editando);
  const attachments = ch.anexos.length ? html`<div class="conv-attachments">${ch.anexos.map((a, i) => html`<div class="conv-attachment"><img src="${a.mini}" alt="" width="36" height="36" decoding="async"><span>${a.nome || 'Foto'}</span><button class="conv-bt" data-a="conv-tirar-foto" data-v="${i}" aria-label="Tirar ${a.nome || 'a foto'}" tabindex="-1">${ic('x')}</button></div>`)}${!isListening && !ch.enviando ? html`<button class="conv-more" data-a="conv-foto">${ic('plus', 'ic-s')}Adicionar mais</button>` : ''}</div>` : '';
  const foot = html`<div class="conv-footer">${rap ? html`<div class="conv-quick">${questionsBlock()}</div>` : ''}${attachments}
      <div class="conv-line">${isListening ? html`<button class="conv-bt" data-a="conv-falar-x" aria-label="Cancelar">${ic('x')}<span class="cb-n">Cancelar</span></button>`
      : html`<button class="conv-bt" data-a="conv-foto" aria-label="Escolher fotos" ?disabled=${ch.enviando}>${ic('image')}<span class="cb-n">Escolher fotos</span></button>`}
        <textarea id="conv-text" class="inp" rows="1" data-size="off" maxlength="${TEXT}" enterkeyhint="${onCellphone() ? 'enter' : 'send'}" placeholder="${isListening ? 'Ouvindo… toque em ✓ quando terminar' : f === 'entendendo' ? 'Entendendo…' : 'Pergunte ou peça'}" aria-label="Mensagem" ?disabled=${isListening || f} .value=${valorVivo(ch.texto)}></textarea>${msgs.length && !isListening && !ch.anexos.length ? html`<button class="conv-bt${rap ? ' on' : ''}" data-a="perg-rapidas" aria-label="Perguntas prontas" title="Perguntas prontas" aria-expanded="${rap ? 'true' : 'false'}">${ic('sparkles')}<span class="cb-n">Perguntas prontas</span></button>` : ''}${together}${pri}</div></div>`;
  return { titulo: 'Conversa', icone: 'chat', alta: true, corpo: body, pe: foot, conversa: true };
}
export function openConversation(speak) {
  if (!iaOn()) return;
  Object.assign(S.ch, { rapidas: false, editando: null });  // a Conversa abre sempre no chat (o padrão da família)
  if (!(S.folha && S.folha.tipo === 'conversa')) openSheet({ tipo: 'conversa' });
  S.ch.rolar = true;
  if (!S.conv) loadConversation();
  render();
  if (speak) setTimeout(speakConversation, 120);
}
// As mensagens de antes que não vieram: a frase na janela (era um aviso que sumia, e a Conversa parecia nova)
function loadConversation() {
  MISSING.delete('conversa');
  api.get('conversa').then(r => { S.conv = r; S.ch.rolar = true; }).catch(err => wasMissing('conversa', err, loadConversation)).finally(render);
}
/* A resposta que se perde no caminho (o celular bloqueou com a IA pensando, a rede trocou, o endereço de fora da casa cortou a espera): o servidor
   já fez o que foi pedido e guardou. A tela manda de novo, com o mesmo número, e ele faz uma vez só (o only_once.py). Se nem assim vier, o texto volta
   para a caixa, e o Enviar leva o mesmo número */
const CONV_WAITS = [600, 1800, 4000];
let lostConv = null;  // {oQue, pedido}: o que ficou sem resposta
export async function sendConv(route, body, whatItIs) {
  whatItIs = JSON.stringify([route, whatItIs]);
  const request = lostConv && lostConv.oQue === whatItIs ? lostConv.pedido : Date.now().toString(36) + Math.random().toString(36).slice(2);
  for (let i = 0; ; i++) {
    try {
      const r = await api.post(route, Object.assign({}, body, { pedido: request }));
      lostConv = null;
      return r;
    } catch (err) {
      lostConv = err.semRede ? { oQue: whatItIs, pedido: request } : null;
      if (!err.semRede || err.message === OFFLINE.sessao || i >= CONV_WAITS.length) throw err;
      await new Promise(wasDone => setTimeout(wasDone, CONV_WAITS[i]));
    }
  }
}
/** ready: uma pergunta pronta, num toque, que não mexe no que está escrito na caixa. */
export async function sendConversation(text, { ready } = {}) {
  const ch = S.ch, t = String(text != null ? text : ch.texto).trim(), attachments = ch.anexos.slice();
  if (ch.enviando || (!t && !attachments.length)) return;
  const noBefore = !S.conv;  // As de antes não vieram: se esta também não for, a frase continua ali
  S.conv = S.conv || { mensagens: [], pendente: null };
  S.conv.mensagens = S.conv.mensagens.map(m => Object.assign({}, m, { sim: false }));
  S.conv.mensagens.push(Object.assign({ papel: 'eu', texto: t }, attachments.length ? { foto: true, fotos: attachments.length, mini: attachments[0].mini, minis: attachments.map(a => a.mini) } : {}));
  S.conv.pendente = null;
  if (!ready) ch.texto = '';
  ch.anexos = []; ch.enviando = true; ch.rolar = true;
  render();
  try {
    S.conv = await sendConv('conversa', Object.assign({ texto: t }, attachments.length ? { anexos: attachments.map(a => ({ tipo: a.tipo, b64: a.b64, mini: a.mini })) } : {}),
      [t, attachments.map(a => [a.nome, a.b64.length])]);
  } catch (err) {
    S.conv.mensagens.pop();
    if (noBefore) S.conv = null;
    // com o que a pessoa escreveu enquanto esperava embaixo; a pergunta pronta, que continua ali, só na caixa vazia
    if (!ready || !ch.texto.trim()) ch.texto = [t, ch.texto].filter(x => x.trim()).join('\n');
    ch.anexos = [...attachments, ...ch.anexos];
    toast(err.message);
  }
  ch.enviando = false; ch.rolar = true;
  render();
  // uma mudança feita pela Conversa: a lista da tela vem de novo
  try { await checkRev(); } catch { /* depois, pela revisão */ }
}
