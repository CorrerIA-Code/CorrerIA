/* A ficha do item: o manual. */
import { API } from "../api/server.js";
import { whenShort } from "../components/ai-usage.js";
import { fail, toast } from "../components/toast.js";
import { refreshAll } from "../core/render.js";
import { sheet } from "../core/router.js";
import { D, derive, setRev, upsertItem } from "../core/state.js";
import { $, esc, ic } from "../helpers/format.js";
import { IMAN, fontesHtml, linkFora } from "./item-research.js";
import { BUSCA_POR } from "./settings.js";

export function itemManualHtml(it) {
  const head = `<h3 class="inews-h">${ic("book")}Manual e recall</h3>`;
  if (!(it.brand && it.model)) return `${head}<p class="muted">Escreva a marca e o modelo no Editar para achar o manual oficial e os recalls no Brasil.</p>`;
  const btn = (icone, rot, novo) => `<button type="button" class="btn" data-act="item-manual"${novo ? ' data-novo="1"' : ""} data-id="${esc(it.id)}">${ic(icone)}${rot}</button>`;
  const tirar = it.manual ? `<button type="button" class="btn" data-act="item-manual-tirar" data-id="${esc(it.id)}">${ic("close")}Tirar o link</button>` : "";
  const st = IMAN.id === it.id ? IMAN.st : null;
  if (!st) return `${head}<p class="muted">O manual oficial e os recalls no Brasil, com as fontes.</p><div class="inews-acts">${btn("search", "Manual e recall")}${tirar}</div>`;
  if (st.busy) return `${head}<div class="wbusy"><span class="spin"></span><p><b>Procurando o manual e os recalls…</b><span>Pode levar até um minuto.</span></p></div>`;
  if (st.error) return `${head}<p class="formerr">${esc(st.error)}</p><div class="inews-acts">${btn("refresh", "Buscar de novo", true)}${tirar}</div>`;
  return `${head}${manualCorpo(it, st)}
      <div class="inews-acts">${btn("refresh", "Buscar de novo", true)}${tirar}</div>`;
}
// a resposta (o resumo, o recall, o manual, as fontes e quem buscou): na ficha e, 1.189.0, na janela dos Recalls e Manuais
export function manualCorpo(it, st) {
  const r = st.r || {}, rec = r.recall || {}, man = r.manual;
  const guardado = !!(man && it.manual && it.manual.url === man.url);
  const recTxt = rec.ha ? `<b>Recall:</b> ${esc(rec.resumo || "há um aviso de recall deste modelo.")}${rec.url ? ` ${linkFora(rec.url, "Ver o aviso")}` : ""}`
    : rec.ha === false ? "Nenhum recall deste modelo no Brasil." : "A busca não disse se há recall deste modelo.";
  return `${r.resumo ? `<p class="man-resumo">${esc(r.resumo)}</p>` : ""}
      <p class="man-rec${rec.ha ? " ruim" : ""}">${ic(rec.ha ? "alert" : "check", "sm")}<span>${recTxt}</span></p>
      ${man ? `<div class="man-link">${linkFora(man.url, man.titulo, "file")}${guardado ? `<span class="pill">Guardado na ficha</span>`
      : `<button type="button" class="btn sm" data-act="item-manual-guardar" data-id="${esc(it.id)}">${ic("check", "sm")}Guardar o link do manual</button>`}</div>`
      : `<p class="muted">Nenhum manual oficial apareceu na busca.</p>`}
      ${fontesHtml(r.fontes)}
      <p class="muted news-foot">${BUSCA_POR[st.ia] || "Pelo Gemini com a busca do Google"}, ${esc(whenShort(st.em))}${st.cache ? " (guardado)" : ""}.</p>`;
}
function paintItemManual() {
  const slot = sheet && sheet.itemId === IMAN.id && $('[data-slot="item-manual"]', sheet.dlg);
  const it = IMAN.id && D.itemById.get(IMAN.id);
  if (slot && it) slot.innerHTML = itemManualHtml(it);
}
export function loadItemManual(it) {
  if (IMAN.id === it.id) { paintItemManual(); return; } // a ficha foi redesenhada: fica como estava
  const my = ++IMAN.gen;
  Object.assign(IMAN, { id: it.id, st: null });
  paintItemManual();
  if (!(it.brand && it.model)) return;
  API.get(`api/manual?item=${encodeURIComponent(it.id)}`).then((r) => {
    if (my !== IMAN.gen || !r || !r.r) return;
    IMAN.st = r;
    paintItemManual();
  }).catch(() => {});
}
export async function searchItemManual(it, novo) {
  const my = ++IMAN.gen;
  Object.assign(IMAN, { id: it.id, st: { busy: true } });
  paintItemManual();
  let st;
  try { st = await API.post("api/manual", { item: it.id, de_novo: !!novo }); }
  catch (e) { st = { error: e.message }; }
  if (my !== IMAN.gen) return;
  IMAN.st = st;
  paintItemManual();
}
export async function guardarManual(it, tirar, man = null) {
  const m = man || (IMAN.id === it.id && IMAN.st && IMAN.st.r && IMAN.st.r.manual); // man: o da janela dos Manuais
  if (!tirar && !m) return false;
  try {
    const res = await API.post("api/manual/guardar", tirar ? { item: it.id, url: "" } : { item: it.id, url: m.url, titulo: m.titulo });
    setRev(res.rev); upsertItem(res.item); derive();
    refreshAll();
    toast(tirar ? "Link do manual tirado da ficha." : "Link do manual guardado na ficha.");
    return true;
  } catch (e) { fail(e); return false; }
}
