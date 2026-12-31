/* As janelas: abrir, fechar, confirmar e perguntar se salva. */
import { $ } from "../core/constants.js";
import { SCREEN_OF, histScreen, keepStart, markScreen, render, setSCREENOF, setSCREENVIEW } from "../core/render.js";
import { JAN, dialogClosed } from "../core/start.js";
import { S, saveUI } from "../core/state.js";
import { CH, CHG, buildChat, stopDictation } from "../screens/chat.js";
import { CAM } from "../shared/camera.js";
import { focusOf, keyboard, returnFocus } from "../shared/keep-focus.js";
import { buildElement, draw, html, keyed, renderToText } from "../shared/lit.js";
import { focusRejected } from "../shared/refused-field.js";
import { DIALOG } from "../shared/window-mode.js";
import { closeCamera } from "./camera.js";
import { DC, ic } from "./date-field.js";
import { applyFields, clearFields } from "./fields.js";
import { moreSection } from "./search.js";
import { closeIdleSuggestions } from "./suggestions.js";
import { adjustTexts } from "./tabs-and-folds.js";
import { REC, AIS, stopSpeech } from "./voice.js";

/* ------------------------------------------------------------------ folhas (bottom sheets) */
// Cada folha (e a câmera) ocupa um nível no histórico: o Voltar do celular fecha só o de cima.
// Uma folha aberta "por cima" (Escolher fotos ou PDF a partir da Nova despesa) volta para a de baixo ao fechar.
export let TOP_SHEET = null, STACK = [];
const levelHist = () => { try { return (history.state && history.state.g) || 0; } catch { return 0; } };
export const level = () => (CAM ? CAM.h : TOP_SHEET ? TOP_SHEET.h : 0);
// O Voltar que o app pede (history.go) chega depois, num popstate. Uma folha aberta antes disso (salvou uma e já abriu
// outra) marcaria o histórico na entrada velha e o popstate a fecharia: ela espera o Voltar chegar para marcar a dela.
export let RETURN = null, MARK = null, RETURN_T = 0, SCREEN_PEND = false;
export function setSCREENPEND(v) { return (SCREEN_PEND = v); }  // SCREEN_PEND: a entrada de uma tela de Mais espera o Voltar que o app pediu
const levelNow = () => (RETURN !== null ? RETURN : levelHist());
export function backHist(h) {
  if (MARK !== null && h < MARK) MARK = null;  // a folha que esperava já fechou: nada a marcar
  const g = levelNow();
  if (g <= h) return;
  try { history.go(h - g); } catch { return; }
  RETURN = h;
  clearTimeout(RETURN_T);
  RETURN_T = setTimeout(returnArrived, 1000);  // se o popstate não vier
}
function returnArrived() {
  clearTimeout(RETURN_T);
  RETURN = null;
  const m = MARK;
  MARK = null;
  if (m !== null && level() >= m) markHist(m);
  // A tela de Mais aberta enquanto o Voltar não chegava (o caminho do painel com uma janela aberta) ganha a entrada agora
  if (SCREEN_PEND) { SCREEN_PEND = false; markScreen(); return true; }
  return m !== null;
}
export function markHist(h) {
  if (RETURN !== null) { MARK = h; return; }
  // a entrada de agora já é desse nível (a câmera acabou de fechar e a folha entra no lugar dela): só troca
  try { if (levelHist() >= h) history.replaceState({ folha: 1, g: h }, ''); else history.pushState({ folha: 1, g: h }, ''); } catch { /* ok */ }
}
// O que rola na janela: o corpo dela (o pé fica preso embaixo) ou, com a tela baixa (o teclado aberto), ela inteira
export const scrollSheet = el => { const c = $('.dialog-body', el); return c && getComputedStyle(c).overflowY === 'visible' ? c.parentElement : c; };
export function openSheet(build, onClose, about) {
  const root = $('#sheets');
  for (const k in DC) delete DC[k]; // uma janela nova abre com os meses dos campos de data fechados
  if (about && TOP_SHEET) {
    const c = scrollSheet(root);
    TOP_SHEET.scroll = c ? c.scrollTop : 0;
    STACK.push(TOP_SHEET);
    TOP_SHEET = { montar: build, aoFechar: onClose, h: TOP_SHEET.h + 1 };
    renderSheet(0);
    markHist(TOP_SHEET.h);
    return;
  }
  closeSheet(true);
  draw(keyed({}, html`<div class="veil" data-a="fechar"></div><section class="page-sheet" role="dialog" aria-modal="true" tabindex="-1"></section>`), root);
  TOP_SHEET = { montar: build, aoFechar: onClose, h: Math.max(1, levelNow()) };
  renderSheet();
  requestAnimationFrame(() => { $('.veil', root).classList.add('on'); $('.page-sheet', root).classList.add('on'); });
  markHist(TOP_SHEET.h);
}
/** Esta janela está aberta, à vista ou embaixo de outra? O que demora a chegar pergunta antes de mexer nela. */
export const sheetOpen = build => [TOP_SHEET, ...STACK].some(s => s && s.montar === build);
// o título de toda janela com o ícone, como as seções. A janela pode dizer o seu (icone); senão, vem das palavras do título (a primeira
// regra que bate)
const SHEET_ICON = [[/^Apagar/, 'trash'], [/^Restaurar|^Versões/, 'archive-restore'], [/^Importar/, 'upload'], [/Falar/, 'mic'],
  [/^Conversa$/, 'chat'], [/^Colar/, 'clipboard-paste'], [/^Escolher fotos|^Imagem/, 'image'], [/IA|^Lendo/, 'ia'],
  [/^Confirmar/, 'check'], [/fatura|^Pagar/, 'card'], [/saldo/i, 'wallet'], [/categoria/, 'tag'], [/banco/i, 'bank'],
  [/oportunidade/i, 'target'], [/milhas/i, 'plane'], [/benefício/i, 'gift'], [/^Aplicar/, 'plus'], [/^Transferir/, 'swap'],
  [/^Horizonte/, 'trend'], [/^Período/, 'calendar'], [/^Adicionar/, 'plus'], [/^Revisar|^Conferir/, 'list-checks'],
  [/remetente|E-mail|@/, 'mail'], [/fix[oa]/, 'repeat'], [/senha/i, 'lock'], [/^Bens/, 'car'], [/investimento|Aporte|aporte/, 'trend'],
  [/recebimento|Recebimento/, 'plus'], [/despesa|Despesa|parcela/, 'minus'], [/plano anual/, 'percent']];
