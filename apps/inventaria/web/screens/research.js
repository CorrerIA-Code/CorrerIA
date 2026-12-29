/* As Pesquisas: a tela, as abas e o Limpar. */
import { API } from "../api/server.js";
import { confirmBox } from "../components/dialog.js";
import { oti, secIc } from "../components/item-row.js";
import { largaLote, leLote, pintaLote } from "../components/research.js";
import { aplicarBuscas, campoBusca, temBusca } from "../components/search-box.js";
import { fail, toast } from "../components/toast.js";
import { renderView } from "../core/render.js";
import { base, hashOf, setBase } from "../core/router.js";
import { algumApp, appsOn, pcOn, pesqNome, pesqTab, pesqTabs, serpMercOn } from "../core/state.js";
import { $, ic } from "../helpers/format.js";
import { attrs, html, keyed, nothing, pedacos } from "../shared/lit.js";
import { IMAN, IMERC, IPAR, IREC, mercDe } from "./item-research.js";
import { LMAN } from "./research-manuals.js";
import { LMERC } from "./research-market.js";
import { loadNews, renderNewsJob } from "./research-news.js";
import { loadRecAll } from "./research-recalls.js";
import { LPAR } from "./research-reviews.js";
import { showMoreTab } from "./settings.js";

// -- Pesquisas da IA: uma aba para cada coisa que a IA busca na internet, cada uma com o que foi achado e o botão de buscar todos. Com uma
// aba só, sem a barra.
export let PESQ_TODAS = false;
export function setPESQ_TODAS(v) { return (PESQ_TODAS = v); }
export function viewPesq() {
  const T = pesqTabs(), tab = pesqTab(base.tab), label = T.find(([k]) => k === tab)[1];
  const bodies = { novidades: pesqNovidades, recursos: pesqRecursos, mercado: pesqMercado, recalls: pesqRecalls, manuais: pesqManuais, pareceres: pesqPareceres };
  const bar = T.length > 1 ? html`<div class="more-anchor" aria-hidden="true"></div>
    <div class="tabs-wrap"><div class="more-tabs" role="tablist" aria-label="Seções das Pesquisas da IA">
      ${T.map(([k, l, i]) => html`<button type="button" role="tab" id="pt-${k}" aria-controls="pp" aria-selected="${k === tab}" tabindex="${k === tab ? 0 : -1}" data-act="pesq-tab" data-tab="${k}">${ic(i, "sm")}<span>${l}</span></button>`)}
    </div><span class="tabs-fim esq" aria-hidden="true">${ic("back", "sm")}</span><span class="tabs-fim dir" aria-hidden="true">${ic("chev", "sm")}</span></div>` : "";
  // No fim de uma linha fina. Acima das abas, com o data-todas (como nas Configurações: o PESQ_TODAS desenha por um instante os cartões de todas as
  // abas, e o dobrartudo.js toca em cada título): o Procurar no alto, com o Abrir tudo ao lado; com algo escrito, os cartões de todas as abas, sem
  // as abas (como nas Configurações)
  const dobrar = html`<button type="button" class="dobrar-tudo" data-cabecas="section.panel > h2 > .fold-btn" data-escopo="#pp" ?data-todas=${T.length > 1} hidden></button>`;
  const busca = campoBusca("pesq", "Procurar nas pesquisas", dobrar);
  // Procurando, só as listas de todas as abas (pesqListas: sem os cartões de conferir e de limpar), e o aplicarBuscas deixa em cada uma só as linhas
  // que casam. O campo é o mesmo nos dois jeitos (o teclado do celular fica aberto); o painel de cada aba nasce de novo
  const procura = temBusca("pesq");
  const panel = procura ? html`<div class="more-panel pesq-tudo" id="pp" aria-label="${pesqNome()}">${pesqListas(T)}</div>`
    : html`<div class="more-panel" id="pp" role="tabpanel" aria-labelledby=${T.length > 1 ? `pt-${tab}` : nothing} aria-label="${label}">${PESQ_TODAS ? T.map(([k]) => bodies[k]()) : bodies[tab]()}</div>`;
  return html`<div class="mscreen pesq">${busca}${procura ? "" : bar}${keyed(procura ? "busca" : PESQ_TODAS ? "todas" : tab, panel)}</div>`;
}
// As listas de cada aba (as de Novidades: Equipamentos e Apps do celular), que a busca do alto mostra juntas
function pesqListas(T) {
  const ks = T.map(([k]) => k);
  return pedacos([ks.includes("novidades") ? pesqNovListas() : "", ks.includes("recursos") ? pesqRecLista() : "", ks.includes("mercado") ? pesqMercLista() : "", ks.includes("recalls") ? pesqRecallLista() : "", ks.includes("manuais") ? pesqManLista() : "", ks.includes("pareceres") ? pesqParLista() : ""]);
}
export function loadPesq() {
  showMoreTab();
  // Procurando, todas as abas (os cartões de todas as abas estão na tela); a busca passa de novo no que chegou
  const LOAD = { novidades: loadNews, recursos: loadRecAll, mercado: () => leLote(LMERC), recalls: () => leLote(LMAN), manuais: () => leLote(LMAN), pareceres: () => leLote(LPAR) };
  const abas = temBusca("pesq") ? pesqTabs().map(([k]) => k) : [pesqTab(base.tab)];
  Promise.all(abas.map((k) => LOAD[k]())).then(aplicarBuscas, aplicarBuscas);
}
export function setPesqTab(k) {
  k = pesqTab(k);
  if (base.name !== "news" || pesqTab(base.tab) === k) return;
  const y = window.scrollY;
  const anchor = $("#view .more-anchor"), tabs = $("#view .more-tabs");
  const natural = anchor && tabs ? anchor.getBoundingClientRect().top + window.scrollY + (parseFloat(getComputedStyle(tabs).marginTop) || 0) : 0;
  setBase({ ...base, tab: k });
  try { history.replaceState(history.state, "", hashOf(base)); } catch { /* ok */ }
  renderView(false);
  window.scrollTo(0, Math.min(y, natural));
  $(`#pt-${k}`)?.focus({ preventScroll: true });
  loadPesq();
}
// Novidades: o que foi achado (Equipamentos, Apps do celular), depois Conferir novidades e, por último, Limpar
function pesqNovListas() {
  return html`
    <section class="panel" id="p-news-list">
      <h2>${secIc("tag")}Equipamentos</h2>
      <div data-slot="news-list"><p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:52%"></div><div class="skel-bar" style="width:86%"></div></div></div>
    </section>
    ${appsOn() ? html`<section class="panel" id="p-news-apps">
      <h2>${secIc("phone")}Apps do celular</h2>
      <div data-slot="news-apps"><p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:46%"></div><div class="skel-bar" style="width:82%"></div></div></div>
    </section>` : ""}
    ${pcOn() ? html`<section class="panel" id="p-news-pc">
      <h2>${secIc("monitor")}Apps do computador</h2>
      <div data-slot="news-pc"><p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:46%"></div><div class="skel-bar" style="width:82%"></div></div></div>
    </section>` : ""}`;
}
// Em toda aba das Pesquisas da IA, o mesmo par, do mesmo tamanho: Todos (pesquisa de novo todos) e Os que faltam. Os dois de contorno, na
// cor normal. Antes de começar, o que os dois fazem; o que o Parar guarda só aparece com o lote andando
const loteHtml = (todos, faltam, verbo, ia = true) => html`<ul class="opts"><li><div class="ot"><b>${oti("checks")}Vários de uma vez</b><span>${ia ? `A IA ${verbo}` : "Busca"} todos de uma vez, ou só os que faltam.</span></div>
        <div class="oa lote-dois"><button type="button" class="btn" ${attrs(todos)}>${ic("checks")}Todos</button><button type="button" class="btn" ${attrs(faltam)}>${ic(ia ? "spark" : "search")}Os que faltam</button></div></li></ul>`;
