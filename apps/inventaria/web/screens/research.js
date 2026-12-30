/* As Pesquisas: a tela, as abas e o Limpar. */
import { API } from "../api/server.js";
import { confirmBox } from "../components/dialog.js";
import { oti, sectionIcon } from "../components/item-row.js";
import { widenBatch, readBatch, renderBatch } from "../components/research.js";
import { applySearches, searchField, hasSearch } from "../components/search-box.js";
import { fail, toast } from "../components/toast.js";
import { renderView } from "../core/render.js";
import { base, hashOf, setBase } from "../core/router.js";
import { someApp, appsOn, pcOn, researchName, researchTab, researchTabs, serpGroceryOn } from "../core/state.js";
import { $, ic } from "../helpers/format.js";
import { attrs, html, keyed, nothing, chunks } from "../shared/lit.js";
import { IMAN, IMARKET, IPAR, IREC, marketOf } from "./item-research.js";
import { LMAN } from "./research-manuals.js";
import { LMARKET } from "./research-market.js";
import { loadNews, renderNewsJob } from "./research-news.js";
import { loadRecAll } from "./research-recalls.js";
import { LPAR } from "./research-reviews.js";
import { showMoreTab } from "./settings.js";

// -- Pesquisas da IA: uma aba para cada coisa que a IA busca na internet, cada uma com o que foi achado e o botão de buscar todos. Com uma
// aba só, sem a barra.
export let RESEARCH_ALL = false;
export function setRESEARCHALL(v) { return (RESEARCH_ALL = v); }
export function viewResearch() {
  const T = researchTabs(), tab = researchTab(base.tab), label = T.find(([k]) => k === tab)[1];
  const bodies = { novidades: researchNews, recursos: researchFeatures, mercado: researchMarket, recalls: researchRecalls, manuais: researchManuals, pareceres: researchOpinions };
  const bar = T.length > 1 ? html`<div class="more-anchor" aria-hidden="true"></div>
    <div class="tabs-wrap"><div class="more-tabs" role="tablist" aria-label="Seções das Pesquisas da IA">
      ${T.map(([k, l, i]) => html`<button type="button" role="tab" id="pt-${k}" aria-controls="pp" aria-selected="${k === tab}" tabindex="${k === tab ? 0 : -1}" data-act="pesq-tab" data-tab="${k}">${ic(i, "sm")}<span>${l}</span></button>`)}
    </div><span class="tabs-end at-left" aria-hidden="true">${ic("back", "sm")}</span><span class="tabs-end at-right" aria-hidden="true">${ic("chev", "sm")}</span></div>` : "";
  // No fim de uma linha fina. Acima das abas, com o data-todas (como nas Configurações: o RESEARCH_ALL desenha por um instante os cartões de todas as
  // abas, e o fold-all.js toca em cada título): o Procurar no alto, com o Abrir tudo ao lado; com algo escrito, os cartões de todas as abas, sem
  // as abas (como nas Configurações)
  const fold = html`<button type="button" class="fold-all-button" data-cabecas="section.panel > h2 > .fold-btn" data-escopo="#pp" ?data-todas=${T.length > 1} hidden></button>`;
  const search = searchField("pesq", "Procurar nas pesquisas", fold);
  // Procurando, só as listas de todas as abas (researchLists: sem os cartões de conferir e de limpar), e o applySearches deixa em cada uma só as linhas
  // que casam. O campo é o mesmo nos dois jeitos (o teclado do celular fica aberto); o painel de cada aba nasce de novo
  const query = hasSearch("pesq");
  const panel = query ? html`<div class="more-panel research-everything" id="pp" aria-label="${researchName()}">${researchLists(T)}</div>`
    : html`<div class="more-panel" id="pp" role="tabpanel" aria-labelledby=${T.length > 1 ? `pt-${tab}` : nothing} aria-label="${label}">${RESEARCH_ALL ? T.map(([k]) => bodies[k]()) : bodies[tab]()}</div>`;
  return html`<div class="mscreen research">${search}${query ? "" : bar}${keyed(query ? "busca" : RESEARCH_ALL ? "todas" : tab, panel)}</div>`;
}
// As listas de cada aba (as de Novidades: Equipamentos e Apps do celular), que a busca do alto mostra juntas
function researchLists(T) {
  const ks = T.map(([k]) => k);
  return chunks([ks.includes("novidades") ? researchNewsLists() : "", ks.includes("recursos") ? researchRecList() : "", ks.includes("mercado") ? researchGroceryList() : "", ks.includes("recalls") ? researchRecallList() : "", ks.includes("manuais") ? researchManualList() : "", ks.includes("pareceres") ? researchPairList() : ""]);
}
export function loadResearch() {
  showMoreTab();
  // Procurando, todas as abas (os cartões de todas as abas estão na tela); a busca passa de novo no que chegou
  const LOAD = { novidades: loadNews, recursos: loadRecAll, mercado: () => readBatch(LMARKET), recalls: () => readBatch(LMAN), manuais: () => readBatch(LMAN), pareceres: () => readBatch(LPAR) };
  const tabs = hasSearch("pesq") ? researchTabs().map(([k]) => k) : [researchTab(base.tab)];
  Promise.all(tabs.map((k) => LOAD[k]())).then(applySearches, applySearches);
}
export function setResearchTab(k) {
  k = researchTab(k);
  if (base.name !== "news" || researchTab(base.tab) === k) return;
  const y = window.scrollY;
  const anchor = $("#view .more-anchor"), tabs = $("#view .more-tabs");
  const natural = anchor && tabs ? anchor.getBoundingClientRect().top + window.scrollY + (parseFloat(getComputedStyle(tabs).marginTop) || 0) : 0;
  setBase({ ...base, tab: k });
  try { history.replaceState(history.state, "", hashOf(base)); } catch { /* ok */ }
  renderView(false);
  window.scrollTo(0, Math.min(y, natural));
  $(`#pt-${k}`)?.focus({ preventScroll: true });
  loadResearch();
}
// Novidades: o que foi achado (Equipamentos, Apps do celular), depois Conferir novidades e, por último, Limpar
function researchNewsLists() {
  return html`
    <section class="panel" id="p-news-list">
      <h2>${sectionIcon("tag")}Equipamentos</h2>
      <div data-slot="news-list"><p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:52%"></div><div class="skel-bar" style="width:86%"></div></div></div>
    </section>
    ${appsOn() ? html`<section class="panel" id="p-news-apps">
      <h2>${sectionIcon("phone")}Apps do celular</h2>
      <div data-slot="news-apps"><p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:46%"></div><div class="skel-bar" style="width:82%"></div></div></div>
    </section>` : ""}
    ${pcOn() ? html`<section class="panel" id="p-news-pc">
      <h2>${sectionIcon("monitor")}Apps do computador</h2>
      <div data-slot="news-pc"><p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:46%"></div><div class="skel-bar" style="width:82%"></div></div></div>
    </section>` : ""}`;
}
// Em toda aba das Pesquisas da IA, o mesmo par, do mesmo tamanho: Todos (pesquisa de novo todos) e Os que faltam. Os dois de contorno, na
// cor normal. Antes de começar, o que os dois fazem; o que o Parar guarda só aparece com o lote andando
const batchHtml = (allItems, stillMissing, verbWord, ia = true) => html`<ul class="opts"><li><div class="ot"><b>${oti("checks")}Vários de uma vez</b><span>${ia ? `A IA ${verbWord}` : "Busca"} todos de uma vez, ou só os que faltam.</span></div>
        <div class="oa batch-two"><button type="button" class="btn" ${attrs(allItems)}>${ic("checks")}Todos</button><button type="button" class="btn" ${attrs(stillMissing)}>${ic(ia ? "spark" : "search")}Os que faltam</button></div></li></ul>`;
