/* A ficha do item: o manual. */
import { API } from "../api/server.js";
import { whenShort } from "../components/ai-usage.js";
import { itemNow } from "../components/research.js";
import { fail, toast } from "../components/toast.js";
import { refreshAll } from "../core/render.js";
import { sheet } from "../core/router.js";
import { D, derive, setRev, upsertItem } from "../core/state.js";
import { $, ic } from "../helpers/format.js";
import { draw, html, nothing } from "../shared/lit.js";
import { IMAN, sourcesHtml, externalLink } from "./item-research.js";
import { SEARCH_BY } from "./settings.js";

export function itemManualHtml(it) {
  const head = html`<h3 class="inews-h">${ic("book")}Manual e recall</h3>`;
  if (!(it.brand && it.model)) return html`${head}<p class="muted">Escreva a marca e o modelo no Editar para achar o manual oficial e os recalls no Brasil.</p>`;
  const btn = (iconName, labelText, newItem) => html`<button type="button" class="btn" data-act="item-manual" data-novo=${newItem ? '1' : nothing} data-id="${it.id}">${ic(iconName)}${labelText}</button>`;
  const remove = it.manual ? html`<button type="button" class="btn" data-act="item-manual-tirar" data-id="${it.id}">${ic("close")}Tirar o link</button>` : "";
  const st = IMAN.id === it.id ? IMAN.st : null;
  if (!st) return html`${head}<p class="muted">O manual oficial e os recalls no Brasil, com as fontes.</p><div class="inews-acts">${btn("search", "Manual e recall")}${remove}</div>`;
  if (st.busy) return html`${head}<div class="wbusy"><span class="spin"></span><p><b>Procurando o manual e os recalls…</b><span>Pode levar até um minuto.</span></p></div>`;
  if (st.error) return html`${head}<p class="formerr">${st.error}</p><div class="inews-acts">${btn("refresh", "Buscar de novo", true)}${remove}</div>`;
  return html`${head}${manualBody(it, st)}
      <div class="inews-acts">${btn("refresh", "Buscar de novo", true)}${remove}</div>`;
}
// a resposta (o resumo, o recall, o manual, as fontes e quem buscou): na ficha e na janela dos Recalls e Manuais
export function manualBody(it, st) {
  const r = st.r || {}, rec = r.recall || {}, man = r.manual;
  const kept = !!(man && it.manual && it.manual.url === man.url);
  const recTxt = rec.ha ? html`<b>Recall:</b> ${rec.resumo || "há um aviso de recall deste modelo."}${rec.url ? html` ${externalLink(rec.url, "Ver o aviso")}` : ""}`
    : rec.ha === false ? "Nenhum recall deste modelo no Brasil." : "A busca não disse se há recall deste modelo.";
  return html`${r.resumo ? html`<p class="manual-summary">${r.resumo}</p>` : ""}
      <p class="manual-rec${rec.ha ? " ruim" : ""}">${ic(rec.ha ? "alert" : "check", "sm")}<span>${recTxt}</span></p>
      ${man ? html`<div class="manual-link">${externalLink(man.url, man.titulo, "file")}${kept ? html`<span class="pill">Guardado na ficha</span>`
      : html`<button type="button" class="btn sm" data-act="item-manual-guardar" data-id="${it.id}">${ic("check", "sm")}Guardar o link do manual</button>`}</div>`
      : html`<p class="muted">Nenhum manual oficial apareceu na busca.</p>`}
      ${sourcesHtml(r.fontes)}
      <p class="muted news-foot">${SEARCH_BY[st.ia] || "Pelo Gemini com a busca do Google"}, ${whenShort(st.em)}${st.cache ? " (guardado)" : ""}.</p>`;
}
function paintItemManual() {
  const slot = sheet && sheet.itemId === IMAN.id && $('[data-slot="item-manual"]', sheet.dlg);
  const it = IMAN.id && D.itemById.get(IMAN.id);
  if (slot && it) draw(itemManualHtml(it), slot);
}
export function loadItemManual(it) {
  if (IMAN.id === it.id && IMAN.was === itemNow(it)) { paintItemManual(); return; } // a ficha foi redesenhada: fica como estava
  const my = ++IMAN.gen;
  Object.assign(IMAN, { id: it.id, was: itemNow(it), st: null });
  paintItemManual();
  if (!(it.brand && it.model)) return;
  API.get(`api/manual?item=${encodeURIComponent(it.id)}`).then((r) => {
    if (my !== IMAN.gen || !r || !r.r) return;
    IMAN.st = r;
    paintItemManual();
  }).catch(() => {});
}
export async function searchItemManual(it, newItem) {
  const my = ++IMAN.gen;
  Object.assign(IMAN, { id: it.id, was: itemNow(it), st: { busy: true } });
  paintItemManual();
  let st;
  try { st = await API.post("api/manual", { item: it.id, de_novo: !!newItem }); }
  catch (e) { st = { error: e.message }; }
  if (my !== IMAN.gen) return;
  IMAN.st = st;
  paintItemManual();
}
export async function storeManual(it, remove, man = null) {
  const m = man || (IMAN.id === it.id && IMAN.st && IMAN.st.r && IMAN.st.r.manual); // man: o da janela dos Manuais
  if (!remove && !m) return false;
  try {
    const res = await API.post("api/manual/guardar", remove ? { item: it.id, url: "" } : { item: it.id, url: m.url, titulo: m.titulo });
    setRev(res.rev); upsertItem(res.item); derive();
    refreshAll();
    toast(remove ? "Link do manual tirado da ficha." : "Link do manual guardado na ficha.");
    return true;
  } catch (e) { fail(e); return false; }
}
