// Entry point of the UI served by the MemorIA app.
import "./shared/select-sheet.js"; // first: its Back comes before the app's
import "./shared/ha-theme.js"; // the background and the cards of the Home Assistant theme (the same file in all the apps)
import { calmKeyboard } from "./shared/phone-keyboard.js"; // the keyboard of the phone does not leave the pages around the app scrolled
import "./shared/text-areas.js"; // the text fields keep the size the person left them (the same file in all the apps)
import "./core/memoria-app.js";
import { Api, appEnv } from "./api/api.js";
import { dialogFromUrl, historyInMemory } from "./core/window-only.js";

calmKeyboard();

// ?novo=<tipo>&janela=1 (o Adicionar do CorrerIA): só a janela de cadastro, com o histórico só na memória (o Voltar é do CorrerIA), antes de o app
// ler o history
const dialog = dialogFromUrl(location.search);
if (dialog) historyInMemory(window);

const root = document.getElementById("app");
const el = document.createElement("memoria-app");
el.janela = dialog;
el.env = appEnv();
el.api = new Api();
root.replaceChildren(el);
