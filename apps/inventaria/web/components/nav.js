/* A barra lateral e a de baixo. */
import { amadosVer } from "../core/constants.js";
import { base, hashOf, inAppNavs, setInAppNavs } from "../core/router.js";
import { dobraLado } from "../core/shared-html.js";
import { D, S, TIPO, aiOn, bensOn, consOn, itensOn, mainTab, pesqNome } from "../core/state.js";
import { IN_MORE } from "../core/theme.js";
import { pontoRoom } from "../helpers/colors.js";
import { $, $$, APP_ICON, BRAND, PREVIEW, ic, int, numTxt } from "../helpers/format.js";
import { zonaAqui, zonaDe } from "../screens/room.js";
import { attrs, desenhar, emTexto, html, nothing, pedacos, valorVivo } from "../shared/lit.js";
import { CURTO, dicaLado, vestirLado } from "../shared/side-menu.js";
import { BUSCA_NADA, dobra, temTudo } from "./search-box.js";
import { voiceReady } from "./voice.js";

export function nav(hash) { setInAppNavs(inAppNavs + 1); location.hash = hash; }

// ------------------------------------------------------------------ moldura: lateral, topo, abas: o Procurar dos cômodos, sempre à vista, pelo
// nome, pelo código e pelos itens de dentro (sem acento nem maiúscula); filtra sem desenhar a barra de novo
export let SIDE_Q = "";
export function setSIDE_Q(v) { return (SIDE_Q = v); }
export function filtraSide() {
  const q = dobra(SIDE_Q);
  let n = 0;
  for (const a of $$("#side .side-rooms a.side-room")) {
    const ok = !q || temTudo(a.dataset.busca || "", q);
    a.hidden = !ok;
    n += ok ? 1 : 0;
  }
  const v = $("#side .side-vazio");
  if (v) v.hidden = !q || n > 0;
}
vestirLado();
export function renderSide() {
  const el = $("#side");
  const cur = base;
  const cr = (name) => (cur.name === name ? { 'aria-current': 'page' } : null);
  // Cada link leva o data-caminho do abanova.js (a rota sem o #), que abre a tela no painel do Home Assistant numa aba nova
  desenhar(html`
      <div class="side-alto"><a class="brand" href="#/" tabindex="-1" aria-label="InventarIA: ir para o Agora" title="Agora">${BRAND}${CURTO ? "" : html`<span class="brand-name">Inventar<span>IA</span></span>`}</a>${dobraLado()}</div>
      <nav class="nav" aria-label="Seções">
        <a href="#/" ${attrs(cr("home"))} ${attrs(dicaLado("Agora"))}>${ic("clock")}<span>Agora</span></a>
        <a href="#/buscar" ${attrs(cr("search"))} ${attrs(dicaLado("Buscar"))}>${ic("search")}<span>Buscar</span><kbd>/</kbd></a>
        ${Object.keys(TIPO).filter((k) => ({ itens: itensOn(), bens: bensOn(), cons: consOn() })[k]).map((k) => html`<a href="${TIPO[k][0]}" ${attrs(cr(k))} ${attrs(dicaLado(TIPO[k][2]))}>${ic(TIPO[k][1])}<span>${TIPO[k][2]}</span></a>`)}
        <a href="#/graficos" ${attrs(cr("charts"))} ${attrs(dicaLado("Gráficos"))}>${ic("bars")}<span>Gráficos</span></a>
        <a href="#/relatorio" ${attrs(cr("report"))} ${attrs(dicaLado("Relatório"))}>${ic("relatorio")}<span>Relatório</span></a>
        <a href="#/mais" aria-current=${inMore(cur.name) && cur.name !== "report" && cur.name !== "charts" && !(cur.name in TIPO) ? 'page' : nothing} ${attrs(dicaLado("Mais"))}>${ic("menu")}<span>Mais</span></a>
      </nav>
      ${itensOn() ? html`<div class="side-h"><h2>Cômodos</h2><span>${int(D.rooms.length)}</span></div>` : ""}
      ${itensOn() ? html`<label class="side-busca">${ic("search", "sm")}<input type="search" id="side-busca" placeholder="Procurar" aria-label="Procurar cômodo" autocomplete="off" enterkeyhint="search" .value=${valorVivo(SIDE_Q)}></label>` : ""}
      <div class="side-rooms" data-resultados ?hidden=${!itensOn()}>
        <p class="side-vazio" hidden>${BUSCA_NADA}</p>
        ${D.rooms.map((r) => html`<a class="side-room" data-resultado href="#/c/${encodeURIComponent(r.id)}" data-busca="${dobra(`${r.name} ${r.code} ${D.items.filter((it) => it.room === r.id).map((it) => it.name).join(" ")}`)}" aria-current=${cur.name === "room" && cur.id === r.id ? 'page' : nothing}>
          <span class="mt soft">${r.code}</span><span class="rn">${pontoRoom(r.id)}${r.name}</span><span class="rv">${numTxt(Math.round(D.roomTotals.get(r.id) || 0))}</span></a>`)}
        <button type="button" class="side-room" data-act="room-new">${ic("plus", "sm")}<span class="rn">Novo cômodo</span></button>
      </div>
      <apps-do-site></apps-do-site>
      <div class="side-foot">${PREVIEW ? "Prévia do app" : `Versão ${emTexto(S.version)}`}</div>`, el);
  el.querySelectorAll('a[href^="#/"]').forEach((a) => a.setAttribute("data-caminho", a.getAttribute("href").slice(1)));
  filtraSide();
}

