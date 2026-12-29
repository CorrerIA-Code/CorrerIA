/* Pesquisas › Manuais. */
import { whenShort } from "../components/ai-usage.js";
import { apagaPesq, daPesq, janelaPesq, leLote, linhaItem, listaPesq, pesqLote, porNome } from "../components/research.js";
import { aplicarBuscas } from "../components/search-box.js";
import { toast } from "../components/toast.js";
import { D, manPesqOn } from "../core/state.js";
import { $, plural } from "../helpers/format.js";
import { desenhar, html } from "../shared/lit.js";
import { guardarManual, manualCorpo } from "./item-manual.js";
import { IMAN, buscaOn } from "./item-research.js";

// -- Pesquisas da IA › Recalls e Manuais: como os Preços de mercado. Os itens da casa e os bens com marca e modelo, um por marca e modelo; a mesma
// busca com fonte acha o manual e o recall, então as duas abas usam a mesma lista e o mesmo lote (LMAN) e o mesmo Limpar; cada aba mostra o seu lado
// da resposta.
export const LMAN = pesqLote({ rota: "api/manual", ato: "man", andando: "Buscando…", listas: ["recall-list", "manual-list"], pinta: () => renderManAll(), liga: () => manPesqOn(),
  fez: (sm, nao) => (sm.buscados ? `${plural(sm.buscados, "item buscado", "itens buscados")}${nao}.` : "Nenhum item buscado."), parou: "Busca parada. Os já buscados ficaram salvos." });
// a resposta é a do item do nome mais curto, que é também o que abre
export const manGroups = () => daPesq(LMAN.ov).map((g) => ({ ...g, open: g.it, r: LMAN.ov.itens[g.it.id] || null, naFicha: g.items.some((x) => x.manual) }));
function renderManAll() {
  if (!LMAN.ov) return;
  const gs = manGroups();
  // tem(g): a resposta traz o que a aba procura (vem primeiro); depois os buscados e, por último, os que faltam. A parte apagada pelo Limpar da aba
  // volta a faltar
  const pinta = (aba, tem, dito, pill) => {
    const sl = $(`#view [data-slot="${aba}-list"]`), feito = (g) => !!g.r && !(g.r.limpo || []).includes(aba), ordem = (g) => (!feito(g) ? 2 : tem(g) ? 0 : 1);
    if (sl) desenhar(listaPesq(gs.toSorted((a, b) => ordem(a) - ordem(b) || porNome(a, b)).map((g) => linhaItem("man-open", g, feito(g) ? `${dito(g)} · ${whenShort(g.r.em)}` : "Ainda não buscado", pill(g, feito(g)))),
      "Nenhum item com marca e modelo. Escreva os dois no Editar do item."), sl);
  };
  const ha = (g) => (g.r.recall ? g.r.recall.ha : null);
  pinta("recall", ha, (g) => (ha(g) ? "Recall" : ha(g) === false ? "Sem recall" : "Sem informação"), (g, feito) => (feito && ha(g) ? html`<span class="pill warn">Recall</span>` : ""));
  pinta("manual", (g) => g.r.manual, (g) => (g.r.manual ? "Manual achado" : "Sem manual"), (g) => (g.naFicha ? html`<span class="pill">Guardado na ficha</span>` : ""));
  aplicarBuscas();
}
// a janela de um item: a mesma resposta da ficha (manualCorpo), com Buscar de novo, Apagar e Ver item
export function openManual(it) {
  if (!buscaOn()) { toast("A busca com fonte está desligada. Ligue em Mais › Configurações › Integrações › Manual e recall."); return; }
  janelaPesq({ titulo: "Manual e recall", icone: "book", slot: "man", classe: "iman", nome: it.name, item: it, procurando: "Procurando o manual e os recalls…", rota: "api/manual", direto: true, pedido: () => ({ item: it.id, de_novo: true }),
    guardado: (r) => r && r.r, corpo: (st) => [manualCorpo(D.itemById.get(it.id) || it, st), true], depois: () => leLote(LMAN),
    achou(st) { if (IMAN.id === it.id) IMAN.st = st; return st; }, apagar: () => apagarManual(it), apagado: "Manual e recall apagados.",
    async clique(e, { atual, pinta }) {
      if (e.target.closest("[data-act='item-manual-guardar']") && atual && atual.r && atual.r.manual && await guardarManual(it, false, atual.r.manual)) { pinta(atual); renderManAll(); }
    } });
}
const apagarManual = (it) => apagaPesq({ rota: "api/manual" }, it, { title: "Apagar o manual e o recall?", body: "O link guardado na ficha fica, e dá para buscar de novo.", aviso: "Manual e recall apagados.",
  depois() { IMAN.id = null; IMAN.st = null; if (LMAN.ov) leLote(LMAN); } }); // a ficha busca de novo a guardada (os itens da mesma marca e modelo também)
