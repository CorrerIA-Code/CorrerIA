/* As janelas: abrir, fechar, confirmar e perguntar se salva. */
import { $ } from "../core/constants.js";
import { TELA_DE, histTela, keepStart, marcarTela, render, setTELA_DE, setTELA_VISTA } from "../core/render.js";
import { JAN, janelaFechou } from "../core/start.js";
import { S, salvarUI } from "../core/state.js";
import { CH, CHG, montarChat, pararDitado } from "../screens/chat.js";
import { CAM } from "../shared/camera.js";
import { focoDe, teclado, voltarFoco } from "../shared/keep-focus.js";
import { buildElement, desenhar, html, keyed, renderToText } from "../shared/lit.js";
import { focarRecusado } from "../shared/refused-field.js";
import { JANELA } from "../shared/window-mode.js";
import { fecharCamera } from "./camera.js";
import { DC, ic } from "./date-field.js";
import { aplicarCampos, clearFields } from "./fields.js";
import { maisTela } from "./search.js";
import { closeIdleSuggestions } from "./suggestions.js";
import { GRAV, IAS, pararFala } from "./voice.js";

/* ------------------------------------------------------------------ folhas (bottom sheets) */
// Cada folha (e a câmera) ocupa um nível no histórico: o Voltar do celular fecha só o de cima.
// Uma folha aberta "por cima" (Escolher fotos ou PDF a partir da Nova despesa) volta para a de baixo ao fechar.
export let FOLHA = null, PILHA = [];
const nivelHist = () => { try { return (history.state && history.state.g) || 0; } catch { return 0; } };
export const nivel = () => (CAM ? CAM.h : FOLHA ? FOLHA.h : 0);
// O Voltar que o app pede (history.go) chega depois, num popstate. Uma folha aberta antes disso (salvou uma e já abriu
// outra) marcaria o histórico na entrada velha e o popstate a fecharia: ela espera o Voltar chegar para marcar a dela.
export let VOLTA = null, MARCAR = null, VOLTA_T = 0, TELA_PEND = false;
export function setTELA_PEND(v) { return (TELA_PEND = v); }  // TELA_PEND: a entrada de uma tela de Mais espera o Voltar que o app pediu
const nivelAgora = () => (VOLTA !== null ? VOLTA : nivelHist());
export function voltarHist(h) {
  if (MARCAR !== null && h < MARCAR) MARCAR = null;  // a folha que esperava já fechou: nada a marcar
  const g = nivelAgora();
  if (g <= h) return;
  try { history.go(h - g); } catch { return; }
  VOLTA = h;
  clearTimeout(VOLTA_T);
  VOLTA_T = setTimeout(chegouVolta, 1000);  // se o popstate não vier
}
function chegouVolta() {
  clearTimeout(VOLTA_T);
  VOLTA = null;
  const m = MARCAR;
  MARCAR = null;
  if (m !== null && nivel() >= m) marcarHist(m);
  // A tela de Mais aberta enquanto o Voltar não chegava (o caminho do painel com uma janela aberta) ganha a entrada agora
  if (TELA_PEND) { TELA_PEND = false; marcarTela(); return true; }
  return m !== null;
}
export function marcarHist(h) {
  if (VOLTA !== null) { MARCAR = h; return; }
  // a entrada de agora já é desse nível (a câmera acabou de fechar e a folha entra no lugar dela): só troca
  try { if (nivelHist() >= h) history.replaceState({ folha: 1, g: h }, ''); else history.pushState({ folha: 1, g: h }, ''); } catch { /* ok */ }
}
// O que rola na janela: o corpo dela (o pé fica preso embaixo) ou, com a tela baixa (o teclado aberto), ela inteira
export const rolaFolha = el => { const c = $('.folha-corpo', el); return c && getComputedStyle(c).overflowY === 'visible' ? c.parentElement : c; };
export function abrirFolha(montar, aoFechar, sobre) {
  const root = $('#folhas');
  for (const k in DC) delete DC[k]; // uma janela nova abre com os meses dos campos de data fechados
  if (sobre && FOLHA) {
    const c = rolaFolha(root);
    FOLHA.scroll = c ? c.scrollTop : 0;
    PILHA.push(FOLHA);
    FOLHA = { montar, aoFechar, h: FOLHA.h + 1 };
    pintarFolha(0);
    marcarHist(FOLHA.h);
    return;
  }
  fecharFolha(true);
  desenhar(keyed({}, html`<div class="veu" data-a="fechar"></div><section class="folha" role="dialog" aria-modal="true" tabindex="-1"></section>`), root);
  FOLHA = { montar, aoFechar, h: Math.max(1, nivelAgora()) };
  pintarFolha();
  requestAnimationFrame(() => { $('.veu', root).classList.add('on'); $('.folha', root).classList.add('on'); });
  marcarHist(FOLHA.h);
}
// o título de toda janela com o ícone, como as seções. A janela pode dizer o seu (icone); senão, vem das palavras do título (a primeira
// regra que bate)
const ICONE_FOLHA = [[/^Apagar/, 'trash'], [/^Restaurar|^Versões/, 'archive-restore'], [/^Importar/, 'upload'], [/Falar/, 'mic'],
  [/^Conversa$/, 'chat'], [/^Colar/, 'clipboard-paste'], [/^Escolher fotos|^Imagem/, 'image'], [/IA|^Lendo/, 'ia'],
  [/^Confirmar/, 'check'], [/fatura|^Pagar/, 'card'], [/saldo/i, 'wallet'], [/categoria/, 'tag'], [/banco/i, 'bank'],
  [/oportunidade/i, 'target'], [/milhas/i, 'plane'], [/benefício/i, 'gift'], [/^Aplicar/, 'plus'], [/^Transferir/, 'swap'],
  [/^Horizonte/, 'trend'], [/^Período/, 'calendar'], [/^Adicionar/, 'plus'], [/^Revisar|^Conferir/, 'list-checks'],
  [/remetente|E-mail|@/, 'mail'], [/fix[oa]/, 'repeat'], [/senha/i, 'lock'], [/^Bens/, 'sofa'], [/investimento|Aporte|aporte/, 'trend'],
  [/recebimento|Recebimento/, 'plus'], [/despesa|Despesa|parcela/, 'minus'], [/plano anual/, 'percent']];
