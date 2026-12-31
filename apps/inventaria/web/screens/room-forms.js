/* As janelas de um cômodo. */
import { API } from "../api/server.js";
import { confirmBox, storeFields, storeBy, enableForm, openDialog, requestClose } from "../components/dialog.js";
import { dlgT } from "../components/item-row.js";
import { nav } from "../components/nav.js";
import { camera, imageFiles, pickFiles, uploadPhoto, wireDrop } from "../components/photos.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen, finalizeSwap } from "../components/viewer.js";
import { refreshAll } from "../core/render.js";
import { dialogAdded } from "../core/add-window.js";
import { D, S, derive, setRev, upsertRoom } from "../core/state.js";
import { colorField, freeRoomColor, roomColor } from "../helpers/colors.js";
import { $, CAMERA, cursorNo, ic, int, norm, plural, src } from "../helpers/format.js";
import { moveAt } from "../shared/drag-rows.js";
import { buildElement, draw, html, valorVivo } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { NAME } from "../shared/text-sizes.js";

// ------------------------------------------------------------------ cômodos
export const suggestCode = (name) => norm(name).replace(/[^a-z0-9]/g, "").slice(0, 3).toUpperCase();
export function openRoomNew() {
  const entry = openDialog({
    cls: "modal narrow", label: "Novo cômodo",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("rooms", `Novo cômodo`)}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-rn><div class="form">
          <div class="field"><label for="rn-name">Nome</label><textarea id="rn-name" class="input grow" rows="1" name="name" aria-required="true" maxlength="${NAME}" placeholder="Ex.: Garagem" autocomplete="off"></textarea></div>
          <div class="field"><label for="rn-code">Código</label><input id="rn-code" class="input" name="code" maxlength="4" autocomplete="off">
            <p class="help">De 1 a 4 letras. Vira o começo do código dos itens, como GAR-001.</p></div>
          ${colorField("rn-cor", freeRoomColor())}
          <div class="formerr" data-err hidden></div>
        </div></form>
        <div class="dlg-f"><button type="button" class="btn other" data-outro>${ic("plus")}Adicionar e abrir outro</button><button class="btn primary" data-ok>${ic("plus")}Adicionar</button></div></div>`,
  });
  const form = $("[data-rn]", entry.dlg);
  let touched = false;
  form.name.addEventListener("input", () => { if (!touched) form.code.value = suggestCode(form.name.value); });
  form.code.addEventListener("input", () => { touched = true; });
  form.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.matches("input") && !e.isComposing) { e.preventDefault(); go(); } }); // Enter cria, em qualquer campo
  cursorNo(form.name);
  // O outro cria o cômodo e deixa a janela limpa para o próximo (sem entrada nova no histórico)
  let isGoing = false; // O segundo toque, antes de a janela fechar, criaria outro cômodo
  const go = async (other = false) => {
    if (isGoing) return;
    const name = form.name.value.trim();
    const err = $("[data-err]", entry.dlg);
    if (!name) { err.hidden = false; err.textContent = "Dê um nome ao cômodo."; refuse(form.name); return; }
    isGoing = true;
    try {
      const color = (form.querySelector("input[name=cor]:checked") || {}).value || "";
      const res = await API.post("api/rooms", { name, code: form.code.value.trim() || suggestCode(name), ...(color ? { cor: color } : {}) });
      setRev(res.rev); S.rooms = res.rooms; derive();
      if (other) {
        refreshAll();
        form.name.value = ""; form.code.value = ""; touched = false; err.hidden = true;
        const free = form.querySelector(`input[name=cor][value="${freeRoomColor()}"]`); // o próximo com a próxima cor livre
        if (free) free.checked = true;
        storeFields(entry); // a janela limpa, com a cor nova, é o começo do próximo
        dialogAdded(res.room.name, res.room.id);
        toast("Adicionado. Pode adicionar o próximo.");
        isGoing = false;
        return;
      }
      finalizeThen(entry, () => { nav(`#/c/${encodeURIComponent(res.room.id)}`); toast(`${res.room.name} criado`); });
    } catch (e) { err.hidden = false; err.textContent = e.message; isGoing = false; }
  };
  enableForm(entry, form, go);
}

