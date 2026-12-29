/* Pesquisas › Recalls. */
import { API, naoCarregou } from "../api/server.js";
import { whenShort } from "../components/ai-usage.js";
import { IA_DESLIGADA, apagaPesq, comecaLote, daPesq, feitosAntes, janelaPesq, linhaItem, listaPesq } from "../components/research.js";
import { aplicarBuscas } from "../components/search-box.js";
import { toast } from "../components/toast.js";
import { D, aiOn } from "../core/state.js";
import { $, int, plural } from "../helpers/format.js";
import { desenhar, html } from "../shared/lit.js";
import { IREC, recBody } from "./item-research.js";
import { LMAN, manGroups } from "./research-manuals.js";
import { LMERC } from "./research-market.js";
import { pollNewsAll, setNewsSo, startNewsAll } from "./research-news.js";
import { LPAR } from "./research-reviews.js";
import { newsJob, setNewsJob } from "./research.js";

// -- Novidades › Eletrônicos: os recursos de cada eletrônico (o mesmo em vários cômodos numa linha só); um toque abre os recursos, como na ficha.
// Conferir novidades › Só eletrônicos busca os que ainda não têm
let recOv = null;
export async function loadRecAll() {
  if (!aiOn()) return;
  try { recOv = await API.get("api/recursos/todos"); }
  catch (e) { naoCarregou(e, "rec-list"); return; }
  renderRecAll();
  if (recOv.job && !newsJob && $('#view [data-slot="news-job"]')) { setNewsJob(recOv.job.id); setNewsSo(recOv.job.so || ""); pollNewsAll(); } // uma busca andando: acompanha
}
function renderRecAll() {
  const sl = $('#view [data-slot="rec-list"]');
  if (!sl || !recOv) return;
  desenhar(listaPesq(daPesq(recOv).sort(feitosAntes).map((g) => linhaItem("rec-open", g, g.r ? `${plural(g.r.n, "recurso", "recursos")} · ${whenShort(g.r.at)}` : "Ainda não buscado",
    g.r ? html`<span class="pill">${int(g.r.n)}</span>` : "")), "Nenhum item em Eletrônicos."), sl);
  aplicarBuscas();
}
// Os Todos das abas (no lugar do Escolher quais): a mesma lista, toda
export function newsTodos(so) {
  if (so !== "recursos") { startNewsAll(so, null, true); return; }
  const gs = daPesq(recOv);
  if (!gs.length) { toast("Nenhum item em Eletrônicos."); return; }
  startNewsAll("recursos", gs.map((g) => g.open.id));
}
export function parTodos() {
  const res = (LPAR.ov && LPAR.ov.itens) || {}, ids = D.consItems.filter((it) => it.id in res).map((it) => it.id);
  if (!ids.length) { toast("Nenhum consumível ainda."); return; }
  comecaLote(LPAR, ids);
}
export function mercTodos() {
  const gs = daPesq(LMERC.ov);
  if (!gs.length) { toast("Nenhum item em Eletrônicos, Utilidades ou Veículos."); return; }
  comecaLote(LMERC, gs.map((g) => g.open.id));
}
export function manTodos() {
  const gs = manGroups();
  if (!gs.length) { toast("Nenhum item com marca e modelo. Escreva os dois no Editar do item."); return; }
  comecaLote(LMAN, gs.map((g) => g.it.id));
}
// a janela dos recursos de um eletrônico: o guardado, sem chamar a IA; sem nada guardado, busca
export function openRec(it) {
  if (!aiOn()) { toast(IA_DESLIGADA); return; }
  janelaPesq({ titulo: "Recursos", icone: "sliders", slot: "rec", nome: it.name, item: it, procurando: "Procurando os recursos…", rota: "api/recursos", pedido: () => ({ item: it.id }),
    guardado: IREC.guardado, achou: (st) => st.rec || {}, corpo: (r) => [recBody(r), !!(r.recursos || []).length], depois: loadRecAll, apagar: () => dismissRec(it), apagado: "Recursos apagados." });
}
export const dismissRec = (it) => apagaPesq(IREC, it, { title: "Apagar os recursos?", aviso: "Recursos apagados.", depois: () => { if (recOv) loadRecAll(); } });
