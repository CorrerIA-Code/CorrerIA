/* A Conversa. */
import { MISSING, OFFLINE, NO_NETWORK, missingDialog, wasMissing, failedMsg } from "../api/server.js";
import { openCamera } from "../components/camera.js";
import { ic } from "../components/date-field.js";
import { noAccent } from "../components/photos.js";
import { SEARCHES, CONFIG_TABS, MORE_SCREENS, iaOn, labelIc } from "../components/search.js";
import { TOP_SHEET, openSheet, closeSheet, renderSheet } from "../components/sheet.js";
import { AIS, setAIS, readyVoice } from "../components/voice.js";
import { $, DEMO, onCellphone } from "../core/constants.js";
import { goTo } from "../core/render.js";
import { api, persist } from "../core/save.js";
import { S } from "../core/state.js";
import { findEntry, addYm, catOf, isContribution, isRec, entriesBetween, cashBalance } from "../helpers/cash-math.js";
import { brl, clone, fData, fDataC, today, iso, pData, parseNum, store } from "../helpers/format.js";
import { rateLabel, todayValue } from "../helpers/investments-math.js";
import { tooMuch } from "../shared/request-size.js";
import { asText, html, live, nothing, chunks, excerpts, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { SimulatedRecorder } from "../shared/voice-demo.js";
import { Recorder, talkFor, VOICE_MAX_S, VOICE_RATE, micError } from "../shared/voice-recorder.js";
import { fileAI, checkRepeated, ownerOf, aiSeen, buildAI, prepareCashReview } from "./ai-reader.js";
import { applyCashAI, applyInvestAI } from "./ai-review.js";
import { contributionInvs } from "./entry-form-parts.js";
import { assetsOn } from "./house-goods.js";
import { startQuantities } from "./investment-quantity.js";
import { openPay, statementByKey, mutPay, mutPayStatement, payStatement } from "./pay.js";
import { finOn } from "./purchase-simulator.js";
import { refundOn } from "./refunds.js";
import { REL_TABS } from "./report.js";
import { NAME } from "../shared/text-sizes.js";
import { numberValue } from "../components/number-choice.js";

/* ------------------------------------------------------------------ Conversar com a IA (o balão ao lado do microfone) */
// A conversa fica guardada no app, inteira. A IA vê os dados e o que está na tela aberta. Quando a pessoa pede
// para lançar, pagar ou atualizar um saldo, a IA propõe e o cartão da ação pede Confirmar; Editar abre a janela de sempre
// (a conferência da leitura por IA ou a de pagar) por cima da conversa, e volta para ela.
export let CH = null, CHG = null, chTimer = null;
export const readyChat = () => iaOn() && (DEMO || !S.ia || S.ia.pronta !== false);
export const chatButton = () => readyChat() ? html`<button class="mic-top" data-a="chat" aria-label="Conversar com a IA" title="Conversar com a IA">${ic('chat')}<span class="top-lbl">Conversar</span></button>` : '';
// as primeiras de cada aba (as outras vêm de appQuestions)
const CH_SUGGESTIONS = {
  caixa: ['Onde eu mais gastei este mês?', 'Quais contas ainda faltam pagar este mês?'],
  investimentos: ['Quanto rende a carteira por mês?', 'O que vence primeiro nos investimentos?', 'Qual investimento rende mais?'],
  mais: ['O que dá para fazer no GerencIA?'],
};
/* Perguntas prontas: as da aba até a pessoa editar (Editar perguntas, guardadas no aparelho em gerencia.perguntas);
   na conversa vazia ficam à vista, e o ✨ ao lado da caixa abre as mesmas a qualquer momento */
const QUESTION_UI = 'gerencia.perguntas';
/* 6 perguntas à vista (as da aba primeiro) e, em Editar perguntas, os outros modelos (um toque põe); as dos bens da casa, das milhas e dos benefícios
   só quando o app tem. Só perguntas que valem em qualquer casa, sem valores, contas ou itens inventados */
function appQuestions() {
  const d = S.d || {}, ben = d.beneficios || [], q = (t, ok = true) => (ok ? [t] : []);
  const miles = ben.some(b => b && b.tipo === 'milhas'), otherItems = ben.some(b => b && b.tipo !== 'milhas');
  return [
    'Como estão minhas finanças este mês?', 'Quais contas vencem esta semana?', 'Onde eu mais gastei este mês?', 'Quanto sobrou este mês?',
    'Qual é o meu patrimônio hoje?', 'Quanto tenho em caixa hoje?', 'Tem alguma conta atrasada?',
    'Quanto está a fatura do cartão?', 'Quais são os meus gastos fixos?', 'Quanto gastei em cada categoria este mês?', 'Quanto eu recebi este mês?',
    'Quais compras parceladas ainda faltam?', 'Quanto rende a carteira por mês?', 'O que vence primeiro nos investimentos?', 'Qual investimento rende mais?',
    'Quanto tenho com liquidez diária?', ...q('Quanto valem os bens da casa?', assetsOn()), ...q('Quantas milhas eu tenho?', miles),
    ...q('Quais benefícios eu ainda não usei?', otherItems), 'Quanto posso gastar até o fim do mês?', 'Compara este mês com o anterior',
    'Qual categoria subiu mais?', 'Como faço para dividir um gasto?', 'Me dá três dicas para gastar menos', 'Quanto vou ter daqui a um ano?',
    'Quais contas ainda faltam pagar este mês?', 'Qual foi o maior gasto do mês?', 'Tem alguma assinatura que eu possa cortar?', 'Quanto guardo de outras pessoas?',
  ];
}
export const defaultQuestions = () => [...new Set([...(CH_SUGGESTIONS[S.ui.tab] || []), ...appQuestions()])].slice(0, 6);
const modelQuestions = () => { const at = defaultQuestions(); return appQuestions().filter(t => !at.includes(t)); };
export function chatQuestions() {
  try {
    const v = JSON.parse(localStorage.getItem(QUESTION_UI) || 'null');
    if (Array.isArray(v)) return v.filter(x => typeof x === 'string' && x.trim());
  } catch { /* sem o armazenamento do aparelho: as da aba */ }
  return defaultQuestions();
}
export function storeAsked(itemList) {
  try { if (itemList == null) localStorage.removeItem(QUESTION_UI); else localStorage.setItem(QUESTION_UI, JSON.stringify(itemList)); } catch { /* modo privado */ }
}
// Em Editar perguntas, Perguntas prontas e Mais perguntas fecham num toque no título, com a seta no canto (o aparelho lembra, em
// gerencia.perguntas-fechadas); de início, as duas abertas. Um toque numa pergunta muda o texto dela.
function editClosed() {
  const v = store.get('perguntas-fechadas', []);
  return new Set(Array.isArray(v) ? v : []);
}
export function editFoldAll(k) {
  const f = editClosed();
  if (f.has(k)) f.delete(k); else f.add(k);
  store.set('perguntas-fechadas', [...f]);
}
const editHeader = (k, iconName, title, closed, cls = '') => html`<button type="button" class="ch-ed-h ch-ed-fold${cls}" data-a="ch-ed-dobra" data-v="${k}" aria-expanded="${!closed}">${ic(iconName, 'ic-s')}<span>${title}</span><span class="ch-ed-arrow" aria-hidden="true">${ic('chev', 'ic-s')}</span></button>`;
function questionsBlock() {
  const ed = CH.editando;
  const F = editClosed();
  if (ed) return html`<div class="ch-ed">${editHeader('prontas', 'edit', `Perguntas prontas (${ed.lista.length})`, F.has('prontas'))}
      ${F.has('prontas') ? '' : html`${ed.lista.map((q, i) => html`<div class="ch-ed-line"><textarea class="ch-ed-txt" data-ch-ed="${i}" rows="${Math.min(4, Math.max(1, Math.ceil(q.length / 32)))}" maxlength="${NAME}" enterkeyhint="done" data-size="off" aria-label="Mudar “${q}”" .value=${valorVivo(q)}></textarea><button class="icbtn" data-a="ch-ed-tirar" data-v="${i}" aria-label="Tirar “${q}”" title="Tirar">${ic('x')}</button></div>`)}
      <div class="ch-ed-new"><input id="ch-ed-txt" class="inp" data-ch="rascunho" maxlength="${NAME}" placeholder="Nova pergunta" aria-label="Nova pergunta" enterkeyhint="done" .value=${valorVivo(ed.rascunho || '')}>
        <button class="btn new-button" data-a="ch-ed-add">${ic('plus')}Adicionar</button></div>`}
      ${((more) => more.length ? html`${editHeader('mais', 'ia', `Mais perguntas (${more.length})`, F.has('mais'), ' ch-ed-more')}
        ${F.has('mais') ? '' : more.map(q => html`<button class="ch-ed-line ch-ed-template" data-a="ch-ed-por" data-v="${q}" aria-label="Pôr “${q}”"><span>${q}</span><span class="ch-ed-more-ic">${ic('plus')}</span></button>`)}` : '')(
        modelQuestions().filter(q => !ed.lista.includes(q)))}
      <div class="ch-ed-bts"><button class="btn" data-a="ch-ed-padrao">${ic('rotate-ccw')}Padrão</button><button class="btn pri" data-a="ch-ed-pronto">${ic('check')}Pronto</button></div></div>`;
  const itemList = chatQuestions();
  return html`${itemList.length ? html`<div class="ch-sug">${itemList.map(t => html`<button class="chip" data-a="ch-sug" data-v="${t}">${ic('ia', 'ic-s')}${t}</button>`)}</div>` : ''}
    <button class="ch-ed-open" data-a="ch-ed-abrir">${ic('edit', 'ic-s')}Editar perguntas</button>`;
}
export function newQuestion() {
  const ed = CH && CH.editando, t = ed && (ed.rascunho || '').trim();
  if (!t) return;
  ed.lista.push(t); ed.rascunho = ''; renderSheet();
  const inp = $('#ch-ed-txt'); if (inp) inp.focus();
}
// Tirar foto, Escolher fotos e Escolher arquivo: fotos e PDFs, que vão junto com a próxima mensagem; vários de uma vez, os PDFs junto com as
// fotos, e o Adicionar mais traz outro do mesmo jeito
export async function attachChat(files) {
  if (!CH) return;
  for (const f of files) {
    const a = await fileAI(f);
    if (!a || !CH) continue;
    CH.anexos.push(a);
  }
  if (CH) { CH.erro = ''; renderSheet(1e9); }
}
function photosInChat(photos) {
  if (!CH) return;
  const n0 = CH.anexos.length;
  photos.forEach((f, i) => CH.anexos.push({ nome: `Foto ${n0 + i + 1}.jpg`, pdf: false, dataUrl: f }));
  CH.erro = ''; renderSheet(1e9);
}
export function attachmentOf(source) {
  if (!CH) return;
  CH.menu = false; CH.fonte = source; renderSheet();
  if (source === 'camera') openCamera(photosInChat);
  else chooseMany(source === 'galeria' ? 'image/*' : 'image/*,application/pdf').then(attachChat);
}
// O app do Home Assistant no Android perde o que se escolhe com multiple; lá, uma foto de cada vez
const haAndroid = () => /Home Assistant\//.test(navigator.userAgent) && /Android/.test(navigator.userAgent);
function chooseMany(accept) {
  return new Promise(res => {
    const inp = document.createElement('input');
    inp.type = 'file'; inp.accept = accept; inp.multiple = !haAndroid(); inp.style.display = 'none';
    inp.onchange = () => { res([...(inp.files || [])]); inp.remove(); };
    document.body.appendChild(inp); inp.click();
  });
}
export const CH_KEEP = { texto: '', anexos: [], fonte: '', erro: '', enviando: null };
export function openChat() {
  if (CH) return;
  const k = CH_KEEP;
  CH = { msgs: null, texto: k.texto, enviando: !!k.enviando, erro: k.erro, rec: 'off', anexos: k.anexos.slice(), fonte: k.fonte, menu: false, rapidas: false, editando: null };
  k.erro = '';
  MISSING.delete('chat');
  openSheet(buildChat, () => {
    stopDictation();
    if (CH) Object.assign(CH_KEEP, { texto: CH.texto, anexos: CH.anexos.slice(), fonte: CH.fonte });
    CH = null; MISSING.delete('chat'); NO_NETWORK.fazer.delete('chat');
  });
  loadChat();
}
// As mensagens de antes que não vieram: a frase na janela, com o Tentar de novo, e sozinha na volta da conexão
function loadChat() {
  const s = CH;
  api.chat().then(r => {
    if (CH !== s || s.msgs) return;
    putMessages(s, r);
    if (CH_KEEP.enviando) { s.msgs = [...s.msgs, CH_KEEP.enviando.temp]; s.enviando = true; }
    renderSheet(1e9); focusChat();
  }).catch(e => { if (CH !== s || s.msgs) return; wasMissing('chat', e.semRede ? e : new Error(failedMsg('Não consegui abrir a conversa.', e).trim()), loadChat); renderSheet(); });
}
// O servidor manda as últimas mensagens; as mais antigas que a pessoa já pediu continuam na janela
function putMessages(s, r) {
  const got = r.mensagens || [], from = (s.msgs || []).findIndex(m => got.length && m.id === got[0].id);
  s.older = from > 0 ? s.older : r.antigas || 0;
  s.msgs = from > 0 ? [...s.msgs.slice(0, from), ...got] : got;
}
export async function olderMessages() {
  const s = CH, rows = () => [...document.querySelectorAll('.ch-list .ch-msg')], had = rows(), top = had.length ? had[0].getBoundingClientRect().top : 0;
  try {
    const r = await api.chat(s.msgs.length + 100);
    if (CH !== s) return;
    s.msgs = r.mensagens || []; s.older = r.antigas || 0;
    renderSheet();
    const now = rows(), same = now[now.length - had.length];  // a que estava à vista continua no lugar
    if (same) same.closest('.dialog-body').scrollTop += same.getBoundingClientRect().top - top;
  } catch (e) { toast(failedMsg('Não consegui abrir as anteriores.', e).trim()); }
}
// no celular o teclado só abre quando a pessoa toca no campo (senão cobre a conversa)
function focusChat() { requestAnimationFrame(() => { const t = $('#ch-txt'); if (t && !matchMedia('(pointer: coarse)').matches) t.focus(); }); }
export function adjustChatHeight(t) { t.style.height = 'auto'; t.style.height = Math.min(t.scrollHeight, 132) + 'px'; }
// o que a IA escreve: **negrito**, listas com "- " e parágrafos; nada de HTML vindo dela
function fmtIA(t) {
  const bold = s => excerpts(s, /\*\*(.+?)\*\*/g, m => html`<b>${m[1]}</b>`), blocks = [];
  let items = null;
  for (const l of String(t || '').split('\n')) {
    const m = /^\s*[-•*]\s+(.*)$/.exec(l);
    if (m) { if (!items) blocks.push(items = []); items.push(html`<li>${bold(m[1])}</li>`); continue; }
    items = null;
    if (l.trim()) blocks.push(html`<p>${bold(l)}</p>`);
  }
  return chunks(blocks.map(b => Array.isArray(b) ? html`<ul>${b}</ul>` : b));
}
const CH_DONE = { lancamentos: 'Lançado', investimentos: 'Atualizado', pagar: 'Pago' };
// feito: o cartão já confirmado não recalcula o antes → depois (o valor de hoje já mudou)
function chatActionRows(g, itemList, done) {
  const li = (t, sub, v, cls) => html`<li><span>${t}${sub ? html`<small>${sub}</small>` : ''}</span><b class=${cls || nothing}>${v}</b></li>`;
  if (g === 'lancamentos') return chunks(itemList.map(it => li(asText(it.descricao) + (it.parcelas_total ? ` · ${it.parcela_atual}/${it.parcelas_total}` : ''),
    [it.data === iso(today()) ? 'hoje' : fData(pData(it.data)), catOf(it.categoria)?.nome, it.cartao ? (it.tipo === 'receita' ? 'estorno no cartão' : 'no cartão') : '', it.situacao === 'pendente' ? (it.tipo === 'receita' ? 'a receber' : 'a pagar') : ''].filter(Boolean).join(' · '),
    brl(it.valor), it.tipo === 'receita' ? 'incoming' : 'outgoing')));
  if (g === 'investimentos') return chunks(itemList.map(it => {
    const ex = it.existente && S.d.investimentos.find(i => i.id === it.existente);
    if (ex && it.aporte > 0 && !(it.valor > 0)) return li(`Aplicar em ${asText(ex.nome)}`, done ? '' : `${brl(todayValue(ex))} → ${brl(todayValue(ex) + it.aporte)}`, '+ ' + brl(it.aporte), 'incoming');
    if (ex) return li(`Saldo de ${asText(ex.nome)}`, done ? '' : `hoje ${brl(todayValue(ex))}`, brl(it.valor));
    return li(`Novo: ${asText(it.nome)}`, [it.banco, rateLabel(it)].filter(Boolean).join(' · '), brl(it.valor || it.aporte));
  }));
  return chunks(itemList.map(it => li(it.descricao, `vence ${fDataC(pData(it.vencimento))}${Math.abs(it.valor - it.valor_conta) > 0.005 ? ` · conta de ${brl(it.valor_conta)}` : ''}`, brl(it.valor), 'outgoing')));
}
function chatActionCard(m, g, i) {
  const key = i == null ? g : `${g}.${i}`;
  const est = (m.estado || {})[key];
  const itemList = i == null ? m.acoes[g] : [m.acoes[g][i]];
  const title = g === 'pagar' ? (itemList[0].tipo === 'fatura' ? 'Pagar fatura' : 'Pagar conta') : g === 'lancamentos' ? (itemList.length > 1 ? `Lançar ${itemList.length}` : 'Lançar') : 'Investimentos';
  const foot = est === 'feito' ? html`<p class="ch-completed">${ic('check', 'ic-s')}${CH_DONE[g]}</p>` : est === 'dispensado' ? html`<p class="ch-completed off">Deixado de lado</p>`
    : html`<div class="ch-bts"><button class="btn" data-a="ch-editar" data-id="${m.id}" data-g="${key}">${ic('edit')}Editar</button><button class="btn pri" data-a="ch-ok" data-id="${m.id}" data-g="${key}">${ic('check')}Confirmar</button></div>`;
  return html`<div class="ch-action${est ? ' ' + ({ feito: 'completed', dispensado: 'dismissed' }[est] || est) : ''}" data-g="${key}"><p class="ch-action-t">${title}</p><ul class="ch-items">${chatActionRows(g, itemList, est === 'feito')}</ul>${foot}</div>`;
}
function chatActionsHTML(m) {
  const a = m.acoes || {};
  return chunks([a.lancamentos?.length ? chatActionCard(m, 'lancamentos') : '', a.investimentos?.length ? chatActionCard(m, 'investimentos') : '',
    ...(a.pagar || []).map((_, i) => chatActionCard(m, 'pagar', i))]);
}
// As telas que a resposta diz, cada uma com o Abrir (o open-path.js, igual em todos os apps, abre a tela, a aba e o cartão e mostra o lugar)
const screenMap = (names = []) => ({
  telas: Object.entries(MORE_SCREENS).filter(([k]) => (k !== 'financia' || finOn()) && (k !== 'reembolsos' || refundOn())), abas: CONFIG_TABS, config: 'config',
  abre: (screen, tab) => {
    if (TOP_SHEET) closeSheet();
    if (tab) S.ui.maisAba = tab;
    if (screen === 'relatorio') S.ui.relAba = (REL_TABS.find(([, n]) => n === names[2]) || REL_TABS[0])[0];
    delete SEARCHES.config; delete SEARCHES['mais-' + screen];  // a busca de antes esconderia o lugar
    goTo('mais', null, screen);
  },
  raiz: () => document, fora: '#sidebar, #nav, #sheets, #toast, .tab-row-wrap.cfg', cor: 'var(--accent)' });
window.abreCaminho.mapa = screenMap;  // o teste abre cada caminho do manual
export const openPath = v => { const names = v.split('/').map(decodeURIComponent).filter(Boolean).slice(0, 8); window.abreCaminho.ir(names, screenMap(names)); };
const answerScreens = m => chunks((m.caminhos || []).filter(c => window.abreCaminho.sabe(c, screenMap())).map(c => html`<div class="ch-screen">${labelIc('map-pin')}
    <span class="ch-screen-t"><b>${c[c.length - 1]}</b><small>${c.slice(0, -1).join(' › ')}</small></span><button class="btn out" data-a="ch-abrir" data-v="${c.map(encodeURIComponent).join('/')}">${ic('chev')}Abrir</button></div>`));
export function buildChat() {
  const s = CH, on = s.rec === 'on', busy = chatBusy(s);
  let body;
  if (!s.msgs) body = missingDialog('chat') || html`<div class="ai-reading"><span class="turnover"></span><p>Abrindo a conversa…</p></div>`;
  else {
    const empty = s.msgs.length ? '' : html`<div class="ch-empty"><p>Pergunte sobre o que está na tela, peça para lançar, pagar ou atualizar um saldo, ou converse sobre outro assunto.</p>
      ${questionsBlock()}</div>`;
    const msgs = chunks(s.msgs.map(m => m.papel === 'eu'
      ? html`<div class="ch-msg from-me"><div class="ch-bubble">${(m.anexos || []).map(n => html`<span class="ch-attachment">${ic('file', 'ic-s')}${n}</span>`)}${m.fala ? ic('mic', 'ic-s') : ''}${excerpts(m.texto, /\n/g, () => html`<br>`)}</div></div>`
      : html`<div class="ch-msg ai-mark"><div class="ch-bubble">${fmtIA(m.texto)}</div>${chatActionsHTML(m)}${answerScreens(m)}</div>`));
    body = html`<div class="ch-list">${s.older ? html`<button type="button" class="btn small ch-older" data-a="ch-antigas">${ic('clock', 'ic-s')}Ver as anteriores (${s.older})</button>` : ''}${empty}${msgs}${s.enviando ? html`<div class="ch-msg ai-mark"><div class="ch-bubble ch-thinking" aria-label="Pensando"><span></span><span></span><span></span></div></div>` : ''}</div>`;
  }
  const ph = on ? 'Ouvindo… toque no visto quando terminar' : s.rec === 'starting' ? 'Abrindo o microfone…' : s.rec === 'transcrevendo' ? 'Transcrevendo…' : 'Escreva para a IA';
  // o clipe (Tirar foto, Escolher fotos, Escolher arquivo) à esquerda; o ✨ das perguntas prontas com a conversa andando; o botão redondo da direita:
  // o microfone com a caixa vazia (ouvindo, o visto), o Enviar com texto ou arquivo; Ouvindo, o clipe dá lugar ao Cancelar (o microfone para e nada
  // é transcrito nem enviado)
  const rap = !busy && s.msgs && s.msgs.length && !s.anexos.length, isOpen = rap && (s.rapidas || s.editando);
  const menu = s.menu && !busy ? html`<div class="ch-menu" role="menu">
      <button class="ch-op" role="menuitem" data-a="ch-camera">${ic('camera')}Tirar foto</button>
      <button class="ch-op" role="menuitem" data-a="ch-galeria">${ic('image')}Escolher fotos</button>
      <button class="ch-op" role="menuitem" data-a="ch-arquivo">${ic('file')}Escolher arquivo</button></div>` : '';
  const prev = s.anexos.length ? html`<div class="ch-prevs">${s.anexos.map((a, i) => html`<div class="ch-prev">${a.pdf ? html`<span class="ai-pdf">${ic('file')}</span>` : html`<img src="${a.dataUrl}" alt="" width="36" height="36" decoding="async">`}<span>${a.nome}</span><button class="icbtn" data-a="ch-anexo-rm" data-v="${i}" aria-label="Tirar ${a.nome}" tabindex="-1">${ic('x')}</button></div>`)}${!busy ? html`<button class="ch-more" data-a="ch-mais">${ic('plus', 'ic-s')}<span>Adicionar mais</span></button>` : ''}</div>` : '';
  const foot = html`<div class="ch-footer">${isOpen ? html`<div class="ch-quick">${questionsBlock()}</div>` : ''}${menu}${prev}${s.erro ? html`<div class="msg-error">${s.erro}</div>` : ''}<div class="ch-field">
        ${on ? html`<button class="icbtn ch-cancel" data-a="ch-mic-cancelar" aria-label="Cancelar: não enviar o que falei" title="Cancelar">${ic('x')}<span class="cb-n">Cancelar</span></button>` : ''}
        ${busy ? '' : html`<button class="icbtn ch-clip${s.menu ? ' on' : ''}" data-a="ch-menu" aria-label="Anexar" title="Anexar" aria-expanded="${s.menu ? 'true' : 'false'}" ?disabled=${s.enviando}>${ic('clip')}<span class="cb-n">Anexar</span></button>`}
        <textarea id="ch-txt" data-ch="texto" rows="1" data-size="off" enterkeyhint="${onCellphone() ? 'enter' : 'send'}" aria-label="Mensagem para a IA" placeholder="${ph}" ?disabled=${busy} .value=${valorVivo(s.texto)}></textarea>
        ${rap ? html`<button class="icbtn ch-qbt${isOpen ? ' on' : ''}" data-a="ch-rapidas" aria-label="Perguntas prontas" title="Perguntas prontas" aria-expanded="${isOpen ? 'true' : 'false'}">${ic('ia')}<span class="cb-n">Perguntas prontas</span></button>` : ''}
        ${speakButton2()}${chatButton1()}</div></div>`;
  return {
    titulo: 'Conversa',
    cab: s.msgs && s.msgs.length ? html`<button class="icbtn" data-a="ch-nova" aria-label="Nova conversa" title="Nova conversa" ?disabled=${s.enviando}>${ic('edit')}</button>` : '',
    corpo: body, pe: foot,
    depois: el => { const t = $('#ch-txt', el); if (t) adjustChatHeight(t); },
  };
}
// com um arquivo e a caixa vazia, o Falar ao lado do Enviar: o que se fala vai junto com os arquivos
export function speakButton2() {
  const s = CH;
  return s && readyVoice() && s.rec === 'off' && s.anexos.length && !s.texto.trim()
    ? html`<button class="icbtn ch-mic ch-speak-2" data-a="ch-mic" aria-label="Falar: junto com os arquivos" title="Falar" ?disabled=${s.enviando}>${ic('mic')}<span class="cb-n">Falar</span></button>` : '';
}
const chatBusy = s => ['on', 'starting', 'transcrevendo'].includes(s.rec);
export const chatMainAction = () => readyVoice() && (chatBusy(CH) || (!CH.texto.trim() && !CH.anexos.length)) ? 'ch-mic' : 'ch-enviar';
function chatButton1() {
  const s = CH, on = s.rec === 'on', busy = chatBusy(s);
  if (chatMainAction() === 'ch-mic')
    return html`<button class="icbtn ch-mic ch-pri${on ? ' on' : ''}" data-a="ch-mic" aria-label="${on ? 'Pronto: enviar o que falei' : 'Falar'}" ?disabled=${s.rec === 'transcrevendo' || s.enviando || s.rec === 'starting'}>${ic(on ? 'check' : 'mic')}<span class="cb-n">${on ? 'Pronto' : 'Falar'}</span></button>`;
  return html`<button class="icbtn ch-env ch-pri" data-a="ch-enviar" aria-label="Enviar" ?disabled=${live(!!(s.enviando || busy || !(s.texto.trim() || s.anexos.length)))}>${ic('send')}<span class="cb-n">Enviar</span></button>`;
}
// o texto da tela que a pessoa está vendo vai junto: "sobre o que está aqui" funciona
function screenText() {
  const app = $('#app');
  return app ? app.innerText.replace(/[ \t]+/g, ' ').replace(/\n\s*\n+/g, '\n').trim().slice(0, 3000) : '';
}
/* A resposta que se perde no caminho (o celular bloqueou com a IA pensando, a rede trocou, o endereço de fora da casa cortou a espera): o servidor
   já fez o que foi pedido e guardou. A tela manda de novo, com o mesmo número, e ele faz uma vez só (o only_once.py). Se nem assim vier, o texto volta
   para o campo, e o Enviar leva o mesmo número */
const CHAT_WAITS = [600, 1800, 4000];
let lostChat = null;  // {oQue, pedido}: a mensagem que ficou sem resposta
async function chatDispatch(body) {
  const whatItIs = JSON.stringify([body.texto, (body.anexos || []).map(a => [a.nome, a.b64.length])]);
  const request = lostChat && lostChat.oQue === whatItIs ? lostChat.pedido : Date.now().toString(36) + Math.random().toString(36).slice(2);
  for (let i = 0; ; i++) {
    try {
      const r = await api.chatSend({ ...body, pedido: request });
      lostChat = null;
      return r;
    } catch (e) {
      lostChat = e.semRede ? { oQue: whatItIs, pedido: request } : null;
      if (!e.semRede || e.curto === OFFLINE.sessao[0] || i >= CHAT_WAITS.length) throw e;
      await new Promise(ok => setTimeout(ok, CHAT_WAITS[i]));
    }
  }
}
/** speech: o que se falou; ready: uma pergunta pronta, num toque, que não mexe no que está escrito na caixa. */
export async function sendChat(text, { speech, ready } = {}) {
  const s = CH;
  text = String(text || '').trim();
  const attachments = s ? s.anexos : [];
  if (!s || s.enviando || !(text || attachments.length) || !(s.msgs || MISSING.has('chat'))) return;
  const much = tooMuch(attachments.map(x => x.dataUrl));
  if (much) return toast(much);
  const before = s.msgs, temp = { id: 'enviando', papel: 'eu', texto: text, fala: !!speech, anexos: attachments.map(a => a.nome) };
  const pending = { temp, text, attachments, ready };
  CH_KEEP.enviando = pending;
  Object.assign(s, { msgs: [...before || [], temp], enviando: true, erro: '', texto: ready ? s.texto : '', anexos: [], menu: false, rapidas: false, editando: null });
  Object.assign(CH_KEEP, { texto: s.texto, anexos: [], erro: '' });
  renderSheet(1e9);
  try {
    const body = { texto: text, tela: screenText(), aba: S.ui.tab, fala: !!speech };
    if (attachments.length) body.anexos = attachments.map(a => ({ nome: a.nome, b64: a.dataUrl }));
    const r = await chatDispatch(body);
    if (CH_KEEP.enviando === pending) CH_KEEP.enviando = null;
    if (!CH || (CH !== s && !CH.enviando)) return;
    if (CH.msgs) CH.msgs = CH.msgs.filter(m => m !== temp);
    putMessages(CH, r);
  } catch (e) {
    if (CH_KEEP.enviando === pending) CH_KEEP.enviando = null;
    const errMsg = e.message || 'Não consegui falar com a IA.';
    const restore = target => {
      // o que foi escrito (ou falado) volta para o campo, para mandar de novo, com o que a pessoa escreveu enquanto esperava embaixo; a pergunta
      // pronta, que continua ali, só no campo vazio
      if (!ready || !target.texto.trim()) target.texto = [text, target.texto].filter(x => x.trim()).join('\n');
      target.anexos = [...attachments, ...target.anexos];
      target.erro = errMsg;
    };
    if (!CH) { restore(CH_KEEP); return; }
    if (CH !== s && !CH.enviando) return;
    CH.msgs = CH === s && !before ? null : CH.msgs && CH.msgs.filter(m => m !== temp);  // as de antes não tinham vindo: a frase continua ali
    restore(CH);
  }
  CH.enviando = false;
  renderSheet(1e9);
}
export async function startDictation() {
  if (!CH || CHG || CH.rec !== 'off') return;
  Object.assign(CH, { rec: 'starting', erro: '' });
  renderSheet();
  const s = CH;
  let g = DEMO && !(navigator.mediaDevices && navigator.mediaDevices.getUserMedia) ? new SimulatedRecorder() : new Recorder();
  CHG = g;
  try { await g.start(); }
  catch (err) {
    g.cancel(); CHG = null;
    if (!DEMO) { if (CH === s) { s.rec = 'off'; s.erro = micError(err); renderSheet(); } return; }
    g = new SimulatedRecorder(); CHG = g; await g.start(); // na prévia, sem microfone: segue simulado
  }
  if (CH !== s || CHG !== g) { g.cancel(); if (CHG === g) CHG = null; return; }
  s.rec = 'on'; renderSheet();
  talkFor(numberValue('falar_minutos'));
  clearInterval(chTimer);
  chTimer = setInterval(() => {
    if (!CHG) return clearInterval(chTimer);
    const sec = CHG.seconds(), t = $('#ch-txt');
    if (t) t.placeholder = `Ouvindo… ${Math.floor(sec / 60)}:${String(Math.floor(sec % 60)).padStart(2, '0')} · toque no visto quando terminar`;
    if (sec >= VOICE_MAX_S) finishDictation();
  }, 250);
}
export function stopDictation() { clearInterval(chTimer); if (CHG) CHG.cancel(); CHG = null; }
export async function finishDictation() {
  const g = CHG, s = CH;
  if (!g || !s) return;
  clearInterval(chTimer); CHG = null;
  const pcm = g.stop();
  if (pcm.length < VOICE_RATE * 0.4) { s.rec = 'off'; s.erro = 'Não ouvi nada. Toque no microfone e fale.'; renderSheet(); return; }
  s.rec = 'transcrevendo'; renderSheet();
  try {
    const r = await api.spokenText(pcm);
    if (CH !== s) return;
    s.rec = 'off';
    if (!String(r.texto || '').trim()) { s.erro = 'Não ouvi nada. Toque no microfone e fale.'; renderSheet(); return; }
    sendChat(r.texto, { speech: true });
  } catch (e) {
    if (CH !== s) return;
    s.rec = 'off'; s.erro = e.message || 'Não consegui transcrever.'; renderSheet();
  }
}
// ---- as ações que a IA propôs: Confirmar faz direto; Editar abre a janela de sempre por cima da conversa
function chatAction(mid, key) {
  const m = CH && (CH.msgs || []).find(x => x.id === mid);
  const [g, i] = String(key || '').split('.');
  if (!m || !m.acoes || !(m.acoes[g] || []).length || (m.estado || {})[key]) return null;
  const itemList = i == null ? m.acoes[g] : [m.acoes[g][+i]].filter(Boolean);
  return itemList.length ? { m, g, chave: key, lista: itemList } : null;
}
export function markChatAction(mid, key) {
  const markHere = () => { const m = CH && (CH.msgs || []).find(x => x.id === mid); if (m) { m.estado = Object.assign({}, m.estado, { [key]: 'feito' }); renderSheet(); } };
  markHere();
  return api.chatDoAction(mid, key, 'feito').then(r => { if (CH && r && r.mensagens) { putMessages(CH, r); renderSheet(); } }).catch(() => { /* feito nos dados; o cartão fica marcado aqui */ });
}
// os lançamentos e investimentos propostos passam pelo mesmo caminho da leitura por IA (conta, categoria, repetidos, parcelas)
function chatAis(a) {
  startQuantities();
  setAIS({ dica: a.g === 'investimentos' ? 'invest' : 'caixa', etapa: 'revisao', rec: 'off', arquivo: null, texto: '', erro: '', conta: '', cartao: false,
    situacao: 'auto', futuras: true, ouvido: '', saldos: false, pessoa: '', soInvest: false, so: '',
    itens: a.g === 'lancamentos' ? clone(a.lista).map(it => Object.assign({ marcado: true }, it)) : [],
    invs: a.g === 'investimentos' ? clone(a.lista).map(it => Object.assign({ marcado: true }, it, { dono: ownerOf(it.dono) })) : [],
    chat: { id: a.m.id, chave: a.chave }, vistos: aiSeen() });
  if (AIS.itens.length) prepareCashReview();
  return AIS;
}
export function editChatAction(mid, key) {
  const a = chatAction(mid, key);
  if (!a) return;
  if (a.g === 'pagar') { if (!a.lista[0].id.startsWith('f:') && findEntry(a.lista[0].id)) openPay(a.lista[0].id, { id: mid, chave: key }, a.lista[0].valor); else payFromChat(a, true); return; }
  chatAis(a);
  openSheet(buildAI, () => { setAIS(null); }, true);
}
export function confirmChatAction(mid, key) {
  const a = chatAction(mid, key);
  if (!a) return;
  if (a.g === 'pagar') { payFromChat(a); return; }
  const s = chatAis(a);
  // parece repetido (já tem um igual lançado): mostra a conferência em vez de lançar direto
  if (s.itens.some(i => i.dup)) { openSheet(buildAI, () => { setAIS(null); }, true); return; }
  const ml = s.itens.filter(i => i.marcado), mi = s.invs.filter(i => i.marcado);
  const msg = ml.length ? (ml.length > 1 ? `${ml.length} lançamentos lançados` : 'Lançado') : mi.length > 1 ? 'Investimentos atualizados' : mi[0]?.aporte > 0 && !(mi[0]?.valor > 0) ? 'Aporte aplicado' : 'Investimento atualizado';
  persist(d => { checkRepeated(d, s, ml, mi); if (ml.length) applyCashAI(d, ml); if (mi.length) applyInvestAI(d, mi); }, msg)
    .then(ok => {
      // O outro aparelho já lançou uma parte: a conferência abre com o que falta marcado
      if (!ok && AIS === s && [...s.itens, ...s.invs].some(i => i.dup)) { openSheet(buildAI, () => { setAIS(null); }, true); return; }
      if (AIS === s) setAIS(null);
      if (ok) markChatAction(mid, key);
    });
}
// na prévia, sem IA: respostas de exemplo com os dados da tela (como a IA simulada do servidor, chat.simulado)
export const CHAT_DEMO = [];
export function chatDemo(text, attachments = 0) {
  const t = noAccent(text), hj = iso(today()), ym = hj.slice(0, 7);
  // com um arquivo e sem pedido conhecido, a nota de exemplo (como o chat.simulado do servidor)
  if (attachments && !/\b(paguei|apliquei|investi|guardei|gastei|comprei)\b|saldo d/.test(t)) return { texto: 'Li o arquivo: uma compra de **R$ 45,00** no mercado. Confira e confirme.',
    acoes: { lancamentos: [{ tipo: 'despesa', descricao: 'Mercado', valor: 45, data: hj, categoria: 'c-mercado', parcela_atual: 0, parcelas_total: 0, cartao: false, banco: '', situacao: 'feito', confianca: 'alta' }] } };
  const value = (x => x ? parseNum(x[1]) * (x[2] ? 1000 : 1) : 0)(/(\d+(?:[.,]\d{1,2})?)\s*(mil\b)?/.exec(t));
  const openOnes = entriesBetween(addYm(ym, -1), addYm(ym, 1)).filter(l => !l.pago && l.tipo !== 'receita' && !l.ajuste);
  const account = /\bpaguei\b/.test(t) && openOnes.find(l => t.includes(noAccent(l.descricao)));
  if (account) {
    const v = (x => x ? parseNum(x[1]) : 0)(/(\d+(?:[.,]\d{1,2})?)/.exec(t.split(noAccent(account.descricao))[1] || ''));
    return { texto: `Certo: marco **${account.descricao}** como paga. Confira e confirme.`,
      acoes: { pagar: [{ id: account.id, descricao: account.descricao, vencimento: account.dc || account.data, valor_conta: +account.valor, valor: v || +account.valor, tipo: account.recorrencia ? 'fixo' : 'conta' }] } };
  }
  const inv = /\b(apliquei|investi|guardei)\b/.test(t) && S.d.investimentos.find(i => noAccent(i.nome).split(/\s+/).some(w => w.length > 3 && t.includes(w)));
  if (inv && value) return { texto: `Anotei o aporte em **${inv.nome}**. Confira e confirme.`,
    acoes: { investimentos: [{ existente: inv.id, nome: inv.nome, banco: '', tipo: inv.tipo, valor: 0, aporte: value, indexador: inv.indexador, taxa: inv.taxa, vencimento: '', liquidez: inv.liquidez || 'vencimento', dono: '', confianca: 'alta' }] } };
  if (/\b(gastei|comprei|paguei)\b/.test(t) && value) {
    const m = /\b(?:no|na|em|de|do|da)\s+([a-z]+)/.exec(t), name = m ? m[1][0].toUpperCase() + m[1].slice(1) : 'Gasto';
    return { texto: `Lanço **${name}**, ${brl(value)}. Confira e confirme.`,
      acoes: { lancamentos: [{ tipo: 'despesa', descricao: name, valor: value, data: hj, categoria: /mercado/.test(t) ? 'c-mercado' : 'c-outros-gastos', parcela_atual: 0, parcelas_total: 0,
        cartao: /cartao/.test(t), banco: '', situacao: 'feito', confianca: 'alta' }] } };
  }
  if (/saldo|caixa|quanto (eu )?tenho/.test(t)) return { texto: `O saldo do caixa hoje é **${brl(cashBalance())}**.` };
  if (/vence|a pagar|\bcontas\b/.test(t)) {
    const nxt = openOnes.filter(l => (l.dc || l.data) >= hj).sort((x, y) => (x.dc || x.data).localeCompare(y.dc || y.data)).slice(0, 5);
    return { texto: nxt.length ? 'As próximas contas:\n' + nxt.map(l => `- ${l.descricao}: ${brl(+l.valor)}, ${fDataC(pData(l.dc || l.data))}`).join('\n') : 'Não tem conta a pagar nos próximos dias.' };
  }
  return { texto: 'Na prévia eu respondo só exemplos. No GerencIA, a IA do Home Assistant responde sobre o seu caixa, as contas e os investimentos, lança, marca contas pagas, atualiza saldos e conversa sobre outros assuntos.' };
}
function payFromChat(a, edit) {
  const it = a.lista[0];
  if (it.id.startsWith('f:')) {
    const f = statementByKey(it.id.slice(2));
    if (!f || f.itens.every(l => l.pago)) { toast('Essa fatura não está mais em aberto.'); return; }
    // o valor que a pessoa disse não é o da fatura (ou ela tocou em Editar): a janela mostra a diferença antes
    if (edit || (it.valor > 0 && Math.abs(it.valor - f.total) > 0.005)) { payStatement(f.k, { id: a.m.id, chave: a.chave }, it.valor); return; }
    persist(d => mutPayStatement(d, f.k, null), 'Fatura paga', true).then(ok => { if (ok) markChatAction(a.m.id, a.chave); });
    return;
  }
  const l = findEntry(it.id);
  if (!l || l.pago) { toast('Essa conta não está mais em aberto.'); return; }
  // aporte: precisa dizer em qual investimento foi aplicado, como no Apliquei do caixa; E a conta sem valor, quanto foi
  if ((isContribution(l) && contributionInvs().length) || !((it.valor > 0 ? it.valor : +l.valor) > 0)) { openPay(it.id, { id: a.m.id, chave: a.chave }, it.valor); return; }
  persist(d => mutPay(d, l, it.valor > 0 ? it.valor : +l.valor || 0, null), isRec(l) ? 'Recebimento confirmado' : 'Pagamento confirmado')
    .then(ok => { if (ok) markChatAction(a.m.id, a.chave); });
}
