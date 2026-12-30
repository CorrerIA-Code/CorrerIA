// O que se guarda de cada calendário: o nome, a cor, se está oculto e se ele já avisa no celular por outro aplicativo.
import { COLORS } from "../helpers/colors.js";
import { AVISAVAM } from "../services/notify-before.js";

/** As mudanças de um calendário, conferidas ({name, color, hidden, avisa}); null tira. */
export function cleanCalendar(raw) {
  if (!raw || typeof raw !== "object") throw Object.assign(new Error("ajustes inválidos"), { code: "invalid_format" });
  const out = {};
  if ("name" in raw) out.name = raw.name == null ? null : String(raw.name).trim().slice(0, 60) || null;
  if ("color" in raw) out.color = COLORS.includes(raw.color) ? raw.color : null;
  if ("hidden" in raw) out.hidden = raw.hidden ? true : null;
  if ("avisa" in raw) out.avisa = typeof raw.avisa === "boolean" ? raw.avisa : null;
  return out;
}

/**
 * Quem já usava: o calendário do Google e o do Outlook contavam como os que avisam sozinhos, e os outros, não. A resposta de cada um fica guardada,
 * uma vez só: nada muda, e ninguém é perguntado de novo. Daí em diante, quem diz é a pessoa. entities: o registro, {id: {platform}}.
 */
export function bringOldAnswers(store, entities) {
  const ids = Object.keys(entities);
  if (store.data.app.cal_perguntado || !ids.length) return false;
  for (const id of ids) if ((store.data.calendars[id] || {}).avisa === undefined) store.setCalendar(id, { avisa: AVISAVAM.has(entities[id].platform) });
  store.setApp({ cal_perguntado: true });
  return true;
}
