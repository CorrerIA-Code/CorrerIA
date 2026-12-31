/* As janelas: abrir, desenhar, fechar e perguntar se salva. */
import { goBack } from "../core/navigation.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { foldAllB, closeCards } from "../core/theme.js";
import { alarmBody, sigAl } from "../screens/alexa.js";
import { arrivalBody, sigChg } from "../screens/arrival.js";
import { boardEditor, previewWindow } from "../screens/board-editor.js";
import { icList } from "../screens/boards.js";
import { bodyOrder } from "../screens/charts.js";
import { mcpBody, sigMc } from "../screens/external-mcps.js";
import { storeBody } from "../screens/find-things.js";
import { closeNewParcel, isNewParcelDirty, newParcelBody } from "../screens/parcel-tracking.js";
import { closeTopic, isTopicDirty, topicBody } from "../screens/followed-topics.js";
import { progDiffBody, progStepsBody, progMoreBody } from "../screens/program.js";
import { editorScreen } from "../screens/rounds.js";
import { zipList } from "../screens/settings-data.js";
import { phoneBody } from "../screens/settings-house.js";
import { closeNewPage, isNewPageDirty, newPageBody } from "../screens/watched-pages.js";
import { focusOf, keyboard, returnFocus } from "../shared/keep-focus.js";
import { draw, html, keyed, chunks } from "../shared/lit.js";
import { foldFields } from "./fields.js";
import { ic } from "./icons.js";
import { WAS_MISSING, againNewsBadge } from "./news-badge.js";
import { backupSteps } from "./quota.js";

/* A janela da família, por cima da tela (embaixo no celular, no meio no computador): os backups, as versões anteriores, uma lista do Quadro e o
   editor de uma ronda. O Voltar do celular, o X e o fundo fecham. */
function dialogContent(e) {
  const d = S.dados || { backups: [], versoes: [] };
  // o Abrir tudo e o Fechar tudo da janela (o Editar ronda, o Novo quadro) no cabeçalho, antes do X, sem a linha fina
  const foldAll = heads => foldAllB(heads, '#window .window', { inHeader: true });
  const hdrJ = (iconName, title, fold = '') => html`<div class="window-header"><span class="rot-ic">${ic(iconName)}</span><h2>${title}</h2>${fold}<button class="bt-icon" data-a="janela-fechar" tabindex="-1" aria-label="Fechar">${ic('x')}</button></div>`;
  if (S.tela === 'ronda-editor' && S.ed) return { larga: true, titulo: S.ed.id ? 'Editar ronda' : 'Nova ronda', html: chunks([hdrJ('ronda', S.ed.id ? 'Editar ronda' : 'Nova ronda', foldAll('.rot, .rounds-app-h, .fold-field')), editorScreen(true)]) };
  if (S.qd && S.tela === 'quadros') return { larga: true, titulo: S.qd.id ? S.qd.nome || 'Quadro' : 'Novo quadro', html: chunks([hdrJ(icList(S.qd), S.qd.id ? S.qd.nome || 'Quadro' : 'Novo quadro', foldAll('.rot, .rounds-app-h, .fold-field')), boardEditor(e)]) };
  const fromOrder = /^(gr|rel)-ordem$/.exec(S.janela || '');  // A dos Gráficos; E a do Relatório
  if (fromOrder) return { titulo: 'Ordem dos cartões', html: chunks([hdrJ('sliders-horizontal', 'Ordem dos cartões'), bodyOrder(fromOrder[1], e)]) };
  if (S.janela === 'chegada' && S.chg) {
    const t = S.chg.id ? 'Editar chegada' : 'Nova chegada';
    return { titulo: t, html: chunks([hdrJ('casa', t, foldAll('.fold-field')), arrivalBody()]) };
  }
  if (S.janela === 'mcp-fora' && S.mc) {
    const t = S.mc.id ? 'Editar MCP' : 'Novo MCP';
    return { titulo: t, html: chunks([hdrJ('plug', t, foldAll('.fold-field')), mcpBody()]) };
  }
  if (S.janela === 'alexa-alarme' && S.al) return { titulo: 'Novo alarme', html: chunks([hdrJ('alarm-clock', 'Novo alarme'), alarmBody()]) };
  if (S.janela === 'prog-mais' && S.pgV) return { titulo: 'Continuar', html: chunks([hdrJ('code', 'Continuar'), progMoreBody()]) };
  if (S.janela === 'prog-passos' && S.pgV) return { titulo: 'Passos', html: chunks([hdrJ('list-checks', 'Passos'), progStepsBody()]) };
  if (S.janela === 'prog-dif' && S.pgV) return { titulo: 'O que mudou', html: chunks([hdrJ('file-text', 'O que mudou'), progDiffBody()]) };
  if (S.janela === 'cel-guardar' && S.celG) return { titulo: 'Onde guardar?', html: chunks([hdrJ('inbox', 'Onde guardar?'), phoneBody()]) };
  if (S.janela === 'enc-guardar' && S.encG) return { titulo: 'Guardar no InventarIA', html: chunks([hdrJ('package', 'Guardar no InventarIA'), storeBody()]) };
  if (S.janela === 'trk-new') return { titulo: 'Acompanhar encomenda', html: chunks([hdrJ('package', 'Acompanhar encomenda', foldAll('.fold-field')), newParcelBody()]) };
  if (S.janela === 'pw-new') return { titulo: 'Vigiar página', html: chunks([hdrJ('eye', 'Vigiar página', foldAll('.fold-field')), newPageBody()]) };
  if (S.janela === 'topic' && S.topic) {
    const t = S.topic.id ? 'Editar assunto' : 'Acompanhar assunto';
    return { larga: true, titulo: t, html: chunks([hdrJ('newspaper', t, foldAll('.fold-field')), topicBody()]) };
  }
  if (S.janela === 'backups') return { titulo: 'Backups', html: chunks([hdrJ('archive', 'Backups'), WAS_MISSING.dados ? againNewsBadge('dados') : d.backups.length ? zipList('backup', d.backups) : html`<p class="empty-text">Nenhum backup. ${(e.dados || {}).nao_abriu ? 'Importe um arquivo em Mais › Configurações › Dados' : 'Toque em Criar backup'}.</p>`]) };
  if (S.janela === 'backup-fora') return { titulo: 'Backup fora de casa', html: chunks([hdrJ('archive', 'Backup fora de casa'), backupSteps(S.bkFora)]) };
  if (S.janela === 'versoes') return { titulo: 'Versões anteriores', html: chunks([hdrJ('archive-restore', 'Versões anteriores'), WAS_MISSING.dados ? againNewsBadge('dados') : d.versoes.length ? zipList('versao', d.versoes) : html`<p class="empty-text">Nenhuma versão anterior. A primeira aparece depois que você mudar alguma coisa.</p>`]) };
  return null;
}
/* O editor da ronda e o do quadro guardam o que era (orig); mudou, o X, o fundo e o Voltar perguntam «Salvar as mudanças?». O Voltar do celular já
   saiu da entrada do editor quando o app fica sabendo: o app volta para ela com o history.forward (nenhuma entrada nova, que o Chrome pularia) e
   mostra a pergunta; o Voltar com a pergunta aberta fecha o editor sem salvar. */
