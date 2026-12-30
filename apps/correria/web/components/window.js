/* As janelas: abrir, desenhar, fechar e perguntar se salva. */
import { voltar } from "../core/navigation.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { dobrarTudoB, fecharCartoes } from "../core/theme.js";
import { alarmeCorpo, sigAl } from "../screens/alexa.js";
import { chegadaCorpo, sigChg } from "../screens/arrival.js";
import { editorQuadro, previaJanela } from "../screens/board-editor.js";
import { icLista } from "../screens/boards.js";
import { ordemCorpo } from "../screens/charts.js";
import { mcpCorpo, sigMc } from "../screens/external-mcps.js";
import { guardarCorpo } from "../screens/find-things.js";
import { closeNewParcel, isNewParcelDirty, newParcelBody } from "../screens/parcel-tracking.js";
import { closeTopic, isTopicDirty, topicBody } from "../screens/followed-topics.js";
import { progDifCorpo, progMaisCorpo } from "../screens/program.js";
import { telaEditor } from "../screens/rounds.js";
import { listaZips } from "../screens/settings-data.js";
import { celularCorpo } from "../screens/settings-house.js";
import { closeNewPage, isNewPageDirty, newPageBody } from "../screens/watched-pages.js";
import { focoDe, teclado, voltarFoco } from "../shared/keep-focus.js";
import { desenhar, html, keyed, pedacos } from "../shared/lit.js";
import { dobrarCampos } from "./fields.js";
import { ic } from "./icons.js";
import { FALTOU, deNovo } from "./news-badge.js";
import { passosBackup } from "./quota.js";

/* A janela da família, por cima da tela (embaixo no celular, no meio no computador): os backups, as versões anteriores, uma lista do Quadro e o
   editor de uma ronda. O Voltar do celular, o X e o fundo fecham. */
