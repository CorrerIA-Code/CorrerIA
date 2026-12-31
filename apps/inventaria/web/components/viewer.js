/* A foto em tela cheia. */
import { API } from "../api/server.js";
import { refreshAll } from "../core/render.js";
import { D, aiOn, derive, setRev, upsertRoom, vl } from "../core/state.js";
import { $, PREVIEW, ic, money, plural, src } from "../helpers/format.js";
import { openCatalog } from "../screens/catalog.js";
import { openEditor } from "../screens/item-editor.js";
import { draw, html, keyed, valorVivo } from "../shared/lit.js";
import { confirmBox, finalize, inheritEntry, ignorePops, openDialog, requestClose, setInherit, setIgnorePops } from "./dialog.js";
import { stack } from "./fields.js";
import { nav } from "./nav.js";
import { fail, toast } from "./toast.js";

// ------------------------------------------------------------------ visualizador de fotos
export function openViewer({ photos, index = 0, roomId = null }) {
  let i = Math.max(0, Math.min(index, photos.length - 1));
  const entry = openDialog({ cls: "viewer", label: "Foto", html: html`<div class="vwrap"></div>` });
  const wrap = $(".vwrap", entry.dlg);
  const render = () => {
    const p = photos[i];
    const its = D.photoItems.get(p.file) || [];
    const room = roomId ? D.roomById.get(roomId) : null;
    const isCover = room && (room.cover || 0) === i;
    // o cursor fora da legenda (data-no-cursor): as setas passam as fotos assim que elas abrem
    draw(html`
        <div class="vtop"><span class="cap">${p.label || (room ? room.name : "Foto")}</span>${photos.length > 1 ? html`<span class="pos">${i + 1} de ${photos.length}</span>` : ""}
          ${PREVIEW ? "" : html`<a class="btn icon" href="${src(p.file, "photos")}" target="_blank" rel="noopener" aria-label="Abrir em tamanho original">${ic("download")}</a>`}
          <button type="button" class="btn icon" data-v="close" tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="vimg">${keyed(p.file, html`<img src="${src(p.file, "photos")}" alt="${p.label || ""}" decoding="async" fetchpriority="high" draggable="false">`)}
          ${photos.length > 1 ? html`<button type="button" class="btn icon vnav prev" data-v="prev" aria-label="Foto anterior">${ic("back")}</button><button type="button" class="btn icon vnav next" data-v="next" aria-label="Próxima foto">${ic("chev")}</button>` : ""}</div>
        <div class="vside">
          ${room ? html`<div class="field"><label for="v-label">Legenda</label><input id="v-label" class="input" data-no-cursor data-v-label .value=${valorVivo(p.label || "")} placeholder="Ex.: Estante do lado da janela"></div>` : ""}
          <div><h3>${its.length ? plural(its.length, "item nesta foto", "itens nesta foto") : "Nenhum item usa esta foto"}</h3>
            ${its.length ? html`<ul class="vlist">${its.map((it) => html`<li><a href="#/i/${encodeURIComponent(it.id)}" data-v="item"><span>${it.name}</span><span class="v">${money(vl(it))}</span></a></li>`)}</ul>` : ""}</div>
          ${room ? html`<div class="vacts">
            <button type="button" class="btn primary" data-v="additem">${ic("plus")}Adicionar item com esta foto</button>
            ${aiOn() ? html`<button type="button" class="btn" data-v="catalog">${ic("scan")}Catalogar esta foto com IA</button>` : ""}
            <button type="button" class="btn" data-v="cover" ?disabled=${isCover}>${ic("image")}${isCover ? "Capa do cômodo" : "Usar como capa do cômodo"}</button>
            <button type="button" class="btn danger" data-v="remove">${ic("trash")}Tirar do cômodo</button></div>` : ""}
        </div>`, wrap);
  };
  const step = (d) => { if (photos.length > 1) { i = (i + d + photos.length) % photos.length; render(); } };
  // Base, o updatedAt das fotos que estão na tela: se o cômodo mudou em outro aparelho, o servidor recusa e aparecem as de agora
  let base = (D.roomById.get(roomId) || {}).updatedAt || "";
  const use = (room) => { upsertRoom(room); derive(); refreshAll(); base = room.updatedAt || ""; return room; };
  // Uma mudança por vez, montada com o cômodo de agora: a legenda escrita e, em seguida, o toque na capa iam com a mesma base, e a segunda era recusada
  // como «alterado em outro aparelho»
  let queue = Promise.resolve();
  const saveRoomPhotos = (change) => (queue = queue.then(() => saveNow(change)));
  const at = (room, file) => Math.max(0, (room.photos || []).findIndex((p) => p.file === file));
  const saveNow = async (change) => {
    try { const res = await API.put(`api/rooms/${encodeURIComponent(roomId)}`, { ...change(D.roomById.get(roomId)), _base: base }); setRev(res.rev); return use(res.room); }
    catch (e) {
      const current = e.status === 409 && e.data && e.data.room;
      if (current) { photos = use(current).photos || []; i = Math.max(0, Math.min(i, photos.length - 1)); if (photos.length) render(); else requestClose(entry, { force: true }); }
      fail(current ? "Este cômodo foi alterado em outro aparelho. Confira as fotos e tente de novo." : e);
      return null;
    }
  };
  entry.dlg.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-v]");
    if (!b) return;
    const act = b.dataset.v;
    const p = photos[i];
    if (act === "close") requestClose(entry, { force: true });
    else if (act === "prev") step(-1);
    else if (act === "next") step(1);
    else if (act === "item") { e.preventDefault(); const href = b.getAttribute("href"); finalizeThen(entry, () => nav(href)); }
    else if (act === "additem") finalizeThen(entry, () => openEditor({ room: roomId, photos: [p.file] }));
    else if (act === "catalog") finalizeThen(entry, () => openCatalog({ room: roomId, file: p.file }));
    else if (act === "cover") { const r = await saveRoomPhotos((room) => ({ cover: at(room, p.file) })); if (r) { render(); toast("Capa do cômodo atualizada"); } }
    else if (act === "remove") {
      const ok = await confirmBox({ title: "Tirar a foto do cômodo?", body: "Os itens que usam esta foto continuam com ela.", ok: "Tirar do cômodo", danger: true });
      if (!ok) return;
      const r = await saveRoomPhotos((room) => {
        const list = (room.photos || []).filter((x) => x.file !== p.file), cover = room.cover || 0, k = at(room, p.file);
        return { photos: list, cover: Math.min(k < cover ? cover - 1 : k === cover ? 0 : cover, Math.max(0, list.length - 1)) };
      });
      if (r) { photos = r.photos; if (!photos.length) { requestClose(entry, { force: true }); return; } i = Math.min(i, photos.length - 1); render(); toast("Foto retirada do cômodo"); }
    }
  });
  entry.dlg.addEventListener("change", async (e) => {
    if (!e.target.matches("[data-v-label]")) return;
    const { file } = photos[i], label = e.target.value.trim();
    const r = await saveRoomPhotos((room) => ({ photos: (room.photos || []).map((p) => (p.file === file ? { ...p, label } : p)) }));
    if (r) { photos = r.photos; toast("Legenda salva"); }
  });
  entry.dlg.addEventListener("keydown", (e) => {
    if (e.target.matches("input")) return;
    if (e.key === "ArrowLeft") step(-1);
    if (e.key === "ArrowRight") step(1);
  });
  let sx = null;
  entry.dlg.addEventListener("pointerdown", (e) => { if (e.target.closest(".vimg")) sx = e.clientX; });
  entry.dlg.addEventListener("pointerup", (e) => { if (sx != null) { const dx = e.clientX - sx; if (Math.abs(dx) > 50) step(dx < 0 ? 1 : -1); sx = null; } });
  render();
}
/* A janela que o Adicionar abre ficava com uma entrada nova no histórico, posta depois do voltar do Adicionar, sem um toque; o Chrome pula essa
   entrada, e o Voltar saía do app. Aqui a janela de baixo sai sem voltar no histórico, e a nova herda a entrada dela (o openDialog troca em vez de
   pôr). Se fn não abrir uma janela, a entrada que sobrou sai. */
export function finalizeSwap(entry, fn) {
  if (!(entry.pushed && !entry.jaSaiu && stack[stack.length - 1] === entry && history.state && history.state.invModal === stack.length)) { finalizeThen(entry, fn); return; }
  entry.closing = true;
  entry.pushed = false;
  finalize(entry);
  setInherit(true);
  try { fn(); } finally {
    if (inheritEntry) { setInherit(false); setIgnorePops(ignorePops + 1); history.back(); }
  }
}
export function finalizeThen(entry, fn) {
  // fecha a janela já (sem esperar o voltar do histórico) e segue
  entry.closing = true;
  if (entry.pushed && !entry.jaSaiu && history.state && history.state.invModal) {
    entry.awaitingPop = true;
    let ran = false;
    const done = () => { if (ran) return; ran = true; window.removeEventListener("popstate", done); setTimeout(fn, 0); };
    window.addEventListener("popstate", done);
    history.back();
    setTimeout(() => { if (stack.includes(entry)) finalize(entry); done(); }, 700);
  } else { finalize(entry); fn(); }
}