export function viewTitle(r) {
  if (r.name === "room") return r.conferir ? "Conferir" : zonaDe(r.id, r.q && r.q.zona) || D.roomById.get(r.id)?.name || "Cômodo";
  return { home: "Agora", search: "Buscar", itens: "Itens", rooms: "Cômodos", report: "Relatório", menu: "Mais", bens: "Bens", cons: "Consumíveis", amados: "Gostos", vendas: "Vendas", charts: "Gráficos", news: pesqNome(), cats: "Categorias", data: "Configurações", about: "Sobre" }[r.name] || "InventarIA";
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
  const up = r.name === "room" ? (r.conferir ? [hashOf({ ...r, conferir: false }), D.roomById.get(r.id)?.name || "Cômodo"] : zonaAqui() ? [`#/c/${encodeURIComponent(r.id)}`, D.roomById.get(r.id).name] : ["#/comodos", "Cômodos"]) : inMore(r.name) && r.name !== "menu" ? ["#/mais", "Mais"] : null;
  // O Relatório com o título; e o ‹ Mais das telas que a barra lateral do computador abre (os tipos e o Relatório) só no celular (.na-lateral)
  const title = r.name === "room" && !r.conferir ? "" : viewTitle(r), icone = r.conferir ? "conferir" : r.name === "news" && !aiOn() ? "wallet" : PAGE_IC[r.name];
  const naLateral = up && (r.name === "report" || r.name === "charts" || r.name in TIPO);
  const aq = addAqui(r);
  // Sem a linha embaixo do título
  desenhar(html`
      <div class="mh-row">
        <p class="eyebrow"><a class="brand-word" href="#/" tabindex="-1" aria-label="InventarIA: ir para o Agora" title="Agora">${APP_ICON}Inventar<span>IA</span></a>${first ? html`<span class="hello"><span class="sep"> · </span>Olá, ${first}</span>` : ""}</p>
        <div class="top-acts">
        ${aiOn() ? html`<button type="button" class="chat-top" data-act="chat" aria-label="Conversar com a IA" title="Conversar">${ic("chat")}<span class="top-lbl">Conversar</span></button>` : ""}
        ${voiceReady() && itensOn() ? html`<button type="button" class="mic-top" data-act="voice" aria-label="Falar: adicionar itens falando" title="Falar">${ic("mic")}<span class="top-lbl">Falar</span></button>` : ""}
        ${/* O Adicionar do alto abre o menu Adicionar (que já traz Adicionar item, Catalogar itens com IA e Falar os itens), como o + da barra */ ""}
        <div class="top-actions">
          <button type="button" class="btn nova wide" data-act="${aq.act}" data-kind=${aq.kind || nothing} data-room=${aq.act === "add-menu" && r.name === "room" ? r.id : nothing} ${attrs(addRotulo(aq))}>${ic("plus")}Adicionar</button></div>
        </div>
      </div>
      ${up ? html`<a class="uplink${naLateral ? " na-lateral" : ""}" href="${up[0]}">${ic("back", "sm")}${up[1]}</a>` : ""}
      ${title ? html`<h1 class="page-title">${icone ? html`<span class="sec-ic" aria-hidden="true">${ic(icone)}</span>` : ""}${title}</h1>` : ""}
`, el);
  // a 3ª aba é a tela do tipo principal: Cômodos; sem os itens da casa, Bens (ou Consumíveis)
  const mt = mainTab(), tab3 = $('.tabbar [data-tab="rooms"]');
  if (tab3 && tab3.dataset.tipo !== mt) { tab3.dataset.tipo = mt; tab3.href = TIPO[mt][0]; desenhar(pedacos([ic(TIPO[mt][1]), TIPO[mt][2]]), tab3); }
  const cur = r.name === mt ? "rooms" : r.name === "rooms" || (r.name === "room" && mt !== "rooms") ? "data" : TAB_OF[r.name]; // Cômodos fora da aba fica no Mais
  $$(".tabbar [data-tab]").forEach((a) => {
    if (a.dataset.tab === cur) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  const add = $(".tabbar .tab-add");
  if (add) { add.setAttribute("aria-label", aq.coisa ? `Adicionar: ${aq.leitor}` : "Adicionar"); add.title = aq.coisa || "Adicionar"; }
}
// O botão laranja do alto diz sempre Adicionar, e o + da barra também; o que cada tela cria fica no aria-label («Adicionar: novo cômodo») e no title
// («Novo cômodo»), como o botaoAdicionar do CorrerIA. A ação é a de cada tela: em Categorias, uma categoria; em Cômodos, um cômodo; em Vendas, pôr à
// venda; em Amados e odiados, amar ou odiar uma marca ou um produto; nas outras, o menu Adicionar
function addAqui(r = base) {
  const so = (act, coisa, leitor = coisa.toLowerCase(), kind = "") => ({ act, coisa, leitor, kind });
  if (r.name === "cats") return so("cat-new", "Nova categoria", undefined, itensOn() || bensOn() ? "" : "consumiveis");
  if (r.name === "rooms" && itensOn()) return so("room-new", "Novo cômodo");
  if (r.name === "vendas") return so("venda-escolher", "Pôr à venda", "item à venda");
  if (r.name === "amados") return amadosVer() === "odiei" ? so("odiar-nova", "Odiar marca ou produto", "marca ou produto odiado")
    : so("amar-nova", "Amar marca ou produto", "marca ou produto amado"); // O Amar, o espelho do Odiar
  if (r.name === "bens") return so("add-menu", "Novo bem"); // nos Bens e nos Consumíveis, o menu abre direto o editor
  if (r.name === "cons") return so("add-menu", "Novo consumível");
  return { act: "add-menu", coisa: "", leitor: "", kind: "" };
}
const addRotulo = (aq) => (aq.coisa ? { 'aria-label': `Adicionar: ${emTexto(aq.leitor)}`, title: aq.coisa } : { 'aria-label': 'Adicionar', title: 'Adicionar' });
