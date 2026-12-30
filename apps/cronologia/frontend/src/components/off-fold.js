// Inativos no fim, recolhidos (a regra de todos os apps da família): o que está desligado, oculto ou pausado de propósito sai do meio da lista e vai
// para uma seção no fim dela, fechada até tocar, com o nome e quantos são ("Ocultos (2)"). Fechada de novo a cada vez que o app abre; o mesmo jeito
// do "Tomados (n)" da Agora. Fora do Tab, como todo título que abre.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { icon } from "../helpers/icon.js";


/** The section of the n off ones at the end of a list (host: the app, for its open sections); rows() draws them. */
export function offFold(host, key, label, n, rows) {
  if (!n) return nothing;
  const open = !!(host._folds && host._folds[key]);
  const toggle = () => {
    host._folds = { ...(host._folds || {}), [key]: !open };
    host.requestUpdate();
  };
  return html`<button class="add-line done-fold off-fold" tabindex="-1" data-fold=${key} aria-expanded=${open ? "true" : "false"} @click=${toggle}>${icon(open ? "chevron-down" : "chevron-right")}<span>${label} (${n})</span></button>
    ${open ? rows() : nothing}`;
}
