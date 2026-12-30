// O que o componente e as partes dele perguntam sobre as janelas: quais são largas, o ícone de cada título e o nome de um campo que
// fecha.
import { HEAD } from "./keys.js";

/* As janelas de adicionar e de editar (.sheet.larga, até 1280 px a partir de 1000 px); a ficha, as confirmações, as listas curtas e a Conversa ficam
   como estão */
export const JANELAS_LARGAS = new Set(["form", "todo", "pessoa", "demerit", "calendar", "catbulk", "extra", "prize", "import", "rvtodo"]);
/** The icon of a window, by its title. */
export const sheetIc = (t = "") =>
  /^Apagar/.test(t) ? "trash" : /^Comprei/.test(t) ? "package" : /^Mudar|^Editar/.test(t) ? "pencil" : /^Adicionar|^Novo|^Nova/.test(t) ? "plus" : /^Prêmio/.test(t) ? "gift" : /^Extrato|^Pontos/.test(t) ? "trophy" :
  /^Versões/.test(t) ? "archive-restore" : /^Backups/.test(t) ? "archive" : /^Trazer|^Revisar/.test(t) ? "list-checks" : /^Quem fez/.test(t) ? "users" : /^Feito em parte/.test(t) ? "circle-pause" : /^Qualquer hora/.test(t) ? "clock" : /^Personalizar/.test(t) ? "sliders-horizontal" :
  /Outlook|^Exportar/.test(t) ? "external-link" : /^Ordem/.test(t) ? "sliders-horizontal" : /calendário/i.test(t) ? "calendar-days" : /^Manutenção/.test(t) ? "wrench" : /^Lendo/.test(t) ? "scan-text" :
  /^Levar para o médico/.test(t) ? "stethoscope" : /^Falar|disse/.test(t) ? "mic" : /^Colar/.test(t) ? "clipboard-paste" : /^Tarefa/.test(t) ? "list-checks" : /^Conversa/.test(t) ? "message-circle" : "calendar";
export const foldKeyOf = (card) => {
  if (!card) return "";
  const head = card.firstElementChild && card.firstElementChild.matches(HEAD) ? card.firstElementChild : null;
  const t = head && (head.querySelector("h2, .overline") || head);
  return card.id || (card.dataset && card.dataset.card) || (t ? t.textContent.trim() : "");
};
export const fieldKeyOf = (field) => {
  const l = field && field.querySelector(":scope > .flabel, :scope > .flabel-row > .flabel");
  return l ? l.textContent.trim().replace(/\s*[(·].*$/, "").replace(/s$/, "") : "";
};
