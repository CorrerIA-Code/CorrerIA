/* A barra lateral e a de baixo. */
import { viewLovedOnes } from "../core/constants.js";
import { base, hashOf, inAppNavs, setInAppNavs } from "../core/router.js";
import { D, S, KIND, aiOn, assetsOn, consOn, goodsNoun, itemsOn, mainTab, researchName } from "../core/state.js";
import { IN_MORE } from "../core/theme.js";
import { roomPoint } from "../helpers/colors.js";
import { $, $$, APP_ICON, BRAND, PREVIEW, ic, int, numTxt } from "../helpers/format.js";
import { zoneHere, zoneOf } from "../screens/room.js";
import { attrs, draw, asText, html, nothing, chunks, valorVivo } from "../shared/lit.js";
import { SHORT, sideHint, foldsSide, putOnSide } from "../shared/side-menu.js";
import { SEARCH_NOTHING, fold, hasAll } from "./search-box.js";
import { voiceReady } from "./voice.js";

export function nav(hash) { setInAppNavs(inAppNavs + 1); location.hash = hash; }

// ------------------------------------------------------------------ moldura: lateral, topo, abas: o Procurar dos cômodos, sempre à vista, pelo
// nome, pelo código e pelos itens de dentro (sem acento nem maiúscula); filtra sem desenhar a barra de novo
export let SIDE_Q = "";
export function setSIDE_Q(v) { return (SIDE_Q = v); }
export function applySideFilter() {
  const q = fold(SIDE_Q);
  let n = 0;
  for (const a of $$("#side .side-rooms a.side-room")) {
    const ok = !q || hasAll(a.dataset.busca || "", q);
    a.hidden = !ok;
    n += ok ? 1 : 0;
  }
  const v = $("#side .side-empty");
  if (v) v.hidden = !q || n > 0;
}
putOnSide();
export function renderSide() {
  const el = $("#side");
  const cur = base;
  const cr = (name) => (cur.name === name ? { 'aria-current': 'page' } : null);
  // Cada link leva o data-caminho do new-tab.js (a rota sem o #), que abre a tela no painel do Home Assistant numa aba nova
  draw(html`
      <div class="side-upper"><a class="brand" href="#/" tabindex="-1" aria-label="InventarIA: ir para o Agora" title="Agora">${BRAND}${SHORT ? "" : html`<span class="brand-name">Inventar<span>IA</span></span>`}</a>${foldsSide()}</div>
      <nav class="nav" aria-label="Seções">
        <a href="#/" ${attrs(cr("home"))} ${attrs(sideHint("Agora"))}>${ic("clock")}<span>Agora</span></a>
        <a href="#/buscar" ${attrs(cr("search"))} ${attrs(sideHint("Buscar"))}>${ic("search")}<span>Buscar</span><kbd>/</kbd></a>
        ${Object.keys(KIND).filter((k) => ({ itens: itemsOn(), bens: assetsOn(), cons: consOn() })[k]).map((k) => html`<a href="${KIND[k][0]}" ${attrs(cr(k))} ${attrs(sideHint(KIND[k][2]))}>${ic(KIND[k][1])}<span>${KIND[k][2]}</span></a>`)}
        <a href="#/graficos" ${attrs(cr("charts"))} ${attrs(sideHint("Gráficos"))}>${ic("bars")}<span>Gráficos</span></a>
        <a href="#/relatorio" ${attrs(cr("report"))} ${attrs(sideHint("Relatório"))}>${ic("relatorio")}<span>Relatório</span></a>
        <a href="#/mais" aria-current=${inMore(cur.name) && cur.name !== "report" && cur.name !== "charts" && !(cur.name in KIND) ? 'page' : nothing} ${attrs(sideHint("Mais"))}>${ic("menu")}<span>Mais</span></a>
      </nav>
      ${itemsOn() ? html`<div class="side-h"><h2>Cômodos</h2><span>${int(D.rooms.length)}</span></div>` : ""}
      ${itemsOn() ? html`<label class="side-search">${ic("search", "sm")}<input type="search" id="side-search" placeholder="Procurar" aria-label="Procurar cômodo" autocomplete="off" enterkeyhint="search" .value=${valorVivo(SIDE_Q)}></label>` : ""}
      <div class="side-rooms" data-results ?hidden=${!itemsOn()}>
        <p class="side-empty" hidden>${SEARCH_NOTHING}</p>
        ${D.rooms.map((r) => html`<a class="side-room" data-resultado href="#/c/${encodeURIComponent(r.id)}" data-busca="${fold(`${r.name} ${r.code} ${D.items.filter((it) => it.room === r.id).map((it) => it.name).join(" ")}`)}" aria-current=${cur.name === "room" && cur.id === r.id ? 'page' : nothing}>
          <span class="mt soft">${r.code}</span><span class="rn">${roomPoint(r.id)}${r.name}</span><span class="rv">${numTxt(Math.round(D.roomTotals.get(r.id) || 0))}</span></a>`)}
        <button type="button" class="side-room" data-act="room-new">${ic("plus", "sm")}<span class="rn">Novo cômodo</span></button>
      </div>
      <apps-do-site></apps-do-site>
      <div class="side-foot">${PREVIEW ? "Prévia do InventarIA" : `Versão ${asText(S.version)}`}</div>`, el);
  el.querySelectorAll('a[href^="#/"]').forEach((a) => a.setAttribute("data-caminho", a.getAttribute("href").slice(1)));
  applySideFilter();
}