// e a janela de uma caixa de seleção (select-sheet.js), com o ícone do que se escolhe (sem um, o do título da caixa)
const ICONE_CAIXA = { 'lf-vinc': 'receipt', categoria: 'tag', contasel: 'bank', existente: 'trend', 'iae-tipo': 'layers', 'iae-idx': 'percent',
  'frem-fixo': 'repeat', 'op-hora': 'clock', nivel: 'gift', cartao_nivel: 'card', 'ia-ent': 'chat', 'ia-fotos': 'camera', 'ia-pesquisa': 'search' };
if (window.__selectSheet) window.__selectSheet.icon = sel => {
  const k = ICONE_CAIXA[sel.id] || ICONE_CAIXA[sel.dataset.iai] || ICONE_CAIXA[sel.dataset.iav] || ICONE_CAIXA[sel.dataset.fbcs];
  return k ? renderToText(ic(k)) : null;
};
// O título de cada campo de uma janela (e de Mais) com o ícone pequeno antes, pelas palavras dele, quando o campo ainda não traz o seu (o padrão da
// família: todo título de linha com ícone)
const ICONE_CAMPO = [[/^opções/i, 'toggle-right'], [/^garantia/i, 'clock'], [/^juros/i, 'percent'], [/^código do boleto/i, 'scan'], [/devolveu/i, 'rotate-ccw'], [/^cor\b/i, 'palette'], [/^repetir|^a cada/i, 'repeat'], [/^o que se junta/i, 'plane'], [/^pede$/i, 'target'], [/^você tem$/i, 'check'], [/^nível do cartão/i, 'card'], [/^lançar todos/i, 'bank'], [/^no correria/i, 'chart-column'], [/^nível|^próximo nível/i, 'gift'], [/^descont|^imposto de renda/i, 'percent'], [/como pagou|onde entrou|de onde sai|^no caixa/i, 'wallet'], [/^situação/i, 'check'],
  [/^liquidez/i, 'clock'], [/^vale para/i, 'mail'], [/^(valor|aplicado) em/i, 'calendar'], [/^o que fazer/i, 'list-checks'], [/fim de semana/i, 'calendar'],
  [/^atalhos/i, 'zap'], [/ganha/i, 'gift'], [/investi/i, 'trend'], [/de onde v/i, 'bank'], [/a partir de|vale até/i, 'calendar'],
  [/^renova/i, 'repeat'], [/^imagens/i, 'image'], [/^como\b(?!\s+(é|pagou))/i, 'blocks'], [/^fotos/i, 'image'], [/^o que é/i, 'info'], [/senha/i, 'lock'], [/milhas/i, 'plane'], [/taxa|%|índice/i, 'percent'], [/página|endereço|link|^site/i, 'external-link'],
  [/cole|mensagem/i, 'clipboard-paste'], [/valor|quanto|r\$|rendimento|cobrança|saldo|limite|preço|moeda/i, 'wallet'],
  [/meses|anos|data|vence|venc|fecha|dia\b|quando|período/i, 'calendar'], [/hor[aá]/i, 'clock'], [/banco|conta\b/i, 'bank'],
  [/cartão|cartões|fatura/i, 'card'], [/fixo|repet|parcela|assinatura/i, 'repeat'], [/de quem|pessoa|titular|quem/i, 'user'],
  [/categoria/i, 'tag'], [/tipo|grupo/i, 'blocks'], [/caminho/i, 'smartphone'], [/e-mail|remetente/i, 'mail'], [/nível/i, 'gift']];