// o lote andando, igual nas abas: em que ponto está, a barra, o que o Parar guarda e o Parar
export const runningBatch = (st, msg, stop) => {
  const p = st.progress || {}, pct = p.total ? Math.round((p.feitos / p.total) * 100) : 0;
  return html`<div class="njob"><p aria-live="polite"><span class="spin"></span><span>${st.msg || msg}</span></p>
        <div class="program" role="progressbar" aria-label="Progresso" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><i style="width:${pct}%"></i></div>
        <p class="help">Se parar, o que já foi feito fica guardado.</p>
        <button type="button" class="btn sm" data-act="${stop}">${ic("close", "sm")}Parar</button></div>`;
};
const appsTxt = () => (appsOn() && pcOn() ? " e dos apps do celular e do computador" : appsOn() ? " e dos apps do celular" : pcOn() ? " e dos apps do computador" : "");
function researchNews() {
  return html`${researchNewsLists()}
    <section class="panel" id="p-news">
      <h2>${sectionIcon("spark")}Conferir novidades</h2>
      <p class="lead">A IA avisa de atualização, modelo novo, recall e fim de suporte dos seus eletrônicos${appsTxt()}.</p>
      ${batchHtml({ 'data-act': 'news-all', 'data-so': '', 'data-todos': '1' }, { 'data-act': 'news-all', 'data-so': '' }, "confere")}
      <div data-slot="news-job"></div>
    </section>
    <section class="panel" id="p-news-clear">
      <h2>${sectionIcon("trash")}Apagar pesquisas</h2>
      <ul class="opts"><li><div class="ot"><b>${oti("spark")}Novidades</b><span>As que a IA achou e o que ela escolheu conferir.</span></div>
        ${someApp() ? html`<div class="oa news-three"><button type="button" class="btn danger" data-act="news-clear" data-so="">${ic("trash")}Apagar todas</button>
          <button type="button" class="btn danger" data-act="news-clear" data-so="itens">${ic("trash")}Apagar as dos equipamentos</button><button type="button" class="btn danger" data-act="news-clear" data-so="apps">${ic("trash")}Apagar as dos apps</button></div>`
        : html`<div class="oa clear-one"><button type="button" class="btn danger" data-act="news-clear" data-so="">${ic("trash")}Apagar novidades</button></div>`}</li></ul>
    </section>`;
}
// Recursos: os eletrônicos (Novidades › Eletrônicos) e Buscar recursos
const researchRecList = () => html`
    <section class="panel" id="p-news-rec">
      <h2>${sectionIcon("sliders")}Eletrônicos</h2>
      <div data-slot="rec-list"><p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:50%"></div><div class="skel-bar" style="width:88%"></div></div></div>
    </section>`;
