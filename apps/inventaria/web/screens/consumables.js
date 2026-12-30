/* Os Consumíveis. */
import { itemRow, oti } from "../components/item-row.js";
import { campoBusca } from "../components/search-box.js";
import { linhaConta, selBarra, selDaTela } from "../components/selection.js";
import { CCAT, CCATS, VENCE, consFiltro, consFiltrosHtml, fimData, pelaValidade, venceGrupo, venceNo } from "../core/constants.js";
import { D, consComodoOn, consId, usadoEm } from "../core/state.js";
import { corCat, corRoom } from "../helpers/colors.js";
import { LS, ic, int, plural } from "../helpers/format.js";
import { html, live } from "../shared/lit.js";
import { agruparHtml, dobrarGrupos, grupoHtml } from "./goods.js";
import { CONS_FRASE, emptyMark } from "./home.js";

// -- Consumíveis (Mais > Consumíveis): o que se gasta e se compra de novo, por categoria, com a quantidade. Os consumíveis arquivados, no
// fim, recolhidos
function arquivadosHtml() {
  if (!D.arqItems.length) return "";
  const its = D.arqItems.toSorted((a, b) => a.name.localeCompare(b.name, "pt-BR"));
  return html`<details class="news-out arquivados" ?open=${live(!!(document.querySelector(".arquivados[open]")))}><summary>${ic("chev", "sm")}${oti("archive")}Arquivados (${int(its.length)})</summary>
      <ul class="ilist">${its.map((it) => itemRow(it, { mode: "room" }))}</ul></details>`;
}
export function viewCons() {
  if (!D.consItems.length) {
    return html`<div class="mscreen"><div class="empty">${emptyMark()}<h2>Nenhum consumível ainda</h2>
        <p>${CONS_FRASE}</p>
        <div class="acts"><button type="button" class="btn nova" data-act="item-new" data-room="${consId()}">${ic("plus")}Adicionar consumível</button></div></div>${arquivadosHtml()}</div>`;
  }
  // Agrupar por Categoria ou, com Consumíveis por cômodo, por Cômodo (o de vários cômodos aparece em cada um; os sem cômodo, no fim); cada grupo
  // fecha pelo título e o aparelho lembra.
  const porNome = (a, b) => a.name.localeCompare(b.name, "pt-BR");
  // E por Vencimento (o Dura até ou a validade), o que acaba primeiro no alto de cada grupo
  const pedido = LS.get("cons-agrupar", "cat");
  const como = pedido === "comodo" && consComodoOn() ? "comodo" : pedido === "vence" ? "vence" : "cat";
  const porData = (a, b) => (fimData(a) || 0) - (fimData(b) || 0) || porNome(a, b);
  const hoje = new Date();
  const filtro = consFiltro(), lista = D.consItems.filter((it) => venceNo(it, filtro, hoje));
  const groups = (como === "comodo"
    ? [...D.rooms.map((r) => [`r:${r.id}`, r.name, "rooms", lista.filter((it) => usadoEm(it).some((x) => x.id === r.id))]),
      ["r:", "Sem cômodo", "rooms", lista.filter((it) => !usadoEm(it).length)]]
    : como === "vence"
      ? VENCE.map(([k, name]) => [`v:${k}`, name, k === "sem" ? "drop" : "clock", lista.filter((it) => venceGrupo(it, hoje) === k)])
        .map(([k, name, i, its]) => [k, k === "v:acabou" && its.some(pelaValidade) ? "Já acabou ou venceu" : name, i, its])
      : CCATS.map(([k, name]) => [`c:${k}`, name, "drop", lista.filter((it) => (CCAT[it.cat] ? it.cat : "c-outros") === k)])
  ).filter((g) => g[3].length);
  const opcoes = [["cat", "Categoria", "grid"], ["vence", "Vencimento", "calendar"], ...(consComodoOn() ? [["comodo", "Cômodo", "rooms"]] : [])];
  // O Selecionar do Buscar também aqui, na linha da contagem; marcados, o Alterar muda a categoria e, com Consumíveis por cômodo, onde são usados
  const sel = selDaTela("cons", lista);
  const n = sel ? sel.size : 0;
  const topo = linhaConta(sel, sel && sel.size === lista.length, html`<span class="ssum-n">${plural(lista.length, "consumível", "consumíveis")}</span>`);
  return html`<div class="mscreen cons">
      ${campoBusca("cons", "Procurar consumível", dobrarGrupos(".mscreen.cons"))}
      <div class="alto-lista">${consFiltrosHtml(filtro)}${agruparHtml("cons-agrupar", opcoes, como, "cons-agrupar", true)}</div>
      ${lista.length ? topo : html`<p class="empty-line" data-slot="cons-nada">${filtro === "amei" ? "Nenhum consumível amado em uso. Os arquivados ficam em Mais › Gostos." : filtro === "odiei" ? "Nenhum consumível odiado em uso." : "Nenhum consumível vence nesse período."}</p>`}
      ${groups.map(([key, name, icone, its]) => grupoHtml("cons-fechados", key, name, icone, plural(its.length, "consumível", "consumíveis"),
      html`<ul class="ilist">${its.sort(como === "vence" ? porData : porNome).map((it) => itemRow(it, { mode: como === "comodo" ? "cons" : "room", ...(sel ? { pick: sel.has(it.id) } : { acoes: true }) }))}</ul>`, key === "v:acabou" ? "acabou" : "", como === "cat" ? corCat(key.slice(2)) : como === "comodo" ? corRoom(key.slice(2)) : ""))}
      ${sel ? selBarra(n, plural(n, "consumível", "consumíveis"), "sel-arquivar", "archive", "Arquivar") : arquivadosHtml()}
    </div>`;
}