function janelaConteudo(e) {
  const d = S.dados || { backups: [], versoes: [] };
  // o Abrir tudo e o Fechar tudo da janela (o Editar ronda, o Novo quadro) no cabeçalho, antes do X, sem a linha fina
  const foldAll = cabecas => dobrarTudoB(cabecas, '#janela .janela', { inHeader: true });
  const cabJ = (icone, titulo, dobrar = '') => html`<div class="jn-cab"><span class="rot-ic">${ic(icone)}</span><h2>${titulo}</h2>${dobrar}<button class="bt-icone" data-a="janela-fechar" tabindex="-1" aria-label="Fechar">${ic('x')}</button></div>`;
  if (S.tela === 'ronda-editor' && S.ed) return { larga: true, titulo: S.ed.id ? 'Editar ronda' : 'Nova ronda', html: pedacos([cabJ('ronda', S.ed.id ? 'Editar ronda' : 'Nova ronda', foldAll('.rot, .rd-app-h, .dobra-campo')), telaEditor(true)]) };
  if (S.qd && S.tela === 'quadros') return { larga: true, titulo: S.qd.id ? S.qd.nome || 'Quadro' : 'Novo quadro', html: pedacos([cabJ(icLista(S.qd), S.qd.id ? S.qd.nome || 'Quadro' : 'Novo quadro', foldAll('.rot, .rd-app-h, .dobra-campo')), editorQuadro(e)]) };
  const daOrdem = /^(gr|rel)-ordem$/.exec(S.janela || '');  // A dos Gráficos; E a do Relatório
  if (daOrdem) return { titulo: 'Ordem dos cartões', html: pedacos([cabJ('sliders-horizontal', 'Ordem dos cartões'), ordemCorpo(daOrdem[1], e)]) };
  if (S.janela === 'chegada' && S.chg) {
    const t = S.chg.id ? 'Editar chegada' : 'Nova chegada';
    return { titulo: t, html: pedacos([cabJ('casa', t, foldAll('.dobra-campo')), chegadaCorpo()]) };
  }
  if (S.janela === 'mcp-fora' && S.mc) {
    const t = S.mc.id ? 'Editar MCP' : 'Novo MCP';
    return { titulo: t, html: pedacos([cabJ('plug', t, foldAll('.dobra-campo')), mcpCorpo()]) };
  }
  if (S.janela === 'alexa-alarme' && S.al) return { titulo: 'Novo alarme', html: pedacos([cabJ('alarm-clock', 'Novo alarme'), alarmeCorpo()]) };
  if (S.janela === 'prog-mais' && S.pgV) return { titulo: 'Continuar', html: pedacos([cabJ('code', 'Continuar'), progMaisCorpo()]) };
  if (S.janela === 'prog-dif' && S.pgV) return { titulo: 'O que mudou', html: pedacos([cabJ('file-text', 'O que mudou'), progDifCorpo()]) };
  if (S.janela === 'cel-guardar' && S.celG) return { titulo: 'Onde guardar?', html: pedacos([cabJ('inbox', 'Onde guardar?'), celularCorpo()]) };
  if (S.janela === 'enc-guardar' && S.encG) return { titulo: 'Guardar no InventarIA', html: pedacos([cabJ('package', 'Guardar no InventarIA'), guardarCorpo()]) };
  if (S.janela === 'trk-new') return { titulo: 'Acompanhar encomenda', html: pedacos([cabJ('package', 'Acompanhar encomenda', foldAll('.dobra-campo')), newParcelBody()]) };
  if (S.janela === 'pw-new') return { titulo: 'Vigiar página', html: pedacos([cabJ('eye', 'Vigiar página', foldAll('.dobra-campo')), newPageBody()]) };
  if (S.janela === 'topic' && S.topic) {
    const t = S.topic.id ? 'Editar assunto' : 'Acompanhar assunto';
    return { larga: true, titulo: t, html: pedacos([cabJ('newspaper', t, foldAll('.dobra-campo')), topicBody()]) };
  }
  if (S.janela === 'backups') return { titulo: 'Backups', html: pedacos([cabJ('archive', 'Backups'), FALTOU.dados ? deNovo('dados') : d.backups.length ? listaZips('backup', d.backups) : html`<p class="vazio">Nenhum backup. ${(e.dados || {}).nao_abriu ? 'Importe um arquivo em Mais › Configurações › Dados' : 'Toque em Criar backup'}.</p>`]) };
  if (S.janela === 'backup-fora') return { titulo: 'Backup fora de casa', html: pedacos([cabJ('archive', 'Backup fora de casa'), passosBackup(S.bkFora)]) };
  if (S.janela === 'versoes') return { titulo: 'Versões anteriores', html: pedacos([cabJ('archive-restore', 'Versões anteriores'), FALTOU.dados ? deNovo('dados') : d.versoes.length ? listaZips('versao', d.versoes) : html`<p class="vazio">Nenhuma versão anterior. A primeira aparece depois que você mudar alguma coisa.</p>`]) };
  return null;
}
/* O editor da ronda e o do quadro guardam o que era (orig); mudou, o X, o fundo e o Voltar perguntam «Salvar as mudanças?». O Voltar do celular já
   saiu da entrada do editor quando o app fica sabendo: o app volta para ela com o history.forward (nenhuma entrada nova, que o Chrome pularia) e
   mostra a pergunta; o Voltar com a pergunta aberta fecha o editor sem salvar. */
