/* Os anexos de um item. */
import { API } from "../api/server.js";
import { refreshAll } from "../core/render.js";
import { D, S, aiOn, shortDate, derive, isAssets, isCons, setRev, upsertItem } from "../core/state.js";
import { $, $$, CAMERA, MULTI_PICK, ic, int, nf1, plural } from "../helpers/format.js";
import { sugList, sugUse } from "../screens/invoice-email.js";
import { hasNote } from "../screens/search.js";
import { buildElement, draw, asText, html, nothing, renderInto } from "../shared/lit.js";
import { confirmBox, openDialog, requestClose } from "./dialog.js";
import { invoiceOn } from "./fields.js";
import { dlgT } from "./item-row.js";
import { camera } from "./photos.js";
import { fail, toast } from "./toast.js";

// ------------------------------------------------------------------ Anexos a nota fiscal, a garantia e o manual de um item da casa ou de um bem; a
// escritura, o IPVA, o seguro e o CRLV de um bem; o recibo de um vendido. PDF ou foto, até 6 por item, até 15 MB cada. Cada um: Baixar, Ler com a IA
// (só com Usar IA: sugestões que a pessoa confere), Mandar ao Gemini Notebook (só com o CorrerIA conectado) e Apagar. O número de série do arquivo
// não é lido nem guardado.
export const ATT_MAX = 6, ATT_MB = 15;
const attKind = (t) => ({ "application/pdf": "PDF", "image/jpeg": "JPG", "image/png": "PNG", "image/webp": "WebP" }[t] || "Arquivo");
export const attSize = (n) => (n >= 1048576 ? `${nf1.format(n / 1048576)} MB` : `${int(Math.max(1, Math.round((+n || 0) / 1024)))} KB`);
export const attUrl = (id, a) => `api/items/${encodeURIComponent(id)}/anexos/${encodeURIComponent(a.file)}`;
const attOwner = (id) => D.itemById.get(id) || (S.sold || []).find((v) => v.id === id) || null;
export const attOf = (id, file) => ((attOwner(id) || {}).anexos || []).find((a) => a.file === file) || null;
function attStatus(a) {
  const s = ((S.notebook || {}).envios || {})[a.file];
  if (!s) return a.nb ? { txt: "Na fila para o Gemini Notebook" } : null;
  if (s.estado === "enviado") return { txt: `Enviado ao Gemini Notebook em ${shortDate(s.em).slice(0, 5) || "?"}` };
  if (s.estado === "repetido") return { txt: "Já estava no Gemini Notebook" };
  if (s.estado === "erro") return { txt: `Não foi ao Gemini Notebook${s.motivo ? `: ${s.motivo}` : ""}`, erro: true };
  return { txt: "Na fila para o Gemini Notebook" };
}
function attachmentRow(it, a, wasSold) {
  const st = attStatus(a), fid = it.id, ff = a.file;
  return html`<li class="attachment-row" data-file="${ff}"><div class="attachment-t">${ic(a.tipo === "application/pdf" ? "file" : "image")}<span class="attachment-n"><b>${a.nome}</b>
        <span>${attKind(a.tipo)} · ${attSize(a.tam)}${a.em ? ` · ${asText(shortDate(a.em))}` : ""}</span>${st ? html`<span class="attachment-nb${st.erro ? " at-end" : ""}">${st.txt}</span>` : ""}</span></div>
      <div class="attachment-b" data-choice-grid><a class="btn sm" data-act="anexo-baixar" href="${attUrl(it.id, a)}" download="${a.nome}">${ic("download", "sm")}Baixar</a>
        ${aiOn() && !wasSold ? html`<button type="button" class="btn sm theme" data-act="anexo-ler" data-id="${fid}" data-file="${ff}">${ic("spark", "sm")}Ler com a IA</button>` : ""}
        ${(S.notebook || {}).conectado ? html`<button type="button" class="btn sm" data-act="anexo-nb" data-id="${fid}" data-file="${ff}">${ic("send", "sm")}Mandar ao Gemini Notebook</button>` : ""}
        <button type="button" class="btn sm danger" data-act="anexo-apagar" data-id="${fid}" data-file="${ff}">${ic("trash", "sm")}Apagar</button></div></li>`;
}
// A linha do anexo segue a largura da lista (container query no style.css): com 720 px ou mais, uma linha; de 480 a 719, os botões em duas colunas
// iguais; menos, como no celular. Nas duas colunas, um nome de botão que não cabe leva a lista ao jeito do celular (.attachment-tight): o nome do botão
// nunca quebra
const attRO = window.ResizeObserver ? new ResizeObserver((es) => { for (const e of es) attShrink(e.target); }) : null;
function attShrink(ul) {
  if (!ul.isConnected) { attRO.unobserve(ul); return; }
  ul.classList.remove("attachment-tight");
  const w = ul.clientWidth;
  if (w >= 480 && w < 720 && $$(".attachment-b > .btn", ul).some((b) => b.scrollWidth > b.clientWidth + 1)) ul.classList.add("attachment-tight");
}
let attRequest = false;
if (attRO && window.MutationObserver) new MutationObserver(() => {
  if (attRequest) return;
  attRequest = true;
  requestAnimationFrame(() => { attRequest = false; for (const ul of $$(".attachment-l:not([data-anx-obs])")) { ul.dataset.anxObs = "1"; attRO.observe(ul); } });
}).observe(document.documentElement, { childList: true, subtree: true });
// o miolo da seção (a ficha, o Editar e os vendidos usam o mesmo; o data-anexos é redesenhado a cada mudança)
export function attachmentsBody(it, { vendido: wasSold = false } = {}) {
  const ls = it.anexos || [], fid = it.id;
  const hint = wasSold ? "O recibo da venda, em PDF ou foto." : isAssets(it.room) ? "A escritura, o IPVA, o seguro, o CRLV: em PDF ou foto."
    : "A nota fiscal, a garantia, o manual: em PDF ou foto.";
  const mail = !wasSold && invoiceOn() && !isCons(it.room) && !hasNote(it);
  return html`${ls.length ? html`<ul class="attachment-l">${ls.map((a) => attachmentRow(it, a, wasSold))}</ul>` : html`<p class="muted attachment-empty">${hint}</p>`}
      ${ls.length < ATT_MAX ? html`<div class="attachment-add${mail && CAMERA ? " three-cols" : ""}"><button type="button" class="btn" data-act="anexo-add" data-id="${fid}">${ic("plus")}Adicionar arquivo</button>
        ${CAMERA ? html`<button type="button" class="btn" data-act="anexo-cam" data-id="${fid}">${ic("camera")}Tirar foto</button>` : ""}
        ${mail ? html`<button type="button" class="btn" data-act="anexo-mail" data-id="${fid}">${ic("mail")}Procurar no e-mail</button>` : ""}</div>`
      : html`<p class="muted attachment-empty">Já são ${ATT_MAX} anexos, o máximo. Apague um para pôr outro.</p>`}`;
}
const attachmentsTitle = (it) => html`${ic("clip")}Anexos${(it.anexos || []).length ? ` (${int(it.anexos.length)})` : ""}`;
export function attachmentsHtml(it, opts = {}) {
  return html`<h3 class="inews-h" ${renderInto(attachmentsTitle(it))}></h3><div data-anexos="${it.id}" ?data-vendido=${opts.vendido} ${renderInto(attachmentsBody(it, opts))}></div>`;
}
function attRedraw(id) {
  const it = attOwner(id);
  for (const el of $$(`[data-anexos="${CSS.escape(id)}"]`)) {
    if (!it) { draw(nothing, el); continue; }
    draw(attachmentsBody(it, { vendido: el.hasAttribute("data-vendido") }), el);
    const h = el.previousElementSibling;
    if (h && h.matches(".inews-h")) draw(attachmentsTitle(it), h);
  }
}
export function attStore(it, rev) {
  setRev(rev);
  if (it.soldAt) S.sold = (S.sold || []).map((v) => (v.id === it.id ? it : v));
  else { upsertItem(it); derive(); }
  refreshAll();
  attRedraw(it.id);
}
export function attachmentChoose(id, photo = false, name = "") { // Nome: um arquivo só, guardado com ele (o Bilhete do cartão)
  const it = attOwner(id);
  if (!it) return;
  const theyFit = ATT_MAX - (it.anexos || []).length;
  if (theyFit <= 0) { toast(`Já são ${ATT_MAX} anexos, o máximo.`); return; }
  if (photo) { camera((fs) => attachmentSend(id, fs), { max: 1, title: "Foto do documento" }); return; }
  const inp = document.createElement("input");
  inp.type = "file"; inp.accept = "application/pdf,image/jpeg,image/png,image/webp"; inp.multiple = !name && MULTI_PICK && theyFit > 1; inp.hidden = true;
  inp.addEventListener("change", () => {
    const fs = [...(inp.files || [])]; inp.remove();
    if (fs.length) attachmentSend(id, name ? fs.slice(0, 1).map((f) => new File([f], name + (/\.[a-z0-9]{2,5}$/i.exec(f.name || "") || [""])[0].toLowerCase(), { type: f.type })) : fs);
  });
  inp.addEventListener("cancel", () => inp.remove());
  document.body.appendChild(inp); inp.click();
}
export async function attachmentSend(id, files) {
  const it = attOwner(id);
  if (!it) return;
  const theyFit = ATT_MAX - (it.anexos || []).length;
  if (files.length > theyFit) toast(theyFit > 0 ? `Cabem mais ${plural(theyFit, "anexo", "anexos")}: os outros ficaram de fora.` : `Já são ${ATT_MAX} anexos, o máximo.`);
  let were = 0;
  for (const f of files.slice(0, Math.max(0, theyFit))) {
    if (f.size > ATT_MB * 1048576) { toast(`${f.name || "O arquivo"} passa de ${ATT_MB} MB.`, { error: true }); continue; }
    try {
      const res = await API.raw("POST", `api/items/${encodeURIComponent(id)}/anexos?nome=${encodeURIComponent(f.name || "")}`, f);
      attStore(res.item, res.rev); were++;
    } catch (e) { fail(e); }
  }
  if (were) toast(were === 1 ? "Anexo guardado" : `${int(were)} anexos guardados`);
}
export async function attachmentDelete(id, file) {
  const a = attOf(id, file);
  if (!a) return;
  const ok = await confirmBox({ title: "Apagar o anexo?", body: html`<b>${a.nome}</b> sai do item e o arquivo é apagado de vez.`, ok: "Apagar", danger: true });
  if (!ok) return;
  try { const res = await API.del(attUrl(id, a)); attStore(res.item, res.rev); toast("Anexo apagado"); }
  catch (e) { fail(e); }
}
export async function attachmentNotebook(id, file) {
  const a = attOf(id, file);
  if (!a) return;
  const ok = await confirmBox({ title: "Mandar ao Gemini Notebook?", ok: "Mandar",
    body: html`<b>${a.nome}</b> vai pelo CorrerIA para o Gemini Notebook. Se o arquivo tiver o número de série, o número vai junto.` });
  if (!ok) return;
  try {
    const res = await API.post(`${attUrl(id, a)}/notebook`);
    setRev(res.rev); a.nb = new Date().toISOString();
    S.notebook = { ...(S.notebook || {}), envios: { ...((S.notebook || {}).envios || {}), [file]: res.status } };
    attRedraw(id);
    toast("Na fila: o CorrerIA manda ao Gemini Notebook");
  } catch (e) { fail(e); }
}
// o status dos que foram mandados, de novo ao abrir a ficha (o CorrerIA escreve como foi)
export async function loadNotebook(id) {
  try { S.notebook = await API.get("api/notebook"); attRedraw(id); } catch { /* fica o de antes */ }
}
// Ler com a IA: a data da compra, o valor, a loja e o fim da garantia; a pessoa marca o que usar (nada é gravado sozinho)
export function attachmentRead(id, file) {
  const it0 = D.itemById.get(id), a = attOf(id, file);
  if (!it0 || !a || !aiOn()) return;
  let sug = null;
  const entry = openDialog({
    cls: "modal", label: "Ler com a IA",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("spark", "Ler com a IA")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b"><p class="muted attachment-reading" data-slot="anx-ler" aria-live="polite"><span class="spin"></span>Lendo ${a.nome}…</p></div>
        <div class="dlg-f"><button type="button" class="btn primary" data-ok disabled>${ic("check")}Usar os marcados</button></div></div>`,
  });
  const slot = $('[data-slot="anx-ler"]', entry.dlg), okB = $("[data-ok]", entry.dlg);
  API.post(`${attUrl(id, a)}/ler`).then((r) => {
    if (!document.contains(slot)) return;
    sug = r.sugestoes || {};
    const itemList = sugList(it0, sug);
    slot.replaceWith(buildElement(itemList ? html`<div data-slot="anx-ler"><p class="help">Marque o que a IA acertou e toque em Usar os marcados.</p>${itemList}</div>`
      : html`<p class="muted" data-slot="anx-ler">A IA não achou a data da compra, o valor, a loja nem a garantia neste arquivo.</p>`));
    okB.disabled = !itemList;
  }).catch((e) => { if (document.contains(slot)) slot.replaceWith(buildElement(html`<p class="formerr" data-slot="anx-ler" aria-live="polite">${e.message}</p>`)); });
  entry.dlg.addEventListener("click", (e) => {
    if (e.target.closest("[data-x]")) { requestClose(entry, { force: true }); return; }
    if (e.target.closest("[data-ok]") && sug) sugUse(entry, okB, id, it0, sug);
  });
}
