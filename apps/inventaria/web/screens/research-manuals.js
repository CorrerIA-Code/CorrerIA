/* Pesquisas › Manuais. */
import { whenShort } from "../components/ai-usage.js";
import { deletesResearch, ofSearch, researchDialog, readBatch, researchItemRow, researchList, researchBatch, byName } from "../components/research.js";
import { applySearches } from "../components/search-box.js";
import { toast } from "../components/toast.js";
import { D, manResearchOn } from "../core/state.js";
import { $, plural } from "../helpers/format.js";
import { draw, html } from "../shared/lit.js";
import { storeManual, manualBody } from "./item-manual.js";
import { IMAN, searchOn } from "./item-research.js";

// -- Pesquisas da IA › Recalls e Manuais: como os Preços de mercado. Os itens da casa e os bens com marca e modelo, um por marca e modelo; a mesma
// busca com fonte acha o manual e o recall, então as duas abas usam a mesma lista e o mesmo lote (LMAN) e o mesmo Limpar; cada aba mostra o seu lado
// da resposta.
export const LMAN = researchBatch({ rota: "api/manual", ato: "man", andando: "Buscando…", listas: ["recall-list", "manual-list"], pinta: () => renderManAll(), liga: () => manResearchOn(),
  did: (sm, no) => (sm.buscados ? `${plural(sm.buscados, "item buscado", "itens buscados")}${no}.` : "Nenhum item buscado."), parou: "Busca parada. Os já buscados ficaram salvos." });
// a resposta é a do item do nome mais curto, que é também o que abre
export const manGroups = () => ofSearch(LMAN.ov).map((g) => ({ ...g, open: g.it, r: LMAN.ov.itens[g.it.id] || null, naFicha: g.items.some((x) => x.manual) }));
function renderManAll() {
  if (!LMAN.ov) return;
  const gs = manGroups();
  // tem(g): a resposta traz o que a aba procura (vem primeiro); depois os buscados e, por último, os que faltam. A parte apagada pelo Limpar da aba
  // volta a faltar
  const paint = (tab, has, spoken, pill) => {
    const sl = $(`#view [data-slot="${tab}-list"]`), done = (g) => !!g.r && !(g.r.limpo || []).includes(tab), order = (g) => (!done(g) ? 2 : has(g) ? 0 : 1);
    if (sl) draw(researchList(gs.toSorted((a, b) => order(a) - order(b) || byName(a, b)).map((g) => researchItemRow("man-open", g, done(g) ? `${spoken(g)} · ${whenShort(g.r.em)}` : "Ainda não buscado", pill(g, done(g)))),
      "Nenhum item com marca e modelo. Escreva os dois no Editar do item."), sl);
  };
  const ha = (g) => (g.r.recall ? g.r.recall.ha : null);
  paint("recall", ha, (g) => (ha(g) ? "Recall" : ha(g) === false ? "Sem recall" : "Sem informação"), (g, done) => (done && ha(g) ? html`<span class="pill warn">Recall</span>` : ""));
  paint("manual", (g) => g.r.manual, (g) => (g.r.manual ? "Manual achado" : "Sem manual"), (g) => (g.naFicha ? html`<span class="pill">Guardado na ficha</span>` : ""));
  applySearches();
}
// a janela de um item: a mesma resposta da ficha (manualBody), com Buscar de novo, Apagar e Ver item
export function openManual(it) {
  if (!searchOn()) { toast("A busca com fonte está desligada. Ligue em Mais › Configurações › Integrações › Manual e recall."); return; }
  researchDialog({ titulo: "Manual e recall", icone: "book", slot: "man", classe: "iman", nome: it.name, item: it, procurando: "Procurando o manual e os recalls…", rota: "api/manual", direto: true, pedido: () => ({ item: it.id, de_novo: true }),
    guardado: (r) => r && r.r, corpo: (st) => [manualBody(D.itemById.get(it.id) || it, st), true], depois: () => readBatch(LMAN),
    didFind(st) { if (IMAN.id === it.id) IMAN.st = st; return st; }, apagar: () => deleteManual(it), apagado: "Manual e recall apagados.",
    async clique(e, { atual: current, pinta: paint }) {
      if (e.target.closest("[data-act='item-manual-guardar']") && current && current.r && current.r.manual && await storeManual(it, false, current.r.manual)) { paint(current); renderManAll(); }
    } });
}
const deleteManual = (it) => deletesResearch({ rota: "api/manual" }, it, { title: "Apagar o manual e o recall?", body: "O link guardado na ficha fica, e dá para buscar de novo.", aviso: "Manual e recall apagados.",
  depois() { IMAN.id = null; IMAN.st = null; if (LMAN.ov) readBatch(LMAN); } }); // a ficha busca de novo a guardada (os itens da mesma marca e modelo também)