// o lote andando, igual nas abas: em que ponto está, a barra, o que o Parar guarda e o Parar
export const loteAndando = (st, msg, parar) => {
  const p = st.progress || {}, pct = p.total ? Math.round((p.feitos / p.total) * 100) : 0;
  return html`<div class="njob"><p aria-live="polite"><span class="spin"></span><span>${st.msg || msg}</span></p>
        <div class="prog" role="progressbar" aria-label="Progresso" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><i style="width:${pct}%"></i></div>
        <p class="help">Se parar, o que já foi feito fica guardado.</p>
        <button type="button" class="btn sm" data-act="${parar}">${ic("close", "sm")}Parar</button></div>`;
};
const appsTxt = () => (appsOn() && pcOn() ? " e dos apps do celular e do computador" : appsOn() ? " e dos apps do celular" : pcOn() ? " e dos apps do computador" : "");
function pesqNovidades() {
  return html`${pesqNovListas()}
    <section class="panel" id="p-news">
      <h2>${secIc("spark")}Conferir novidades</h2>
      <p class="lead">A IA avisa de atualização, modelo novo, recall e fim de suporte dos seus eletrônicos${appsTxt()}.</p>
      ${loteHtml({ 'data-act': 'news-all', 'data-so': '', 'data-todos': '1' }, { 'data-act': 'news-all', 'data-so': '' }, "confere")}
      <div data-slot="news-job"></div>
    </section>
    <section class="panel" id="p-news-clear">
      <h2>${secIc("trash")}Apagar pesquisas</h2>
      <ul class="opts"><li><div class="ot"><b>${oti("spark")}Novidades</b><span>As que a IA achou e o que ela escolheu conferir.</span></div>
        ${algumApp() ? html`<div class="oa news-tres"><button type="button" class="btn danger" data-act="news-clear" data-so="">${ic("trash")}Apagar todas</button>
          <button type="button" class="btn danger" data-act="news-clear" data-so="itens">${ic("trash")}Apagar as dos equipamentos</button><button type="button" class="btn danger" data-act="news-clear" data-so="apps">${ic("trash")}Apagar as dos apps</button></div>`
        : html`<div class="oa limpar-um"><button type="button" class="btn danger" data-act="news-clear" data-so="">${ic("trash")}Apagar novidades</button></div>`}</li></ul>
    </section>`;
}
// Recursos: os eletrônicos (Novidades › Eletrônicos até a 1.106) e Buscar recursos
const pesqRecLista = () => html`
    <section class="panel" id="p-news-rec">
      <h2>${secIc("sliders")}Eletrônicos</h2>
      <div data-slot="rec-list"><p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:50%"></div><div class="skel-bar" style="width:88%"></div></div></div>
    </section>`;