export const sigEd = ed => JSON.stringify([ed.nome || '', ed.resumo || '', !!ed.onde, ed.etapas.map(x => [x.de || x.ferramenta || x.id || '', x.pergunta || '', x.quando || '', x.pedido || ''])]);
export const sigQd = qd => JSON.stringify([qd.nome || '', qd.album || '', qd.origem || '', String(qd.quantas ?? ''), qd.bloco || '', qd.modo || '', qd.sensores.map(x => [x.id, x.nome || '']), qd.estilo || '', qd.colunas || 0, qd.tamanho || '', !!qd.visita, Object.entries(qd.limites || {}).filter(([, v]) => v !== '').map(([k, v]) => [k, String(v)]).sort()]);
// O estilo e as colunas de cada lista (os de início, como o quadro.estilo_de do servidor)
const START_STYLE = {};  // Os prontos começam no desenho próprio (o do Ar-condicionado são os cartões)
export const ownItems = () => (S.e && S.e.quadro && S.e.quadro.proprios) || [];  // Os quadros com desenho próprio (quadro.VIS)
// O que era fixo no painel da CronologIA (ela desenha; aqui só o bloco): A seguir, Depois, Tarefas do dia e a folha; o Acontecendo agora
export const CR_RECURRINGS = ['aseguir', 'depois', 'tarefasdia', 'folha', 'agora'];
export const NO_STYLE = ['placar', 'tempo', 'energia', 'fotos', ...CR_RECURRINGS];
export const styleOf = l => {
  const has = ownItems().includes(l.pronta);
  const e = l.estilo === 'linhas' || l.estilo === 'cartoes' || (l.estilo === 'proprio' && has) ? l.estilo : START_STYLE[l.pronta] || (has ? 'proprio' : 'linhas');
  return [e, [1, 2, 3].includes(l.colunas) ? l.colunas : e === 'linhas' ? 1 : 2];
};
export const editorChanged = () => !!((S.tela === 'ronda-editor' && S.ed && S.ed.orig !== sigEd(S.ed)) || (S.tela === 'quadros' && S.qd && S.qd.orig !== sigQd(S.qd)) || (S.janela === 'chegada' && S.chg && S.chg.orig !== sigChg(S.chg)) || (S.janela === 'mcp-fora' && S.mc && S.mc.orig !== sigMc(S.mc)) || (S.janela === 'alexa-alarme' && S.al && S.al.orig !== sigAl(S.al)) || (S.janela === 'prog-mais' && String(S.num['prog-mais'] || '').trim()) || isNewParcelDirty() || isNewPageDirty() || isTopicDirty());
const askLeave = () => html`<div class="leave-backdrop" id="leave" data-a="sair-ficar"><div class="leave-box" role="alertdialog" aria-modal="true" aria-labelledby="leave-t">
      <div class="window-header"><span class="rot-ic">${ic('alert')}</span><h2 id="leave-t">Salvar as mudanças?</h2></div>
      <p>Você mudou e não salvou.</p>
      <div class="data-actions two-cols"><button class="btn risk" data-a="sair-descartar">${ic('x', 'ic-s')}Descartar</button><button class="btn pri" data-a="sair-salvar">${ic('check', 'ic-s')}Salvar</button></div></div></div>`;