// e a janela de uma caixa de seleção (select-sheet.js), com o ícone do que se escolhe (sem um, o do título da caixa)
const BOX_ICON = { 'lf-linked': 'receipt', categoria: 'tag', contasel: 'bank', existente: 'trend', 'iae-kind': 'layers', 'iae-idx': 'percent',
  'frem-fixed': 'repeat', 'op-time': 'clock', nivel: 'gift', cartao_nivel: 'card', 'ai-incoming': 'chat', 'ai-photos': 'camera', 'ai-research': 'search' };
if (window.__selectSheet) window.__selectSheet.icon = sel => {
  const k = BOX_ICON[sel.id] || BOX_ICON[sel.dataset.iai] || BOX_ICON[sel.dataset.iav] || BOX_ICON[sel.dataset.fbcs];
  return k ? renderToText(ic(k)) : null;
};
// O título de cada campo de uma janela (e de Mais) com o ícone pequeno antes, pelas palavras dele, quando o campo ainda não traz o seu (o padrão da
// família: todo título de linha com ícone)
const FIELD_ICON = [[/^opções/i, 'toggle-right'], [/^garantia/i, 'clock'], [/^juros/i, 'percent'], [/^código do boleto/i, 'scan'], [/devolveu/i, 'rotate-ccw'], [/^cor\b/i, 'palette'], [/^repetir|^a cada/i, 'repeat'], [/^o que se junta/i, 'plane'], [/^pede$/i, 'target'], [/^você tem$/i, 'check'], [/^nível do cartão/i, 'card'], [/^lançar todos/i, 'bank'], [/^no correria/i, 'chart-column'], [/^nível|^próximo nível/i, 'gift'], [/^descont|^imposto de renda/i, 'percent'], [/como pagou|onde entrou|de onde sai|^no caixa/i, 'wallet'], [/^situação/i, 'check'],
  [/^liquidez/i, 'clock'], [/^vale para/i, 'mail'], [/^(valor|aplicado) em/i, 'calendar'], [/^o que fazer/i, 'list-checks'], [/fim de semana/i, 'calendar'],
  [/^atalhos/i, 'zap'], [/ganha/i, 'gift'], [/investi/i, 'trend'], [/de onde v/i, 'bank'], [/a partir de|vale até/i, 'calendar'],
  [/^renova/i, 'repeat'], [/^imagens/i, 'image'], [/^como\b(?!\s+(é|pagou))/i, 'blocks'], [/^fotos/i, 'image'], [/^o que é/i, 'info'], [/senha/i, 'key'], [/milhas/i, 'plane'], [/taxa|%|índice/i, 'percent'], [/página|endereço|link|^site/i, 'external-link'],
  [/cole|mensagem/i, 'clipboard-paste'], [/valor|quanto|r\$|rendimento|cobrança|saldo|limite|preço|moeda/i, 'wallet'],
  [/meses|anos|data|vence|venc|fecha|dia\b|quando|período/i, 'calendar'], [/hor[aá]/i, 'clock'], [/banco|conta\b/i, 'bank'],
  [/cartão|cartões|fatura/i, 'card'], [/fixo|repet|parcela|assinatura/i, 'repeat'], [/de quem|pessoa|titular|quem/i, 'user'],
  [/categoria/i, 'tag'], [/tipo|grupo/i, 'layers'], [/caminho/i, 'smartphone'], [/e-mail|remetente/i, 'mail'], [/nível/i, 'gift']];
