/* Procurar a foto de um item na internet. */
import { API } from "../api/server.js";
import { CAT, CCAT } from "../core/constants.js";
import { D, aiOn, isCons } from "../core/state.js";
import { $, $$, ic, money } from "../helpers/format.js";
import { clearBusy, draw, html, markBusy, travar, valorVivo } from "../shared/lit.js";
import { openDialog, requestClose } from "./dialog.js";
import { dlgT } from "./item-row.js";
import { nav } from "./nav.js";
import { uploadPhoto } from "./photos.js";
import { changeItem } from "./save-items.js";
import { fail, toast } from "./toast.js";
import { NAME } from "../shared/text-sizes.js";

// ------------------------------------------------------------------ fotos da internet
// A IA do Home Assistant (com a busca na web) acha páginas do produto e o servidor separa as fotos.
// Na mesma chamada, a IA devolve os dados do produto (nome, detalhes, categoria e valor): `fills(produto)` diz
// o que dá para preencher no item, e a janela mostra isso para a pessoa decidir, sem outra chamada de IA.
// Devolve { file, src, product } (product só se ela quiser preencher; file null se ela usar só os dados) ou null.
export const siteOf = (u) => { try { return new URL(u).hostname.replace(/^(www\d?|m)\./, ""); } catch { return ""; } };
const WEB_FIELDS = { name: "Nome", details: "Detalhes", cat: "Categoria", value: "Valor" };
// o que os dados da IA preenchem: só campos vazios (e o nome, num item novo, que ainda é o que a pessoa buscou)
export function webFills(cur, p, withName, cons = false) {
  const out = {};
  if (!p) return out;
  if (cons) { // Um consumível não tem valor, e a categoria é uma das dele
    if (withName && p.name && p.name.trim().toLowerCase() !== String(cur.name || "").trim().toLowerCase()) out.name = p.name;
    if (p.details && !String(cur.details || "").trim()) out.details = p.details;
    if (p.cat && CCAT[p.cat] && (!cur.cat || !CCAT[cur.cat] || (cur.cat === "c-outros" && p.cat !== "c-outros"))) out.cat = p.cat;
    return out;
  }
  if (withName && p.name && p.name.trim().toLowerCase() !== String(cur.name || "").trim().toLowerCase()) out.name = p.name;
  if (p.details && !String(cur.details || "").trim()) out.details = p.details;
  if (p.cat && CAT[p.cat] && (!cur.cat || (cur.cat === "outros" && p.cat !== "outros"))) out.cat = p.cat;
  if (p.value > 0 && !(+cur.value > 0)) out.value = p.value;
  return out;
}
// A mesma foto com outro endereço e outro tamanho (o servidor só vê os bytes e o nome do arquivo): a tela compara o desenho. Cada foto vira 64 bits
// (9 × 8 tons de cinza: cada ponto é mais claro que o da direita?); duas com até 4 bits de diferença são a mesma, e fica a maior. Uma foto lisa
// (todos os bits iguais) ou que não abriu não é comparada.
function photoBits(src) {
  return new Promise((resolve) => {
    const img = new Image();
    const end = setTimeout(() => resolve(null), 6000);
    img.onload = () => {
      clearTimeout(end);
      try {
        const c = document.createElement("canvas");
        c.width = 9; c.height = 8;
        const g = c.getContext("2d", { willReadFrequently: true });
        g.fillStyle = "#fff"; g.fillRect(0, 0, 9, 8); // o fundo transparente vira branco
        g.drawImage(img, 0, 0, 9, 8);
        const d = g.getImageData(0, 0, 9, 8).data, gray = (i) => d[i * 4] * 0.299 + d[i * 4 + 1] * 0.587 + d[i * 4 + 2] * 0.114;
        const bits = [];
        for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) bits.push(gray(y * 9 + x) > gray(y * 9 + x + 1) + 6 ? 1 : 0); // a folga: um fundo liso não vira ruído
        const ones = bits.reduce((a, b) => a + b, 0);
        resolve(ones === 0 || ones === 64 ? null : bits);
      } catch { resolve(null); }
    };
    img.onerror = () => { clearTimeout(end); resolve(null); };
    img.src = src;
  });
}
async function withoutRepeats(itemList, srcOf) {
  const bits = await Promise.all(itemList.map((x) => photoBits(srcOf(x))));
  const stays = [];
  itemList.forEach((x, i) => {
    const b = bits[i], area = (x.w || 0) * (x.h || 0);
    const isEqual = b && stays.find((f) => f.b && f.b.reduce((n, v, k) => n + (v !== b[k] ? 1 : 0), 0) <= 4);
    if (!isEqual) stays.push({ x, b, area });
    else if (area > isEqual.area) Object.assign(isEqual, { x, area });
  });
  return stays.map((f) => f.x);
}
const webImg = (job, n) => (window.INV_WEB_IMG ? window.INV_WEB_IMG(job, n) : `api/web-photos/${job}/${n}`);
export function webPhotoSearch({ name, details = "", qty = "1", fills = null, cons = false }) {
  if (!aiOn()) { toast("A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações."); return Promise.resolve(null); }
  return new Promise((resolve) => {
    let job = null, timer = null, chosen = null, results = [], got = null, gen = 0, product = null;
    const entry = openDialog({
      cls: "modal", label: "Buscar foto na internet",
      html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("search", `Buscar foto na internet`)}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
          <div class="dlg-b"><form class="wq" data-wq><label class="wq-field">${ic("search", "sm")}
            <input id="wq" class="input" type="search" name="q" .value=${valorVivo(name)} maxlength="${NAME}" autocomplete="off" enterkeyhint="search" placeholder="Procurar" aria-label="Procurar foto na internet"></label>
            <button type="submit" class="btn" data-go>${ic("search")}<span class="lbl">Buscar</span></button></form>
            <div data-slot="web" aria-live="polite"></div></div>
          <div class="dlg-f">
            <button type="button" class="btn primary" data-ok disabled>${ic("check")}<span>Usar foto</span></button></div></div>`,
      onClose: () => { gen++; clearTimeout(timer); if (job) API.del(`api/web-photos/${job}`).catch(() => {}); resolve(got); },
    });
    const dlg = entry.dlg, form = $("[data-wq]", dlg), slot = $('[data-slot="web"]', dlg), ok = $("[data-ok]", dlg);
    const show = (brand) => { draw(brand, slot); };
    const busy = (msg) => show(html`<div class="wbusy"><span class="spin lg"></span><p><b>${msg}</b><span>Pode levar até um minuto.</span></p></div>`);
    async function start() {
      const q = form.q.value.trim();
      if (!q) { form.q.focus(); return; }
      const my = ++gen;
      clearTimeout(timer);
      if (job) { API.del(`api/web-photos/${job}`).catch(() => {}); job = null; }
      chosen = null; results = []; product = null; travar(ok);
      busy("Procurando o produto na internet…");
      try {
        const r = await API.post("api/web-photos", { name: q, details: q === name ? details : "", qty, ...(cons ? { consumivel: true } : {}) });
        if (my !== gen) return;
        job = r.id;
        poll(my);
      } catch (e) { if (my === gen) show(html`<p class="formerr">${e.message}</p>`); }
    }
    async function poll(my) {
      let st;
      try { st = await API.get(`api/web-photos/${job}`); }
      catch (e) { if (my === gen) show(html`<p class="formerr">${e.message}</p>`); return; }
      if (my !== gen) return;
      if (st.stage === "busy") { busy(st.msg); timer = setTimeout(() => poll(my), 1200); return; }
      product = st.product || null;
      if (st.stage === "error") {
        // sem fotos, os dados que a IA achou ainda servem
        show(html`<p class="formerr">${st.msg}</p>${prodCard(false)}`);
        return;
      }
      results = await withoutRepeats(st.results || [], (x) => webImg(job, x.n));
      if (my !== gen) return;
      show(html`${prodCard(true)}<p class="wsum">${results.length === 1 ? "1 foto encontrada" : `${results.length} fotos encontradas`}.</p>
          <div class="wgrid" role="radiogroup" aria-label="Fotos encontradas">${results.map((x) => html`<button type="button" class="wimg" role="radio" aria-checked="false" data-n="${x.n}">
            <img src="${webImg(job, x.n)}" alt="Foto de ${x.site}" loading="lazy" decoding="async"><span>${x.site}</span></button>`)}</div>
          <p class="muted wtip">${st.example ? "Exemplo simulado da prévia, com fotos do próprio inventário. " : ""}A foto fica marcada como ilustrativa, com o site de origem.</p>`);
    }
    // o que a IA achou do produto, com o que vai para o item; com foto, dá para desmarcar
    function prodCard(withPhotos) {
      const f = fills ? fills(product) : {};
      const keys = Object.keys(f);
      if (!keys.length) return "";
      const what = keys.map((k) => WEB_FIELDS[k].toLowerCase());
      const list = what.length > 1 ? `${what.slice(0, -1).join(", ")} e ${what[what.length - 1]}` : what[0];
      return html`<div class="wprod">
            ${withPhotos ? html`<label class="check sw-line"><span>Preencher também ${list}</span><span class="switch"><input type="checkbox" role="switch" switch data-fill checked><span class="track" aria-hidden="true"></span></span></label>` : html`<p class="wprod-h">A IA achou estes dados do produto</p>`}
            <dl>${keys.map((k) => html`<div><dt>${WEB_FIELDS[k]}</dt><dd>${k === "cat" ? (CCAT[f[k]] || CAT[f[k]]) : k === "value" ? money(f[k]) : f[k]}</dd></div>`)}</dl>
            <button type="button" class="btn sm" data-only>${ic("check", "sm")}${withPhotos ? "Usar só os dados, sem foto" : "Usar estes dados"}</button></div>`;
    }
    const wantsFill = () => { const c = $("[data-fill]", dlg); return !!product && (!c || c.checked); };
    async function use() {
      const r = results.find((x) => x.n === chosen);
      if (!r || !job) return;
      markBusy(ok, html`<span class="spin"></span>Salvando`);
      try {
        const res = await fetch(webImg(job, r.n), { cache: "no-store", credentials: "same-origin" });
        if (!res.ok) throw new Error("Esta busca terminou. Busque de novo.");
        const blob = await res.blob();
        const file = await uploadPhoto(new File([blob], `internet.${blob.type.split("/")[1] || "jpg"}`, { type: blob.type || "image/jpeg" }));
        got = { file, src: r.page || r.image, product: wantsFill() ? product : null };
        requestClose(entry, { force: true });
      } catch (e) { fail(e); clearBusy(ok); }
    }
    form.addEventListener("submit", (e) => { e.preventDefault(); start(); });
    dlg.addEventListener("click", (e) => {
      if (e.target.closest("[data-x]")) { requestClose(entry, { force: true }); return; }
      if (e.target.closest("[data-ok]")) { use(); return; }
      if (e.target.closest("[data-only]") && product) { got = { file: null, src: null, product }; requestClose(entry, { force: true }); return; }
      const t = e.target.closest(".wimg");
      if (t) {
        chosen = +t.dataset.n;
        $$(".wimg", dlg).forEach((b) => b.setAttribute("aria-checked", String(b === t)));
        ok.disabled = false;
      }
    });
    dlg.addEventListener("dblclick", (e) => { if (e.target.closest(".wimg")) use(); });
    start();
  });
}
export async function addWebPhoto(it) {
  // na ficha, o item já existe: os dados da IA só completam o que está vazio (nunca o nome nem um valor já dado)
  const got = await webPhotoSearch({ name: it.name, details: it.details, qty: it.qty, fills: (p) => webFills(D.itemById.get(it.id) || it, p, false, isCons(it.room)), cons: isCons(it.room) });
  const cur = got && D.itemById.get(it.id);
  if (!cur) return;
  const add = webFills(cur, got.product, false, isCons(it.room));
  const keys = Object.keys(add);
  if (!got.file && !keys.length) return;
  const before = { photos: [...(cur.photos || [])], photoSrc: { ...(cur.photoSrc || {}) } };
  keys.forEach((k) => { before[k] = cur[k]; });
  const body = { ...add };
  if (got.file) Object.assign(body, { photos: [...before.photos, got.file], photoSrc: { ...before.photoSrc, [got.file]: got.src } });
  await changeItem(cur, body, before, got.file ? `Foto de ${siteOf(got.src)} adicionada${keys.length ? ", com os dados do produto" : ""}` : "Dados do produto preenchidos");
}

// ------------------------------------------------------------------ detalhe do item. A ficha aberta já numa parte dela (o data-slot), com
// o foco no botão marcado de lá
export let profileAt = "";
export function setRecordIn(v) { return (profileAt = v); }
export function openRecordAt(it, slot) { profileAt = slot; nav(`#/i/${encodeURIComponent(it.id)}`); }