function pesqRecursos() {
  return html`${pesqRecLista()}
    <section class="panel" id="p-rec">
      <h2>${secIc("spark")}Buscar recursos</h2>
      <p class="lead">Funções, modos e conexões de cada eletrônico, pela página do fabricante.</p>
      ${loteHtml({ 'data-act': 'news-all', 'data-so': 'recursos', 'data-todos': '1' }, { 'data-act': 'news-all', 'data-so': 'recursos' }, "busca")}
      <div data-slot="news-job"></div>
    </section>
    ${limparHtml("p-rec-clear", "sliders", "Recursos", "De todos os eletrônicos.", "rec-clear", "Apagar recursos")}`;
}
// O cartão Apagar pesquisas de cada aba (chamava-se Limpar); o botão diz o que sai
function limparHtml(id, icone, nome, sub, act, rot) {
  return html`<section class="panel" id="${id}">
      <h2>${secIc("trash")}Apagar pesquisas</h2>
      <ul class="opts"><li><div class="ot"><b>${oti(icone)}${nome}</b><span>${sub}</span></div>
        <div class="oa limpar-um"><button type="button" class="btn danger" data-act="${act}">${ic("trash")}${rot}</button></div></li></ul>
    </section>`;
}
export async function clearPesquisa(qual) {
  const rec = qual === "recursos", merc = qual === "mercado";
  const ok = await confirmBox({ title: rec ? "Apagar os recursos?" : merc ? "Apagar os preços de mercado?" : "Apagar os pareceres?", body: "O inventário não muda, e dá para buscar de novo.", ok: "Apagar", danger: true });
  if (!ok) return;
  try { await API.del(rec ? "api/recursos?todos=1" : merc ? "api/mercado?todos=1" : "api/parecer?todos=1"); }
  catch (e) { fail(e); return; }
  // a busca ou a avaliação em andamento parou no servidor
  if (rec) { if (newsJob && (newsOv && newsOv.job ? newsOv.job.so : "recursos") === "recursos") { newsJob = null; clearTimeout(newsTimer); renderNewsJob(null); } IREC.st = null; loadRecAll(); }
  else if (merc) { if (LMERC.job) { largaLote(LMERC); pintaLote(LMERC, null); } IMERC.st = null; leLote(LMERC); }
  else { if (LPAR.job) { largaLote(LPAR); pintaLote(LPAR, null); } IPAR.st = null; leLote(LPAR); }
  toast(rec ? "Recursos apagados." : merc ? "Preços de mercado apagados." : "Pareceres apagados.");
}
// O Limpar dos Recalls e dos Manuais (a mesma busca acha os dois); o link guardado na ficha fica: o Limpar de cada aba apaga só o dela (so: manual
// ou recall)
export async function clearManuais(so) {
  const man = so === "manual";
  const ok = await confirmBox({ title: man ? "Apagar os manuais?" : "Apagar os recalls?",
    body: man ? "O link guardado na ficha de cada item fica, e dá para buscar de novo." : "Dá para buscar de novo.", ok: "Apagar", danger: true });
  if (!ok) return;
  try { await API.del(`api/manual?todos=1&so=${so}`); }
  catch (e) { fail(e); return; }
  if (LMAN.job) { largaLote(LMAN); pintaLote(LMAN, null); } // o lote parou no servidor
  IMAN.id = null; IMAN.st = null;
  leLote(LMAN);
  toast(man ? "Manuais apagados." : "Recalls apagados.");
}
// Pareceres: os consumíveis, com a nota de cada um, e Avaliar consumíveis (os sem parecer, ou os escolhidos)
const pesqParLista = () => html`
    <section class="panel" id="p-par-list">
      <h2>${secIc("drop")}Consumíveis</h2>
      <div data-slot="par-list"><p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:48%"></div><div class="skel-bar" style="width:84%"></div></div></div>
    </section>`;