export const fieldIcon = t => (FIELD_ICON.find(([re]) => re.test(String(t || ''))) || [0, 'edit'])[1];
export function fieldIcons(root) {
  // E o dos campos lado a lado (Fecha dia e Vence dia, Saldo e Nível, Para quem e Limite)
  for (const l of root.querySelectorAll('.form-field > label, .form-field > .lbl, .form-field .duo > div > label, .form-field .duo > div > .lbl, label.lbl')) {
    if (l.querySelector('svg') || !l.textContent.trim() || l.closest('.line-sw, .opts, .seg')) continue;
    const icon = buildElement(ic(fieldIcon(l.textContent), 'ic-s field-ic'));
    l.prepend(icon);
    ADDED_ICONS.add(icon);
  }
}
// O que a tela ganhou depois de desenhada (estes ícones, e o que o applyFields põe) sai antes da pintura seguinte: o elemento é o mesmo, e o Lit
// tem de o achar como o deixou
const ADDED_ICONS = new Set();
export function clearDecorations(root) {
  for (const icon of ADDED_ICONS) if (root.contains(icon) || !icon.isConnected) { icon.remove(); ADDED_ICONS.delete(icon); }
  clearFields(root);
  closeIdleSuggestions();
  for (const field of root.querySelectorAll('[aria-invalid]')) field.removeAttribute('aria-invalid');
}
const sheetIcon = t => (SHEET_ICON.find(([re]) => re.test(String(t || '').split(/<[^>]*>/).join(' ').trim())) || [0, 'edit'])[1];
export function renderSheet(scrollTarget) {
  if (!TOP_SHEET) return;
  const el = $('#sheets .page-sheet');
  const prevBody = scrollSheet(el);
  const scroll = typeof scrollTarget === 'number' ? scrollTarget : prevBody ? prevBody.scrollTop : 0;
  const f = TOP_SHEET.montar();
  const focus = focusOf(el);  // Desenhada de novo, a janela devolve o foco do teclado para o mesmo lugar
  el.classList.toggle('dialog-chat', TOP_SHEET.montar === buildChat);  // No computador, a Conversa na lateral
  const veil = $('#sheets .veil');
  if (veil) veil.classList.toggle('chat-veil', TOP_SHEET.montar === buildChat);
  // Na janela que o CorrerIA abre, o ‹ Voltar antes do título (como no ResolvIA e na Nota fiscal do InventarIA), fora do Tab: fecha como o X (com a
  // pergunta, se mudou algo) e o CorrerIA volta ao menu do Adicionar. Só na primeira: a sub-janela volta para ela pelo X
  const dialogBack = DIALOG && JAN.tipo && !STACK.length
    ? html`<button class="icbtn dialog-back" data-a="folha-voltar" tabindex="-1" aria-label="Voltar" title="Voltar">${ic('back')}</button>` : '';
  clearDecorations(el);
  // outra janela nasce de novo; na mesma, só o que mudou
  draw(keyed(TOP_SHEET, html`<div class="dialog-header">${dialogBack}<h2><span class="dialog-ic" aria-hidden="true">${ic(f.icone || sheetIcon(f.titulo))}</span><span class="dialog-tt">${f.titulo}</span></h2>${f.cab || ''}<button class="icbtn" data-a="fechar" tabindex="-1" aria-label="Fechar">${ic('x')}</button></div>
    <div class="dialog-body">${f.corpo}</div>${f.pe ? html`<div class="dialog-footer">${f.pe}</div>` : ''}`), el);
  // A janela com campos (adicionar, editar) fica larga no computador; as confirmações, as listas (Backups, Versões) e a Conversa, como estão
  el.classList.toggle('is-wide', TOP_SHEET.montar !== buildChat && !!el.querySelector('.dialog-body .form-field'));
  // O Falar (e o Transcrevendo… depois dele), passo da janela Ler com IA, até 440 px no computador; no celular, como antes
  el.classList.toggle('speak', !!f.falar);
  fieldIcons(el);
  applyFields(el);
  if (f.depois) f.depois(el);
  adjustTexts();  // os números grandes da janela também encolhem até caber (os Bens da casa)
  // A rolagem volta depois de os campos fecharem e de a linha do Abrir tudo entrar; antes, a linha entrava no quadro seguinte e o navegador, para
  // segurar o que estava à vista, descia a janela a cada toque
  if (window.dobrarTudo) window.dobrarTudo.rotular(document);
  scrollSheet(el).scrollTop = scroll;
  if (TOP_SHEET.foto === undefined) { TOP_SHEET.salva = saveFromSheet(el); TOP_SHEET.foto = TOP_SHEET.salva ? photoSheet(el) : null; }
  if (focus) returnFocus(el, focus);
  else if (TOP_SHEET.foco === undefined && keyboard()) { TOP_SHEET.foco = true; if (!el.contains(document.activeElement)) el.focus({ preventScroll: true }); }  // o Tab começa na janela
  refusedItems(el);
  ovSync();
}
/* O campo que o Salvar recusou (o .error, nele ou no .prefix dele) ganha o aria-invalid, que sai assim que a pessoa escreve; logo depois de um Salvar
   (o toque num botão do pé ou cheio da janela, ou o Enter num campo dela), no computador o foco vai para o primeiro recusado, à vista; no celular,
   nunca o foco (abriria o teclado): só a rolagem até ele, quando está fora da tela */