export function discardEditor() {
  S.sair = false;
  if (S.janela === 'chegada') { S.chg = S.janela = null; render(); return; }
  if (S.janela === 'mcp-fora') { S.mc = S.janela = null; render(); return; }
  if (S.janela === 'alexa-alarme') { S.al = S.janela = null; render(); return; }
  if (S.janela === 'trk-new') { closeNewParcel(); render(); return; }
  if (S.janela === 'pw-new') { closeNewPage(); render(); return; }
  if (S.janela === 'topic') { closeTopic(); render(); return; }
  if (/^prog-/.test(S.janela || '')) { S.pgV = S.janela = null; delete S.num['prog-mais']; render(); return; }
  if (S.tela === 'ronda-editor' && S.ed) {
    S.ed.orig = sigEd(S.ed);
    if ((history.state || {}).tela === 'ronda-editor') goBack();
    else { S.tela = (history.state || {}).tela || 'rondas'; render(); }
  } else { S.qd = null; S.confirma = null; render(); }
}
export function closeWindow() {
  if (editorChanged()) { S.sair = true; render(); return; }
  if (S.tela === 'ronda-editor') { goBack(); return; }
  S.janela = null; S.qd = null; S.chg = null; S.mc = null; S.confirma = '';
  render();
}
export function renderDialogWindow(e) {
  let el = document.getElementById('window');
  const j = S.e ? dialogContent(e) : null;
  document.body.classList.toggle('with-window', !!j);
  if (!j) { S.qdVer = false; if (el) el.remove(); return; }
  const newItem = !el;
  if (newItem) { el = document.createElement('div'); el.id = 'window'; el.className = 'window-backdrop'; document.body.appendChild(el); }
  const body = el.querySelector('.window'), top = body ? body.scrollTop : 0;
  const focus = focusOf(el), focused = document.activeElement;
  if (!S.qd) S.qdVer = false;
  if (!editorChanged()) S.sair = false;
  // Outra janela nasce de novo; a mesma só se atualiza. As de editar (a ronda, o quadro) vão até 1280 px no computador
  draw(html`${keyed(S.tela === 'ronda-editor' ? S.tela : S.qd ? 'quadro' : S.janela, html`<div class="window${j.larga ? ' is-wide' : ''}" role="dialog" aria-modal="true" tabindex="-1" aria-label="${j.titulo}">${j.html}</div>`)}${S.sair ? askLeave() : S.qdVer ? previewWindow() : ''}`, el);
  // Os cartões da janela também fecham pelo cabeçalho, e os campos dela e da Prévia, pelo título
  closeCards(el);
  foldFields(el);
  // A linha do Fechar tudo (a do app e a que o fold-all.js põe nas outras janelas) antes de voltar a rolagem
  if (window.dobrarTudo) window.dobrarTudo.rotular(document);
  el.querySelector('.window').scrollTop = top;
  // a linha que mudou de lugar larga o foco; o que saiu da página o passa para o vizinho
  if (focus && focused.isConnected) focused.focus({ preventScroll: true });
  else if (focus) returnFocus(el, focus);
  else if (newItem && keyboard()) el.querySelector('.window').focus({ preventScroll: true });  // O Tab começa na janela
  // o botão que se apagou, ou que esperou o servidor, larga o foco: ele fica na janela, e o leitor de tela continua nela
  if (!newItem && document.activeElement === document.body) el.querySelector('.window').focus({ preventScroll: true });
}
