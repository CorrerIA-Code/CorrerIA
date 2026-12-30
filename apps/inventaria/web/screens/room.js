/* Um cômodo, a zona e a lista dos cômodos. */
import { itemRow } from "../components/item-row.js";
import { nothingSearch, searchField, searchFor } from "../components/search-box.js";
import { accountRow, selBar, screenSel } from "../components/selection.js";
import { CAT, CATS } from "../core/constants.js";
import { base, hashOf } from "../core/router.js";
import { D, roomFilter, tokens, vl, zonesOf, zonesOn } from "../core/state.js";
import { catColor, roomPoint } from "../helpers/colors.js";
import { LS, ic, int, moneyR, norm, pct, pctFmt, plural, src } from "../helpers/format.js";
import { html, chunks, renderInto } from "../shared/lit.js";
import { confWhen } from "./check-room.js";
import { groupByHtml, foldGroups, groupMarkup } from "./goods.js";
import { NAME_ONLY, catalogBtn, emptyMark, newBtn } from "./home.js";
import { handle } from "./room-forms.js";
import { matches } from "./search.js";
import { touchTagButton } from "./touch-tag.js";

// -- cômodo. A zona de um endereço (o nome como está ou sem os acentos); "" se o cômodo não tem mais
export const zoneOf = (id, name) => { const zs = name ? zonesOf(id) : []; return zs.find((z) => z === name) || zs.find((z) => norm(z).trim() === norm(name).trim()) || ""; };
export const zoneHere = () => (base.name === "room" ? zoneOf(base.id, base.q && base.q.zona) : "");
// a tela de uma zona (o QR Code da etiqueta): o nome dela, o cômodo e só os itens dela
function viewZone(r, zone) {
  const list = (D.byRoom.get(r.id) || []).filter((i) => i.zone === zone), total = list.reduce((t, i) => t + vl(i), 0);
  return html`
    <section class="rhead">
      <div class="rhead-top">
        <div class="rhead-name"><span class="mt lg">${r.code}</span>${roomPoint(r.id)}<h1>${zone}</h1>
          <div class="stats"><span>${r.name}</span><span><b>${int(list.length)}</b> ${list.length === 1 ? "item" : "itens"}</span></div>
        </div>
        <div class="rhead-val"><div class="big">${moneyR(total)}</div><div class="small">${pctFmt(pct(total, D.roomTotals.get(r.id) || 0))} do cômodo</div></div>
      </div>
      <div class="rhead-acts"><a class="btn" href="#/c/${encodeURIComponent(r.id)}">${ic("rooms")}Ver o cômodo</a>
        <button type="button" class="btn" data-act="etiqueta" data-room="${r.id}" data-zona="${zone}">${ic("printer")}Imprimir etiqueta</button>${touchTagButton(r.id, zone)}</div>
    </section>
    <div id="zones" ${renderInto(zonesHtml(r.id))}></div>`;
}
export function viewRoom(id, zone = "") {
  const r = D.roomById.get(id);
  if (!r) return html`<div class="empty">${emptyMark()}<h2>Cômodo não encontrado</h2><p>Ele pode ter sido apagado ou renomeado.</p><div class="acts"><a class="btn" href="#/comodos">${ic("rooms")}Ver os cômodos</a></div></div>`;
  if (zone) return viewZone(r, zone);
  const list = D.byRoom.get(id) || [];
  const total = D.roomTotals.get(id) || 0;
  const photos = r.photos || [];
  const zones = new Set(list.map((i) => i.zone || "Sem zona"));
  return html`
    <section class="rhead">
      <div class="rhead-top">
        <div class="rhead-name"><span class="mt lg">${r.code}</span>${roomPoint(id)}<h1>${r.name}</h1>
          <div class="stats"><span><b>${int(list.length)}</b> ${list.length === 1 ? "item" : "itens"}</span>${zonesOn() ? html`<span><b>${int(zones.size)}</b> ${zones.size === 1 ? "zona" : "zonas"}</span>` : ""}<span><b>${int(photos.length)}</b> ${photos.length === 1 ? "foto" : "fotos"}</span>${confWhen(id)}</div>
        </div>
        <div class="rhead-val"><div class="big">${moneyR(total)}</div><div class="small">${pctFmt(pct(total, D.houseTotal))} ${D.bensItems.length ? "da casa" : "do patrimônio"}</div></div>
      </div>
      ${/* O Editar cômodo é o lápis da linha do cômodo em Mais › Cômodos (a aba Cômodos no celular; a barra lateral no computador). O que se faz com o
   cômodo, em botões à vista */
    list.length ? html`<div class="rhead-acts"><a class="btn" href="${hashOf({ name: "room", id, conferir: true })}">${ic("conferir")}Conferir</a>
        <button type="button" class="btn" data-act="etiqueta" data-room="${id}">${ic("printer")}Imprimir etiqueta</button>${touchTagButton(id)}</div>` : ""}
    </section>
    ${/* A busca, com o Abrir tudo e o Fechar tudo dos grupos à direita (sem a busca, no fim da linha fina), e logo embaixo o Agrupar por; as fotos do
   cômodo vêm depois */ ""}
    ${list.length > 6 ? html`<div class="search-line">${searchFor({ 'data-input': 'room-filter', 'data-room': id }, "Procurar neste cômodo", roomFilter[id])}${foldGroups("#zones")}</div>` : ""}
    ${list.length ? groupByHtml("comodo-agrupar", roomGroupOptions(), roomLike(), "comodo-agrupar") : ""}
    <div class="strip" role="list" aria-label="Fotos do cômodo">
      ${photos.map((p, i) => {
      const n = (D.photoItems.get(p.file) || []).length;
      const name = p.label || `Foto ${i + 1}`;
      return html`<div class="phi" role="listitem" aria-label="${name}"><button type="button" class="ph" data-act="viewer-room" data-room="${id}" data-i="${i}" aria-label="${n ? `${name}, ${plural(n, "item", "itens")}` : name}">
          <img src="${src(p.file)}" alt="" width="72" height="72" loading="lazy" decoding="async">${n ? html`<span class="cnt">${plural(n, "item", "itens")}</span>` : ""}</button></div>`;
    })}
      <div class="phi" role="listitem"><button type="button" class="ph add" data-act="room-photo-add" data-room="${id}">${ic("plus")}Foto do cômodo</button></div>
    </div>
    <div id="zones" ${renderInto(zonesHtml(id))}></div>`;
}
export function zonesHtml(id) {
  const zone = zoneHere(), allItems = D.byRoom.get(id) || [], all = zone ? allItems.filter((i) => i.zone === zone) : allItems;
  if (!all.length) {
    return html`<div class="empty">${emptyMark()}<h2>Nenhum item aqui ainda</h2><p>${NAME_ONLY}</p>
        <div class="acts">${newBtn("item", id)}${catalogBtn(id)}</div></div>`;
  }
  const toks = tokens((!zone && roomFilter[id]) || ""); // a tela de uma zona não tem a busca nem o Agrupar por
  const list = toks.length ? all.filter((it) => matches(it, toks)) : all;
  if (!list.length) return nothingSearch("room-filter");
  // Agrupar por Zona (com as zonas ligadas), Categoria ou Nenhum; cada grupo com o ícone, o nome, quantos e o valor, que fecha pelo nome (o
  // aparelho lembra). O Agrupar por saiu daqui para logo embaixo da busca (viewRoom), antes das fotos do cômodo
  const how = zone ? "" : roomLike();
  // A linha da contagem (quantos e a soma, o Fechar tudo e o Selecionar, como nos Consumíveis); marcados, o Pôr à venda e o Alterar do Buscar (o
  // selEdit)
  const sel = screenSel("room", all, id);
  const n = sel ? sel.size : 0;
  const top = accountRow(sel, sel && list.length && list.every((i) => sel.has(i.id)), html`<span class="ssum-n">${plural(list.length, "item", "itens")} · <b>${moneyR(list.reduce((t, i) => t + vl(i), 0))}</b></span>${all.length > 6 ? "" : foldGroups("#zones")}`);
  const foot = sel ? selBar(n, plural(n, "item", "itens"), "sel-venda", "tag", "Pôr à venda") : "";
  const rows = (its) => html`<ul class="ilist">${its.map((it) => itemRow(it, { toks, mode: "room", ...(sel ? { pick: sel.has(it.id) } : { acoes: true }) }))}</ul>`;
  // O Nenhum é um grupo só, Itens, que fecha, com o Abrir tudo
  if (!how) return chunks([top, groupMarkup("comodo-fechados", `${id}::${zone || "todos"}`, "Itens", "grid", html`${plural(list.length, "item", "itens")}<b>${moneyR(list.reduce((s, i) => s + vl(i), 0))}</b>`, rows(list)), foot]);
  const groups = new Map();
  for (const it of list) {
    const k = how === "zona" ? it.zone || "Sem zona" : CAT[it.cat] ? it.cat : "outros";
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(it);
  }
  const ordered = how === "zona"
    ? [...groups.entries()].sort((a, b) => Math.min(...a[1].map((i) => i.seq || 0)) - Math.min(...b[1].map((i) => i.seq || 0)))
    : CATS.map(([k]) => k).filter((k) => groups.has(k)).map((k) => [k, groups.get(k)]);
  return chunks([top, ordered.map(([k, its]) => groupMarkup("comodo-fechados", `${id}:${how}:${k}`, how === "zona" ? k : CAT[k] || "Outros", how === "zona" ? "pin" : "grid",
    html`${plural(its.length, "item", "itens")}<b>${moneyR(its.reduce((s, i) => s + vl(i), 0))}</b>`, rows(its), "", how === "zona" ? "" : catColor(k))), foot]);
}
const roomGroupOptions = () => [...(zonesOn() ? [["zona", "Zona", "pin"]] : []), ["cat", "Categoria", "grid"], ["", "Nenhum", "sort"]];
const roomLike = () => { const k = LS.get("comodo-agrupar", null); const ops = roomGroupOptions(); return ops.some(([o]) => o === k) ? k : ops[0][0]; };