export function viewTitle(r) {
  if (r.name === "room") return r.conferir ? "Conferir" : zoneOf(r.id, r.q && r.q.zona) || D.roomById.get(r.id)?.name || "Cômodo";
  return { home: "Agora", search: "Buscar", itens: "Itens", rooms: "Cômodos", report: "Relatório", menu: "Mais", bens: "Bens", cons: "Consumíveis", amados: "Gostos", vendas: "Vendas", charts: "Gráficos", news: researchName(), cats: "Categorias", data: "Configurações", about: "Sobre" }[r.name] || "InventarIA";
}
// Topo de cada tela, igual nos apps da família (EconomIA, ResolvIA): nome do app com "IA" na cor do app, saudação ao usuário do Home Assistant e o
// título grande da tela. O título de cada tela com o ícone (o mesmo da linha do Mais ou da aba de baixo), como as seções
const PAGE_IC = { home: "clock", search: "search", itens: "package", rooms: "rooms", menu: "more", bens: "home", cons: "drop", amados: "heart", vendas: "tag", charts: "bars", news: "spark", cats: "grid", data: "gear", about: "info", report: "relatorio" };
const TAB_OF = { home: "home", search: "search", itens: "data", rooms: "rooms", room: "rooms", menu: "data", bens: "data", cons: "data", amados: "data", vendas: "data", charts: "data", news: "data", cats: "data", data: "data", report: "data", about: "data" };
export const inMore = (name) => IN_MORE.includes(name) && name !== mainTab(); // a tela do tipo que está na aba não fica embaixo do Mais
export function renderTop() {
  const el = $("#topbar");
  const r = base;
  const first = (S.user || "").trim().split(/\s+/)[0];
  const up = r.name === "room" ? (r.conferir ? [hashOf({ ...r, conferir: false }), D.roomById.get(r.id)?.name || "Cômodo"] : zoneHere() ? [`#/c/${encodeURIComponent(r.id)}`, D.roomById.get(r.id).name] : ["#/comodos", "Cômodos"]) : inMore(r.name) && r.name !== "menu" ? ["#/mais", "Mais"] : null;
  // O Relatório com o título; e o ‹ Mais das telas que a barra lateral do computador abre (os tipos e o Relatório) só no celular (.in-side)
  const title = r.name === "room" && !r.conferir ? "" : viewTitle(r), iconName = r.conferir ? "conferir" : r.name === "news" && !aiOn() ? "wallet" : PAGE_IC[r.name];
  const inSidebar = up && (r.name === "report" || r.name === "charts" || r.name in KIND);
  const aq = addHere(r);
  // Sem a linha embaixo do título
  draw(html`
      <div class="mh-row">
        <p class="eyebrow"><a class="brand-word" href="#/" tabindex="-1" aria-label="InventarIA: ir para o Agora" title="Agora">${APP_ICON}Inventar<span>IA</span></a>${first ? html`<span class="hello"><span class="sep"> · </span>Olá, ${first}</span>` : ""}</p>
        <div class="top-acts">
        ${aiOn() ? html`<button type="button" class="chat-top" data-act="chat" aria-label="Conversar com a IA" title="Conversar">${ic("chat")}<span class="top-lbl">Conversar</span></button>` : ""}
        ${voiceReady() && itemsOn() ? html`<button type="button" class="mic-top" data-act="voice" aria-label="Falar: adicionar itens falando" title="Falar">${ic("mic")}<span class="top-lbl">Falar</span></button>` : ""}
        ${/* O Adicionar do alto abre o menu Adicionar (que já traz Adicionar item, Catalogar itens com IA e Falar os itens), como o + da barra */ ""}
        <div class="top-actions">
          <button type="button" class="btn new-button wide" data-act="${aq.act}" data-kind=${aq.kind || nothing} data-room=${aq.act === "add-menu" && r.name === "room" ? r.id : nothing} ${attrs(addLabel(aq))}>${ic("plus")}Adicionar</button></div>
        </div>
      </div>
      ${up ? html`<a class="uplink${inSidebar ? " in-side" : ""}" href="${up[0]}">${ic("back", "sm")}${up[1]}</a>` : ""}
      ${title ? html`<h1 class="page-title">${iconName ? html`<span class="sec-ic" aria-hidden="true">${ic(iconName)}</span>` : ""}${title}</h1>` : ""}
`, el);
  // a 3ª aba é a tela do tipo principal: Cômodos; sem os itens da casa, Bens (ou Consumíveis)
  const mt = mainTab(), tab3 = $('.tabbar [data-tab="rooms"]');
  if (tab3 && tab3.dataset.tipo !== mt) { tab3.dataset.tipo = mt; tab3.href = KIND[mt][0]; draw(chunks([ic(KIND[mt][1]), KIND[mt][2]]), tab3); }
  const cur = r.name === mt ? "rooms" : r.name === "rooms" || (r.name === "room" && mt !== "rooms") ? "data" : TAB_OF[r.name]; // Cômodos fora da aba fica no Mais
  $$(".tabbar [data-tab]").forEach((a) => {
    if (a.dataset.tab === cur) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  const add = $(".tabbar .tab-add");
  if (add) { add.setAttribute("aria-label", aq.coisa ? `Adicionar: ${aq.leitor}` : "Adicionar"); add.title = aq.coisa || "Adicionar"; }
}
// O botão laranja do alto diz sempre Adicionar, e o + da barra também; o que cada tela cria fica no aria-label («Adicionar: novo cômodo») e no title
// («Novo cômodo»), como o addButton do CorrerIA. A ação é a de cada tela: em Categorias, uma categoria; em Cômodos, um cômodo; em Vendas, pôr à
// venda; em Amados e odiados, amar ou odiar uma marca ou um produto; nas outras, o menu Adicionar
function addHere(r = base) {
  const so = (act, thing, reader = thing.toLowerCase(), kind = "") => ({ act, coisa: thing, leitor: reader, kind });
  if (r.name === "cats") return so("cat-new", "Nova categoria", undefined, itemsOn() || assetsOn() ? "" : "consumiveis");
  if (r.name === "rooms" && itemsOn()) return so("room-new", "Novo cômodo");
  if (r.name === "vendas") return so("venda-escolher", "Pôr à venda", `${goodsNoun()[0]} à venda`);
  if (r.name === "amados") return viewLovedOnes() === "odiei" ? so("odiar-nova", "Odiar marca ou produto", "marca ou produto odiado")
    : so("amar-nova", "Amar marca ou produto", "marca ou produto amado"); // O Amar, o espelho do Odiar
  if (r.name === "bens") return so("add-menu", "Novo bem"); // nos Bens e nos Consumíveis, o menu abre direto o editor
  if (r.name === "cons") return so("add-menu", "Novo consumível");
  return { act: "add-menu", coisa: "", leitor: "", kind: "" };
}
const addLabel = (aq) => (aq.coisa ? { 'aria-label': `Adicionar: ${asText(aq.leitor)}`, title: aq.coisa } : { 'aria-label': 'Adicionar', title: 'Adicionar' });
