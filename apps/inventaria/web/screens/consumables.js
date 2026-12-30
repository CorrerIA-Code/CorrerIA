/* Os Consumíveis. */
import { itemRow, oti } from "../components/item-row.js";
import { searchField } from "../components/search-box.js";
import { accountRow, selBar, screenSel } from "../components/selection.js";
import { CCAT, CCATS, DUE, consFilter, consFiltersHtml, finalDate, byExpiry, dueGroup, dueOn } from "../core/constants.js";
import { D, consRoomOn, consId, usedAt } from "../core/state.js";
import { catColor, roomColor } from "../helpers/colors.js";
import { LS, ic, int, plural } from "../helpers/format.js";
import { html, live } from "../shared/lit.js";
import { groupByHtml, foldGroups, groupMarkup } from "./goods.js";
import { CONS_SENTENCE, emptyMark } from "./home.js";

// -- Consumíveis (Mais > Consumíveis): o que se gasta e se compra de novo, por categoria, com a quantidade. Os consumíveis arquivados, no
// fim, recolhidos
function archivedHtml() {
  if (!D.arqItems.length) return "";
  const its = D.arqItems.toSorted((a, b) => a.name.localeCompare(b.name, "pt-BR"));
  return html`<details class="news-out archived" ?open=${live(!!(document.querySelector(".archived[open]")))}><summary>${ic("chev", "sm")}${oti("archive")}Arquivados (${int(its.length)})</summary>
      <ul class="ilist">${its.map((it) => itemRow(it, { mode: "room" }))}</ul></details>`;
}
export function viewConsumables() {
  if (!D.consItems.length) {
    return html`<div class="mscreen"><div class="empty">${emptyMark()}<h2>Nenhum consumível ainda</h2>
        <p>${CONS_SENTENCE}</p>
        <div class="acts"><button type="button" class="btn new-button" data-act="item-new" data-room="${consId()}">${ic("plus")}Adicionar consumível</button></div></div>${archivedHtml()}</div>`;
  }
  // Agrupar por Categoria ou, com Consumíveis por cômodo, por Cômodo (o de vários cômodos aparece em cada um; os sem cômodo, no fim); cada grupo
  // fecha pelo título e o aparelho lembra.
  const byName = (a, b) => a.name.localeCompare(b.name, "pt-BR");
  // E por Vencimento (o Dura até ou a validade), o que acaba primeiro no alto de cada grupo
  const request = LS.get("cons-agrupar", "cat");
  const how = request === "comodo" && consRoomOn() ? "comodo" : request === "vence" ? "vence" : "cat";
  const byDate = (a, b) => (finalDate(a) || 0) - (finalDate(b) || 0) || byName(a, b);
  const today = new Date();
  const filterSel = consFilter(), itemList = D.consItems.filter((it) => dueOn(it, filterSel, today));
  const groups = (how === "comodo"
    ? [...D.rooms.map((r) => [`r:${r.id}`, r.name, "rooms", itemList.filter((it) => usedAt(it).some((x) => x.id === r.id))]),
      ["r:", "Sem cômodo", "rooms", itemList.filter((it) => !usedAt(it).length)]]
    : how === "vence"
      ? DUE.map(([k, name]) => [`v:${k}`, name, k === "sem" ? "drop" : "clock", itemList.filter((it) => dueGroup(it, today) === k)])
        .map(([k, name, i, its]) => [k, k === "v:acabou" && its.some(byExpiry) ? "Já acabou ou venceu" : name, i, its])
      : CCATS.map(([k, name]) => [`c:${k}`, name, "drop", itemList.filter((it) => (CCAT[it.cat] ? it.cat : "c-outros") === k)])
  ).filter((g) => g[3].length);
  const options = [["cat", "Categoria", "grid"], ["vence", "Vencimento", "calendar"], ...(consRoomOn() ? [["comodo", "Cômodo", "rooms"]] : [])];
  // O Selecionar do Buscar também aqui, na linha da contagem; marcados, o Alterar muda a categoria e, com Consumíveis por cômodo, onde são usados
  const sel = screenSel("cons", itemList);
  const n = sel ? sel.size : 0;
  const top = accountRow(sel, sel && sel.size === itemList.length, html`<span class="ssum-n">${plural(itemList.length, "consumível", "consumíveis")}</span>`);
  return html`<div class="mscreen cons">
      ${searchField("cons", "Procurar consumível", foldGroups(".mscreen.cons"))}
      <div class="upper-list">${consFiltersHtml(filterSel)}${groupByHtml("cons-agrupar", options, how, "cons-agrupar", true)}</div>
      ${itemList.length ? top : html`<p class="empty-line" data-slot="cons-nada">${filterSel === "amei" ? "Nenhum consumível amado em uso. Os arquivados ficam em Mais › Gostos." : filterSel === "odiei" ? "Nenhum consumível odiado em uso." : "Nenhum consumível vence nesse período."}</p>`}
      ${groups.map(([key, name, iconName, its]) => groupMarkup("cons-fechados", key, name, iconName, plural(its.length, "consumível", "consumíveis"),
      html`<ul class="ilist">${its.sort(how === "vence" ? byDate : byName).map((it) => itemRow(it, { mode: how === "comodo" ? "cons" : "room", ...(sel ? { pick: sel.has(it.id) } : { acoes: true }) }))}</ul>`, key === "v:acabou" ? "ended" : "", how === "cat" ? catColor(key.slice(2)) : how === "comodo" ? roomColor(key.slice(2)) : ""))}
      ${sel ? selBar(n, plural(n, "consumível", "consumíveis"), "sel-arquivar", "archive", "Arquivar") : archivedHtml()}
    </div>`;
}
