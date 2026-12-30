/* As sugestões embaixo de um campo. */
import { draw, html, chunks } from "../shared/lit.js";
import { noAccent } from "./photos.js";

/* Sugestões no visual do app, no lugar da lista do celular (<datalist>, que no Android abre fora do padrão): o campo com
   data-sug="<id do datalist>" mostra logo abaixo, dentro da janela, até 6 sugestões que combinam com o que foi digitado.
   Tocar numa preenche o campo (com os eventos input e change de sempre); sair do campo ou escolher fecha. */
let SUG = null; // {inp, box}
function sugClosing() { if (SUG) { SUG.box.remove(); SUG = null; } }
export const closeIdleSuggestions = () => { if (SUG && document.activeElement !== SUG.inp) sugClosing(); };
function sugShowList(inp) {
  const dl = document.getElementById(inp.dataset.sug), q = noAccent(inp.value);
  const ops = dl ? [...new Set([...dl.options].map(o => o.value))].filter(v => v && noAccent(v) !== q && (!q || noAccent(v).includes(q))).slice(0, 6) : [];
  if (!ops.length) { sugClosing(); return; }
  if (!SUG || SUG.inp !== inp || !SUG.box.isConnected) {
    sugClosing();
    const box = document.createElement('div');
    box.className = 'sug-box'; box.setAttribute('role', 'listbox');
    // embaixo do campo (ou da linha dele, quando o campo divide a linha com um botão)
    (inp.closest('.account-l, .prefix') || inp).insertAdjacentElement('afterend', box);
    SUG = { inp, box };
  }
  draw(chunks(ops.map(v => html`<button type="button" class="sug-op" role="option" data-sugv="${v}">${v}</button>`)), SUG.box);
}
const isSug = t => !!t.matches && t.matches('input[data-sug], textarea[data-sug]');
// O cursor que a janela já traz (o accessibility.js) não abre a lista por cima dela: ela espera a pessoa escrever ou tocar no campo
document.addEventListener('focusin', e => { if (isSug(e.target) && !window.accessibility?.placing) sugShowList(e.target); });
document.addEventListener('click', e => { if (!SUG && isSug(e.target)) sugShowList(e.target); });
document.addEventListener('input', e => { if (isSug(e.target)) sugShowList(e.target); });
// Os campos de número são de texto; o que não é dígito sai ao digitar
document.addEventListener('input', e => { if (e.target.matches && e.target.matches('#horizon-years, #per-behind, #per-front')) { const d = e.target.value.replace(/\D/g, ''); if (d !== e.target.value) e.target.value = d; } });
document.addEventListener('focusout', e => { if (SUG && e.target === SUG.inp) setTimeout(closeIdleSuggestions, 120); });
// o toque na sugestão não tira o foco do campo (pointerdown), e o campo recebe o valor como se fosse digitado
document.addEventListener('pointerdown', e => {
  const b = e.target.closest && e.target.closest('.sug-op');
  if (!b || !SUG) return;
  e.preventDefault();
  const inp = SUG.inp;
  inp.value = b.dataset.sugv;
  sugClosing();
  inp.dispatchEvent(new Event('input', { bubbles: true }));
  inp.dispatchEvent(new Event('change', { bubbles: true }));
  sugClosing();
}, true);