export const sigEd = ed => JSON.stringify([ed.nome || '', ed.resumo || '', !!ed.onde, ed.etapas.map(x => [x.de || x.ferramenta || x.id || '', x.pergunta || '', x.quando || '', x.pedido || ''])]);
export const sigQd = qd => JSON.stringify([qd.nome || '', qd.album || '', qd.origem || '', qd.bloco || '', qd.modo || '', qd.sensores.map(x => [x.id, x.nome || '']), qd.estilo || '', qd.colunas || 0, qd.tamanho || '', !!qd.visita, Object.entries(qd.limites || {}).filter(([, v]) => v !== '').map(([k, v]) => [k, String(v)]).sort()]);
// O estilo e as colunas de cada lista (os de início, como o quadro.estilo_de do servidor)
const ESTILO_INICIO = {};  // Os prontos começam no desenho próprio (o do Ar-condicionado são os cartões)
export const proprios = () => (S.e && S.e.quadro && S.e.quadro.proprios) || [];  // Os quadros com desenho próprio (quadro.VIS)
// O que era fixo no painel da CronologIA (ela desenha; aqui só o bloco): A seguir, Depois, Tarefas do dia e a folha; o Acontecendo agora
export const FIXOS_CR = ['aseguir', 'depois', 'tarefasdia', 'folha', 'agora'];
export const SEM_ESTILO = ['placar', 'tempo', 'energia', 'fotos', ...FIXOS_CR];
export const estiloDe = l => {
  const tem = proprios().includes(l.pronta);
  const e = l.estilo === 'linhas' || l.estilo === 'cartoes' || (l.estilo === 'proprio' && tem) ? l.estilo : ESTILO_INICIO[l.pronta] || (tem ? 'proprio' : 'linhas');
  return [e, [1, 2, 3].includes(l.colunas) ? l.colunas : e === 'linhas' ? 1 : 2];
};
export const mudouEditor = () => !!((S.tela === 'ronda-editor' && S.ed && S.ed.orig !== sigEd(S.ed)) || (S.tela === 'quadros' && S.qd && S.qd.orig !== sigQd(S.qd)) || (S.janela === 'chegada' && S.chg && S.chg.orig !== sigChg(S.chg)) || (S.janela === 'mcp-fora' && S.mc && S.mc.orig !== sigMc(S.mc)) || (S.janela === 'alexa-alarme' && S.al && S.al.orig !== sigAl(S.al)) || (S.janela === 'prog-mais' && String(S.num['prog-mais'] || '').trim()) || isNewParcelDirty() || isNewPageDirty() || isTopicDirty());
const perguntaSair = () => html`<div class="sair-fundo" id="sair" data-a="sair-ficar"><div class="sair-caixa" role="alertdialog" aria-modal="true" aria-labelledby="sair-t">
      <div class="jn-cab"><span class="rot-ic">${ic('alert')}</span><h2 id="sair-t">Salvar as mudanças?</h2></div>
      <p>Você mudou e não salvou.</p>
      <div class="dados-acoes dois"><button class="btn perigo" data-a="sair-descartar">${ic('x', 'ic-s')}Descartar</button><button class="btn pri" data-a="sair-salvar">${ic('check', 'ic-s')}Salvar</button></div></div></div>`;
export function descartarEditor() {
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
    if ((history.state || {}).tela === 'ronda-editor') voltar();
    else { S.tela = (history.state || {}).tela || 'rondas'; render(); }
  } else { S.qd = null; S.confirma = null; render(); }
}
export function fecharJanela() {
  if (mudouEditor()) { S.sair = true; render(); return; }
  if (S.tela === 'ronda-editor') { voltar(); return; }
  S.janela = null; S.qd = null; S.chg = null; S.mc = null; S.confirma = '';
  render();
}
export function pintarJanela(e) {
  let el = document.getElementById('janela');
  const j = S.e ? janelaConteudo(e) : null;
  document.body.classList.toggle('com-janela', !!j);
  if (!j) { S.qdVer = false; if (el) el.remove(); return; }
  const novo = !el;
  if (novo) { el = document.createElement('div'); el.id = 'janela'; el.className = 'jn-fundo'; document.body.appendChild(el); }
  const corpo = el.querySelector('.janela'), topo = corpo ? corpo.scrollTop : 0;
  const foco = focoDe(el), focused = document.activeElement;
  if (!S.qd) S.qdVer = false;
  if (!mudouEditor()) S.sair = false;
  // Outra janela nasce de novo; a mesma só se atualiza. As de editar (a ronda, o quadro) vão até 1280 px no computador
  desenhar(html`${keyed(S.tela === 'ronda-editor' ? S.tela : S.qd ? 'quadro' : S.janela, html`<div class="janela${j.larga ? ' larga' : ''}" role="dialog" aria-modal="true" tabindex="-1" aria-label="${j.titulo}">${j.html}</div>`)}${S.sair ? perguntaSair() : S.qdVer ? previaJanela() : ''}`, el);
  // Os cartões da janela também fecham pelo cabeçalho, e os campos dela e da Prévia, pelo título
  fecharCartoes(el);
  dobrarCampos(el);
  // A linha do Fechar tudo (a do app e a que o fold-all.js põe nas outras janelas) antes de voltar a rolagem
  if (window.dobrarTudo) window.dobrarTudo.rotular(document);
  el.querySelector('.janela').scrollTop = topo;
  // a linha que mudou de lugar larga o foco; o que saiu da página o passa para o vizinho
  if (foco && focused.isConnected) focused.focus({ preventScroll: true });
  else if (foco) voltarFoco(el, foco);
  else if (novo && teclado()) el.querySelector('.janela').focus({ preventScroll: true });  // O Tab começa na janela
  // o botão que se apagou, ou que esperou o servidor, larga o foco: ele fica na janela, e o leitor de tela continua nela
  if (!novo && document.activeElement === document.body) el.querySelector('.janela').focus({ preventScroll: true });
}
