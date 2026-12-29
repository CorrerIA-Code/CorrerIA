/* As sugestões embaixo de um campo. */
import { norm } from "../helpers/format.js";
import { desenhar, html, keyed } from "../shared/lit.js";

// ------------------------------------------------------------------ sugestões no visual do app
// No lugar da lista do celular (<datalist>, que no Android abre fora do padrão), como no GerencIA: o campo com
// data-sug="<id do datalist>" mostra logo abaixo, dentro da janela, até 6 sugestões que combinam com o que foi
// digitado (sem acento); ao entrar num campo que já tem uma delas, as outras. Tocar numa preenche o campo (com os
// eventos input e change de sempre); sair do campo, Esc ou escolher fecha. No teclado, as setas marcam uma e o Enter escolhe.
export let SUG = null; // {inp, box, at, press}
export function sugClose() { if (SUG) { SUG.box.remove(); SUG = null; } }
function sugShow(inp, entering = false) {
  const dl = document.getElementById(inp.dataset.sug), cur = norm(inp.value.trim());
  const all = dl ? [...new Set([...dl.options].map((o) => o.value))].filter(Boolean) : [];
  const q = entering && all.some((v) => norm(v) === cur) ? "" : cur;
  const ops = all.filter((v) => norm(v) !== cur && (!q || norm(v).includes(q))).slice(0, 6);
  if (!ops.length) { sugClose(); return; }
  const fresh = !SUG || SUG.inp !== inp || !SUG.box.isConnected;
  if (fresh) {
    sugClose();
    const box = document.createElement("div");
    box.className = "sug-box";
    box.setAttribute("role", "listbox");
    if (inp.id) box.id = `${inp.id}-sug`;
    // embaixo do campo (ou da linha dele, quando o campo divide a linha com outros, como no Catalogar)
    (inp.closest(".frow2") || inp).insertAdjacentElement("afterend", box);
    SUG = { inp, box, at: -1, press: false };
  }
  SUG.at = -1;
  desenhar(keyed({}, ops.map((v) => html`<button type="button" class="sug-op" role="option" tabindex="-1" data-sugv="${v}">${v}</button>`)), SUG.box); // de novo: a marcada pelas setas não passa para a lista nova
  if (fresh) requestAnimationFrame(() => { if (SUG && SUG.box.isConnected) SUG.box.scrollIntoView({ block: "nearest" }); });
}
export function sugPick(b) {
  if (!SUG) return;
  const inp = SUG.inp;
  inp.value = b.dataset.sugv;
  sugClose();
  inp.dispatchEvent(new Event("input", { bubbles: true }));
  inp.dispatchEvent(new Event("change", { bubbles: true }));
  sugClose(); // o input acima mostraria as que ainda combinam: escolher fecha
}
const isSug = (t) => t && t.matches && t.matches("input[data-sug]");
// o cursor que a janela já traz (o accessibility.js) não abre a lista por cima dela: ela espera a pessoa escrever ou tocar no campo
document.addEventListener("focusin", (e) => { if (isSug(e.target) && !window.accessibility?.placing) sugShow(e.target, true); });
document.addEventListener("click", (e) => { if (!SUG && isSug(e.target)) sugShow(e.target, true); });
document.addEventListener("input", (e) => { if (isSug(e.target) && document.activeElement === e.target) sugShow(e.target); });
document.addEventListener("focusout", (e) => {
  if (!SUG || e.target !== SUG.inp) return;
  setTimeout(() => { if (SUG && !SUG.press && document.activeElement !== SUG.inp) sugClose(); }, 150);
});
// o toque na sugestão não tira o foco do campo (o teclado do celular fica); arrastar para rolar não escolhe
document.addEventListener("pointerdown", (e) => {
  const b = e.target.closest && e.target.closest(".sug-op");
  if (!b || !SUG) return;
  e.preventDefault();
  SUG.press = true;
}, true);
document.addEventListener("mousedown", (e) => { if (e.target.closest && e.target.closest(".sug-op")) e.preventDefault(); }, true);
const sugRelease = () => { if (SUG) { SUG.press = false; if (document.activeElement !== SUG.inp) sugClose(); } };
document.addEventListener("pointercancel", sugRelease, true);
document.addEventListener("pointerup", () => { if (SUG && SUG.press) setTimeout(sugRelease, 300); }, true); // depois do clique
document.addEventListener("click", (e) => {
  const b = e.target.closest && e.target.closest(".sug-op");
  if (!b || !SUG || !SUG.box.contains(b)) return;
  e.preventDefault();
  e.stopPropagation();
  sugPick(b);
}, true);
