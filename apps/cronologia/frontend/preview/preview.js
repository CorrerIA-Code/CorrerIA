import "../src/shared/select-sheet.js";
import "../src/shared/ha-theme.js";
import "../src/shared/text-areas.js";
import "../src/components/when-picker.js";
import "../src/core/cronologia-app.js";
import { calmKeyboard } from "../src/shared/phone-keyboard.js";
import { MockApi } from "./mock-api.js";

calmKeyboard(); // no celular, nada abre o teclado sozinho, como no módulo

// Deep links for screenshots: cronologia-preview.html#/calendario
if (location.hash.length > 1) {
  history.replaceState({ rvDepth: 0, rvPath: location.hash.slice(1) }, "");
}
const el = document.createElement("cronologia-app");
el.env = { topbar: false };
el.api = new MockApi();
document.getElementById("app").appendChild(el);