export function openRoomEdit(id) {
  const r = D.roomById.get(id);
  if (!r) return;
  // base e fotos: o updatedAt de quando abriu (o servidor recusa se o cômodo mudou em outro aparelho) e se a pessoa mexeu nas fotos: sem mexer, elas
  // não vão no pedido
  const R = { name: r.name, code: r.code, cor: roomColor(id), photos: (r.photos || []).map((p) => ({ ...p })), cover: r.cover || 0, dirty: false, uploading: 0, base: r.updatedAt || "", fotos: false };
  const hasTouched = () => { R.dirty = R.fotos = true; };
  const count = (D.byRoom.get(id) || []).length, before = `Mova ou apague ${count === 1 ? "o item" : `os ${int(count)} itens`}`;
  const entry = openDialog({
    cls: "modal", label: "Editar cômodo",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("rooms", `Editar cômodo`)}</h2><button class="btn ghost icon" data-re="cancel" tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b drop" data-re-form><div class="form">
          ${/* O Escolher fotos (e o Tirar foto) na linha do Nome e do Código */ ""}
          <div class="row2 re-line">
            <div class="field"><label for="re-name">Nome</label><textarea id="re-name" class="input grow" rows="1" name="name" aria-required="true" maxlength="${NAME}" .value=${valorVivo(R.name)}></textarea></div>
            <div class="field"><label for="re-code">Código</label><input id="re-code" class="input" name="code" maxlength="4" .value=${valorVivo(R.code)}></div>
            <div class="re-photos">${CAMERA ? html`<button type="button" class="btn" data-re="camera">${ic("camera")}Tirar foto</button>` : ""}<button type="button" class="btn" data-re="upload">${ic("image")}Escolher fotos</button></div>
          </div>
          ${colorField("re-cor", R.cor)}
          <div class="field"><span class="lbl">Fotos do cômodo</span><div data-slot="rphotos"></div></div>
          <div class="formerr" data-err hidden></div>
        </div></form>
        <div class="dlg-f"><button type="button" class="btn danger only-ic" data-re="delete" aria-label="Apagar cômodo" title="${count ? `${before} antes` : "Apagar cômodo"}">${ic("trash")}</button><button type="button" class="btn primary" data-re="save">${ic("check")}Salvar</button></div></div>`,
    guard: storeBy(() => R.dirty, () => save()),
  });
  const dlg = entry.dlg;
  const form = $("[data-re-form]", dlg);
  cursorNo(form.name);
  const renderPhotos = () => {
    draw(html`<ul class="opts">${R.photos.map((p, i) => html`<li class="rph" data-ordem="${i}">
          <img src="${src(p.file)}" alt="" loading="lazy" decoding="async">
          <textarea class="input grow" rows="1" data-re-label="${i}" placeholder="Legenda" aria-label="Legenda da foto" data-size="legenda" .value=${valorVivo(p.label || "")}></textarea>
          <button type="button" class="chip" data-re="cover" data-i="${i}" aria-pressed="${R.cover === i}">${ic("image", "sm")}${R.cover === i ? "Capa" : "Usar como capa"}</button>
          ${R.photos.length > 1 ? handle("foto", p.label || `foto ${i + 1}`) : html`<span class="grip-empty"></span>`}
          <button type="button" class="btn sm icon danger" data-re="rm" data-i="${i}" tabindex="-1" aria-label="Apagar foto">${ic("trash", "sm")}</button></li>`)}</ul>
        ${R.uploading ? html`<p class="rph-add muted rph-env"><span class="spin sm"></span> Enviando ${plural(R.uploading, "foto", "fotos")}…</p>` : ""}`, $('[data-slot="rphotos"]', dlg));
  };
  const addFiles = async (files) => {
    const all = [...(files || [])];
    files = imageFiles(all);
    if (files.length < all.length) toast(all.length === 1 ? "Escolha uma foto em JPG ou PNG." : `${plural(all.length - files.length, "arquivo não é imagem e ficou", "arquivos não são imagens e ficaram")} de fora.`, { error: true });
    if (!files.length) return;
    R.uploading += files.length; hasTouched(); renderPhotos();
    for (const f of files) {
      try { R.photos.push({ file: await uploadPhoto(f), label: "" }); } catch (e) { fail(e); }
      finally { R.uploading -= 1; if (document.contains(dlg)) renderPhotos(); }
    }
  };
  wireDrop(entry, form, addFiles);
  renderPhotos();
  form.addEventListener("input", (e) => {
    R.dirty = true;
    if (e.target.dataset.reLabel != null) { R.photos[+e.target.dataset.reLabel].label = e.target.value; R.fotos = true; }
    else if (e.target.name) R[e.target.name] = e.target.value;
  });
  const save = async () => {
    const err = $("[data-err]", dlg);
    if (!R.name.trim()) { err.hidden = false; err.textContent = "Dê um nome ao cômodo."; refuse($("#re-name", dlg)); return; }
    if (R.uploading) { toast("Espere as fotos terminarem de enviar."); return; }
    try {
      const res = await API.put(`api/rooms/${encodeURIComponent(id)}`, { name: R.name.trim(), code: R.code.trim().toUpperCase(), ...(R.cor ? { cor: R.cor } : {}), ...(R.fotos ? { photos: R.photos, cover: R.cover } : {}), _base: R.base });
      setRev(res.rev); upsertRoom(res.room); derive(); R.dirty = false;
      requestClose(entry, { force: true }); refreshAll(); toast("Cômodo salvo");
    } catch (e) {
      err.hidden = false; err.textContent = e.message;
      const current = e.status === 409 && e.data && e.data.room;
      if (!current) return;
      entry.conflict = current;
      err.append(buildElement(html`<div class="err-actions">
          <button type="button" class="btn sm" data-re="theirs">${ic("refresh", "sm")}Carregar a versão atual</button>
          <button type="button" class="btn sm" data-re="mine">${ic("check", "sm")}Salvar a minha mesmo assim</button></div>`));
      err.scrollIntoView({ block: "nearest" });
    }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); save(); });
  // A ordem das fotos pela alça (o evento `arrastou` do `arrastar`); a capa vai junto com a foto dela
  dlg.addEventListener("arrastou", (e) => {
    const { grupo: group, de: src, para: to, teclado: keyboard } = e.detail;
    if (group !== "foto" || !R.photos[src] || !R.photos[to]) return;
    const capa = R.photos[R.cover];
    moveAt(R.photos, src, to);
    R.cover = Math.max(0, R.photos.indexOf(capa)); hasTouched(); renderPhotos();
    if (keyboard) $(`.rph[data-ordem="${to}"] .grip`, dlg)?.focus();
  });
  dlg.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-re]");
    if (!b) return;
    const act = b.dataset.re, i = +b.dataset.i;
    if (act === "cancel") requestClose(entry);
    else if (act === "save") save();
    else if (act === "upload") pickFiles(addFiles);
    else if (act === "camera") camera(addFiles, { max: Infinity, title: "Fotos do cômodo" });
    else if (act === "cover") { R.cover = i; hasTouched(); renderPhotos(); }
    else if (act === "rm") { R.photos.splice(i, 1); if (R.cover === i) R.cover = 0; else if (R.cover > i) R.cover -= 1; hasTouched(); renderPhotos(); }
    // O cômodo mudou em outro aparelho enquanto a janela estava aberta
    else if (act === "theirs" || act === "mine") {
      const current = entry.conflict;
      upsertRoom(current); derive(); refreshAll();
      R.base = current.updatedAt || "";
      $("[data-err]", dlg).hidden = true;
      if (act === "mine") { save(); return; }
      finalizeSwap(entry, () => openRoomEdit(id));
    }
    else if (act === "delete") {
      if (count) { toast(`${before} de ${r.name} antes de apagar o cômodo.`, { error: true }); return; }
      const ok = await confirmBox({ title: `Apagar ${r.name}?`, ok: "Apagar cômodo", danger: true });
      if (!ok) return;
      try {
        const res = await API.del(`api/rooms/${encodeURIComponent(id)}`);
        setRev(res.rev); S.rooms = res.rooms; derive(); R.dirty = false;
        finalizeThen(entry, () => { nav("#/comodos"); toast("Cômodo apagado"); });
      } catch (er) { fail(er); }
    }
  });
}

// A alça (`alca`, o `.grip` com o `data-arrasta` do grupo); a linha é o pai mais perto com o `data-ordem` (o índice na lista que se grava); as
// linhas do mesmo grupo e do mesmo pai abrem espaço e, solta noutro lugar, a alça avisa pelo evento `arrastou` ({grupo, de, para, id}), que sobe até
// quem grava. Pelo ponteiro (o dedo e o mouse), como o `_dragStart` do ResolvIA; com o foco na alça, as setas para cima e para baixo andam uma
// posição (`teclado: true`).
export function handle(group, name) {
  return html`<button type="button" class="btn ghost icon sm grip" data-arrasta="${group}" tabindex="-1" aria-label="Arrastar ${name}" title="Arrastar para mudar a ordem">${ic("grip", "sm")}</button>`;
}