// -- cômodos (aba própria): lista para abrir cada cômodo. O Procurar no alto (o searchField, pelo nome e pelo código) e, em cada linha, o link do
// cômodo, o lápis (Editar cômodo) e a alça (arrastar e soltar grava a ordem); procurando, a alça some (o .searching do applySearches)
function roomThumb(r) {
  const ps = r.photos || [];
  const p = ps.length ? ps[Math.min(Math.max(r.cover || 0, 0), ps.length - 1)] : null;
  return p ? html`<img class="thumb" src="${src(p.file)}" alt="" loading="lazy" decoding="async" width="56" height="56">` : html`<span class="thumb">${ic("rooms")}</span>`;
}
export function viewRooms() {
  if (!D.rooms.length) {
    return html`<div class="empty">${emptyMark()}<h2>Nenhum cômodo ainda</h2><p>Sala, cozinha, quarto: onde ficam os itens.</p>
        <div class="acts"><button type="button" class="btn new-button" data-act="room-new">${ic("plus")}Novo cômodo</button></div></div>`;
  }
  const last = D.rooms.length - 1;
  const rows = chunks(D.rooms.map((r, i) => {
    const n = (D.byRoom.get(r.id) || []).length;
    const id = r.id, name = r.name;
    const body = html`<span class="ib"><span class="nm">${roomPoint(r.id)}${name}</span><span class="meta"><span class="mt soft">${r.code}</span><span class="rc">${plural(n, "item", "itens")}</span></span></span>`;
    // A alça (arrastar e soltar, `alca`/`arrastar`); o toque no resto da linha abre o cômodo
    return html`<li data-ordem="${i}" data-id="${id}" data-busca="${`${r.name} ${r.code}`}"><div class="irow croom" data-room-row="${id}">
        <a class="croom-a" href="#/c/${encodeURIComponent(r.id)}">${roomThumb(r)}${body}<span class="iv"><span class="val">${moneyR(D.roomTotals.get(r.id) || 0)}</span></span></a>
        <span class="ra"><button type="button" class="btn sm icon" data-act="room-edit" data-room="${id}" aria-label="Editar cômodo" title="Editar cômodo">${ic("edit", "sm")}</button>${last > 0 ? handle("comodo", r.name) : ""}</span></div></li>`;
  }));
  return html`
    <div class="rooms-search">${searchField("comodos", "Procurar cômodo")}</div>
    <section class="zone"><ul class="ilist rooms" data-results>${rows}</ul></section>`;
}