export const iconeCampo = t => (ICONE_CAMPO.find(([re]) => re.test(String(t || ''))) || [0, 'edit'])[1];
export function iconesCampos(raiz) {
  // E o dos campos lado a lado (Fecha dia e Vence dia, Saldo e Nível, Para quem e Limite)
  for (const l of raiz.querySelectorAll('.campo > label, .campo > .lbl, .campo .duo > div > label, .campo .duo > div > .lbl, label.lbl')) {
    if (l.querySelector('svg') || !l.textContent.trim() || l.closest('.linha-sw, .opts, .seg')) continue;
    const icon = buildElement(ic(iconeCampo(l.textContent), 'ic-s campo-ic'));
    l.prepend(icon);
    ADDED_ICONS.add(icon);
  }
}
// O que a tela ganhou depois de desenhada (estes ícones, e o que o aplicarCampos põe) sai antes da pintura seguinte: o elemento é o mesmo, e o Lit
// tem de o achar como o deixou
const ADDED_ICONS = new Set();
export function clearDecorations(root) {
  for (const icon of ADDED_ICONS) if (root.contains(icon) || !icon.isConnected) { icon.remove(); ADDED_ICONS.delete(icon); }
  clearFields(root);
  closeIdleSuggestions();
  for (const field of root.querySelectorAll('[aria-invalid]')) field.removeAttribute('aria-invalid');
}
const iconeFolha = t => (ICONE_FOLHA.find(([re]) => re.test(String(t || '').split(/<[^>]*>/).join(' ').trim())) || [0, 'edit'])[1];
export function pintarFolha(scrollPara) {
  if (!FOLHA) return;
  const el = $('#folhas .folha');
  const corpoAnt = rolaFolha(el);
  const scroll = typeof scrollPara === 'number' ? scrollPara : corpoAnt ? corpoAnt.scrollTop : 0;
  const f = FOLHA.montar();
  const foco = focoDe(el);  // Desenhada de novo, a janela devolve o foco do teclado para o mesmo lugar
  el.classList.toggle('folha-chat', FOLHA.montar === montarChat);  // No computador, a Conversa na lateral
  const veu = $('#folhas .veu');
  if (veu) veu.classList.toggle('chat-veu', FOLHA.montar === montarChat);
  // Na janela que o CorrerIA abre, o ‹ Voltar antes do título (como no ResolvIA e na Nota fiscal do InventarIA), fora do Tab: fecha como o X (com a
  // pergunta, se mudou algo) e o CorrerIA volta ao menu do Adicionar. Só na primeira: a sub-janela volta para ela pelo X
  const voltaJan = JANELA && JAN.tipo && !PILHA.length
    ? html`<button class="icbtn folha-volta" data-a="folha-voltar" tabindex="-1" aria-label="Voltar" title="Voltar">${ic('back')}</button>` : '';
  clearDecorations(el);
  // outra janela nasce de novo; na mesma, só o que mudou
  desenhar(keyed(FOLHA, html`<div class="folha-cab">${voltaJan}<h2><span class="folha-ic" aria-hidden="true">${ic(f.icone || iconeFolha(f.titulo))}</span><span class="folha-tt">${f.titulo}</span></h2>${f.cab || ''}<button class="icbtn" data-a="fechar" tabindex="-1" aria-label="Fechar">${ic('x')}</button></div>
    <div class="folha-corpo">${f.corpo}</div>${f.pe ? html`<div class="folha-pe">${f.pe}</div>` : ''}`), el);
  // A janela com campos (adicionar, editar) fica larga no computador; as confirmações, as listas (Backups, Versões) e a Conversa, como estão
  el.classList.toggle('larga', FOLHA.montar !== montarChat && !!el.querySelector('.folha-corpo .campo'));
  // O Falar (e o Transcrevendo… depois dele), passo da janela Ler com IA, até 440 px no computador; no celular, como antes
  el.classList.toggle('falar', !!f.falar);
  iconesCampos(el);
  aplicarCampos(el);
  if (f.depois) f.depois(el);
  // A rolagem volta depois de os campos fecharem e de a linha do Abrir tudo entrar; antes, a linha entrava no quadro seguinte e o navegador, para
  // segurar o que estava à vista, descia a janela a cada toque
  if (window.dobrarTudo) window.dobrarTudo.rotular(document);
  rolaFolha(el).scrollTop = scroll;
  if (FOLHA.foto === undefined) { FOLHA.salva = salvarDaFolha(el); FOLHA.foto = FOLHA.salva ? fotoFolha(el) : null; }
  if (foco) voltarFoco(el, foco);
  else if (FOLHA.foco === undefined && teclado()) { FOLHA.foco = true; if (!el.contains(document.activeElement)) el.focus({ preventScroll: true }); }  // o Tab começa na janela
  recusados(el);
  ovSync();
}
/* O campo que o Salvar recusou (o .erro, nele ou no .pref dele) ganha o aria-invalid, que sai assim que a pessoa escreve; logo depois de um Salvar
   (o toque num botão do pé ou cheio da janela, ou o Enter num campo dela), no computador o foco vai para o primeiro recusado, à vista; no celular,
   nunca o foco (abriria o teclado): só a rolagem até ele, quando está fora da tela */
