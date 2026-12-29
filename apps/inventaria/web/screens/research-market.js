/* Pesquisas › Preço de mercado. */
import { whenShort } from "../components/ai-usage.js";
import { apagaPesq, daPesq, feitosAntes, janelaPesq, leLote, linhaItem, listaPesq, pesqLote } from "../components/research.js";
import { aplicarBuscas } from "../components/search-box.js";
import { toast } from "../components/toast.js";
import { D, aiOn, bensOn, itensOn, serpMercOn } from "../core/state.js";
import { $, money, plural } from "../helpers/format.js";
import { desenhar, html } from "../shared/lit.js";
import { IMERC, mercBody, parseMercValor, usarValor } from "./item-research.js";

// -- Pesquisas da IA › Preços de mercado: preço médio de venda de usados no Brasil (Eletrônicos, Utilidades e Veículos)
export const LMERC = pesqLote({ rota: "api/mercado", ato: "merc", andando: "Pesquisando…", listas: ["merc-list"], pinta: () => renderMercAll(), liga: () => (aiOn() || serpMercOn()) && (itensOn() || bensOn()),
  fez: (sm, nao) => (sm.pesquisados ? `${plural(sm.pesquisados, "item pesquisado", "itens pesquisados")}${nao}.` : "Nenhum item pesquisado."), parou: "Pesquisa parada. Os já pesquisados ficaram salvos." });
function renderMercAll() {
  const sl = $('#view [data-slot="merc-list"]');
  if (!sl || !LMERC.ov) return;
  desenhar(listaPesq(daPesq(LMERC.ov).sort(feitosAntes).map((g) => linhaItem("merc-open", g, g.r ? `Usado · ${whenShort(g.r.at)}` : "Ainda não pesquisado",
    g.r && g.r.preco_medio ? html`<span class="pill">${money(g.r.preco_medio)}</span>` : "")), "Nenhum item em Eletrônicos, Utilidades ou Veículos."), sl);
  aplicarBuscas();
}
export function openMerc(it) {
  const aviso = IMERC.desligada();
  if (aviso) { toast(aviso); return; }
  const j = janelaPesq({ titulo: "Preço de mercado", icone: "wallet", slot: "merc", nome: it.name, item: it, procurando: "Pesquisando preço de mercado…", rota: "api/mercado", pedido: () => ({ item: it.id }),
    guardado: IMERC.guardado, achou: (st) => st.mercado || {}, corpo: (m) => [mercBody(m || {}, D.itemById.get(it.id) || it), !!(m && m.preco_medio)], depois: () => leLote(LMERC),
    apagar: () => dismissMerc(it), apagado: "Preço de mercado apagado.",
    async clique(e, { slot, atual, pinta }) {
      if (!e.target.closest("[data-act='merc-usar']")) return;
      const inp = $("[data-merc-val]", slot), v = inp ? parseMercValor(inp.value) : (atual && atual.preco_medio);
      if (!v) { toast("Digite um valor maior que zero."); if (inp) inp.focus(); return; }
      await usarValor(D.itemById.get(it.id) || it, v);
      pinta(atual);
    } });
  j.dlg.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || !e.target.matches("[data-merc-val]")) return;
    e.preventDefault();
    const btn = $("[data-act='merc-usar']", j.slot);
    if (btn) btn.click();
  });
}
export const dismissMerc = (it) => apagaPesq(IMERC, it, { title: "Apagar o preço de mercado?", aviso: "Preço de mercado apagado.", depois: () => { if (LMERC.ov) leLote(LMERC); } });
