import "../src/shared/selectsheet.js";
import "../src/shared/hatema.js";
import "../src/shared/textareas.js";
import "../src/core/memoria-app.js";
import { MockApi } from "./mock-api.js";

// Deep links for screenshots: memoria-preview.html#/blocos
if (location.hash.length > 1) {
  history.replaceState({ rvDepth: 0, rvPath: location.hash.slice(1) }, "");
}
const el = document.createElement("memoria-app");
el.env = { topbar: false };
el.api = new MockApi();
document.getElementById("app").appendChild(el);