function researchFeatures() {
  return html`${researchRecList()}
    <section class="panel" id="p-rec">
      <h2>${sectionIcon("spark")}Buscar recursos</h2>
      <p class="lead">Funções, modos e conexões de cada eletrônico, pela página do fabricante.</p>
      ${batchHtml({ 'data-act': 'news-all', 'data-so': 'recursos', 'data-todos': '1' }, { 'data-act': 'news-all', 'data-so': 'recursos' }, "busca")}
      <div data-slot="news-job"></div>
    </section>
    ${clearHtml("p-rec-clear", "sliders", "Recursos", "De todos os eletrônicos.", "rec-clear", "Apagar recursos")}`;
}
// O cartão Apagar pesquisas de cada aba (chamava-se Limpar); o botão diz o que sai
function clearHtml(id, iconName, name, sub, act, labelText) {
  return html`<section class="panel" id="${id}">
      <h2>${sectionIcon("trash")}Apagar pesquisas</h2>
      <ul class="opts"><li><div class="ot"><b>${oti(iconName)}${name}</b><span>${sub}</span></div>
        <div class="oa clear-one"><button type="button" class="btn danger" data-act="${act}">${ic("trash")}${labelText}</button></div></li></ul>
    </section>`;
}
export async function clearResearch(which) {
  const rec = which === "recursos", market = which === "mercado";
  const ok = await confirmBox({ title: rec ? "Apagar os recursos?" : market ? "Apagar os preços de mercado?" : "Apagar os pareceres?", body: "O inventário não muda, e dá para buscar de novo.", ok: "Apagar", danger: true });
  if (!ok) return;
  try { await API.del(rec ? "api/recursos?todos=1" : market ? "api/mercado?todos=1" : "api/parecer?todos=1"); }
  catch (e) { fail(e); return; }
  // a busca ou a avaliação em andamento parou no servidor
  if (rec) { if (newsJob && (newsOv && newsOv.job ? newsOv.job.so : "recursos") === "recursos") { newsJob = null; clearTimeout(newsTimer); renderNewsJob(null); } IREC.st = null; loadRecAll(); }
  else if (market) { if (LMARKET.job) { widenBatch(LMARKET); renderBatch(LMARKET, null); } IMARKET.st = null; readBatch(LMARKET); }
  else { if (LPAR.job) { widenBatch(LPAR); renderBatch(LPAR, null); } IPAR.st = null; readBatch(LPAR); }
  toast(rec ? "Recursos apagados." : market ? "Preços de mercado apagados." : "Pareceres apagados.");
}
// O Limpar dos Recalls e dos Manuais (a mesma busca acha os dois); o link guardado na ficha fica: o Limpar de cada aba apaga só o dela (so: manual
// ou recall)
export async function clearManuals(so) {
  const man = so === "manual";
  const ok = await confirmBox({ title: man ? "Apagar os manuais?" : "Apagar os recalls?",
    body: man ? "O link guardado na ficha de cada item fica, e dá para buscar de novo." : "Dá para buscar de novo.", ok: "Apagar", danger: true });
  if (!ok) return;
  try { await API.del(`api/manual?todos=1&so=${so}`); }
  catch (e) { fail(e); return; }
  if (LMAN.job) { widenBatch(LMAN); renderBatch(LMAN, null); } // o lote parou no servidor
  IMAN.id = null; IMAN.st = null;
  readBatch(LMAN);
  toast(man ? "Manuais apagados." : "Recalls apagados.");
}
// Pareceres: os consumíveis, com a nota de cada um, e Avaliar consumíveis (os sem parecer, ou os escolhidos)
const researchPairList = () => html`
    <section class="panel" id="p-par-list">
      <h2>${sectionIcon("drop")}Consumíveis</h2>
      <div data-slot="par-list"><p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:48%"></div><div class="skel-bar" style="width:84%"></div></div></div>
    </section>`;