let SALVOU = false;
const salvou = () => { SALVOU = true; setTimeout(() => { SALVOU = false; }, 0); };
document.addEventListener('click', e => { if (e.target.closest && e.target.closest('.folha .folha-pe button, .folha .btn.pri')) salvou(); }, true);
document.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.isComposing && e.keyCode !== 229 && e.target.matches && e.target.matches('.folha input, .folha textarea')) salvou(); }, true);
document.addEventListener('input', e => {
  const t = e.target;
  if (!t || !t.getAttribute || t.getAttribute('aria-invalid') !== 'true') return;
  t.removeAttribute('aria-invalid');
  t.classList.remove('erro');
  const p = t.closest('.pref');
  if (p) p.classList.remove('erro');
}, true);
function recusados(el) {
  const campos = [...el.querySelectorAll('input.erro, textarea.erro, select.erro, .pref.erro')].map(e => (e.matches('.pref') ? e.querySelector('input') : e)).filter(Boolean);
  for (const c of campos) c.setAttribute('aria-invalid', 'true');
  if (!campos.length || !SALVOU) return;
  SALVOU = false;
  focarRecusado(campos[0]);
}
/* O que abre por cima de uma janela (o microfone do Falar e da Conversa, o menu do clipe, as perguntas prontas) ganha uma entrada no histórico
   quando abre, no toque; o Voltar que a tira só para a gravação ou fecha o menu. Pôr a entrada depois do Voltar não serve: o Chrome pula a entrada
   posta sem um toque, e o Voltar seguinte sairia do app. */
