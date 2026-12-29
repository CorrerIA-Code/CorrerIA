/* As mudanças: mandar, desfazer e receber as dos outros aparelhos. */
import { abrirNovo } from "../api/lists.js";
import { tentarCapas } from "../components/header.js";
import { $ } from "../components/icons.js";
import { soCategoria } from "../components/nav.js";
import { abrirAdicionar } from "../components/voice.js";
import { ligados, temFonte } from "../helpers/format.js";
import { carregarGr, telaGr } from "../screens/charts.js";
import { carregarIA } from "../screens/chat.js";
import { abrirJuntos, porJuntos } from "../screens/draw-title.js";
import { FALTA, deNovo, pedirDeNovo } from "../screens/home.js";
import { porNovas } from "../screens/more.js";
import { carregarBib } from "../screens/prices.js";
import { carregarNov } from "../screens/research.js";
import { salvarNotas } from "../screens/title-sheet.js";
import { desenhar, html } from "../shared/lit.js";
import { opening } from "../shared/opening.js";
import { toast } from "../shared/toast.js";
import { abrirFolha, fecharFolha } from "./navigation.js";
import { render } from "./render.js";
import { JANELA, S, api, avisar, daRede } from "./state.js";
import { aplicarCor } from "./theme.js";

/* ---------- as ações */
export function trocar(t) {
  const i = S.e.titulos.findIndex(x => x.id === t.id);
  if (i >= 0) S.e.titulos[i] = t; else S.e.titulos.unshift(t);
}
// depois de gravar daqui, a revisão nova só vale se é a seguinte à que a tela tinha; senão, outro aparelho (ou o CorrerIA) gravou no meio,
// e a revisão nova já conta a dele: a próxima conferida traz a lista de novo
export const novaRev = rev => { if (rev === S.e.rev + 1) S.e.rev = rev; };
// a lista mudou no servidor ou o dia virou (o hoje do servidor): a tela lê de novo
export async function conferirRev() {
  const r = await api.get('rev');
  if (r.rev !== S.e.rev || (r.hoje && r.hoje !== S.e.hoje)) await carregar();
  else {  // Lidas em outro aparelho, ou achadas agora; E a escolha de quem chamou
    const nov = porNovas(r.novas), jun = porJuntos(r.juntos);
    if (nov) S.novSujo = !!S.nov;
    if (nov || jun) render();
  }
}
// Concluído sem guardar o que foi concluído: o servidor tirou da lista e devolveu como estava, para o Desfazer
export function saiuConcluido(r) {
  const fora = r.concluidos;  // o mudar_titulo sempre manda a lista (vazia: nada saiu)
  if (!fora.length) return false;
  const ids = new Set(fora.map(t => t.id));
  S.e.titulos = S.e.titulos.filter(t => !ids.has(t.id));
  if (S.folha && ids.has(S.folha.id)) fecharFolha();
  toast(`${fora.map(t => t.nome).join(', ')}: concluído e fora da lista.`, { rotulo: 'Desfazer', fazer: async () => {
    try { const v = await api.post('titulo', { acao: 'restaurar', titulos: fora }); v.titulos.forEach(trocar); novaRev(v.rev); render(); toast('Desfeito.'); } catch (err) { toast(err.message); }
  } });
  return true;
}
// aviso: o que dizer quando o título andou (a situação, o episódio, a página), com o Desfazer. Devolve se gravou
export async function mudar(id, campos, aviso) {
  try {
    const r = await api.post('titulo', { acao: 'mudar', id, campos });
    if (saiuConcluido(r)) { novaRev(r.rev); render(); return true; }
    trocar(r.titulo);
    novaRev(r.rev);
    if (r.ritmo) S.e.ritmo = r.ritmo;
    render();
    if (aviso && r.antes) toast(aviso(r.titulo), desfazer(id, r.antes));
    return true;
  } catch (err) { toast(err.message); return false; }
}
// Antes: a situação, o episódio, a página e a data como estavam (o servidor manda, e põe de volta)
export const desfazer = (id, antes) => ({ rotulo: 'Desfazer', fazer: async () => {
  try { const v = await api.post('titulo', { acao: 'desfazer', id, antes }); trocar(v.titulo); novaRev(v.rev); delete S.tempEsc[id]; render(); toast('Desfeito.'); } catch (err) { toast(err.message); }
} });
// Um título que sai da lista (o Apagar da ficha) volta pelo Desfazer, com a capa, as notas e o episódio: o mesmo caminho do Selecionar
export async function tirarDaLista(id, aviso) {
  const r = await api.post('titulo', { acao: 'apagar_varios', ids: [id] });
  S.e.titulos = S.e.titulos.filter(t => t.id !== id);
  novaRev(r.rev);
  S.conf = '';
  toast(aviso, { rotulo: 'Desfazer', fazer: async () => {
    try { const v = await api.post('titulo', { acao: 'restaurar', titulos: r.apagados }); v.titulos.forEach(trocar); novaRev(v.rev); render(); toast('Desfeito.'); } catch (err) { toast(err.message); }
  } });
}
export async function carregar() {
  const e = await api.get('estado');
  const primeira = !S.e;
  S.e = e;
  tentarCapas();
  if (porNovas(e.novas) && S.nov) S.novSujo = true;
  aplicarCor();
  render();
  if (primeira) { carregarIA(); abrirDeInicio(); salvarNotas(); }
}
// Sem conexão na abertura, a frase e o Tentar de novo (era uma tela vazia, com o erro em inglês). Sem conexão ou com o app reiniciando,
// tenta de novo sozinho a cada 5 segundos
export function abrir() {
  clearTimeout(abrir.t);
  return carregar().catch(err => {
    if (S.e) return;
    desenhar(html`<div class="boot">${deNovo(err.semRede ? err.message : 'Não consegui abrir o OdisseIA. ' + err.message, 'abrir-de-novo')}</div>`, $('#app'));
    if (err.semRede) abrir.t = setTimeout(abrir, 5000);
  }).finally(() => opening(false));
}
// A conexão voltou: as notas que esperavam vão, e o que não tinha vindo vem sozinho
export function religar() {
  salvarNotas();
  const gr = daRede(S.gr.erro) && telaGr(), nov = daRede(S.novErro), bib = daRede(S.bibErro);
  // Também os cartões das Configurações e as janelas dos backups e da coleção
  const falta = [...FALTA].filter(([, x]) => x.semRede), dados = S.dados && daRede(S.dados.erro), col = S.col && daRede(S.col.erro);
  if (gr) carregarGr(true);
  if (nov) { S.novErro = ''; carregarNov(true); }
  if (bib) { S.bibErro = ''; carregarBib(true); }
  falta.forEach(([nome]) => pedirDeNovo(nome));
  if (dados) S.dados = null;
  if (col) S.col = null;
  if (gr || nov || bib || falta.length || dados || col) render();
}
// A janela do CorrerIA abre só com um tipo que dá para criar agora (ligado e com de onde vir, os novos do correria.json); outro tipo: fechou, com o
// erro
function abrirDeInicio() {
  if (JANELA) {
    if (JANELA.fim) return;
    if (!ligados().includes(JANELA.tipo) || !temFonte(JANELA.tipo)) { JANELA.fim = true; avisar('fechou', { erro: 'tipo' }); return; }
    abrirAdicionar(JANELA.tipo);
    JANELA.aberta = true;
    avisar('pronto');
  } else if (S.novoPend) abrirNovo(S.novoPend);
  else if (S.juntosPend) abrirJuntos();
  else if (S.catPend) soCategoria(S.catPend);
  else if (S.titPend) abrirTitulo(S.titPend);
}
// O caminho /titulo/<id> (o Procurar do CorrerIA)
export function abrirTitulo(id) {
  S.titPend = S.e ? '' : id;
  if (!S.e) return;
  if (S.e.titulos.some(t => t.id === id)) abrirFolha({ tipo: 'titulo', id }); else toast('Este título não está mais aqui.');
}
