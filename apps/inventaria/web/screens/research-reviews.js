/* Pesquisas › Pareceres. */
import { whenShort } from "../components/ai-usage.js";
import { oti } from "../components/item-row.js";
import { AI_DISABLED, deletesResearch, researchDialog, readBatch, researchRow, researchList, researchBatch } from "../components/research.js";
import { applySearches } from "../components/search-box.js";
import { toast } from "../components/toast.js";
import { CCAT } from "../core/constants.js";
import { D, aiOn, consOn, usedAt } from "../core/state.js";
import { $, ic, int, plural } from "../helpers/format.js";
import { draw, html, live, chunks } from "../shared/lit.js";
import { IPAR, parBody } from "./item-research.js";

// -- Pesquisas da IA › Pareceres: os consumíveis com a nota de cada um (os avaliados primeiro); um toque abre o parecer (sem ele, avalia). Avaliar
// consumíveis: os que ainda não têm, ou os escolhidos, um por um, com o Parar.
export const LPAR = researchBatch({ rota: "api/parecer", ato: "par", andando: "Avaliando…", listas: ["par-list"], pinta: () => renderParAll(), liga: () => aiOn() && consOn(),
  did: (sm, no) => (sm.avaliados ? `${plural(sm.avaliados, "consumível avaliado", "consumíveis avaliados")}${no}.` : "Nenhum consumível avaliado."), parou: "Avaliação parada. Os já avaliados ficaram salvos." });
const ratingTxt = (n) => String(n).replace(".", ",");
function renderParAll() {
  const sl = $('#view [data-slot="par-list"]');
  if (!sl || !LPAR.ov) return;
  const res = LPAR.ov.itens || {};
  const its = D.consItems.filter((it) => it.id in res).sort((a, b) => Number(!res[a.id]) - Number(!res[b.id]) || a.name.localeCompare(b.name, "pt-BR"));
  const row = (it) => {
    const r = res[it.id];
    return researchRow({ ato: "par-open", id: it.id, nome: it.name, sub: `${CCAT[it.cat] || "Outros"} · ${r ? `Avaliado ${whenShort(r.at)}` : "Ainda não avaliado"}`, busca: `${it.name} ${CCAT[it.cat] || ""} ${usedAt(it).map((x) => x.name).join(" ")}`,
      pill: r && r.nota ? html`<span class="pill research-pill" aria-label="Nota ${ratingTxt(r.nota)}">${ic("star", "sm")}${ratingTxt(r.nota)}</span>` : "" });
  };
  // Os arquivados com parecer, no fim, recolhidos; o parecer abre como o dos outros
  const file = D.arqItems.filter((it) => res[it.id]).sort((a, b) => a.name.localeCompare(b.name, "pt-BR"));
  draw(chunks([researchList(its.map(row), "Nenhum consumível ainda."), file.length ? html`<details class="news-out research-file" ?open=${live(!!(document.querySelector(".research-file[open]")))}><summary>${ic("chev", "sm")}${oti("archive")}Arquivados (${int(file.length)})</summary>
        <ul class="nlist" data-results>${file.map(row)}</ul></details>` : ""]), sl);
  applySearches();
}
// a janela do parecer de um consumível: o guardado, sem chamar a IA; sem nada guardado, avalia
export function openPair(it) {
  if (!aiOn()) { toast(AI_DISABLED); return; }
  researchDialog({ titulo: "Parecer da IA", icone: "star", slot: "par", nome: it.name, item: it, procurando: "Avaliando…", rota: "api/parecer", pedido: () => ({ item: it.id }),
    guardado: IPAR.guardado, didFind: (st) => st.parecer || {}, corpo: (r) => [parBody(r), true], depois: () => readBatch(LPAR), apagar: () => dismissPar(it), apagado: "Parecer apagado." });
}
export const dismissPar = (it) => deletesResearch(IPAR, it, { title: "Apagar o parecer?", aviso: "Parecer apagado.", depois: () => { const res = LPAR.ov && LPAR.ov.itens; if (res && it.id in res) { res[it.id] = null; renderParAll(); } } });
