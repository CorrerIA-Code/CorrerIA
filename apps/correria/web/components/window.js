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
import { progDifCorpo, progMaisCorpo } from "../screens/program.js";
import { telaEditor } from "../screens/rounds.js";
import { listaZips } from "../screens/settings-data.js";
import { celularCorpo } from "../screens/settings-house.js";
import { focoDe, teclado, voltarFoco } from "../shared/keep-focus.js";
import { dobrarCampos } from "./fields.js";
import { esc, ic } from "./icons.js";
import { FALTOU, deNovo } from "./news-badge.js";
import { passosBackup } from "./quota.js";

/* A janela da família, por cima da tela (embaixo no celular, no meio no computador): os backups, as versões anteriores, uma lista do Quadro e o
   editor de uma ronda. O Voltar do celular, o X e o fundo fecham. */
function janelaConteudo(e) {
  const d = S.dados || { backups: [], versoes: [] };
  // o Abrir tudo e o Fechar tudo da janela (o Editar ronda, o Novo quadro) no cabeçalho, antes do X, sem a linha fina
  const cabJ = (icone, titulo, dobrar = '') => `<div class="jn-cab"><span class="rot-ic">${ic(icone)}</span><h2>${esc(titulo)}</h2>${dobrar.replace('class="dobrar-tudo"', 'class="dobrar-tudo dt-cab"')}<button class="bt-icone" data-a="janela-fechar" tabindex="-1" aria-label="Fechar">${ic('x')}</button></div>`;
  if (S.tela === 'ronda-editor' && S.ed) return { larga: true, titulo: S.ed.id ? 'Editar ronda' : 'Nova ronda', html: cabJ('ronda', S.ed.id ? 'Editar ronda' : 'Nova ronda', dobrarTudoB('.rot, .rd-app-h, .dobra-campo', '#janela .janela')) + telaEditor(true) };
  if (S.qd && S.tela === 'quadros') return { larga: true, titulo: S.qd.id ? S.qd.nome || 'Quadro' : 'Novo quadro', html: cabJ(icLista(S.qd), S.qd.id ? S.qd.nome || 'Quadro' : 'Novo quadro', dobrarTudoB('.rot, .rd-app-h, .dobra-campo', '#janela .janela')) + editorQuadro(e) };
  const daOrdem = /^(gr|rel)-ordem$/.exec(S.janela || '');  // A dos Gráficos; E a do Relatório
  if (daOrdem) return { titulo: 'Ordem dos cartões', html: cabJ('grip-vertical', 'Ordem dos cartões') + ordemCorpo(daOrdem[1], e) };
  if (S.janela === 'chegada' && S.chg) {
    const t = S.chg.id ? 'Editar chegada' : 'Nova chegada';
    return { titulo: t, html: cabJ('casa', t, dobrarTudoB('.dobra-campo', '#janela .janela')) + chegadaCorpo() };
  }
  if (S.janela === 'mcp-fora' && S.mc) {
    const t = S.mc.id ? 'Editar MCP' : 'Novo MCP';
    return { titulo: t, html: cabJ('plug', t, dobrarTudoB('.dobra-campo', '#janela .janela')) + mcpCorpo() };
  }
  if (S.janela === 'alexa-alarme' && S.al) return { titulo: 'Novo alarme', html: cabJ('alarm-clock', 'Novo alarme') + alarmeCorpo() };
  if (S.janela === 'prog-mais' && S.pgV) return { titulo: 'Continuar', html: cabJ('code', 'Continuar') + progMaisCorpo() };
  if (S.janela === 'prog-dif' && S.pgV) return { titulo: 'O que mudou', html: cabJ('file-text', 'O que mudou') + progDifCorpo() };
  if (S.janela === 'cel-guardar' && S.celG) return { titulo: 'Onde guardar?', html: cabJ('inbox', 'Onde guardar?') + celularCorpo() };
  if (S.janela === 'enc-guardar' && S.encG) return { titulo: 'Guardar no InventarIA', html: cabJ('package', 'Guardar no InventarIA') + guardarCorpo() };
  if (S.janela === 'backups') return { titulo: 'Backups', html: cabJ('archive', 'Backups') + (FALTOU.dados ? deNovo('dados') : d.backups.length ? listaZips('backup', d.backups) : `<p class="vazio">Nenhum backup. ${(e.dados || {}).nao_abriu ? 'Importe um arquivo em Mais › Configurações › Dados' : 'Toque em Criar backup'}.</p>`) };
  if (S.janela === 'backup-fora') return { titulo: 'Backup fora de casa', html: cabJ('archive', 'Backup fora de casa') + passosBackup(S.bkFora) };
  if (S.janela === 'versoes') return { titulo: 'Versões anteriores', html: cabJ('archive-restore', 'Versões anteriores') + (FALTOU.dados ? deNovo('dados') : d.versoes.length ? listaZips('versao', d.versoes) : '<p class="vazio">Nenhuma versão anterior. A primeira aparece depois que você mudar alguma coisa.</p>') };
  return null;
}
/* O editor da ronda e o do quadro guardam o que era (orig); mudou, o X, o fundo e o Voltar perguntam «Salvar as mudanças?». O Voltar do celular já
   saiu da entrada do editor quando o app fica sabendo: o app volta para ela com o history.forward (nenhuma entrada nova, que o Chrome pularia) e
   mostra a pergunta; o Voltar com a pergunta aberta fecha o editor sem salvar. */
