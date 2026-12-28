import "../src/shared/selectsheet.js";
import "../src/shared/hatema.js";
import "../src/shared/textareas.js";
import "../src/components/whenpick.js";
import "../src/core/cronologia-app.js";
import { MockApi } from "./mock-api.js";

// Deep links for screenshots: cronologia-preview.html#/calendario
if (location.hash.length > 1) {
  history.replaceState({ rvDepth: 0, rvPath: location.hash.slice(1) }, "");
}
const el = document.createElement("cronologia-app");
el.env = { topbar: false };
el.api = new MockApi();
document.getElementById("app").appendChild(el);
