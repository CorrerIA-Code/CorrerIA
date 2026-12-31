/* O Colar mensagem: a janela em que a pessoa cola um texto para a IA ler. */
import { $, ic } from "../helpers/format.js";
import { html, valorVivo } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { openDialog, requestClose } from "./dialog.js";
import { dlgT } from "./item-row.js";
import { finalizeThen } from "./viewer.js";
import { TEXT } from "../shared/text-sizes.js";

// onRead(texto): depois de a janela fechar; draft: o texto que a IA não conseguiu ler, para a pessoa mudar
export function pasteMessage(onRead, draft = "") {
  const entry = openDialog({
    cls: "modal narrow", label: "Colar mensagem",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("paste", "Colar mensagem")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-paste-form><div class="form">
          <div class="field"><label for="paste-text">Mensagem</label><textarea id="paste-text" class="input grow" rows="4" maxlength="${TEXT}" aria-required="true" .value=${valorVivo(draft)}></textarea></div></div></form>
        <div class="dlg-f"><button type="button" class="btn primary" data-ok>${ic("spark")}Ler com IA</button></div></div>`,
  });
  const field = $("#paste-text", entry.dlg);
  const read = () => {
    const message = field.value.trim();
    if (!message) { refuse(field); return; }
    finalizeThen(entry, () => onRead(message));
  };
  entry.dlg.addEventListener("click", (e) => { if (e.target.closest("[data-x]")) requestClose(entry, { force: true }); if (e.target.closest("[data-ok]")) read(); });
  $("[data-paste-form]", entry.dlg).addEventListener("submit", (e) => { e.preventDefault(); read(); });
}
