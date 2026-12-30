/* Pesquisas › Recalls. */
import { API, didNotLoad } from "../api/server.js";
import { whenShort } from "../components/ai-usage.js";
import { AI_DISABLED, deletesResearch, startsBatch, ofSearch, doneBefore, researchDialog, researchItemRow, researchList } from "../components/research.js";
import { applySearches } from "../components/search-box.js";
import { toast } from "../components/toast.js";
import { D, aiOn } from "../core/state.js";
import { $, int, plural } from "../helpers/format.js";
import { draw, html } from "../shared/lit.js";
import { IREC, recBody } from "./item-research.js";
import { LMAN, manGroups } from "./research-manuals.js";
import { LMARKET } from "./research-market.js";
import { pollNewsAll, setNewsOnly, startNewsAll } from "./research-news.js";
import { LPAR } from "./research-reviews.js";
import { newsJob, setNewsJob } from "./research.js";

// -- Novidades › Eletrônicos: os recursos de cada eletrônico (o mesmo em vários cômodos numa linha só); um toque abre os recursos, como na ficha.
// Conferir novidades › Só eletrônicos busca os que ainda não têm
let recOv = null;
export async function loadRecAll() {
  if (!aiOn()) return;
  try { recOv = await API.get("api/recursos/todos"); }
  catch (e) { didNotLoad(e, "rec-list"); return; }
  renderRecAll();
  if (recOv.job && !newsJob && $('#view [data-slot="news-job"]')) { setNewsJob(recOv.job.id); setNewsOnly(recOv.job.so || ""); pollNewsAll(); } // uma busca andando: acompanha
}
function renderRecAll() {
  const sl = $('#view [data-slot="rec-list"]');
  if (!sl || !recOv) return;
  draw(researchList(ofSearch(recOv).sort(doneBefore).map((g) => researchItemRow("rec-open", g, g.r ? `${plural(g.r.n, "recurso", "recursos")} · ${whenShort(g.r.at)}` : "Ainda não buscado",
    g.r ? html`<span class="pill">${int(g.r.n)}</span>` : "")), "Nenhum item em Eletrônicos."), sl);
  applySearches();
}
// Os Todos das abas (no lugar do Escolher quais): a mesma lista, toda
export function newsAll(so) {
  if (so !== "recursos") { startNewsAll(so, null, true); return; }
  const gs = ofSearch(recOv);
  if (!gs.length) { toast("Nenhum item em Eletrônicos."); return; }
  startNewsAll("recursos", gs.map((g) => g.open.id));
}
export function pairAll() {
  const res = (LPAR.ov && LPAR.ov.itens) || {}, ids = D.consItems.filter((it) => it.id in res).map((it) => it.id);
  if (!ids.length) { toast("Nenhum consumível ainda."); return; }
  startsBatch(LPAR, ids);
}
export function marketAll() {
  const gs = ofSearch(LMARKET.ov);
  if (!gs.length) { toast("Nenhum item em Eletrônicos, Utilidades ou Veículos."); return; }
  startsBatch(LMARKET, gs.map((g) => g.open.id));
}
export function manAll() {
  const gs = manGroups();
  if (!gs.length) { toast("Nenhum item com marca e modelo. Escreva os dois no Editar do item."); return; }
  startsBatch(LMAN, gs.map((g) => g.it.id));
}
// a janela dos recursos de um eletrônico: o guardado, sem chamar a IA; sem nada guardado, busca
export function openRec(it) {
  if (!aiOn()) { toast(AI_DISABLED); return; }
  researchDialog({ titulo: "Recursos", icone: "sliders", slot: "rec", nome: it.name, item: it, procurando: "Procurando os recursos…", rota: "api/recursos", pedido: () => ({ item: it.id }),
    guardado: IREC.guardado, didFind: (st) => st.rec || {}, corpo: (r) => [recBody(r), !!(r.recursos || []).length], depois: loadRecAll, apagar: () => dismissRec(it), apagado: "Recursos apagados." });
}
export const dismissRec = (it) => deletesResearch(IREC, it, { title: "Apagar os recursos?", aviso: "Recursos apagados.", depois: () => { if (recOv) loadRecAll(); } });
