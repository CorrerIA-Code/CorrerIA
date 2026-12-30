/* As mudanças: mandar, desfazer e receber as dos outros aparelhos. */
import { openNew } from "../api/lists.js";
import { tentarCapas } from "../components/header.js";
import { $ } from "../components/icons.js";
import { categoryOnly } from "../components/nav.js";
import { openAdder } from "../components/voice.js";
import { enabled, hasSource } from "../helpers/format.js";
import { loadGr, screenGr } from "../screens/charts.js";
import { loadIA } from "../screens/chat.js";
import { openTogether, byMerged } from "../screens/draw-title.js";
import { MISSING, again, requestAgain } from "../screens/home.js";
import { byNew } from "../screens/more.js";
import { loadLibrary } from "../screens/prices.js";
import { loadNews } from "../screens/research.js";
import { saveNotes } from "../screens/title-sheet.js";
import { draw, html } from "../shared/lit.js";
import { opening } from "../shared/opening.js";
import { toast } from "../shared/toast.js";
import { openSheet, closeSheet } from "./navigation.js";
import { render } from "./render.js";
import { DIALOG, S, api, notify, fromNetwork } from "./state.js";
import { applyColor } from "./theme.js";

/* ---------- as ações */
export function replace(t) {
  const i = S.e.titulos.findIndex(x => x.id === t.id);
  if (i >= 0) S.e.titulos[i] = t; else S.e.titulos.unshift(t);
}
// depois de gravar daqui, a revisão nova só vale se é a seguinte à que a tela tinha; senão, outro aparelho (ou o CorrerIA) gravou no meio,
// e a revisão nova já conta a dele: a próxima conferida traz a lista de novo
export const newRev = rev => { if (rev === S.e.rev + 1) S.e.rev = rev; };
// a lista mudou no servidor ou o dia virou (o hoje do servidor): a tela lê de novo
export async function checkRev() {
  const r = await api.get('rev');
  if (r.rev !== S.e.rev || (r.hoje && r.hoje !== S.e.hoje)) await loadAll();
  else {  // Lidas em outro aparelho, ou achadas agora; E a escolha de quem chamou
    const nov = byNew(r.novas), jun = byMerged(r.juntos);
    if (nov) S.novSujo = !!S.nov;
    if (nov || jun) render();
  }
}
// Concluído sem guardar o que foi concluído: o servidor tirou da lista e devolveu como estava, para o Desfazer
export function completedExit(r) {
  const outside = r.concluidos;  // o mudar_titulo sempre manda a lista (vazia: nada saiu)
  if (!outside.length) return false;
  const ids = new Set(outside.map(t => t.id));
  S.e.titulos = S.e.titulos.filter(t => !ids.has(t.id));
  if (S.folha && ids.has(S.folha.id)) closeSheet();
  toast(`${outside.map(t => t.nome).join(', ')}: concluído e fora da lista.`, { rotulo: 'Desfazer', fazer: async () => {
    try { const v = await api.post('titulo', { acao: 'restaurar', titulos: outside }); v.titulos.forEach(replace); newRev(v.rev); render(); toast('Desfeito.'); } catch (err) { toast(err.message); }
  } });
  return true;
}
// aviso: o que dizer quando o título andou (a situação, o episódio, a página), com o Desfazer. Devolve se gravou
export async function doChange(id, fields, notice) {
  try {
    const r = await api.post('titulo', { acao: 'mudar', id, campos: fields });
    if (completedExit(r)) { newRev(r.rev); render(); return true; }
    replace(r.titulo);
    newRev(r.rev);
    if (r.ritmo) S.e.ritmo = r.ritmo;
    render();
    if (notice && r.antes) toast(notice(r.titulo), undo(id, r.antes));
    return true;
  } catch (err) { toast(err.message); return false; }
}
// Antes: a situação, o episódio, a página e a data como estavam (o servidor manda, e põe de volta)
export const undo = (id, before) => ({ rotulo: 'Desfazer', fazer: async () => {
  try { const v = await api.post('titulo', { acao: 'desfazer', id, antes: before }); replace(v.titulo); newRev(v.rev); delete S.tempEsc[id]; render(); toast('Desfeito.'); } catch (err) { toast(err.message); }
} });
// Um título que sai da lista (o Apagar da ficha) volta pelo Desfazer, com a capa, as notas e o episódio: o mesmo caminho do Selecionar
export async function takeOffList(id, notice) {
  const r = await api.post('titulo', { acao: 'apagar_varios', ids: [id] });
  S.e.titulos = S.e.titulos.filter(t => t.id !== id);
  newRev(r.rev);
  S.conf = '';
  toast(notice, { rotulo: 'Desfazer', fazer: async () => {
    try { const v = await api.post('titulo', { acao: 'restaurar', titulos: r.apagados }); v.titulos.forEach(replace); newRev(v.rev); render(); toast('Desfeito.'); } catch (err) { toast(err.message); }
  } });
}
export async function loadAll() {
  const e = await api.get('estado');
  const first = !S.e;
  S.e = e;
  tentarCapas();
  if (byNew(e.novas) && S.nov) S.novSujo = true;
  applyColor();
  render();
  if (first) { loadIA(); openAtStart(); saveNotes(); }
}
// Sem conexão na abertura, a frase e o Tentar de novo (era uma tela vazia, com o erro em inglês). Sem conexão ou com o app reiniciando,
// tenta de novo sozinho a cada 5 segundos
export function open() {
  clearTimeout(open.t);
  return loadAll().catch(err => {
    if (S.e) return;
    draw(html`<div class="boot">${again(err.semRede ? err.message : 'Não consegui abrir o OdisseIA. ' + err.message, 'abrir-de-novo')}</div>`, $('#app'));
    if (err.semRede) open.t = setTimeout(open, 5000);
  }).finally(() => opening(false));
}
// A conexão voltou: as notas que esperavam vão, e o que não tinha vindo vem sozinho
export function reenable() {
  saveNotes();
  const gr = fromNetwork(S.gr.erro) && screenGr(), nov = fromNetwork(S.novErro), library = fromNetwork(S.bibErro);
  // Também os cartões das Configurações e as janelas dos backups e da coleção
  const missing = [...MISSING].filter(([, x]) => x.semRede), data = S.dados && fromNetwork(S.dados.erro), col = S.col && fromNetwork(S.col.erro);
  if (gr) loadGr(true);
  if (nov) { S.novErro = ''; loadNews(true); }
  if (library) { S.bibErro = ''; loadLibrary(true); }
  missing.forEach(([name]) => requestAgain(name));
  if (data) S.dados = null;
  if (col) S.col = null;
  if (gr || nov || library || missing.length || data || col) render();
}
// A janela do CorrerIA abre só com um tipo que dá para criar agora (ligado e com de onde vir, os novos do correria.json); outro tipo: fechou, com o
// erro
function openAtStart() {
  if (DIALOG) {
    if (DIALOG.fim) return;
    if (!enabled().includes(DIALOG.tipo) || !hasSource(DIALOG.tipo)) { DIALOG.fim = true; notify('fechou', { erro: 'tipo' }); return; }
    openAdder(DIALOG.tipo);
    DIALOG.aberta = true;
    notify('pronto');
  } else if (S.novoPend) openNew(S.novoPend);
  else if (S.juntosPend) openTogether();
  else if (S.catPend) categoryOnly(S.catPend);
  else if (S.titPend) openTitle(S.titPend);
}
// O caminho /titulo/<id> (o Procurar do CorrerIA)
export function openTitle(id) {
  S.titPend = S.e ? '' : id;
  if (!S.e) return;
  if (S.e.titulos.some(t => t.id === id)) openSheet({ tipo: 'titulo', id }); else toast('Este título não está mais aqui.');
}
