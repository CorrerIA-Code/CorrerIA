// O desenho de um ícone nos três apps em Lit: cada um diz o conjunto dele e o que aparece quando o nome não existe (o helpers/icon.js).
import { html, unsafeSVG } from "../../vendor/lit-all.min.js";

export const makeIcon = (drawings, spare) => (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(drawings[name] || drawings[spare] || "")}</svg>`;
