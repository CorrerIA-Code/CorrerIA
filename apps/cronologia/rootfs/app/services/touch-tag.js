// De que item é uma etiqueta (o servidor, integrations/touch-tags.js, e a tela, touch-tag-ui.js, usam a mesma conta).
import { parseKind, foldText } from "./kinds.js";

export const READ_MS = 60000; // quanto o Ler agora espera

/** «remedio|dipirona|davi»; "" para o que não pode ter uma. */
export const tagKey = (kind, name, who) =>
  (kind === "rotina" || kind === "remedio") && foldText(name) ? `${kind}|${foldText(name).slice(0, 120)}|${foldText(who || "").slice(0, 40)}` : "";

/** A de um evento, como ele está no calendário. */
export const tagOfThe = (ev) => {
  const k = (ev && parseKind(ev.description)) || {};
  return tagKey(k.kind, ev && ev.summary, k.who);
};
