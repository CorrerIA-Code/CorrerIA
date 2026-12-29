/* Arrastar e soltar para mudar a ordem. */
import { API } from "../api/server.js";
import { refreshAll } from "../core/render.js";
import { D, S, derive, setRev } from "../core/state.js";
import { $ } from "../helpers/format.js";
import { aoPegarAlca, levarLinha, linhasIrmas, moverEm } from "../shared/drag-rows.js";
import { fail } from "./toast.js";

const linhasDe = (linha, g) => linhasIrmas(linha, "[data-ordem]").filter((x) => x.querySelector(`.grip[data-arrasta="${g}"]`));
const avisaArrastou = (grip, linha, alvo, teclado = false) => grip.dispatchEvent(new CustomEvent("arrastou", {
  bubbles: true, detail: { grupo: grip.dataset.arrasta, de: +linha.dataset.ordem, para: +alvo.dataset.ordem, id: linha.dataset.id || "", teclado } }));
aoPegarAlca((ev, grip) => {
  const linhas = linhasDe(grip.closest("[data-ordem]"), grip.dataset.arrasta);
  levarLinha(ev, grip, linhas, (de, para) => avisaArrastou(grip, linhas[de], linhas[para]), { borda: 70, passo: Infinity, presa: true });
});
// Na janela do navegador, antes do keyboard-keys.js: na alça, as setas mudam a ordem (nas linhas, elas andam pela lista). Com o Alt, é o accessibility.js, que
// também diz o lugar novo
window.addEventListener("keydown", (ev) => {
  const g = ev.target && ev.target.closest && ev.target.closest(".grip[data-arrasta]");
  if (!g || ev.altKey || (ev.key !== "ArrowUp" && ev.key !== "ArrowDown")) return;
  const linha = g.closest("[data-ordem]");
  if (!linha) return;
  const linhas = linhasDe(linha, g.dataset.arrasta), alvo = linhas[linhas.indexOf(linha) + (ev.key === "ArrowUp" ? -1 : 1)];
  ev.preventDefault(); ev.stopPropagation();
  if (alvo) avisaArrastou(g, linha, alvo, true);
}, true);
// os cômodos (Cômodos › Organizar): um movimento por vez (os seguidos entram na fila), pelo id da linha, e a linha movida fica
// no mesmo lugar da tela
let roomMoves = Promise.resolve();
document.addEventListener("arrastou", (e) => {
  if (e.detail.grupo !== "comodo") return;
  const { id, de, para, teclado } = e.detail, passo = teclado ? Math.sign(para - de) : null;
  roomMoves = roomMoves.then(() => moveRoomNow(id, passo, para));
});
async function moveRoomNow(id, passo, para) {
  const ids = D.rooms.map((r) => r.id);
  const i = ids.indexOf(id), j = passo != null ? i + passo : para;
  if (i < 0 || j < 0 || j >= ids.length || i === j) return;
  moverEm(ids, i, j);
  const rowOf = () => $(`#view [data-room-row="${CSS.escape(id)}"]`);
  const before = rowOf()?.getBoundingClientRect().top;
  try {
    const res = await API.post("api/rooms/order", { ids }); setRev(res.rev); S.rooms = res.rooms; derive(); refreshAll();
    const row = rowOf();
    if (!row) return;
    if (passo != null && before != null) window.scrollBy(0, row.getBoundingClientRect().top - before);
    row.classList.remove("moved"); // a linha é a mesma de uma pintura para a outra: sem isto, a segunda vez não acendia
    void row.offsetWidth;
    row.classList.add("moved");
    setTimeout(() => row.classList.remove("moved"), 1200);
    if (passo != null) $(".grip", row)?.focus({ preventScroll: true });
  } catch (e) { fail(e); }
}
