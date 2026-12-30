/* Pesquisas › Preço de mercado. */
import { whenShort } from "../components/ai-usage.js";
import { deletesResearch, ofSearch, doneBefore, researchDialog, readBatch, researchItemRow, researchList, researchBatch } from "../components/research.js";
import { applySearches } from "../components/search-box.js";
import { toast } from "../components/toast.js";
import { D, aiOn, assetsOn, itemsOn, serpGroceryOn } from "../core/state.js";
import { $, money, plural } from "../helpers/format.js";
import { draw, html } from "../shared/lit.js";
import { IMARKET, marketBody, parseGroceryValue, useValue } from "./item-research.js";

// -- Pesquisas da IA › Preços de mercado: preço médio de venda de usados no Brasil (Eletrônicos, Utilidades e Veículos)
export const LMARKET = researchBatch({ rota: "api/mercado", ato: "merc", andando: "Pesquisando…", listas: ["merc-list"], pinta: () => renderMercAll(), liga: () => (aiOn() || serpGroceryOn()) && (itemsOn() || assetsOn()),
  did: (sm, no) => (sm.pesquisados ? `${plural(sm.pesquisados, "item pesquisado", "itens pesquisados")}${no}.` : "Nenhum item pesquisado."), parou: "Pesquisa parada. Os já pesquisados ficaram salvos." });
function renderMercAll() {
  const sl = $('#view [data-slot="merc-list"]');
  if (!sl || !LMARKET.ov) return;
  draw(researchList(ofSearch(LMARKET.ov).sort(doneBefore).map((g) => researchItemRow("merc-open", g, g.r ? `Usado · ${whenShort(g.r.at)}` : "Ainda não pesquisado",
    g.r && g.r.preco_medio ? html`<span class="pill">${money(g.r.preco_medio)}</span>` : "")), "Nenhum item em Eletrônicos, Utilidades ou Veículos."), sl);
  applySearches();
}
export function openGrocery(it) {
  const notice = IMARKET.disabled();
  if (notice) { toast(notice); return; }
  const j = researchDialog({ titulo: "Preço de mercado", icone: "wallet", slot: "merc", nome: it.name, item: it, procurando: "Pesquisando preço de mercado…", rota: "api/mercado", pedido: () => ({ item: it.id }),
    guardado: IMARKET.guardado, didFind: (st) => st.mercado || {}, corpo: (m) => [marketBody(m || {}, D.itemById.get(it.id) || it), !!(m && m.preco_medio)], depois: () => readBatch(LMARKET),
    apagar: () => dismissMerc(it), apagado: "Preço de mercado apagado.",
    async clique(e, { slot, atual: current, pinta: paint }) {
      if (!e.target.closest("[data-act='merc-usar']")) return;
      const inp = $("[data-merc-val]", slot), v = inp ? parseGroceryValue(inp.value) : (current && current.preco_medio);
      if (!v) { toast("Digite um valor maior que zero."); if (inp) inp.focus(); return; }
      await useValue(D.itemById.get(it.id) || it, v);
      paint(current);
    } });
  j.dlg.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || !e.target.matches("[data-merc-val]")) return;
    e.preventDefault();
    const btn = $("[data-act='merc-usar']", j.slot);
    if (btn) btn.click();
  });
}
export const dismissMerc = (it) => deletesResearch(IMARKET, it, { title: "Apagar o preço de mercado?", aviso: "Preço de mercado apagado.", depois: () => { if (LMARKET.ov) readBatch(LMARKET); } });
