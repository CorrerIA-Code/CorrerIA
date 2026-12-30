/* Arrastar e soltar para mudar a ordem. */
import { API } from "../api/server.js";
import { refreshAll } from "../core/render.js";
import { D, S, derive, setRev } from "../core/state.js";
import { $ } from "../helpers/format.js";
import { onGrabHandle, moveRow, siblingRows, moveAt } from "../shared/drag-rows.js";
import { fail } from "./toast.js";

const rowsOf = (row, g) => siblingRows(row, "[data-ordem]").filter((x) => x.querySelector(`.grip[data-arrasta="${g}"]`));
const notifyDragged = (grip, row, target, keyboard = false) => grip.dispatchEvent(new CustomEvent("arrastou", {
  bubbles: true, detail: { grupo: grip.dataset.arrasta, de: +row.dataset.ordem, para: +target.dataset.ordem, id: row.dataset.id || "", teclado: keyboard } }));
onGrabHandle((ev, grip) => {
  const rows = rowsOf(grip.closest("[data-ordem]"), grip.dataset.arrasta);
  moveRow(ev, grip, rows, (src, to) => notifyDragged(grip, rows[src], rows[to]), { borda: 70, passo: Infinity, presa: true });
});
// Na janela do navegador, antes do keyboard-keys.js: na alça, as setas mudam a ordem (nas linhas, elas andam pela lista). Com o Alt, é o accessibility.js, que
// também diz o lugar novo
window.addEventListener("keydown", (ev) => {
  const g = ev.target && ev.target.closest && ev.target.closest(".grip[data-arrasta]");
  if (!g || ev.altKey || (ev.key !== "ArrowUp" && ev.key !== "ArrowDown")) return;
  const row = g.closest("[data-ordem]");
  if (!row) return;
  const rows = rowsOf(row, g.dataset.arrasta), target = rows[rows.indexOf(row) + (ev.key === "ArrowUp" ? -1 : 1)];
  ev.preventDefault(); ev.stopPropagation();
  if (target) notifyDragged(g, row, target, true);
}, true);
// os cômodos (Cômodos › Organizar): um movimento por vez (os seguidos entram na fila), pelo id da linha, e a linha movida fica
// no mesmo lugar da tela
let roomMoves = Promise.resolve();
document.addEventListener("arrastou", (e) => {
  if (e.detail.grupo !== "comodo") return;
  const { id, de: src, para: to, teclado: keyboard } = e.detail, step = keyboard ? Math.sign(to - src) : null;
  roomMoves = roomMoves.then(() => moveRoomNow(id, step, to));
});
async function moveRoomNow(id, step, to) {
  const ids = D.rooms.map((r) => r.id);
  const i = ids.indexOf(id), j = step != null ? i + step : to;
  if (i < 0 || j < 0 || j >= ids.length || i === j) return;
  moveAt(ids, i, j);
  const rowOf = () => $(`#view [data-room-row="${CSS.escape(id)}"]`);
  const before = rowOf()?.getBoundingClientRect().top;
  try {
    const res = await API.post("api/rooms/order", { ids }); setRev(res.rev); S.rooms = res.rooms; derive(); refreshAll();
    const row = rowOf();
    if (!row) return;
    if (step != null && before != null) window.scrollBy(0, row.getBoundingClientRect().top - before);
    row.classList.remove("moved"); // a linha é a mesma de uma pintura para a outra: sem isto, a segunda vez não acendia
    void row.offsetWidth;
    row.classList.add("moved");
    setTimeout(() => row.classList.remove("moved"), 1200);
    if (step != null) $(".grip", row)?.focus({ preventScroll: true });
  } catch (e) { fail(e); }
}