function pesqPareceres() {
  return html`${pesqParLista()}
    <section class="panel" id="p-par">
      <h2>${secIc("star")}Avaliar consumíveis</h2>
      <p class="lead">Nota, pontos fortes e fracos, dicas e outras opções, pelas avaliações na internet.</p>
      ${loteHtml({ 'data-act': 'par-todos' }, { 'data-act': 'par-faltam' }, "avalia")}
      <div data-slot="par-job"></div>
    </section>
    ${limparHtml("p-par-clear", "star", "Pareceres", "De todos os consumíveis.", "par-clear", "Apagar pareceres")}`;
}
// Preços de mercado (venda de usados no Brasil): os itens das categorias fixas (Eletrônicos, Utilidades e Veículos)
const pesqMercLista = () => html`
    <section class="panel" id="p-merc-list">
      <h2>${secIc("wallet")}Eletrônicos, utilidades e veículos</h2>
      <div data-slot="merc-list"><p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:54%"></div><div class="skel-bar" style="width:80%"></div></div></div>
    </section>`;
function pesqMercado() {
  return html`${pesqMercLista()}
    <section class="panel" id="p-merc">
      <h2>${secIc(serpMercOn() ? "search" : "spark")}Buscar preços de mercado</h2>
      <p class="lead">${mercDe()}${serpMercOn() ? " Cada item usa de 2 a 4 buscas do SerpApi." : ""}</p>
      ${loteHtml({ 'data-act': 'merc-todos' }, { 'data-act': 'merc-faltam' }, "busca", !serpMercOn())}
      <div data-slot="merc-job"></div>
    </section>
    ${limparHtml("p-merc-clear", "wallet", "Preços de mercado", "De todos os itens.", "merc-clear", "Apagar preços")}`;
}
// Recalls e Manuais (a busca com fonte): os itens com marca e modelo, Buscar e Limpar, como os Preços de mercado
const manListaHtml = (id, icone, slot, titulo) => html`
    <section class="panel" id="${id}">
      <h2>${secIc(icone)}${titulo}</h2>
      <div data-slot="${slot}"><p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:52%"></div><div class="skel-bar" style="width:84%"></div></div></div>
    </section>`;
const pesqRecallLista = () => manListaHtml("p-recall-list", "alert", "recall-list", "Recalls dos itens");
const pesqManLista = () => manListaHtml("p-manual-list", "book", "manual-list", "Manuais dos itens");
const manBuscarHtml = (id, titulo, lead) => html`
    <section class="panel" id="${id}">
      <h2>${secIc("spark")}${titulo}</h2>
      <p class="lead">${lead}</p>
      ${loteHtml({ 'data-act': 'man-todos' }, { 'data-act': 'man-faltam' }, "busca")}
      <div data-slot="man-job"></div>
    </section>`;
const pesqRecalls = () => html`${pesqRecallLista()}${manBuscarHtml("p-recall", "Buscar recalls", "Avisos de recall no Brasil, com as fontes.")}
    ${limparHtml("p-recall-clear", "alert", "Recalls", "De todos os itens.", "recall-clear", "Apagar recalls")}`;
const pesqManuais = () => html`${pesqManLista()}${manBuscarHtml("p-manual", "Buscar manuais", "O manual oficial de cada item, com as fontes.")}
    ${limparHtml("p-manual-clear", "book", "Manuais", "De todos os itens.", "man-clear", "Apagar manuais")}`;
export let newsOv = null, newsJob = null, newsTimer = null, newsNums = null;
export function setNewsTimer(v) { return (newsTimer = v); }
export function setNewsNums(v) { return (newsNums = v); }
export function setNewsJob(v) { return (newsJob = v); }
export function setNewsOv(v) { return (newsOv = v); }
