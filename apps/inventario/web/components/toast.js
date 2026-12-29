/* O aviso que aparece e some (toast). */
import { $, ic } from "../helpers/format.js";
import { desenhar, html } from "../shared/lit.js";
import { stack } from "./fields.js";

// ------------------------------------------------------------------ avisos
function toastBox() {
  let box = document.getElementById("toasts");
  if (!box) {
    box = document.createElement("div");
    box.className = "toasts"; box.id = "toasts";
    box.setAttribute("role", "status"); box.setAttribute("aria-live", "polite");
    document.body.append(box);
  }
  return box;
}
export function toast(msg, opts = {}) {
  const box = toastBox();
  const el = document.createElement("div");
  el.className = "toast" + (opts.error ? " err" : "");
  desenhar(html`<span class="tmsg">${msg}</span>${opts.action ? html`<button type="button">${ic(opts.icon || "back", "sm")}${opts.action}</button>` : ""}`, el);
  let done = false;
  const close = () => { if (!done) { done = true; el.remove(); } };
  if (opts.action) el.querySelector("button").addEventListener("click", () => { close(); opts.onAction && opts.onAction(); });
  box.append(el);
  while (box.children.length > 3) box.firstElementChild.remove();
  showToasts();
  setTimeout(close, opts.ms || (opts.action ? 8000 : 3800));
  return close;
}
export const fail = (e) => toast(e?.message || String(e), { error: true, ms: 7000 });
// Quem rola numa janela: o miolo ou, na tela baixa (o teclado aberto), a janela inteira, com o pé junto (o style.css)
export const rolaDaJanela = (dlg) => { const d = $(".dlg", dlg); return d && /auto|scroll/.test(getComputedStyle(d).overflowY) ? d : $(".dlg-b", dlg); };
export function showToasts() {
  // Janelas abertas ficam numa camada acima da página; os avisos vão para dentro da janela de cima
  // para aparecer (e o botão "Desfazer" funcionar) mesmo com o editor aberto.
  const box = toastBox();
  const host = (stack.length && stack[stack.length - 1].dlg) || document.body;
  if (box.parentElement !== host) host.append(box);
}