let OV_VOLTA = false;
const ovQuer = () => !!(FOLHA && !CAM && (GRAV || CHG || (CH && FOLHA.montar === montarChat && (CH.menu || CH.rapidas || CH.editando))));
function ovSync() {
  if (!FOLHA || CAM || VOLTA !== null || nivelHist() !== FOLHA.h) return;
  const tem = !!(history.state && history.state.ov), quer = ovQuer();
  if (quer && !tem) { try { history.pushState({ folha: 1, g: FOLHA.h, ov: 1 }, ''); } catch { /* ok */ } }
  else if (!quer && tem && !OV_VOLTA) { OV_VOLTA = true; try { history.back(); } catch { OV_VOLTA = false; } }
}
/* A janela com Salvar (o botão cheio do pé que começa por Salvar) guarda a foto dos campos ao abrir (FOLHA.foto, no primeiro pintarFolha); mudou, o
   X, o Cancelar, o fundo, o Esc e o Voltar mostram «Salvar as mudanças?», por cima da janela e sem entrada no histórico. No Voltar, o app volta para
   a entrada da janela com o history.forward (PULA_POP: o popstate dele não conta); o Voltar com a pergunta aberta fecha a janela sem salvar. */
export let SAIR = false, PULA_POP = 0;
const ESCOLHA_SEL = ':is(.chips, .seg, .imp-tiles, .escolhas, .cores) :is(.on, [aria-pressed="true"], [aria-checked="true"])';
function fotoFolha(el) {
  const c = el && el.querySelector('.folha-corpo');
  if (!c) return '';
  return JSON.stringify([...c.querySelectorAll(`input, textarea, select, ${ESCOLHA_SEL}, .sw`)].filter(x => x.type !== 'file' && !x.dataset.busca)
    .map(x => x.matches('input, textarea, select') ? (x.type === 'checkbox' || x.type === 'radio' ? x.checked : x.value)
      : x.matches('.sw') ? x.classList.contains('on') : `${x.dataset.a || ''}:${x.dataset.v || x.dataset.k || x.textContent.trim()}`));
}
// O botão que grava diz Salvar ou, numa janela que cria, Adicionar; o «Adicionar e lançar outro» fica por último
const salvarDaFolha = el => {
  const bs = el ? [...el.querySelectorAll('.folha-pe .btn.pri')].filter(x => /^(Salvar|Adicionar)\b/.test(x.textContent.trim())) : [];
  const b = bs.find(x => !/ e /.test(x.textContent.trim())) || bs[0];
  return b ? b.dataset.a : '';
};
const mudouFolha = () => !!(FOLHA && FOLHA.foto && FOLHA.foto !== fotoFolha($('#folhas .folha')));
// O Adicionar e lançar outro de uma janela que abriu preenchida: o que ficou nos campos é o novo ponto de partida, e fechar não pergunta. Num instante
// depois, quando o escolhido de cada campo já mudou também para o leitor de tela
export function restartChanges() { setTimeout(() => { if (FOLHA) FOLHA.foto = fotoFolha($('#folhas .folha')); }); }
function pintarSair() {
  const root = $('#folhas'), velho = root && $('.sair-fundo', root);
  if (velho) velho.remove();
  if (!SAIR || !root) return;
  root.append(buildElement(html`<div class="sair-fundo" data-a="sair-ficar"><div class="sair-caixa" role="alertdialog" aria-modal="true" aria-labelledby="sair-t" data-a="sair-nada">
    <h2 id="sair-t"><span class="folha-ic" aria-hidden="true">${ic('alert')}</span>Salvar as mudanças?</h2>
    <p>Você mudou e não salvou.</p>
    <div class="btns-2"><button class="btn perigo" data-a="sair-descartar">${ic('x')}Descartar</button><button class="btn pri" data-a="sair-salvar">${ic('check')}Salvar</button></div></div></div>`));
}
// o X, o Cancelar, o fundo e o Esc: com mudança, pergunta antes (true: a pergunta abriu)
export function guardaFolha() {
  if (!mudouFolha()) return false;
  SAIR = true; pintarSair();
  return true;
}
export function sairDaPergunta(acao) {
  SAIR = false; pintarSair();
  if (acao === 'descartar' && FOLHA) { FOLHA.foto = null; fecharFolha(false, true); }
  else if (acao === 'salvar' && FOLHA) { const b = $(`#folhas .folha-pe .btn.pri[data-a="${FOLHA.salva}"]`); if (b) b.click(); }
}