let HAS_SAVED = false;
const hasSaved = () => { HAS_SAVED = true; setTimeout(() => { HAS_SAVED = false; }, 0); };
document.addEventListener('click', e => { if (e.target.closest && e.target.closest('.page-sheet .dialog-footer button, .page-sheet .btn.pri')) hasSaved(); }, true);
document.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.isComposing && e.keyCode !== 229 && e.target.matches && e.target.matches('.page-sheet input, .page-sheet textarea')) hasSaved(); }, true);
document.addEventListener('input', e => {
  const t = e.target;
  if (!t || !t.getAttribute || t.getAttribute('aria-invalid') !== 'true') return;
  t.removeAttribute('aria-invalid');
  t.classList.remove('error');
  const p = t.closest('.prefix');
  if (p) p.classList.remove('error');
}, true);
function refusedItems(el) {
  const fields = [...el.querySelectorAll('input.error, textarea.error, select.error, .prefix.error')].map(e => (e.matches('.prefix') ? e.querySelector('input') : e)).filter(Boolean);
  for (const c of fields) c.setAttribute('aria-invalid', 'true');
  if (!fields.length || !HAS_SAVED) return;
  HAS_SAVED = false;
  focusRejected(fields[0]);
}
/* O que abre por cima de uma janela (o microfone do Falar e da Conversa, o menu do clipe, as perguntas prontas) ganha uma entrada no histórico
   quando abre, no toque; o Voltar que a tira só para a gravação ou fecha o menu. Pôr a entrada depois do Voltar não serve: o Chrome pula a entrada
   posta sem um toque, e o Voltar seguinte sairia do app. */
let OV_BACK = false;
const ovWants = () => !!(TOP_SHEET && !CAM && (REC || CHG || (CH && TOP_SHEET.montar === buildChat && (CH.menu || CH.rapidas || CH.editando))));
function ovSync() {
  if (!TOP_SHEET || CAM || RETURN !== null || levelHist() !== TOP_SHEET.h) return;
  const has = !!(history.state && history.state.ov), wants = ovWants();
  if (wants && !has) { try { history.pushState({ folha: 1, g: TOP_SHEET.h, ov: 1 }, ''); } catch { /* ok */ } }
  else if (!wants && has && !OV_BACK) { OV_BACK = true; try { history.back(); } catch { OV_BACK = false; } }
}
/* A janela com Salvar (o botão cheio do pé que começa por Salvar) guarda a foto dos campos ao abrir (TOP_SHEET.foto, no primeiro renderSheet); mudou, o
   X, o Cancelar, o fundo, o Esc e o Voltar mostram «Salvar as mudanças?», por cima da janela e sem entrada no histórico. No Voltar, o app volta para
   a entrada da janela com o history.forward (SKIPS_POP: o popstate dele não conta); o Voltar com a pergunta aberta fecha a janela sem salvar. */
