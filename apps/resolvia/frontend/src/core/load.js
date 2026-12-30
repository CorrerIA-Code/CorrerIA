// Pedir ao servidor o que uma parte da tela mostra, e guardar nele o de uma tarefa. panel: o componente do app.
import { didNotSave, failedMsg } from "../helpers/util.js";

const hasServer = (panel) => !!(panel.hass && panel.hass.resolvia);

/** Pede, entrega a resposta a take e desenha; sem resposta, roda o failed. */
export async function loadInto(panel, type, take, failed) {
  if (!hasServer(panel)) return;
  try {
    take(await panel.hass.callWS({ type }));
  } catch {
    failed();
  }
  panel.requestUpdate();
}

/** Manda o de uma tarefa, entrega a resposta a take e desenha; não deu, diz («Não consegui guardar o lugar.»). True quando foi. */
export async function saveTask(panel, msg, take, what) {
  if (!hasServer(panel)) return false;
  try {
    take(await panel.hass.callWS(msg));
    panel.requestUpdate();
    return true;
  } catch (err) {
    didNotSave(panel, err, what, failedMsg(`Não consegui guardar ${what}.`, err));
    return false;
  }
}

/** O nome de antes, quando a tarefa mudou de nome. */
export const renamedFrom = (previous) => (previous != null ? { previous_summary: previous } : {});
