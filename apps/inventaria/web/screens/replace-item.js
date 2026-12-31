/* Arquivar um item e trocar por outro. */
import { API } from "../api/server.js";
import { storeFields, openDialog, requestClose } from "../components/dialog.js";
import { fieldIcons } from "../components/fields.js";
import { dlgT, oti } from "../components/item-row.js";
import { pasteMessage } from "../components/paste-message.js";
import { b64, camera, imageFiles, loadImg, toJpeg, uploadPhoto } from "../components/photos.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { DURS, durNum, durParts, tasteOf } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { sheet } from "../core/router.js";
import { D, aiOn, derive, removeItem, setRev, upsertItem } from "../core/state.js";
import { $, ANDROID_APP, MULTI_PICK, cursorNo, ic, icTxt } from "../helpers/format.js";
import { tooMuch } from "../shared/request-size.js";
import { draw, asText, html, chunks, travar } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { howIsIt } from "./consumable-duration.js";
import { NAME } from "../shared/text-sizes.js";

const goTo = (id) => { if (sheet) location.replace(`#/i/${encodeURIComponent(id)}`); }; // a ficha aberta passa para o outro, sem entrada nova
export async function archiveItem(it, on) {
  try {
    const res = await API.post(`api/items/${encodeURIComponent(it.id)}/archive`, { on });
    setRev(res.rev); upsertItem(res.item); derive(); refreshAll();
    toast(on ? "Arquivado" : "De volta aos consumíveis", { action: "Desfazer", onAction: async () => {
      try { const r = await API.post(`api/items/${encodeURIComponent(it.id)}/archive`, { on: !on }); setRev(r.rev); upsertItem(r.item); derive(); refreshAll(); }
      catch (e) { fail(e); }
    } });
  } catch (e) { fail(e); }
}
// antes: o arquivado que voltou, como estava; sem ele, o Desfazer deixava a duração contando de hoje
async function undoReplacement(res, before) {
  try {
    const enc = encodeURIComponent;
    let r = await API.post(`api/items/${enc(res.antigo.id)}/archive`, { on: false });
    setRev(r.rev); upsertItem(r.item);
    if (res.criado) { r = await API.del(`api/items/${enc(res.novo.id)}?desfazer=1`); setRev(r.rev); removeItem(res.novo.id); } // (não vai para os Apagados)
    else if (before) { r = await API.post("api/items/bulk", { items: [before] }); setRev(r.rev); r.items.forEach(upsertItem); }
    derive();
    if (sheet && sheet.itemId === res.novo.id) goTo(res.antigo.id);
    refreshAll();
  } catch (e) { fail(e); }
}
export function openReplace(it) {
  const byName = (a, b) => a.name.localeCompare(b.name, "pt-BR");
  // A câmera do app do Home Assistant no Android só abre em https
  const camOk = !ANDROID_APP || window.isSecureContext !== false;
  const L = { lido: null, fotos: [], lendo: false }; // o que a IA leu e as fotos que vão para o novo
  const file = D.arqItems.filter((i) => i.id !== it.id).sort(byName);
  const entry = openDialog({
    // O nome do consumível no título, como no openDurationRow; embaixo, só o que acontece com ele
    cls: "modal narrow", label: `Substituir ${it.name}`,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("swap", it.name)}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-sb><div class="form">
          ${/* Trocar um amado (ou um odiado) mostra o porquê antes */ tasteOf(it) ? html`<p class="sb-taste ${tasteOf(it).v}">${ic(tasteOf(it).v === "amei" ? "heart" : "thumbs-down", "sm")}<span><b>${tasteOf(it).v === "amei" ? "Vocês amam este" : "Vocês odeiam este"}</b>${tasteOf(it).por ? `: ${asText(tasteOf(it).por)}` : "."}</span></p>` : ""}
          ${file.length ? html`<div class="field"><span class="lbl" id="sb-which-l">O que entra no lugar</span>
            <div class="chips grid sb-which" role="radiogroup" aria-labelledby="sb-which-l"><label class="chip"><input type="radio" name="sb-qual" value="" checked>${icTxt("plus", "Um novo")}</label>${file.map((a) => html`<label class="chip"><input type="radio" name="sb-qual" value="${a.id}">${(tasteOf(a) || {}).v === "amei" ? html`${ic("heart", "sm loved-ic")}<span class="sr">Amado: </span><span>${a.name}</span>` : icTxt("archive", a.name)}</label>`)}</div></div>` : ""}
          <div class="field" data-sb-novo><label for="sb-name">Nome do novo</label><input id="sb-name" class="input" name="nome" maxlength="${NAME}" autocomplete="off" aria-required="true"></div>
          ${aiOn() ? html`<div class="field imp-field" data-sb-ler><span class="lbl">${oti("scan")}Trazer de mensagem ou foto</span>
            <div class="imp-tiles">
              <button type="button" class="imp-tile" data-sb-imp="texto">${ic("paste")}<span>Colar mensagem</span></button>
              <button type="button" class="imp-tile" data-sb-imp="arquivos">${ic("image")}<span>Escolher fotos ou PDF</span></button>
              <button type="button" class="imp-tile${camOk ? "" : " no-cam"}" data-sb-imp="camera" ?disabled=${!camOk}>${ic("scan")}<span>Digitalizar com\u00a0IA</span>${camOk ? "" : html`<small>Precisa de endereço seguro</small>`}</button>
            </div>
            <p class="sb-reading" data-sb-lendo hidden><span class="spin"></span>Lendo com IA…</p></div>` : ""}
          <div class="field" data-sb-fotos hidden><span class="lbl">Fotos do novo</span><div class="sb-photos" data-slot="sb-fotos"></div></div>
          <div class="field"><span class="lbl" id="sb-dur-l">Duração estimada</span>
            <div class="chips grid durs sb-dur" data-choice-grid role="radiogroup" aria-labelledby="sb-dur-l"><label class="chip"><input type="radio" name="sb-dur" value="" checked>${icTxt("check", "A mesma")}</label>${DURS.map(([d, t]) => html`<label class="chip"><input type="radio" name="sb-dur" value="${d}">${icTxt("calendar", t)}</label>`)}<label class="chip sb-dur-other-c"><input type="radio" name="sb-dur" value="outra">${icTxt("edit", "Outra")}</label></div>
            <div class="sub-box duration-other" data-sb-dur-outra hidden><div class="row2">
              <div class="field"><label for="sb-dur-n">Quanto</label><input id="sb-dur-n" class="input" name="sbDurN" inputmode="numeric" maxlength="4" placeholder="Ex.: 45"></div>
              <div class="field"><label for="sb-dur-u">Unidade</label><select id="sb-dur-u" class="select" name="sbDurU"><option value="1">dias</option><option value="7">semanas</option><option value="30" selected>meses</option><option value="365">anos</option></select></div>
            </div></div></div>
          <div class="formerr" data-err hidden></div>
        </div></form>
        <div class="dlg-f"><button class="btn primary" data-ok>${ic("swap")}Substituir</button></div></div>`,
  });
  const form = $("[data-sb]", entry.dlg), err = $("[data-err]", entry.dlg), newItem = $("[data-sb-novo]", entry.dlg);
  const read = $("[data-sb-ler]", entry.dlg), photosF = $("[data-sb-fotos]", entry.dlg), ok = $("[data-ok]", entry.dlg);
  const target = () => { const r = $('input[name="sb-qual"]:checked', entry.dlg); return r ? r.value : ""; };
  const renderPhotos = () => {
    photosF.hidden = !L.fotos.length || !!target();
    draw(chunks(L.fotos.map((f, i) => html`<div class="sb-photo"><img src="${f.url}" alt="Foto ${i + 1}" loading="lazy" decoding="async"><button type="button" class="btn ghost icon" data-sb-rm="${i}" tabindex="-1" aria-label="Tirar a foto ${i + 1}">${ic("close", "sm")}</button></div>`)), $('[data-slot="sb-fotos"]', entry.dlg));
  };
  const shows = () => { const other = !!target(); newItem.hidden = other; if (read) read.hidden = other; renderPhotos(); };
  if (!newItem.hidden) cursorNo(form.nome);
  const durOtherBox = $("[data-sb-dur-outra]", entry.dlg);
  const showOtherDur = (focusOn = false) => {
    const r = $('input[name="sb-dur"]:checked', entry.dlg);
    const on = !!(r && r.value === "outra");
    if (durOtherBox) durOtherBox.hidden = !on;
    if (on) { fieldIcons(entry.dlg); if (focusOn && form.sbDurN) form.sbDurN.focus(); }
  };
  entry.dlg.addEventListener("change", (e) => {
    if (e.target.name === "sb-qual") shows(); // um arquivado: sem o nome
    else if (e.target.name === "sb-dur") { err.hidden = true; showOtherDur(true); }
  });
  const isReading = (on) => {
    L.lendo = on;
    if (read) { $("[data-sb-lendo]", read).hidden = !on; read.querySelectorAll("[data-sb-imp]").forEach((b) => { b.disabled = on || (b.dataset.sbImp === "camera" && !camOk); }); }
    ok.disabled = on;
  };
  // A IA lê o produto novo
  async function readWith({ texto: text = "", files = [] }) {
    const attachments = [];
    for (const f of files) {
      const pdf = f.type === "application/pdf" || /\.pdf$/i.test(f.name || "");
      try {
        if (pdf) {
          if (f.size > 15 * 1024 * 1024) throw new Error("O arquivo passa de 15 MB, o máximo para anexar.");
          attachments.push({ nome: f.name || "arquivo.pdf", b64: "data:application/pdf;base64," + await b64(f) });
          continue;
        }
        if (!imageFiles([f]).length) throw new Error("Escolha uma foto ou um PDF.");
        let img, url;
        try {
          try { img = await createImageBitmap(f, { imageOrientation: "from-image" }); } catch { url = URL.createObjectURL(f); img = await loadImg(url); }
          const blob = await toJpeg(img, 1600, 0.85);
          attachments.push({ nome: f.name || `Foto ${attachments.length + 1}.jpg`, b64: "data:image/jpeg;base64," + await b64(blob), blob });
        } finally { if (url) URL.revokeObjectURL(url); if (img && img.close) img.close(); }
      } catch (e) { fail(e); }
    }
    if (!text && !attachments.length) return;
    err.hidden = true; isReading(true);
    try {
      const much = tooMuch(attachments);
      if (much) throw new Error(much);
      const r = await API.post("api/ai/consumivel", { texto: text, antigo: it.id, anexos: attachments.map(({ nome: name, b64: datum }) => ({ nome: name, b64: datum })) });
      if (!document.contains(entry.dlg)) return;
      const x = r.item || {};
      L.lido = { name: x.name || "", details: x.details || "", cat: x.cat || "" };
      form.nome.value = x.name || "";
      form.nome.dispatchEvent(new Event("input", { bubbles: true }));
      const chip = x.dur ? $(`input[name="sb-dur"][value="${+x.dur}"]`, entry.dlg) : null;
      if (chip) { chip.checked = true; chip.dispatchEvent(new Event("change", { bubbles: true })); }
      else if (durNum(x.dur)) {
        const oc = $('input[name="sb-dur"][value="outra"]', entry.dlg);
        const [qn, qu] = durParts(+x.dur);
        if (oc) { oc.checked = true; if (form.sbDurN) form.sbDurN.value = String(qn); if (form.sbDurU) form.sbDurU.value = String(qu); showOtherDur(false); }
      }
      // as fotos (os PDFs não) vão para o novo; a pessoa tira a que não for do produto (um print da conversa, a nota)
      const newList = attachments.filter((a) => a.blob).map((a) => ({ blob: a.blob, url: URL.createObjectURL(a.blob) }));
      if (newList.length) { L.fotos.forEach((f) => URL.revokeObjectURL(f.url)); L.fotos = newList; }
      renderPhotos();
      toast("Preenchido pela IA: confira e toque em Substituir");
    } catch (e) { if (document.contains(entry.dlg)) { err.hidden = false; err.textContent = e.message; } }
    finally { if (document.contains(entry.dlg)) isReading(false); }
  }
  function chooseFiles() {
    const inp = document.createElement("input");
    inp.type = "file"; inp.accept = "image/*,application/pdf"; inp.multiple = MULTI_PICK; inp.hidden = true;
    inp.addEventListener("change", () => { const fs = [...(inp.files || [])]; inp.remove(); if (fs.length) readWith({ files: fs }); });
    inp.addEventListener("cancel", () => inp.remove());
    document.body.appendChild(inp); inp.click();
  }
  const go = async () => {
    if (L.lendo) return;
    const id = target(), name = form.nome.value.trim(), d = $('input[name="sb-dur"]:checked', entry.dlg);
    let dur = 0;
    if (d && d.value === "outra") {
      const q = Math.trunc(+String((form.sbDurN && form.sbDurN.value) || "").replace(/\D+/g, "")), u = +(form.sbDurU && form.sbDurU.value) || 1;
      dur = q > 0 ? q * u : 0;
      if (!dur || dur > 3650) { err.hidden = false; err.textContent = "Diga quanto dura, até 10 anos."; if (form.sbDurN) refuse(form.sbDurN); return; }
    } else {
      dur = d && d.value ? +d.value : 0;
    }
    if (!id && !name) { err.hidden = false; err.textContent = "Escreva o nome do novo."; refuse(form.nome); return; }
    try {
      const extra = {};
      if (!id && L.lido) { extra.details = L.lido.details; if (L.lido.cat) extra.cat = L.lido.cat; extra.source = "ia"; }
      if (!id && L.fotos.length) {
        travar(ok);
        try { extra.photos = []; for (const f of L.fotos) extra.photos.push(await uploadPhoto(new File([f.blob], "foto.jpg", { type: "image/jpeg" }))); }
        finally { ok.disabled = false; }
      }
      const back = file.find((x) => x.id === id), before = back && { ...howIsIt(back), archived: back.archived || undefined, replacedBy: back.replacedBy };
      const res = await API.post(`api/items/${encodeURIComponent(it.id)}/substitute`, { ...(id ? { id } : { name: name, ...extra }), ...(dur ? { dur } : {}) });
      setRev(res.rev); upsertItem(res.antigo); upsertItem(res.novo); derive();
      finalizeThen(entry, () => {
        if (sheet && sheet.itemId === it.id) goTo(res.novo.id);
        refreshAll();
        toast(res.reativado ? `${res.novo.name} de volta, no lugar de ${it.name}` : `${res.novo.name} no lugar de ${it.name}`, { action: "Desfazer", onAction: () => undoReplacement(res, before) });
      });
    } catch (e) { err.hidden = false; err.textContent = e.message; }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); go(); });
  form.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.isComposing && e.target === form.nome) { e.preventDefault(); go(); } });
  storeFields(entry);
  entry.onClose = () => L.fotos.forEach((f) => URL.revokeObjectURL(f.url));
  entry.dlg.addEventListener("click", (e) => {
    if (e.target.closest("[data-x]")) requestClose(entry);
    if (e.target.closest("[data-ok]")) go();
    const rm = e.target.closest("[data-sb-rm]");
    if (rm) { const [f] = L.fotos.splice(+rm.dataset.sbRm, 1); if (f) URL.revokeObjectURL(f.url); renderPhotos(); }
    const imp = e.target.closest("[data-sb-imp]");
    if (!imp || imp.disabled || L.lendo) return;
    const k = imp.dataset.sbImp;
    if (k === "texto") pasteMessage((text) => readWith({ texto: text }));
    else if (k === "arquivos") chooseFiles();
    else camera((files) => readWith({ files }), { max: Infinity, title: "Digitalizar com IA" });
  });
}
