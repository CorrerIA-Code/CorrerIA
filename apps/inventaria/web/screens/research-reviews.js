/* Pesquisas › Pareceres. */
import { whenShort } from "../components/ai-usage.js";
import { oti } from "../components/item-row.js";
import { IA_DESLIGADA, apagaPesq, janelaPesq, leLote, linhaPesq, listaPesq, pesqLote } from "../components/research.js";
import { aplicarBuscas } from "../components/search-box.js";
import { toast } from "../components/toast.js";
import { CCAT } from "../core/constants.js";
import { D, aiOn, consOn, usadoEm } from "../core/state.js";
import { $, ic, int, plural } from "../helpers/format.js";
import { desenhar, html, live, pedacos } from "../shared/lit.js";
import { IPAR, parBody } from "./item-research.js";

// -- Pesquisas da IA › Pareceres: os consumíveis com a nota de cada um (os avaliados primeiro); um toque abre o parecer (sem ele, avalia). Avaliar
// consumíveis: os que ainda não têm, ou os escolhidos, um por um, com o Parar.
export const LPAR = pesqLote({ rota: "api/parecer", ato: "par", andando: "Avaliando…", listas: ["par-list"], pinta: () => renderParAll(), liga: () => aiOn() && consOn(),
  fez: (sm, nao) => (sm.avaliados ? `${plural(sm.avaliados, "consumível avaliado", "consumíveis avaliados")}${nao}.` : "Nenhum consumível avaliado."), parou: "Avaliação parada. Os já avaliados ficaram salvos." });
const notaTxt = (n) => String(n).replace(".", ",");
function renderParAll() {
  const sl = $('#view [data-slot="par-list"]');
  if (!sl || !LPAR.ov) return;
  const res = LPAR.ov.itens || {};
  const its = D.consItems.filter((it) => it.id in res).sort((a, b) => Number(!res[a.id]) - Number(!res[b.id]) || a.name.localeCompare(b.name, "pt-BR"));
  const linha = (it) => {
    const r = res[it.id];
    return linhaPesq({ ato: "par-open", id: it.id, nome: it.name, sub: `${CCAT[it.cat] || "Outros"} · ${r ? `Avaliado ${whenShort(r.at)}` : "Ainda não avaliado"}`, busca: `${it.name} ${CCAT[it.cat] || ""} ${usadoEm(it).map((x) => x.name).join(" ")}`,
      pill: r && r.nota ? html`<span class="pill par-pill" aria-label="Nota ${notaTxt(r.nota)}">${ic("star", "sm")}${notaTxt(r.nota)}</span>` : "" });
  };
  // Os arquivados com parecer, no fim, recolhidos; o parecer abre como o dos outros
  const arq = D.arqItems.filter((it) => res[it.id]).sort((a, b) => a.name.localeCompare(b.name, "pt-BR"));
  desenhar(pedacos([listaPesq(its.map(linha), "Nenhum consumível ainda."), arq.length ? html`<details class="news-out par-arq" ?open=${live(!!(document.querySelector(".par-arq[open]")))}><summary>${ic("chev", "sm")}${oti("archive")}Arquivados (${int(arq.length)})</summary>
        <ul class="nlist" data-resultados>${arq.map(linha)}</ul></details>` : ""]), sl);
  aplicarBuscas();
}
// a janela do parecer de um consumível: o guardado, sem chamar a IA; sem nada guardado, avalia
export function openPar(it) {
  if (!aiOn()) { toast(IA_DESLIGADA); return; }
  janelaPesq({ titulo: "Parecer da IA", icone: "star", slot: "par", nome: it.name, item: it, procurando: "Avaliando…", rota: "api/parecer", pedido: () => ({ item: it.id }),
    guardado: IPAR.guardado, achou: (st) => st.parecer || {}, corpo: (r) => [parBody(r), true], depois: () => leLote(LPAR), apagar: () => dismissPar(it), apagado: "Parecer apagado." });
}
export const dismissPar = (it) => apagaPesq(IPAR, it, { title: "Apagar o parecer?", aviso: "Parecer apagado.", depois: () => { const res = LPAR.ov && LPAR.ov.itens; if (res && it.id in res) { res[it.id] = null; renderParAll(); } } });
