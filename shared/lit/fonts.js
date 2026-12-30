// Same typography as InventarIA: Barlow for text, Barlow Condensed for titles, numbers and times. Font files ship inside
// the app (work offline). @font-face does not work inside shadow roots, so it goes in document.head.
import barlow400 from "../../fonts/barlow-400.woff2";
import barlow500 from "../../fonts/barlow-500.woff2";
import barlow600 from "../../fonts/barlow-600.woff2";
import cond500 from "../../fonts/barlow-condensed-500.woff2";
import cond600 from "../../fonts/barlow-condensed-600.woff2";
import cond700 from "../../fonts/barlow-condensed-700.woff2";
import { APP } from "../core/app.js";

const FALLBACK = `system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`;
export const FONT_BODY = `"${APP.letra} Barlow", ${FALLBACK}`;
export const FONT_DISPLAY = `"${APP.letra} Barlow Condensed", ${FALLBACK}`;
/** The handwriting: only the apps with the pages of the notebook load it (core/fonts.js). */
export const FONT_HAND = `"${APP.letra} Caveat", "Segoe Print", "Bradley Hand", cursive`;

/** mais: the other faces of the app, [name, file, weight]. */
export function ensureFonts(more = []) {
  const id = `${APP.chave}-fonts`;
  if (document.getElementById(id)) return;
  const face = ([name, src, weight]) =>
    `@font-face{font-family:"${APP.letra} ${name}";src:url(${JSON.stringify(src)}) format("woff2");font-weight:${weight};font-style:normal;font-display:swap}`;
  const style = document.createElement("style");
  style.id = id;
  style.textContent = [
    ["Barlow", barlow400, 400],
    ["Barlow", barlow500, 500],
    ["Barlow", barlow600, "600 900"],
    ["Barlow Condensed", cond500, 500],
    ["Barlow Condensed", cond600, 600],
    ["Barlow Condensed", cond700, "700 900"],
    ...more,
  ]
    .map(face)
    .join("\n");
  document.head.appendChild(style);
}
