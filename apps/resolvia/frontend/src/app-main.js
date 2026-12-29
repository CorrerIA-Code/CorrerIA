// Entry point of the UI served by the ResolvIA app.
import "./shared/select-sheet.js"; // first: its Back comes before the app's
import "./shared/ha-theme.js"; // the background and the cards of the Home Assistant theme (the same file in all the apps)
import { tecladoCalmo } from "./shared/phone-keyboard.js"; // the keyboard of the phone does not leave the pages around the app scrolled
import "./shared/text-areas.js"; // the text fields keep the size the person left them (the same file in all the apps)
import "./core/resolvia-panel.js";
import { createAppHass, appEnv, textoDaEspera } from "./api/app-hass.js";
import { detectDark } from "./shared/connection.js";
import { opening } from "./shared/opening.js";

tecladoCalmo();

const root = document.getElementById("app");
const el = document.createElement("resolvia-panel");
el.env = appEnv();
el.narrow = window.innerWidth < 870;
window.addEventListener("resize", () => (el.narrow = window.innerWidth < 870));

// The logo that comes with the page, in the theme chosen here, until the screen is there or there is something to say
const showWaiting = (text) => {
  document.getElementById("boot").textContent = text;
  opening(!text, el._theme === "auto" ? detectDark() : el._theme === "dark");
};
showWaiting("");

createAppHass(
  (hass) => {
    el.hass = hass;
  },
  // before the screen is there: what it waits for (it opens by itself when the app or Home Assistant is back)
  (up, err) => showWaiting(textoDaEspera(up, err)),
).then((hass) => {
  el.hass = hass;
  root.replaceChildren(el);
  opening(false);
});
