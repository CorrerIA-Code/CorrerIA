/* As Vendas: pôr à venda e os aparelhos. */
import { API, didNotCome } from "../api/server.js";
import { dayPlus } from "../components/calendar.js";
import { storeFields, storeBy, openDialog, requestClose } from "../components/dialog.js";
import { saleOn } from "../components/fields.js";
import { dlgT, itemRow, oti } from "../components/item-row.js";
import { withUndo, unmarksAll, putItems } from "../components/save-items.js";
import { nothingSearch, searchField, fold, searchFor, hasAll } from "../components/search-box.js";
import { selBar } from "../components/selection.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { CAT, CATS } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { D, S, aiOn, assetsOn, attOn, shortDate, derive, goodsNoun, isArea, isAssets, isCons, itemsOn, removeItem, serpGroceryOn, setRev, upsertItem, vl } from "../core/state.js";
import { catColor, roomColor, roomPoint, roomPk } from "../helpers/colors.js";
import { $, $$, LS, ic, icTxt, int, money, moneyInput, numTxt, plural } from "../helpers/format.js";
import { attrs, draw, asText, html, live, chunks, valorVivo } from "../shared/lit.js";
import { onSale, groupByHtml, foldGroups, groupMarkup } from "./goods.js";
import { emptyMark } from "./home.js";
import { SEL, SEL_SCREEN, longList } from "./search.js";
import { TEXT } from "../shared/text-sizes.js";

