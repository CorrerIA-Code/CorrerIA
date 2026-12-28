/* Um cômodo, a zona e a lista dos cômodos. */
import { itemRow } from "../components/item-row.js";
import { buscaNada, campoBusca, procurar } from "../components/search-box.js";
import { linhaConta, selBarra, selDaTela } from "../components/selection.js";
import { CAT, CATS } from "../core/constants.js";
import { base, hashOf } from "../core/router.js";
import { D, roomFilter, tokens, vl, zonesOf, zonesOn } from "../core/state.js";
import { LS, corCat, esc, ic, int, moneyR, norm, pct, pctFmt, plural, pontoRoom, src } from "../helpers/format.js";
import { confQuando } from "./check-room.js";
import { agruparHtml, dobrarGrupos, grupoHtml } from "./goods.js";
import { SO_NOME, catalogarBtn, emptyMark, novoBtn } from "./home.js";
import { alca } from "./room-forms.js";
import { matches } from "./search.js";

// -- cômodo
// 1.226.0, IN-R05: a zona de um endereço (o nome como está ou sem os acentos); "" se o cômodo não tem mais
export const zonaDe = (id, nome) => { const zs = nome ? zonesOf(id) : []; return zs.find((z) => z === nome) || zs.find((z) => norm(z).trim() === norm(nome).trim()) || ""; };
export const zonaAqui = () => (base.name === "room" ? zonaDe(base.id, base.q && base.q.zona) : "");
// a tela de uma zona (o QR Code da etiqueta): o nome dela, o cômodo e só os itens dela
function viewZona(r, zona) {
  const list = (D.byRoom.get(r.id) || []).filter((i) => i.zone === zona), total = list.reduce((t, i) => t + vl(i), 0);
  return `
    <section class="rhead">
      <div class="rhead-top">
        <div class="rhead-name"><span class="mt lg">${esc(r.code)}</span>${pontoRoom(r.id)}<h1>${esc(zona)}</h1>
          <div class="stats"><span>${esc(r.name)}</span><span><b>${int(list.length)}</b> ${list.length === 1 ? "item" : "itens"}</span></div>
        </div>
        <div class="rhead-val"><div class="big">${moneyR(total)}</div><div class="small">${pctFmt(pct(total, D.roomTotals.get(r.id) || 0))} do cômodo</div></div>
      </div>
      <div class="rhead-acts"><a class="btn" href="#/c/${encodeURIComponent(r.id)}">${ic("rooms")}Ver o cômodo</a>
        <button type="button" class="btn" data-act="etiqueta" data-room="${esc(r.id)}" data-zona="${esc(zona)}">${ic("printer")}Imprimir etiqueta</button></div>
    </section>
    <div id="zones">${zonesHtml(r.id)}</div>`;
}
export function viewRoom(id, zona = "") {
  const r = D.roomById.get(id);
  if (!r) return `<div class="empty">${emptyMark()}<h2>Cômodo não encontrado</h2><p>Ele pode ter sido apagado ou renomeado.</p><div class="acts"><a class="btn" href="#/comodos">${ic("rooms")}Ver os cômodos</a></div></div>`;
  if (zona) return viewZona(r, zona);
  const list = D.byRoom.get(id) || [];
  const total = D.roomTotals.get(id) || 0;
  const photos = r.photos || [];
  const zones = new Set(list.map((i) => i.zone || "Sem zona"));
  return `
    <section class="rhead">
      <div class="rhead-top">
        <div class="rhead-name"><span class="mt lg">${esc(r.code)}</span>${pontoRoom(id)}<h1>${esc(r.name)}</h1>
          <div class="stats"><span><b>${int(list.length)}</b> ${list.length === 1 ? "item" : "itens"}</span>${zonesOn() ? `<span><b>${int(zones.size)}</b> ${zones.size === 1 ? "zona" : "zonas"}</span>` : ""}<span><b>${int(photos.length)}</b> ${photos.length === 1 ? "foto" : "fotos"}</span>${confQuando(id)}</div>
        </div>
        <div class="rhead-val"><div class="big">${moneyR(total)}</div><div class="small">${pctFmt(pct(total, D.houseTotal))} ${D.bensItems.length ? "da casa" : "do patrimônio"}</div></div>
      </div>
      ${/* O Editar cômodo é o lápis da linha do cômodo em Mais › Cômodos (a aba Cômodos no celular; a barra lateral no computador). O que se faz com o
   cômodo, em botões à vista */
    list.length ? `<div class="rhead-acts"><a class="btn" href="${hashOf({ name: "room", id, conferir: true })}">${ic("conferir")}Conferir</a>
        <button type="button" class="btn" data-act="etiqueta" data-room="${esc(id)}">${ic("printer")}Imprimir etiqueta</button></div>` : ""}
    </section>
    ${/* A busca, com o Abrir tudo e o Fechar tudo dos grupos à direita (sem a busca, no fim da linha fina), e logo embaixo o Agrupar por; as fotos do
   cômodo vêm depois */ ""}
    ${list.length > 6 ? `<div class="busca-linha">${procurar(`data-input="room-filter" data-room="${esc(id)}"`, "Procurar neste cômodo", roomFilter[id])}${dobrarGrupos("#zones")}</div>` : ""}
    ${list.length ? agruparHtml("comodo-agrupar", comodoOpcoes(), comodoComo(), "comodo-agrupar") : ""}
    <div class="strip" role="list" aria-label="Fotos do cômodo">
      ${photos.map((p, i) => {
      const n = (D.photoItems.get(p.file) || []).length;
      return `<div class="phi" role="listitem" aria-label="${esc(p.label || `Foto ${i + 1}`)}"><button type="button" class="ph" data-act="viewer-room" data-room="${esc(id)}" data-i="${i}" aria-label="${esc(p.label || `Foto ${i + 1}`)}">
          <img src="${esc(src(p.file))}" alt="" width="72" height="72" loading="lazy" decoding="async">${n ? `<span class="cnt">${plural(n, "item", "itens")}</span>` : ""}</button></div>`;
    }).join("")}
      <div class="phi" role="listitem"><button type="button" class="ph add" data-act="room-photo-add" data-room="${esc(id)}">${ic("plus")}Foto do cômodo</button></div>
    </div>
    <div id="zones">${zonesHtml(id)}</div>`;
}
export function zonesHtml(id) {
  const zona = zonaAqui(), todos = D.byRoom.get(id) || [], all = zona ? todos.filter((i) => i.zone === zona) : todos;
  if (!all.length) {
    return `<div class="empty">${emptyMark()}<h2>Nenhum item aqui ainda</h2><p>${SO_NOME}</p>
        <div class="acts">${novoBtn("item", id)}${catalogarBtn(id)}</div></div>`;
  }
  const toks = tokens((!zona && roomFilter[id]) || ""); // a tela de uma zona não tem a busca nem o Agrupar por
  const list = toks.length ? all.filter((it) => matches(it, toks)) : all;
  if (!list.length) return buscaNada("room-filter");
  // Agrupar por Zona (com as zonas ligadas), Categoria ou Nenhum; cada grupo com o ícone, o nome, quantos e o valor, que fecha pelo nome (o aparelho
  // lembra) 1.138.0: o Agrupar por saiu daqui para logo embaixo da busca (viewRoom), antes das fotos do cômodo
  const como = zona ? "" : comodoComo();
  // A linha da contagem (quantos e a soma, o Fechar tudo e o Selecionar, como nos Consumíveis); marcados, o Pôr à venda e o Alterar do Buscar (o
  // selEdit)
  const sel = selDaTela("room", all, id);
  const n = sel ? sel.size : 0;
  const topo = linhaConta(sel, sel && list.length && list.every((i) => sel.has(i.id)), `<span class="ssum-n">${plural(list.length, "item", "itens")} · <b>${moneyR(list.reduce((t, i) => t + vl(i), 0))}</b></span>${all.length > 6 ? "" : dobrarGrupos("#zones")}`);
  const pe = sel ? selBarra(n, plural(n, "item", "itens"), "sel-venda", "tag", "Pôr à venda") : "";
  const linhas = (its) => `<ul class="ilist">${its.map((it) => itemRow(it, { toks, mode: "room", ...(sel ? { pick: sel.has(it.id) } : { acoes: true }) })).join("")}</ul>`;
  // O Nenhum é um grupo só, Itens, que fecha, com o Abrir tudo
  if (!como) return `${topo}${grupoHtml("comodo-fechados", `${id}::${zona || "todos"}`, "Itens", "grid", `${plural(list.length, "item", "itens")}<b>${moneyR(list.reduce((s, i) => s + vl(i), 0))}</b>`, linhas(list))}${pe}`;
  const groups = new Map();
  for (const it of list) {
    const k = como === "zona" ? it.zone || "Sem zona" : CAT[it.cat] ? it.cat : "outros";
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(it);
  }
  const ordered = como === "zona"
    ? [...groups.entries()].sort((a, b) => Math.min(...a[1].map((i) => i.seq || 0)) - Math.min(...b[1].map((i) => i.seq || 0)))
    : CATS.map(([k]) => k).filter((k) => groups.has(k)).map((k) => [k, groups.get(k)]);
  return topo + ordered.map(([k, its]) => grupoHtml("comodo-fechados", `${id}:${como}:${k}`, como === "zona" ? k : CAT[k] || "Outros", como === "zona" ? "pin" : "grid",
    `${plural(its.length, "item", "itens")}<b>${moneyR(its.reduce((s, i) => s + vl(i), 0))}</b>`, linhas(its), "", como === "zona" ? "" : corCat(k))).join("") + pe;
}
const comodoOpcoes = () => [...(zonesOn() ? [["zona", "Zona", "pin"]] : []), ["cat", "Categoria", "grid"], ["", "Nenhum", "sort"]];
const comodoComo = () => { const k = LS.get("comodo-agrupar", null); const ops = comodoOpcoes(); return ops.some(([o]) => o === k) ? k : ops[0][0]; };