export let LEAVE = false, SKIPS_POP = 0;
const CHOICE_SEL = ':is(.chips, .seg, .imp-tiles, .choices, .colors) :is(.on, [aria-pressed="true"], [aria-checked="true"])';
function photoSheet(el) {
  const c = el && el.querySelector('.dialog-body');
  if (!c) return '';
  return JSON.stringify([...c.querySelectorAll(`input, textarea, select, ${CHOICE_SEL}, .sw`)].filter(x => x.type !== 'file' && !x.dataset.busca)
    .map(x => x.matches('input, textarea, select') ? (x.type === 'checkbox' || x.type === 'radio' ? x.checked : x.value)
      : x.matches('.sw') ? x.classList.contains('on') : `${x.dataset.a || ''}:${x.dataset.v || x.dataset.k || x.textContent.trim()}`));
}
// O botão que grava diz Salvar ou, numa janela que cria, Adicionar; o «Adicionar e abrir outro» fica por último
const saveFromSheet = el => {
  const bs = el ? [...el.querySelectorAll('.dialog-footer .btn.pri')].filter(x => /^(Salvar|Adicionar)\b/.test(x.textContent.trim())) : [];
  const b = bs.find(x => !/ e /.test(x.textContent.trim())) || bs[0];
  return b ? b.dataset.a : '';
};
const sheetChanged = () => !!(TOP_SHEET && TOP_SHEET.foto && TOP_SHEET.foto !== photoSheet($('#sheets .page-sheet')));
// O Adicionar e abrir outro de uma janela que abriu preenchida: o que ficou nos campos é o novo ponto de partida, e fechar não pergunta. Num instante
// depois, quando o escolhido de cada campo já mudou também para o leitor de tela
export function restartChanges() { setTimeout(() => { if (TOP_SHEET) TOP_SHEET.foto = photoSheet($('#sheets .page-sheet')); }); }
function renderLeave() {
  const root = $('#sheets'), stale = root && $('.leave-backdrop', root);
  if (stale) stale.remove();
  if (!LEAVE || !root) return;
  // a janela de um fixo tem dois Salvar (só este mês, todos os meses): a pergunta também, para um não valer pelo outro
  const saves = TOP_SHEET ? [...root.querySelectorAll(`.dialog-footer [data-a="${TOP_SHEET.salva}"][data-v]`)] : [];
  const discard = html`<button class="btn risk" data-a="sair-descartar">${ic('x')}Descartar</button>`;
  root.append(buildElement(html`<div class="leave-backdrop" data-a="sair-ficar"><div class="leave-box" role="alertdialog" aria-modal="true" aria-labelledby="leave-t" data-a="sair-nada">
    <h2 id="leave-t"><span class="dialog-ic" aria-hidden="true">${ic('alert')}</span>Salvar as mudanças?</h2>
    <p>Você mudou e não salvou.</p>
    ${saves.length > 1 ? html`<div class="footer-col">${saves.map(b => html`<button class="btn${b.matches('.pri') ? ' pri' : ''}" data-a="sair-salvar" data-v="${b.dataset.v}">${ic('check')}${b.textContent.trim()}</button>`)}${discard}</div>`
    : html`<div class="btns-2">${discard}<button class="btn pri" data-a="sair-salvar">${ic('check')}Salvar</button></div>`}</div></div>`));
}
// o X, o Cancelar, o fundo e o Esc: com mudança, pergunta antes (true: a pergunta abriu)
export function storeSheet() {
  if (!sheetChanged()) return false;
  LEAVE = true; renderLeave();
  return true;
}
export function leaveQuestion(action, reach) {
  LEAVE = false; renderLeave();
  if (action === 'descartar' && TOP_SHEET) { TOP_SHEET.foto = null; closeSheet(false, true); }
  else if (action === 'salvar' && TOP_SHEET) { const b = $(`#sheets .dialog-footer .btn${reach ? `[data-v="${reach}"]` : '.pri'}[data-a="${TOP_SHEET.salva}"]`); if (b) b.click(); }
}