export const sigEd = ed => JSON.stringify([ed.nome || '', ed.resumo || '', !!ed.onde, ed.etapas.map(x => [x.de || x.ferramenta || x.id || '', x.pergunta || '', x.quando || '', x.pedido || ''])]);
export const sigQd = qd => JSON.stringify([qd.nome || '', qd.album || '', qd.bloco || '', qd.modo || '', qd.sensores.map(x => [x.id, x.nome || '']), qd.estilo || '', qd.colunas || 0, qd.tamanho || '', !!qd.visita]);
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
export const mudouEditor = () => !!((S.tela === 'ronda-editor' && S.ed && S.ed.orig !== sigEd(S.ed)) || (S.tela === 'quadros' && S.qd && S.qd.orig !== sigQd(S.qd)) || (S.janela === 'chegada' && S.chg && S.chg.orig !== sigChg(S.chg)) || (S.janela === 'mcp-fora' && S.mc && S.mc.orig !== sigMc(S.mc)) || (S.janela === 'alexa-alarme' && S.al && S.al.orig !== sigAl(S.al)) || (S.janela === 'prog-mais' && String(S.num['prog-mais'] || '').trim()));
const perguntaSair = () => `<div class="sair-fundo" id="sair" data-a="sair-ficar"><div class="sair-caixa" role="alertdialog" aria-modal="true" aria-labelledby="sair-t">
      <div class="jn-cab"><span class="rot-ic">${ic('alert')}</span><h2 id="sair-t">Salvar as mudanças?</h2></div>
      <p>Você mudou e não salvou.</p>
      <div class="dados-acoes dois"><button class="btn perigo" data-a="sair-descartar">${ic('x', 'ic-s')}Descartar</button><button class="btn pri" data-a="sair-salvar">${ic('check', 'ic-s')}Salvar</button></div></div></div>`;
export function descartarEditor() {
  S.sair = false;
  if (S.janela === 'chegada') { S.chg = S.janela = null; render(); return; }
  if (S.janela === 'mcp-fora') { S.mc = S.janela = null; render(); return; }
  if (S.janela === 'alexa-alarme') { S.al = S.janela = null; render(); return; }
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
  const foco = focoDe(el);  // Desenhada de novo, a janela devolve o foco do teclado para o mesmo lugar
  // As de editar (a ronda, o quadro) vão até 1280 px no computador
  el.innerHTML = `<div class="janela${j.larga ? ' larga' : ''}" role="dialog" aria-modal="true" tabindex="-1" aria-label="${esc(j.titulo)}">${j.html}</div>`;
  // Os cartões da janela também fecham pelo cabeçalho (antes, só os da tela: o toque gravava e nada mudava)
  fecharCartoes(el);
  dobrarCampos(el);
  // A linha do Fechar tudo (a do app e a que o dobrartudo.js põe nas outras janelas) antes de voltar a rolagem
  if (window.dobrarTudo) window.dobrarTudo.rotular(document);
  el.querySelector('.janela').scrollTop = topo;
  if (S.sair && mudouEditor()) el.insertAdjacentHTML('beforeend', perguntaSair()); else S.sair = false;
  if (S.qdVer && S.qd && !S.sair) {
    el.insertAdjacentHTML('beforeend', previaJanela());
    // Os campos dela fecham pelo título, com o Abrir tudo
    dobrarCampos(el.querySelector('#qd-ver'));
    if (window.dobrarTudo) window.dobrarTudo.rotular(document);
  } else if (!S.qd) S.qdVer = false;
  if (foco) voltarFoco(el, foco);
  else if (novo && teclado()) el.querySelector('.janela').focus({ preventScroll: true });  // O Tab começa na janela
}