// -- cômodos (aba própria): lista para abrir cada cômodo. O Procurar no alto (o campoBusca, pelo nome e pelo código) e, em cada linha, o link do
// cômodo, o lápis (Editar cômodo) e a alça (arrastar e soltar grava a ordem); procurando, a alça some (o .buscando do aplicarBuscas)
function roomThumb(r) {
  const ps = r.photos || [];
  const p = ps.length ? ps[Math.min(Math.max(r.cover || 0, 0), ps.length - 1)] : null;
  return p ? `<img class="thumb" src="${esc(src(p.file))}" alt="" loading="lazy" decoding="async" width="56" height="56">` : `<span class="thumb">${ic("rooms")}</span>`;
}
export function viewRooms() {
  if (!D.rooms.length) {
    return `<div class="empty">${emptyMark()}<h2>Nenhum cômodo ainda</h2><p>Sala, cozinha, quarto: onde ficam os itens.</p>
        <div class="acts"><button type="button" class="btn nova" data-act="room-new">${ic("plus")}Novo cômodo</button></div></div>`;
  }
  const last = D.rooms.length - 1;
  const rows = D.rooms.map((r, i) => {
    const n = (D.byRoom.get(r.id) || []).length;
    const id = esc(r.id), name = esc(r.name);
    const body = `<span class="ib"><span class="nm">${pontoRoom(r.id)}${name}</span><span class="meta"><span class="mt soft">${esc(r.code)}</span><span class="rc">${plural(n, "item", "itens")}</span></span></span>`;
    // A alça (arrastar e soltar, `alca`/`arrastar`); o toque no resto da linha abre o cômodo
    return `<li data-ordem="${i}" data-id="${id}" data-busca="${esc(`${r.name} ${r.code}`)}"><div class="irow croom" data-room-row="${id}">
        <a class="croom-a" href="#/c/${encodeURIComponent(r.id)}">${roomThumb(r)}${body}<span class="iv"><span class="val">${moneyR(D.roomTotals.get(r.id) || 0)}</span></span></a>
        <span class="ra"><button type="button" class="btn sm icon" data-act="room-edit" data-room="${id}" aria-label="Editar cômodo" title="Editar cômodo">${ic("edit", "sm")}</button>${last > 0 ? alca("comodo", r.name) : ""}</span></div></li>`;
  }).join("");
  return `
    <div class="rooms-busca">${campoBusca("comodos", "Procurar cômodo")}</div>
    <section class="zone"><ul class="ilist rooms" data-resultados>${rows}</ul></section>`;
}

// -- dados e ajustes
const SW_TAG = "M8 0h20a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H8L0 13V7z";
export const SWATCH = `<svg viewBox="-5 -5 40 30" aria-hidden="true"><path class="sw-ring" d="${SW_TAG}"/><path class="sw-gap" d="${SW_TAG}"/><path class="sw-fill" d="${SW_TAG}M9.7 10a2.7 2.7 0 1 0-5.4 0a2.7 2.7 0 1 0 5.4 0z"/><path class="sw-check" d="m14.6 10.3 3.2 3.2 6.5-6.9"/></svg>`;