export function saleHtml(it) {
  const s = it.sale, bt = (act, iconName, txt, cls = "") => html`<button type="button" class="btn${cls}" data-act="${act}" data-id="${it.id}">${ic(iconName)}${txt}</button>`;
  return html`<h3 class="inews-h">${ic("tag")}Venda</h3>
      ${s ? html`<p class="sale-l" data-slot="venda-l"><b>À venda</b>${s.price ? ` · pedindo ${asText(money(s.price))}` : ""}${s.note ? ` · ${asText(s.note)}` : ""}</p>` : ""}
      <div class="sale-b">${s ? chunks([bt("venda-vendido", "check", "Vendido", " primary"), bt("venda-por", "tag", "Alterar venda"), bt("venda-tirar", "close", "Tirar da venda")])
      : chunks([bt("venda-por", "tag", "Pôr à venda"), bt("venda-vendido", "check", "Vendido")])}</div>`;
}
export function viewSales() {
  const its = onSale().sort((a, b) => String((b.sale || {}).at || "").localeCompare(String((a.sale || {}).at || "")));
  const soldItems = (S.sold || []).toSorted((a, b) => String(b.soldAt || "").localeCompare(String(a.soldAt || "")) || String(b.soldTs || "").localeCompare(String(a.soldTs || "")));
  if (!its.length && !soldItems.length) {
    // Com a lista vazia, o Pôr à venda (o + também)
    return html`<div class="mscreen"><div class="empty">${emptyMark()}<h2>Nada à venda</h2><p>Escolha ${[itemsOn() && "um item da casa", assetsOn() && "um bem"].filter(Boolean).join(" ou ")}.</p>
        <div class="acts"><button type="button" class="btn" data-act="venda-escolher">${ic("tag")}Pôr à venda</button></div></div></div>`;
  }
  const [one, many] = goodsNoun(), how = itemsOn() ? LS.get("vendas-agrupar", "comodo") : ""; // só os bens: um grupo só
  const key = (it) => how === "cat" ? (isArea(it.room) ? "Bens" : CAT[it.cat] || "Outros") : how === "comodo" ? (D.roomById.get(it.room) || {}).name || "Outros" : "";
  const names = [...new Set(its.map(key))].sort((a, b) => a.localeCompare(b, "pt-BR"));
  const request = its.reduce((t, i) => t + (+(i.sale || {}).price || 0), 0);
  // O Selecionar da família, como nos Consumíveis: na linha da contagem (o Fechar tudo à esquerda dele) ou segurando o dedo numa linha; em cima o X,
  // quantos e o Todos; embaixo o Alterar (o selEditSale)
  const sel = SEL && SEL_SCREEN === "vendas" ? SEL : null;
  if (sel) { const ok = new Set(its.map((i) => i.id)); for (const id of [...sel]) if (!ok.has(id)) sel.delete(id); }
  const ns = sel ? sel.size : 0;
  const itemList = (ls) => html`<ul class="ilist">${ls.map((it) => itemRow(it, { mode: "venda", ...(sel ? { pick: sel.has(it.id) } : { acoes: true }) }))}</ul>`;
  const rowV = (v) => html`<li class="sale" data-vid="${v.id}"><div class="sold-t"><b>${v.name}</b>
        <span>${money(v.soldValue || 0)} · ${shortDate(v.soldAt)}${v.soldRoom ? ` · ${asText(v.soldRoom)}` : ""}${v.soldReceived ? " · no GerencIA" : ""}</span></div>
      <div class="sold-b"><button type="button" class="btn sm" data-act="vendido-desfazer" data-id="${v.id}">${ic("undo-2", "sm")}Desfazer</button>
        ${S.gerenciaRecebe && !v.soldReceived && +v.soldValue ? html`<button type="button" class="btn sm" data-act="vendido-receber" data-id="${v.id}">${ic("wallet", "sm")}Lançar no GerencIA</button>` : ""}
        ${saleOn() && String(v.soldAt || "") >= dayPlus(-30) ? html`<button type="button" class="btn sm" data-act="vendido-parar" data-id="${v.id}">${ic("ban", "sm")}Parar o resto</button>` : ""}
        ${attOn() ? html`<button type="button" class="btn sm" data-act="vendido-anexos" data-id="${v.id}">${ic("clip", "sm")}Anexos${(v.anexos || []).length ? ` (${int(v.anexos.length)})` : ""}</button>` : ""}
        <button type="button" class="btn sm danger" data-act="vendido-apagar" data-id="${v.id}">${ic("trash", "sm")}Apagar</button></div></li>`;
  return html`<div class="mscreen vendas">
      ${searchField("vendas", `Procurar ${one}`, foldGroups(".mscreen.vendas"))}
      ${its.length ? html`${itemsOn() ? groupByHtml("vendas-agrupar", [["comodo", "Cômodo", "rooms"], ["cat", "Categoria", "grid"], ["", "Nenhum", "sort"]], how, "vendas-agrupar") : ""}
        ${sel ? html`<div class="ssum sel"><button type="button" class="btn ghost icon sm" data-act="sel-end" aria-label="Cancelar seleção">${ic("close")}</button>
          <span class="sel-n">${ns ? plural(ns, "selecionado", "selecionados") : "Selecionar"}</span>
          <button type="button" class="btn ghost sm" data-act="sel-all">${ic("checks", "sm")}${ns && ns === its.length ? "Nenhum" : "Todos"}</button></div>`
      : html`<div class="ssum"><span class="ssum-n">${plural(its.length, `${one} à venda`, `${many} à venda`)}${request ? html` · <b>${money(request)}</b>` : ""}</span><button type="button" class="sel-go" data-act="sel-start">${ic("checks", "sm")}Selecionar</button></div>`}
        ${how ? names.map((n) => { const ls = its.filter((i) => key(i) === n); const ck = how === "cat" && (CATS.find(([, v]) => v === n) || [])[0]; return groupMarkup("vendas-fechados", n, n, isAssets(ls[0].room) ? "home" : how === "cat" ? "grid" : "rooms", plural(ls.length, "item", "itens"), itemList(ls), "", ck ? catColor(ck) : how === "comodo" ? roomColor(ls[0].room) : ""); }) : groupMarkup("vendas-fechados", "-", "À venda", "tag", plural(its.length, "item", "itens"), itemList(its))}
        ${sel ? selBar(ns, plural(ns, one, many), "sel-tirar-venda", "close", "Tirar da venda") : ""}`
      : html`<p class="muted sales-nothing">Nada à venda agora.</p>`}
      ${soldItems.length ? html`<details class="news-out sold" ?open=${live(!!(document.querySelector(".sold[open]")))}><summary>${ic("chev", "sm")}${oti("archive")}Vendidos (${int(soldItems.length)})</summary>
        <p class="sold-sum">${money(soldItems.reduce((t, v) => t + (+v.soldValue || 0), 0))} no total</p>${longList(soldItems, rowV, "sold-l")}</details>` : ""}
    </div>`;
}
// Pôr à venda por Mais › Vendas (o + da barra e o botão da lista vazia): os itens da casa e os bens que não estão à venda, com a busca no alto; o
// toque abre o preço pedido e a observação, como na ficha
export function openSaleChoose() {
  const its = D.items.concat(D.bensItems || []).filter((it, i, a) => !it.sale && !isCons(it.room) && a.findIndex((x) => x.id === it.id) === i)
    .sort((a, b) => a.name.localeCompare(b.name, "pt-BR"));
  if (!its.length) { toast(`Nenhum ${goodsNoun()[0]} para pôr à venda.`); return; }
  chooseItem("tag", "Pôr à venda", its, openSaleBy);
}
// A lista de itens com a busca no alto, para escolher um: o Pôr à venda e o Associar de um aparelho
function chooseItem(iconName, title, its, onChoose) {
  const where = (it) => [(D.roomById.get(it.room) || {}).name || "", vl(it) > 0 ? money(vl(it)) : ""].filter(Boolean).join(" · "); // O valor de hoje, como nas outras telas
  const entry = openDialog({
    cls: "modal", label: title,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT(iconName, title)}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b">${searchFor({ 'data-vq': '', 'data-input': 'venda-q' }, `Procurar ${goodsNoun()[0]}`)}
          ${nothingSearch("venda-q", { 'data-vq-nada': '', hidden: true })}
          <ul class="nlist sale-choice" data-results>${its.map((it) => html`<li data-t="${fold(`${it.name} ${where(it)}`)}"><button type="button" class="nrow" data-vid="${it.id}"><span class="nb"><b>${it.name}</b><span class="nm">${where(it)}</span></span>${ic("chev", "sm")}</button></li>`)}</ul></div></div>`,
  });
  const dlg = entry.dlg, inp = $("[data-vq]", dlg), nothingVal = $("[data-vq-nada]", dlg);
  const applyFilter = () => {
    const q = fold(inp.value);
    let someOne = false;
    $$(".sale-choice > li", dlg).forEach((li) => { const v = !q || hasAll(li.dataset.t, q); li.hidden = !v; if (v) someOne = true; });
    nothingVal.hidden = someOne;
  };
  inp.addEventListener("input", applyFilter);
  dlg.addEventListener("click", (e) => {
    if (e.target.closest("[data-x]")) { requestClose(entry, { force: true }); return; }
    const b = e.target.closest("[data-vid]"), it = b && D.itemById.get(b.dataset.vid);
    if (it) finalizeThen(entry, () => onChoose(it));
  });
}
/* os aparelhos que o Home Assistant conhece, por cômodo, nenhum marcado. Marcar e Adicionar cria um item de cada; o Associar liga o
   aparelho a um item que já existe; no fim, os que já estão no inventário, com o Desassociar */
export async function openDevices() {
  const title = "Aparelhos do Home Assistant", SEAL = new Set(), LIVING_ROOM = new Map(); // SALA: o cômodo escolhido para o de um cômodo que o inventário não tem
  let A = null, error = null, isGoing = false;
  const entry = openDialog({
    cls: "modal", label: title,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("plug", title)}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b"><div class="search-line">${searchFor({ 'data-apq': '', 'data-input': 'ap-q' }, "Procurar aparelho")}${foldGroups("^.dlg-b")}</div>
          ${nothingSearch("ap-q", { 'data-ap-nada': '', hidden: true })}<div data-slot="ap"></div></div>
        <div class="dlg-f"><button type="button" class="btn primary" data-ok disabled>${ic("plus")}Adicionar</button></div></div>`,
    guard: storeBy(() => SEAL.size > 0, () => add()),
  });
  const dlg = entry.dlg, q = $("[data-apq]", dlg), ok = $("[data-ok]", dlg), topEdge = $(".search-line", dlg), body = $('[data-slot="ap"]', dlg);
  const key = (a) => a.ids[0], brand = (a) => [a.marca, a.modelo].filter(Boolean).join(" · ");
  const roomOfSale = (a) => (D.roomById.has(a.comodo) ? a.comodo : LIVING_ROOM.get(a.area) ?? (a.area ? "+" : "")); // +: um cômodo novo com o nome de lá
  const itemOf = (a) => D.pat.find((it) => (it.ha || []).some((x) => a.ids.includes(x)));
  const search = (a, more = "") => fold([a.nome, a.marca, a.modelo, a.area, more].join(" "));
  const row = (a) => html`<li class="ai-li" data-t="${search(a)}"><button type="button" class="irow selr" data-ap="${key(a)}" aria-pressed="${SEAL.has(key(a))}"><span class="pk" aria-hidden="true">${ic("check", "sm")}</span>
      <span class="ib"><span class="nm">${a.nome}</span>${brand(a) ? html`<span class="meta"><span class="z">${brand(a)}</span></span>` : ""}</span></button>
      <div class="iacts"><button type="button" class="ai-b" data-ap-liga="${key(a)}" aria-label="Associar ${a.nome} a um item">${ic("link")}<span class="ai-t">Associar</span></button></div></li>`;
  const isEnabled = (a, it) => html`<li class="ai-li" data-t="${search(a, it.name)}"><div class="irow"><span class="ib"><span class="nm">${a.nome}</span>
      <span class="meta"><span class="z">${roomPoint(it.room)}${[it.name, (D.roomById.get(it.room) || {}).name].filter(Boolean).join(" · ")}</span></span></span></div>
      <div class="iacts"><button type="button" class="ai-b" data-ap-solta="${key(a)}" aria-label="Desassociar ${a.nome} de ${it.name}">${ic("close")}<span class="ai-t">Desassociar</span></button></div></li>`;
  const rooms = (area, as) => {
    if (!as.some((a) => SEAL.has(key(a))) || D.roomById.has(as[0].comodo)) return "";
    const v = roomOfSale(as[0]), bt = (id, cls, attr, ico, name) => html`<button type="button" class="pk${v === id ? " on" : ""}${cls}" data-ap-sala="${id}" data-area="${area}" aria-pressed="${v === id}" ${attrs(attr)}>${ico}<span>${name}</span></button>`;
    return html`<div class="field device-room" data-ap-comodo><span class="lbl">${oti("rooms")}Em qual cômodo?</span><div class="pick-grid" role="group" aria-label="Em qual cômodo?">${area ? bt("+", "", null, ic("plus", "sm"), `Criar ${area}`) : ""}${
      D.rooms.map((r) => { const p = roomPk(r.id); return bt(r.id, p.cls, p.attr, p.ico, r.name); })}</div></div>`;
  };
  function paint() {
    const newOnes = (A || []).filter((a) => !itemOf(a)), with_ = (A || []).filter(itemOf);
    for (const k of [...SEAL]) if (!newOnes.some((a) => key(a) === k)) SEAL.delete(k);
    topEdge.hidden = !A || !A.length;
    ok.disabled = isGoing || !SEAL.size;
    draw(isGoing ? html`<span class="spin"></span>Adicionando` : chunks([ic("plus"), SEAL.size ? `Adicionar ${plural(SEAL.size, "item", "itens")}` : "Adicionar"]), ok);
    const n = (l) => plural(l.length, "aparelho", "aparelhos");
    draw(error ? didNotCome(error, { 'data-ap-denovo': '' }) : !A ? html`<p class="muted"><span class="spin"></span> Lendo os aparelhos…</p>`
      : !A.length ? html`<p class="muted">O Home Assistant não tem nenhum aparelho.</p>`
      : chunks([[...new Set(newOnes.map((a) => a.area))].map((area) => { const as = newOnes.filter((a) => a.area === area);
        return groupMarkup("ap-fechados", `a:${area}`, area || "Sem cômodo no Home Assistant", "rooms", n(as), html`<ul class="ilist device-l">${as.map(row)}</ul>${rooms(area, as)}`); }), with_.length ? groupMarkup("ap-fechados", "com", "Já no inventário", "check", n(with_), html`<ul class="ilist device-l">${with_.map((a) => isEnabled(a, itemOf(a)))}</ul>`) : ""]), body);
    applyFilter();
  }
  function applyFilter() {
    const t = fold(q.value), shut = new Set(LS.get("ap-fechados", []));
    let someOne = !t;
    $$("section.zone", body).forEach((z) => {
      let v = 0;
      $$("li[data-t]", z).forEach((li) => { li.hidden = !!t && !hasAll(li.dataset.t, t); if (!li.hidden) v++; });
      z.hidden = !v;
      z.classList.toggle("folded", !t && shut.has(z.dataset.zk)); // com uma busca, o grupo fechado mostra o que achou
      if (v) someOne = true;
    });
    $("[data-ap-nada]", dlg).hidden = someOne;
  }
  async function read() {
    error = null; paint();
    try { A = (await API.get("api/aparelhos")).aparelhos || []; } catch (e) { error = e; }
    if (document.contains(dlg)) paint();
  }
  // grava num item o aparelho (e o que ele não tinha: a marca, o modelo e a pilha); o Desfazer volta o que era
  async function write(it, change) {
    const r = await API.put(`api/items/${encodeURIComponent(it.id)}`, change);
    setRev(r.rev); upsertItem(r.item); derive(); refreshAll();
    if (document.contains(dlg)) paint();
  }
  async function doChange(it, change, txt) {
    const was = { ha: it.ha || [], brand: it.brand || "", model: it.model || "", pilha: it.pilha || null };
    try { await write(it, change); toast(txt, { action: "Desfazer", onAction: () => write(it, was).catch(fail) }); } catch (e) { fail(e); }
  }
  const link = (a) => chooseItem("link", `Associar ${a.nome}`, D.pat.toSorted((x, y) => x.name.localeCompare(y.name, "pt-BR")), (it) => doChange(it, {
    ha: [...(it.ha || []), ...a.ids], ...(it.brand || it.model ? {} : { brand: a.marca, model: a.modelo }), ...(a.pilha && !it.pilha ? { pilha: a.pilha } : {}),
  }, `${a.nome} associado a ${it.name}`));
  async function add() {
    const as = (A || []).filter((a) => SEAL.has(key(a)));
    if (isGoing || !as.length) return;
    const missing = as.find((a) => !roomOfSale(a));
    if (missing) { toast(`Escolha o cômodo de ${missing.nome}.`, { error: true }); $(`[data-ap-sala][data-area="${CSS.escape(missing.area)}"]`, dlg)?.focus(); return; }
    isGoing = true; paint();
    const createdList = [], newOnes = [];
    const undoes = async () => {
      for (const it of newOnes) { setRev((await API.del(`api/items/${encodeURIComponent(it.id)}?desfazer=1`)).rev); removeItem(it.id); }
      for (const r of createdList) { const v = await API.del(`api/rooms/${encodeURIComponent(r.id)}`); setRev(v.rev); S.rooms = v.rooms; }
      derive(); refreshAll();
    };
    try {
      const livingRoom = new Map();
      for (const area of new Set(as.filter((a) => roomOfSale(a) === "+").map((a) => a.area))) {
        const r = await API.post("api/rooms", { name: area });
        setRev(r.rev); S.rooms = r.rooms; createdList.push(r.room); livingRoom.set(area, r.room.id);
      }
      const bodies = as.map((a) => ({ room: roomOfSale(a) === "+" ? livingRoom.get(a.area) : roomOfSale(a), name: a.nome, brand: a.marca, model: a.modelo, cat: CAT.eletronicos ? "eletronicos" : "outros",
        ha: a.ids, pilha: a.pilha, source: "aparelhos" }));
      for (let i = 0; i < bodies.length; i += 60) {
        const r = await API.post("api/items/batch", { items: bodies.slice(i, i + 60) });
        setRev(r.rev); r.items.forEach(upsertItem); newOnes.push(...r.items);
      }
    } catch (e) {
      isGoing = false;
      await undoes().catch(() => {}); // tudo ou nada
      fail(e);
      if (document.contains(dlg)) paint();
      return;
    }
    derive(); SEAL.clear();
    requestClose(entry, { force: true });
    refreshAll();
    toast(plural(newOnes.length, "item adicionado", "itens adicionados"), { action: "Desfazer", onAction: () => undoes().catch(fail) });
  }
  q.addEventListener("input", applyFilter);
  dlg.addEventListener("click", (e) => {
    const src = (k) => { const b = e.target.closest(`[data-${k}]`); return b && (A || []).find((a) => key(a) === b.getAttribute(`data-${k}`)); };
    const m = src("ap"), l = src("ap-liga"), s = src("ap-solta"), c = e.target.closest("[data-ap-sala]");
    if (e.target.closest("[data-x]")) requestClose(entry);
    else if (e.target.closest("[data-ap-denovo]")) read();
    else if (e.target.closest("[data-ok]")) add();
    else if (isGoing) return;
    else if (m) { if (!SEAL.delete(key(m))) SEAL.add(key(m)); paint(); $(`[data-ap="${CSS.escape(key(m))}"]`, dlg)?.focus({ preventScroll: true }); }
    else if (c) { LIVING_ROOM.set(c.dataset.area, c.dataset.apSala); paint(); $(`[data-ap-sala="${CSS.escape(c.dataset.apSala)}"][data-area="${CSS.escape(c.dataset.area)}"]`, dlg)?.focus({ preventScroll: true }); }
    else if (l) link(l);
    else if (s) { const it = itemOf(s); if (it) doChange(it, { ha: it.ha.filter((x) => !s.ids.includes(x)) }, `${s.nome} desassociado de ${it.name}`); }
  });
  await read();
}
// O Percentual sobre o valor (o de cada item, o de hoje com o Valor de hoje ligado) calcula o preço pedido; com vários itens (Buscar › Selecionar ›
// Pôr à venda), cada um pelo seu valor
export const PCTS = [-30, -20, -10, 10, 20, 30];
export const pctOf = (t) => {
  const m = /^\s*([+\-−–]?)\s*(\d{1,3}(?:[.,]\d{1,2})?)\s*%?\s*$/.exec(String(t || ""));
  if (!m) return null;
  const p = parseFloat(m[2].replace(",", ".")) * (m[1] && m[1] !== "+" ? -1 : 1);
  return p > -100 && p <= 500 ? p : null;
};
export const withPct = (v, p) => Math.round(v * (1 + p / 100) * 100) / 100;
export const pctLabel = (p) => `${p > 0 ? "+" : "−"}${numTxt(Math.abs(p))}%`;
export function openSaleBy(arg) {
  const its = (Array.isArray(arg) ? arg : [arg]).filter(Boolean);
  if (!its.length) return;
  const one = its.length === 1, it = its[0], s = one ? it.sale || {} : {}, edit = one && !!it.sale;
  const base = new Map(its.map((i) => [i.id, Math.round((vl(i) || 0) * 100) / 100]));
  const withAmount = its.filter((i) => base.get(i.id) > 0).length;
  const title = edit ? "À venda" : one ? "Pôr à venda" : `Pôr ${plural(its.length, ...goodsNoun())} à venda`;
  const pctField = withAmount ? html`<div class="field" data-f="pct"><span class="lbl" id="sale-price-pct-l">Percentual sobre o valor</span>
            <p class="help">${one ? `O valor do ${goodsNoun()[0]}: ${asText(money(base.get(it.id)))}.` : `Sobre o valor de cada um.${withAmount < its.length ? ` ${plural(its.length - withAmount, `${goodsNoun()[0]} sem valor fica`, `${goodsNoun()[1]} sem valor ficam`)} sem preço.` : ""}`}</p>
            <div class="chips sale-price-pcts" role="radiogroup" aria-labelledby="sale-price-pct-l">${PCTS.map((p) => html`<label class="chip"><input type="radio" name="vp-pct" value="${p}">${icTxt("tag", pctLabel(p))}</label>`)}</div>
            <div class="sale-price-other"><input id="sale-price-pct" class="input" ?data-no-cursor=${one} name="pct" inputmode="text" placeholder="Outro: -15 ou 15" autocomplete="off" aria-label="Outro percentual"><span aria-hidden="true">%</span></div></div>` : "";
  const canGrocery = one && (aiOn() || serpGroceryOn());
  let marketJob = null, marketTimer = null, marketGen = 0;
  const entry = openDialog({
    cls: "modal narrow", label: title,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("tag", title)}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-vp><div class="form">
          ${pctField}
          ${"" /* O preço pedido começa no valor (a base do percentual, o de hoje com o Valor de hoje ligado); À venda (editar) mostra o gravado; sem valor, vazio */}
          ${one ? html`<div class="field"><label for="sale-price-value">Preço de venda</label><div class="money"><input id="sale-price-value" class="input" name="preco" inputmode="decimal" .value=${valorVivo(moneyInput(edit ? s.price : base.get(it.id)))} placeholder="Opcional" autocomplete="off"></div>${canGrocery ? html`<div class="sale-price-market" data-vp-merc></div>` : ""}</div>`
          : html`<ul class="sale-price-list" data-vp-lista></ul>`}
          <div class="field"><label for="vp-nota">Observação</label><textarea id="vp-nota" class="input grow" rows="1" name="nota" maxlength="${TEXT}" placeholder="Opcional" autocomplete="off" .value=${valorVivo(s.note || "")}></textarea></div>
          <div class="formerr" data-err hidden></div>
        </div></form>
        <div class="dlg-f"><button class="btn primary" data-ok>${ic("check")}${edit ? "Salvar" : "Pôr à venda"}</button></div></div>`,
    onClose: () => { marketGen++; clearTimeout(marketTimer); if (marketJob) API.del(`api/mercado/${marketJob}`).catch(() => {}); marketJob = null; },
  });
  const form = $("[data-vp]", entry.dlg), err = $("[data-err]", entry.dlg);
  const marketSlot = $("[data-vp-merc]", entry.dlg);
  const renderVpGrocery = (m) => {
    if (!marketSlot) return;
    if (m && m.preco_medio) {
      const band = m.preco_min && m.preco_max && m.preco_min !== m.preco_max ? ` (entre ${money(m.preco_min)} e ${money(m.preco_max)})` : "";
      draw(html`<p class="help">Preço de mercado: <b>${money(m.preco_medio)}</b>${band}.</p>
          <div class="sale-price-market-bts"><button type="button" class="btn" data-vp-usar="${m.preco_medio}">${ic("check")}Usar este preço</button>
            <button type="button" class="btn" data-vp-buscar>${ic("refresh")}Buscar de novo</button></div>`, marketSlot);
    } else {
      draw(html`<div class="sale-price-market-bts"><button type="button" class="btn" data-vp-buscar>${ic("search")}Buscar preço de mercado</button></div>`, marketSlot);
    }
  };
  const groceryVpError = (txt) => { draw(html`<p class="formerr">${txt}</p><div class="sec-action"><button type="button" class="btn" data-vp-buscar>${ic("search")}Buscar preço de mercado</button></div>`, marketSlot); }; // com o Buscar, para tentar de novo
  const searchVpMarket = async () => {
    if (!marketSlot) return;
    const my = ++marketGen;
    clearTimeout(marketTimer);
    if (marketJob) { API.del(`api/mercado/${marketJob}`).catch(() => {}); marketJob = null; }
    draw(html`<p class="help">Pesquisando preço de mercado…</p>`, marketSlot);
    try { marketJob = (await API.post("api/mercado", { item: it.id })).id; }
    catch (e) { if (my === marketGen) groceryVpError(e.message); return; }
    const poll = async () => {
      if (my !== marketGen) return;
      let st;
      try { st = await API.get(`api/mercado/${marketJob}`); }
      catch (e) { if (my === marketGen) groceryVpError(e.message); return; }
      if (my !== marketGen) return;
      if (st.stage === "busy") { marketTimer = setTimeout(poll, 1000); return; }
      API.del(`api/mercado/${marketJob}`).catch(() => {}); marketJob = null;
      if (st.stage === "error") { groceryVpError(st.msg || "Não consegui pesquisar."); return; }
      renderVpGrocery(st.mercado || {});
    };
    poll();
  };
  if (marketSlot) {
    renderVpGrocery(null);
    API.get(`api/mercado?item=${encodeURIComponent(it.id)}`).then((r) => { if (document.contains(entry.dlg) && r && r.preco_medio) renderVpGrocery(r); }).catch(() => {});
    marketSlot.addEventListener("click", (e) => {
      const use = e.target.closest("[data-vp-usar]");
      if (use) {
        form.preco.value = moneyInput(+use.dataset.vpUsar);
        $$('input[name="vp-pct"]', entry.dlg).forEach((r) => (r.checked = false));
        if (form.pct) form.pct.value = "";
        return;
      }
      if (e.target.closest("[data-vp-buscar]")) searchVpMarket();
    });
  }
  const pct = () => { const r = $('input[name="vp-pct"]:checked', entry.dlg); return r ? +r.value : form.pct ? pctOf(form.pct.value) : null; };
  const itemList = () => {
    const ul = $("[data-vp-lista]", entry.dlg);
    if (!ul) return;
    const p = pct();
    draw(chunks(its.map((i) => {
      const b = base.get(i.id), price = p != null && b > 0 ? withPct(b, p) : (i.sale || {}).price || 0;
      return html`<li><span class="sale-price-n">${i.name}</span><span class="sale-price-v">${price ? money(price) : "Sem preço"}</span></li>`;
    })), ul);
  };
  const applyPct = () => {
    const p = pct();
    if (one && p != null && base.get(it.id) > 0) form.preco.value = moneyInput(withPct(base.get(it.id), p));
    itemList();
  };
  itemList();
  entry.dlg.addEventListener("change", (e) => {
    if (e.target.name === "vp-pct") { if (form.pct) form.pct.value = ""; applyPct(); }
  });
  entry.dlg.addEventListener("input", (e) => {
    if (e.target === form.pct) { $$('input[name="vp-pct"]', entry.dlg).forEach((r) => (r.checked = false)); if (pctOf(form.pct.value) != null) applyPct(); else itemList(); }
    else if (one && e.target === form.preco) { $$('input[name="vp-pct"]', entry.dlg).forEach((r) => (r.checked = false)); if (form.pct) form.pct.value = ""; } // o preço escrito à mão vale
  });
  const go = async () => {
    if (form.pct && form.pct.value.trim() && pctOf(form.pct.value) == null) { err.hidden = false; err.textContent = "Percentual: um número de -99 a 500, como -20 ou 20."; return; }
    const note = form.nota.value.trim();
    try {
      if (one) {
        const res = await API.put(`api/items/${encodeURIComponent(it.id)}`, { sale: { price: form.preco.value.trim(), note: note }, _base: it.updatedAt });
        setRev(res.rev); upsertItem(res.item); derive();
        finalizeThen(entry, () => { refreshAll(); toast(edit ? "Venda salva" : "À venda"); });
        return;
      }
      const p = pct();
      const todo = its.map((i) => ({ id: i.id, sale: { ...(p != null && base.get(i.id) > 0 ? { price: withPct(base.get(i.id), p) } : {}), ...(note ? { note: note } : {}) } }));
      const before = its.map((i) => ({ id: i.id, sale: i.sale || false }));
      const done = await putItems(todo);
      unmarksAll();
      finalizeThen(entry, () => { refreshAll(); withUndo(`${plural(done.length, ...goodsNoun())} à venda`, before); });
    } catch (e) { err.hidden = false; err.textContent = e.message; }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); go(); });
  // O formulário tem dois campos de texto e o botão fora dele, então o navegador não envia sozinho; o Enter num campo de uma linha (o Preço pedido,
  // o Outro percentual) salva
  form.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.isComposing && e.target.matches("input:not([type=radio]):not([type=checkbox])")) { e.preventDefault(); go(); } });
  storeFields(entry); // «Salvar as mudanças?»
  entry.dlg.addEventListener("click", (e) => { if (e.target.closest("[data-x]")) requestClose(entry); if (e.target.closest("[data-ok]")) go(); });
}