function researchOpinions() {
  return html`${researchPairList()}
    <section class="panel" id="p-par">
      <h2>${sectionIcon("star")}Avaliar consumíveis</h2>
      <p class="lead">Nota, pontos fortes e fracos, dicas e outras opções, pelas avaliações na internet.</p>
      ${batchHtml({ 'data-act': 'par-todos' }, { 'data-act': 'par-faltam' }, "avalia")}
      <div data-slot="par-job"></div>
    </section>
    ${clearHtml("p-par-clear", "star", "Pareceres", "De todos os consumíveis.", "par-clear", "Apagar pareceres")}`;
}
// Preços de mercado (venda de usados no Brasil): os itens das categorias fixas (Eletrônicos, Utilidades e Veículos)
const researchGroceryList = () => html`
    <section class="panel" id="p-merc-list">
      <h2>${sectionIcon("wallet")}Eletrônicos, utilidades e veículos</h2>
      <div data-slot="merc-list"><p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:54%"></div><div class="skel-bar" style="width:80%"></div></div></div>
    </section>`;
function researchMarket() {
  return html`${researchGroceryList()}
    <section class="panel" id="p-merc">
      <h2>${sectionIcon(serpGroceryOn() ? "search" : "spark")}Buscar preços de mercado</h2>
      <p class="lead">${marketOf()}${serpGroceryOn() ? " Cada item usa de 2 a 4 buscas do SerpApi." : ""}</p>
      ${batchHtml({ 'data-act': 'merc-todos' }, { 'data-act': 'merc-faltam' }, "busca", !serpGroceryOn())}
      <div data-slot="merc-job"></div>
    </section>
    ${clearHtml("p-merc-clear", "wallet", "Preços de mercado", "De todos os itens.", "merc-clear", "Apagar preços")}`;
}
// Recalls e Manuais (a busca com fonte): os itens com marca e modelo, Buscar e Limpar, como os Preços de mercado
const manListHtml = (id, iconName, slot, title) => html`
    <section class="panel" id="${id}">
      <h2>${sectionIcon(iconName)}${title}</h2>
      <div data-slot="${slot}"><p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:52%"></div><div class="skel-bar" style="width:84%"></div></div></div>
    </section>`;
const researchRecallList = () => manListHtml("p-recall-list", "alert", "recall-list", "Recalls dos itens");
const researchManualList = () => manListHtml("p-manual-list", "book", "manual-list", "Manuais dos itens");
const manSearchHtml = (id, title, lead) => html`
    <section class="panel" id="${id}">
      <h2>${sectionIcon("spark")}${title}</h2>
      <p class="lead">${lead}</p>
      ${batchHtml({ 'data-act': 'man-todos' }, { 'data-act': 'man-faltam' }, "busca")}
      <div data-slot="man-job"></div>
    </section>`;
const researchRecalls = () => html`${researchRecallList()}${manSearchHtml("p-recall", "Buscar recalls", "Avisos de recall no Brasil, com as fontes.")}
    ${clearHtml("p-recall-clear", "alert", "Recalls", "De todos os itens.", "recall-clear", "Apagar recalls")}`;
const researchManuals = () => html`${researchManualList()}${manSearchHtml("p-manual", "Buscar manuais", "O manual oficial de cada item, com as fontes.")}
    ${clearHtml("p-manual-clear", "book", "Manuais", "De todos os itens.", "man-clear", "Apagar manuais")}`;
export let newsOv = null, newsJob = null, newsTimer = null, newsNums = null;
export function setNewsTimer(v) { return (newsTimer = v); }
export function setNewsNums(v) { return (newsNums = v); }
export function setNewsJob(v) { return (newsJob = v); }
export function setNewsOv(v) { return (newsOv = v); }