// umNivel: o X, o Cancelar, o fundo escuro e o Voltar fecham só a folha de cima; o resto (salvou, trocou de tela) fecha todas
export function fecharFolha(semHistorico, umNivel) {
  if (!FOLHA) return;
  if (SAIR) { SAIR = false; pintarSair(); }
  if (umNivel && PILHA.length) {
    const cb = FOLHA.aoFechar;
    FOLHA = PILHA.pop();
    pintarFolha(FOLHA.scroll || 0);
    if (!semHistorico) voltarHist(FOLHA.h);
    if (cb) cb();
    return;
  }
  const root = $('#folhas');
  const veu = $('.veu', root), fo = $('.folha', root);
  const cbs = [FOLHA, ...PILHA.toReversed()].map(f => f.aoFechar).filter(Boolean);
  FOLHA = null; PILHA = [];
  if (veu) veu.classList.remove('on');
  if (fo) fo.classList.remove('on');
  setTimeout(() => { if (!FOLHA) root.replaceChildren(); }, 240);
  if (!semHistorico) voltarHist(nivel());
  cbs.forEach(cb => cb());
  if (JAN.aberta) janelaFechou();
}
window.addEventListener('popstate', () => {
  if (JANELA) return;  // Na janela do CorrerIA não há entradas no histórico (o Voltar é dele)
  keepStart();
  if (PULA_POP) { PULA_POP--; return; }  // O history.forward que voltou para a entrada da janela
  // o Voltar que o app pediu chegou; uma folha aberta enquanto isso marca a entrada dela agora
  if (VOLTA !== null && chegouVolta()) return;
  // Saiu a entrada do microfone ou do menu (ovSync): só para a gravação ou fecha o menu, e a janela continua aberta
  if (OV_VOLTA) { OV_VOLTA = false; return; }
  if (FOLHA && !CAM && nivelHist() === FOLHA.h && !(history.state && history.state.ov) && ovQuer()) {
    if (GRAV) { pararFala(); if (IAS && IAS.etapa === 'voz') IAS.rec = 'off'; }
    if (CHG) { pararDitado(); if (CH) CH.rec = 'off'; }
    if (CH) Object.assign(CH, { menu: false, rapidas: false, editando: null });
    pintarFolha();
    return;
  }
  const lsel = !!(history.state && history.state.lsel);
  if (!lsel && S.lsel && !FOLHA) { S.lsel = null; render(); }
  else if (lsel && !S.lsel && !FOLHA && !CAM) { try { history.back(); } catch { /* ok */ } return; }
  const alvo = nivelHist();
  if (CAM && CAM.h > alvo) fecharCamera(true);
  // Na janela com mudança, o Voltar abre a pergunta; com a pergunta aberta, o Voltar fecha a janela sem salvar
  if (!CAM && FOLHA && FOLHA.h === alvo + 1 && !SAIR && mudouFolha()) {
    SAIR = true; pintarSair();
    PULA_POP++;
    try { history.forward(); } catch { PULA_POP--; }
    return;
  }
  while (FOLHA && FOLHA.h > alvo) fecharFolha(true, true);
  if (nivel() < alvo) voltarHist(nivel()); // entradas que sobraram de folhas já fechadas
  // as telas de Mais (marcarTela): saiu da entrada da tela aberta, volta para onde se estava;
  // caiu na entrada de uma tela que já não está aberta (sobrou), volta mais uma
  if (alvo || FOLHA || CAM || !S.d) return;
  const t = histTela(), agora = maisTela();
  if (t && t !== agora) { try { history.back(); } catch { /* ok */ } }
  else if (!t && agora) {
    const de = TELA_DE;
    setTELA_DE(null);
    setTELA_VISTA('');
    S.ui.maisTela = '';
    if (de) S.ui.tab = de;
    salvarUI();
    render();
    window.scrollTo(0, 0);
  }
});

// como escolher: de dentro de outra janela, fica por cima dela e o Cancelar volta para ela
export function confirmar({ titulo, texto, botao, perigo, acao }) {
  abrirFolha(() => ({
    titulo,
    corpo: html`<p class="conf-txt">${texto}</p>`,
    pe: html`<button class="btn" data-a="fechar">${ic('x')}Cancelar</button><button class="btn ${perigo ? 'perigo' : 'pri'}" data-a="confirmar">${ic(perigo ? 'trash' : 'check')}${botao}</button>`,
  }), null, !!FOLHA);
  FOLHA.confirmar = acao;
}
