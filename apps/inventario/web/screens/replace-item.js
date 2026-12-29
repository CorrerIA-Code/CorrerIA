/* Arquivar um item e trocar por outro. */
import { API } from "../api/server.js";
import { guardaCampos, openDialog, requestClose } from "../components/dialog.js";
import { iconesCampos } from "../components/fields.js";
import { dlgT, oti } from "../components/item-row.js";
import { b64, camera, imageFiles, loadImg, toJpeg, uploadPhoto } from "../components/photos.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { DURS, durNum, durPartes, gostoDe } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { sheet } from "../core/router.js";
import { D, aiOn, derive, removeItem, setRev, upsertItem } from "../core/state.js";
import { $, ANDROID_APP, MULTI_PICK, cursorNo, ic, icTxt } from "../helpers/format.js";
import { desenhar, emTexto, html, pedacos, travar } from "../shared/lit.js";
import { recusar } from "../shared/refuse-field.js";
import { comoEsta } from "./consumable-duration.js";

const irPara = (id) => { if (sheet) location.replace(`#/i/${encodeURIComponent(id)}`); }; // a ficha aberta passa para o outro, sem entrada nova
export async function arquivarItem(it, on) {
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
async function desfazSubst(res, antes) {
  try {
    const enc = encodeURIComponent;
    let r = await API.post(`api/items/${enc(res.antigo.id)}/archive`, { on: false });
    setRev(r.rev); upsertItem(r.item);
    if (res.criado) { r = await API.del(`api/items/${enc(res.novo.id)}?desfazer=1`); setRev(r.rev); removeItem(res.novo.id); } // (não vai para os Apagados)
    else if (antes) { r = await API.post("api/items/bulk", { items: [antes] }); setRev(r.rev); r.items.forEach(upsertItem); }
    derive();
    if (sheet && sheet.itemId === res.novo.id) irPara(res.antigo.id);
    refreshAll();
  } catch (e) { fail(e); }
}
export function openSubstituir(it) {
  const porNome = (a, b) => a.name.localeCompare(b.name, "pt-BR");
  // A câmera do app do Home Assistant no Android só abre em https
  const camOk = !ANDROID_APP || window.isSecureContext !== false;
  const L = { lido: null, fotos: [], lendo: false }; // o que a IA leu e as fotos que vão para o novo
  const arq = D.arqItems.filter((i) => i.id !== it.id).sort(porNome);
  const entry = openDialog({
    // O nome do consumível no título, como no openLinhaDur; embaixo, só o que acontece com ele
    cls: "modal narrow", label: `Substituir ${it.name}`,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("swap", it.name)}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-sb><div class="form">
          ${/* Trocar um amado (ou um odiado) mostra o porquê antes */ gostoDe(it) ? html`<p class="sb-gosto ${gostoDe(it).v}">${ic(gostoDe(it).v === "amei" ? "heart" : "thumbs-down", "sm")}<span><b>${gostoDe(it).v === "amei" ? "Vocês amam este" : "Vocês odeiam este"}</b>${gostoDe(it).por ? `: ${emTexto(gostoDe(it).por)}` : "."}</span></p>` : ""}
          ${arq.length ? html`<div class="field"><span class="lbl" id="sb-qual-l">O que entra no lugar</span>
            <div class="chips grid sb-qual" role="radiogroup" aria-labelledby="sb-qual-l"><label class="chip"><input type="radio" name="sb-qual" value="" checked>${icTxt("plus", "Um novo")}</label>${arq.map((a) => html`<label class="chip"><input type="radio" name="sb-qual" value="${a.id}">${(gostoDe(a) || {}).v === "amei" ? html`${ic("heart", "sm amei-ic")}<span class="sr">Amado: </span><span>${a.name}</span>` : icTxt("archive", a.name)}</label>`)}</div></div>` : ""}
          <div class="field" data-sb-novo><label for="sb-nome">Nome do novo</label><input id="sb-nome" class="input" name="nome" maxlength="200" autocomplete="off" aria-required="true"></div>
          ${aiOn() ? html`<div class="field imp-field" data-sb-ler><span class="lbl">${oti("scan")}Trazer de mensagem ou foto</span>
            <div class="imp-tiles">
              <button type="button" class="imp-tile" data-sb-imp="texto">${ic("paste")}<span>Colar mensagem</span></button>
              <button type="button" class="imp-tile" data-sb-imp="arquivos">${ic("images")}<span>Escolher fotos ou PDF</span></button>
              <button type="button" class="imp-tile${camOk ? "" : " no-cam"}" data-sb-imp="camera" ?disabled=${!camOk}>${ic("scan")}<span>Digitalizar com\u00a0IA</span>${camOk ? "" : html`<small>Precisa de endereço seguro</small>`}</button>
            </div>
            <p class="sb-lendo" data-sb-lendo hidden><span class="spin"></span>Lendo com IA…</p></div>` : ""}
          <div class="field" data-sb-fotos hidden><span class="lbl">Fotos do novo</span><div class="sb-fotos" data-slot="sb-fotos"></div></div>
          <div class="field"><span class="lbl" id="sb-dur-l">Duração estimada</span>
            <div class="chips grid durs sb-dur" data-sc-grade role="radiogroup" aria-labelledby="sb-dur-l"><label class="chip"><input type="radio" name="sb-dur" value="" checked>${icTxt("check", "A mesma")}</label>${DURS.map(([d, t]) => html`<label class="chip"><input type="radio" name="sb-dur" value="${d}">${icTxt("calendar", t)}</label>`)}<label class="chip sb-dur-outra-c"><input type="radio" name="sb-dur" value="outra">${icTxt("edit", "Outra")}</label></div>
            <div class="sub-box dur-outra" data-sb-dur-outra hidden><div class="row2">
              <div class="field"><label for="sb-dur-n">Quanto</label><input id="sb-dur-n" class="input" name="sbDurN" inputmode="numeric" maxlength="4" placeholder="Ex.: 45"></div>
              <div class="field"><label for="sb-dur-u">Unidade</label><select id="sb-dur-u" class="select" name="sbDurU"><option value="1">dias</option><option value="7">semanas</option><option value="30" selected>meses</option><option value="365">anos</option></select></div>
            </div></div></div>
          <div class="formerr" data-err hidden></div>
        </div></form>
        <div class="dlg-f"><button class="btn primary" data-ok>${ic("swap")}Substituir</button></div></div>`,
  });
  const form = $("[data-sb]", entry.dlg), err = $("[data-err]", entry.dlg), novo = $("[data-sb-novo]", entry.dlg);
  const ler = $("[data-sb-ler]", entry.dlg), fotosF = $("[data-sb-fotos]", entry.dlg), ok = $("[data-ok]", entry.dlg);
  const alvo = () => { const r = $('input[name="sb-qual"]:checked', entry.dlg); return r ? r.value : ""; };
  const pintaFotos = () => {
    fotosF.hidden = !L.fotos.length || !!alvo();
    desenhar(pedacos(L.fotos.map((f, i) => html`<div class="sb-foto"><img src="${f.url}" alt="Foto ${i + 1}" loading="lazy" decoding="async"><button type="button" class="btn ghost icon" data-sb-rm="${i}" tabindex="-1" aria-label="Tirar a foto ${i + 1}">${ic("close", "sm")}</button></div>`)), $('[data-slot="sb-fotos"]', entry.dlg));
  };
  const mostra = () => { const outro = !!alvo(); novo.hidden = outro; if (ler) ler.hidden = outro; pintaFotos(); };
  if (!novo.hidden) cursorNo(form.nome);
  const durOutraBox = $("[data-sb-dur-outra]", entry.dlg);
  const mostraDurOutra = (focar = false) => {
    const r = $('input[name="sb-dur"]:checked', entry.dlg);
    const on = !!(r && r.value === "outra");
    if (durOutraBox) durOutraBox.hidden = !on;
    if (on) { iconesCampos(entry.dlg); if (focar && form.sbDurN) form.sbDurN.focus(); }
  };
  entry.dlg.addEventListener("change", (e) => {
    if (e.target.name === "sb-qual") mostra(); // um arquivado: sem o nome
    else if (e.target.name === "sb-dur") { err.hidden = true; mostraDurOutra(true); }
  });
  const lendo = (on) => {
    L.lendo = on;
    if (ler) { $("[data-sb-lendo]", ler).hidden = !on; ler.querySelectorAll("[data-sb-imp]").forEach((b) => { b.disabled = on || (b.dataset.sbImp === "camera" && !camOk); }); }
    ok.disabled = on;
  };
  // A IA lê o produto novo
  async function lerCom({ texto = "", files = [] }) {
    const anexos = [];
    for (const f of files) {
      if (anexos.length >= 6) { toast("Até 6 arquivos de cada vez."); break; }
      const pdf = f.type === "application/pdf" || /\.pdf$/i.test(f.name || "");
      try {
        if (pdf) {
          if (f.size > 15 * 1024 * 1024) throw new Error("O arquivo passa de 15 MB, o máximo para anexar.");
          anexos.push({ nome: f.name || "arquivo.pdf", b64: "data:application/pdf;base64," + await b64(f) });
          continue;
        }
        if (!imageFiles([f]).length) throw new Error("Escolha uma foto ou um PDF.");
        let img, url;
        try {
          try { img = await createImageBitmap(f, { imageOrientation: "from-image" }); } catch { url = URL.createObjectURL(f); img = await loadImg(url); }
          const blob = await toJpeg(img, 1600, 0.85);
          anexos.push({ nome: f.name || `Foto ${anexos.length + 1}.jpg`, b64: "data:image/jpeg;base64," + await b64(blob), blob });
        } finally { if (url) URL.revokeObjectURL(url); if (img && img.close) img.close(); }
      } catch (e) { fail(e); }
    }
    if (!texto && !anexos.length) return;
    err.hidden = true; lendo(true);
    try {
      const r = await API.post("api/ai/consumivel", { texto, antigo: it.id, anexos: anexos.map(({ nome, b64: dado }) => ({ nome, b64: dado })) });
      if (!document.contains(entry.dlg)) return;
      const x = r.item || {};
      L.lido = { name: x.name || "", details: x.details || "", cat: x.cat || "" };
      form.nome.value = x.name || "";
      form.nome.dispatchEvent(new Event("input", { bubbles: true }));
      const chip = x.dur ? $(`input[name="sb-dur"][value="${+x.dur}"]`, entry.dlg) : null;
      if (chip) { chip.checked = true; chip.dispatchEvent(new Event("change", { bubbles: true })); }
      else if (durNum(x.dur)) {
        const oc = $('input[name="sb-dur"][value="outra"]', entry.dlg);
        const [qn, qu] = durPartes(+x.dur);
        if (oc) { oc.checked = true; if (form.sbDurN) form.sbDurN.value = String(qn); if (form.sbDurU) form.sbDurU.value = String(qu); mostraDurOutra(false); }
      }
      // as fotos (os PDFs não) vão para o novo; a pessoa tira a que não for do produto (um print da conversa, a nota)
      const novas = anexos.filter((a) => a.blob).map((a) => ({ blob: a.blob, url: URL.createObjectURL(a.blob) }));
      if (novas.length) { L.fotos.forEach((f) => URL.revokeObjectURL(f.url)); L.fotos = novas.slice(0, 6); }
      pintaFotos();
      toast("Preenchido pela IA: confira e toque em Substituir");
    } catch (e) { if (document.contains(entry.dlg)) { err.hidden = false; err.textContent = e.message; } }
    finally { if (document.contains(entry.dlg)) lendo(false); }
  }
  function colarMensagem() {
    const sub = openDialog({
      cls: "modal narrow", label: "Colar mensagem",
      html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("paste", "Colar mensagem")}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
          <form class="dlg-b" data-sb-msg><div class="form">
            <div class="field"><label for="sb-msg">Mensagem</label><textarea id="sb-msg" class="input grow" rows="4" maxlength="4000" aria-required="true"></textarea></div></div></form>
          <div class="dlg-f"><button class="btn primary" data-ok>${ic("spark")}Ler com IA</button></div></div>`,
    });
    const ta = $("#sb-msg", sub.dlg);
    const vai = () => {
      const t = ta.value.trim();
      if (!t) { recusar(ta); return; }
      finalizeThen(sub, () => lerCom({ texto: t }));
    };
    sub.dlg.addEventListener("click", (e) => { if (e.target.closest("[data-x]")) requestClose(sub, { force: true }); if (e.target.closest("[data-ok]")) vai(); });
    $("[data-sb-msg]", sub.dlg).addEventListener("submit", (e) => { e.preventDefault(); vai(); });
  }
  function escolherArquivos() {
    const inp = document.createElement("input");
    inp.type = "file"; inp.accept = "image/*,application/pdf"; inp.multiple = MULTI_PICK; inp.hidden = true;
    inp.addEventListener("change", () => { const fs = [...(inp.files || [])]; inp.remove(); if (fs.length) lerCom({ files: fs }); });
    inp.addEventListener("cancel", () => inp.remove());
    document.body.appendChild(inp); inp.click();
  }
  const go = async () => {
    if (L.lendo) return;
    const id = alvo(), nome = form.nome.value.trim(), d = $('input[name="sb-dur"]:checked', entry.dlg);
    let dur = 0;
    if (d && d.value === "outra") {
      const q = Math.trunc(+String((form.sbDurN && form.sbDurN.value) || "").replace(/\D+/g, "")), u = +(form.sbDurU && form.sbDurU.value) || 1;
      dur = q > 0 ? q * u : 0;
      if (!dur || dur > 3650) { err.hidden = false; err.textContent = "Diga quanto dura, até 10 anos."; if (form.sbDurN) recusar(form.sbDurN); return; }
    } else {
      dur = d && d.value ? +d.value : 0;
    }
    if (!id && !nome) { err.hidden = false; err.textContent = "Escreva o nome do novo."; recusar(form.nome); return; }
    try {
      const extra = {};
      if (!id && L.lido) { extra.details = L.lido.details; if (L.lido.cat) extra.cat = L.lido.cat; extra.source = "ia"; }
      if (!id && L.fotos.length) {
        travar(ok);
        try { extra.photos = []; for (const f of L.fotos) extra.photos.push(await uploadPhoto(new File([f.blob], "foto.jpg", { type: "image/jpeg" }))); }
        finally { ok.disabled = false; }
      }
      const volta = arq.find((x) => x.id === id), antes = volta && { ...comoEsta(volta), archived: volta.archived || undefined, replacedBy: volta.replacedBy };
      const res = await API.post(`api/items/${encodeURIComponent(it.id)}/substitute`, { ...(id ? { id } : { name: nome, ...extra }), ...(dur ? { dur } : {}) });
      setRev(res.rev); upsertItem(res.antigo); upsertItem(res.novo); derive();
      finalizeThen(entry, () => {
        if (sheet && sheet.itemId === it.id) irPara(res.novo.id);
        refreshAll();
        toast(res.reativado ? `${res.novo.name} de volta, no lugar de ${it.name}` : `${res.novo.name} no lugar de ${it.name}`, { action: "Desfazer", onAction: () => desfazSubst(res, antes) });
      });
    } catch (e) { err.hidden = false; err.textContent = e.message; }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); go(); });
  form.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.isComposing && e.target === form.nome) { e.preventDefault(); go(); } });
  guardaCampos(entry);
  entry.onClose = () => L.fotos.forEach((f) => URL.revokeObjectURL(f.url));
  entry.dlg.addEventListener("click", (e) => {
    if (e.target.closest("[data-x]")) requestClose(entry);
    if (e.target.closest("[data-ok]")) go();
    const rm = e.target.closest("[data-sb-rm]");
    if (rm) { const [f] = L.fotos.splice(+rm.dataset.sbRm, 1); if (f) URL.revokeObjectURL(f.url); pintaFotos(); }
    const imp = e.target.closest("[data-sb-imp]");
    if (!imp || imp.disabled || L.lendo) return;
    const k = imp.dataset.sbImp;
    if (k === "texto") colarMensagem();
    else if (k === "arquivos") escolherArquivos();
    else camera((files) => lerCom({ files }), { max: 6, title: "Digitalizar com IA" });
  });
}
