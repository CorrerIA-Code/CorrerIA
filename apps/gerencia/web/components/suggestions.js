/* As sugestões embaixo de um campo. */
import { desenhar, html, pedacos } from "../shared/lit.js";
import { semAcento } from "./photos.js";

/* Sugestões no visual do app, no lugar da lista do celular (<datalist>, que no Android abre fora do padrão): o campo com
   data-sug="<id do datalist>" mostra logo abaixo, dentro da janela, até 6 sugestões que combinam com o que foi digitado.
   Tocar numa preenche o campo (com os eventos input e change de sempre); sair do campo ou escolher fecha. */
let SUG = null; // {inp, box}
function sugFechar() { if (SUG) { SUG.box.remove(); SUG = null; } }
export const closeIdleSuggestions = () => { if (SUG && document.activeElement !== SUG.inp) sugFechar(); };
function sugMostrar(inp) {
  const dl = document.getElementById(inp.dataset.sug), q = semAcento(inp.value);
  const ops = dl ? [...new Set([...dl.options].map(o => o.value))].filter(v => v && semAcento(v) !== q && (!q || semAcento(v).includes(q))).slice(0, 6) : [];
  if (!ops.length) { sugFechar(); return; }
  if (!SUG || SUG.inp !== inp || !SUG.box.isConnected) {
    sugFechar();
    const box = document.createElement('div');
    box.className = 'sug-box'; box.setAttribute('role', 'listbox');
    // embaixo do campo (ou da linha dele, quando o campo divide a linha com um botão)
    (inp.closest('.conta-l, .pref') || inp).insertAdjacentElement('afterend', box);
    SUG = { inp, box };
  }
  desenhar(pedacos(ops.map(v => html`<button type="button" class="sug-op" role="option" data-sugv="${v}">${v}</button>`)), SUG.box);
}
const isSug = t => !!t.matches && t.matches('input[data-sug], textarea[data-sug]');
// O cursor que a janela já traz (o accessibility.js) não abre a lista por cima dela: ela espera a pessoa escrever ou tocar no campo
document.addEventListener('focusin', e => { if (isSug(e.target) && !window.accessibility?.placing) sugMostrar(e.target); });
document.addEventListener('click', e => { if (!SUG && isSug(e.target)) sugMostrar(e.target); });
document.addEventListener('input', e => { if (isSug(e.target)) sugMostrar(e.target); });
// Os campos de número são de texto; o que não é dígito sai ao digitar
document.addEventListener('input', e => { if (e.target.matches && e.target.matches('#hz-anos, #per-atras, #per-frente')) { const d = e.target.value.replace(/\D/g, ''); if (d !== e.target.value) e.target.value = d; } });
document.addEventListener('focusout', e => { if (SUG && e.target === SUG.inp) setTimeout(closeIdleSuggestions, 120); });
// o toque na sugestão não tira o foco do campo (pointerdown), e o campo recebe o valor como se fosse digitado
document.addEventListener('pointerdown', e => {
  const b = e.target.closest && e.target.closest('.sug-op');
  if (!b || !SUG) return;
  e.preventDefault();
  const inp = SUG.inp;
  inp.value = b.dataset.sugv;
  sugFechar();
  inp.dispatchEvent(new Event('input', { bubbles: true }));
  inp.dispatchEvent(new Event('change', { bubbles: true }));
  sugFechar();
}, true);