// umNivel: o X, o Cancelar, o fundo escuro e o Voltar fecham só a folha de cima; o resto (salvou, trocou de tela) fecha todas
export function closeSheet(noHistory, oneLevel) {
  if (!TOP_SHEET) return;
  if (LEAVE) { LEAVE = false; renderLeave(); }
  if (oneLevel && STACK.length) {
    const cb = TOP_SHEET.aoFechar;
    TOP_SHEET = STACK.pop();
    renderSheet(TOP_SHEET.scroll || 0);
    if (!noHistory) backHist(TOP_SHEET.h);
    if (cb) cb();
    return;
  }
  const root = $('#sheets');
  const veil = $('.veil', root), fo = $('.page-sheet', root);
  const cbs = [TOP_SHEET, ...STACK.toReversed()].map(f => f.aoFechar).filter(Boolean);
  TOP_SHEET = null; STACK = [];
  if (veil) veil.classList.remove('on');
  if (fo) fo.classList.remove('on');
  setTimeout(() => { if (!TOP_SHEET) root.replaceChildren(); }, 240);
  if (!noHistory) backHist(level());
  cbs.forEach(cb => cb());
  if (JAN.aberta) dialogClosed();
}
window.addEventListener('popstate', () => {
  if (DIALOG) return;  // Na janela do CorrerIA não há entradas no histórico (o Voltar é dele)
  keepStart();
  if (SKIPS_POP) { SKIPS_POP--; return; }  // O history.forward que voltou para a entrada da janela
  // o Voltar que o app pediu chegou; uma folha aberta enquanto isso marca a entrada dela agora
  if (RETURN !== null && returnArrived()) return;
  // Saiu a entrada do microfone ou do menu (ovSync): só para a gravação ou fecha o menu, e a janela continua aberta
  if (OV_BACK) { OV_BACK = false; return; }
  if (TOP_SHEET && !CAM && levelHist() === TOP_SHEET.h && !(history.state && history.state.ov) && ovWants()) {
    if (REC) { stopSpeech(); if (AIS && AIS.etapa === 'voz') AIS.rec = 'off'; }
    if (CHG) { stopDictation(); if (CH) CH.rec = 'off'; }
    if (CH) Object.assign(CH, { menu: false, rapidas: false, editando: null });
    renderSheet();
    return;
  }
  const lsel = !!(history.state && history.state.lsel);
  if (!lsel && S.lsel && !TOP_SHEET) { S.lsel = null; render(); }
  else if (lsel && !S.lsel && !TOP_SHEET && !CAM) { try { history.back(); } catch { /* ok */ } return; }
  const target = levelHist();
  if (CAM && CAM.h > target) closeCamera(true);
  // Na janela com mudança, o Voltar abre a pergunta; com a pergunta aberta, o Voltar fecha a janela sem salvar
  if (!CAM && TOP_SHEET && TOP_SHEET.h === target + 1 && !LEAVE && sheetChanged()) {
    LEAVE = true; renderLeave();
    SKIPS_POP++;
    try { history.forward(); } catch { SKIPS_POP--; }
    return;
  }
  while (TOP_SHEET && TOP_SHEET.h > target) closeSheet(true, true);
  if (level() < target) backHist(level()); // entradas que sobraram de folhas já fechadas
  // as telas de Mais (markScreen): saiu da entrada da tela aberta, volta para onde se estava;
  // caiu na entrada de uma tela que já não está aberta (sobrou), volta mais uma
  if (target || TOP_SHEET || CAM || !S.d) return;
  const t = histScreen(), now = moreSection();
  if (t && t !== now) { try { history.back(); } catch { /* ok */ } }
  else if (!t && now) {
    const src = SCREEN_OF;
    setSCREENOF(null);
    setSCREENVIEW('');
    S.ui.maisTela = '';
    if (src) S.ui.tab = src;
    saveUI();
    render();
    window.scrollTo(0, 0);
  }
});

// como escolher: de dentro de outra janela, fica por cima dela e o Cancelar volta para ela
export function confirm({ titulo: title, texto: text, botao: button, perigo: danger, acao: action }) {
  openSheet(() => ({
    titulo: title,
    corpo: html`<p class="confirm-txt">${text}</p>`,
    pe: html`<button class="btn" data-a="fechar">${ic('x')}Cancelar</button><button class="btn ${danger ? 'risk' : 'pri'}" data-a="confirmar">${ic(danger ? 'trash' : 'check')}${button}</button>`,
  }), null, !!TOP_SHEET);
  TOP_SHEET.confirmar = action;
}
