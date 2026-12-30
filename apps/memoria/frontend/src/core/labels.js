// O que o componente e as partes dele perguntam sobre as janelas: quais são largas, o ícone de cada título e o nome de um campo que
// fecha.
import { INTERNET_RECIPE } from "../screens/recipe.js";

/** The icon of each screen (the family: every title with its icon). */
/* As janelas de adicionar e de editar (.sheet.is-wide, até 1280 px a partir de 1000 px); as confirmações, os menus, o link e a Conversa ficam como
   estão. A da folha (pagemenu: o horário, o Fica no Agora, o bloco e as opções) também */
export const WIDE_DIALOGS = new Set(["new", "block", "category", "bulk", "pagemenu", "compras", "cardapio", "cardapiodia", "cardapiorepetir", "fazer", "outro", "wifi"]);
/** The icon of each window, by its title. */
export const sheetIc = (title = "") =>
  /^Novo|^Nova/.test(title) ? "plus" : /^Folha/.test(title) ? "notebook-text" : /^Alterar/.test(title) ? "pencil" : /^Ajustes/.test(title) ? "sliders-horizontal" :
  { "Adicionar link": "link", [INTERNET_RECIPE]: "chef-hat", Categoria: "tag", "Colar mensagem": "clipboard-paste", Falar: "mic", "Lendo…": "scan-text", "Organizando…": "sparkles", "Transcrevendo…": "mic", "Revisar folha": "list-checks", "Versões anteriores": "archive-restore", Backups: "archive" }[title] || "notebook";
export const fieldKeyOf = (field) => {
  const l = field && field.querySelector(":scope > .flabel");
  // Um título que muda com a escolha (Cômodo/Cômodos, Equipamento/Equipamentos) guarda pelo data-chave
  if (l && field.dataset && field.dataset.chave) return field.dataset.chave;
  return l ? l.textContent.trim().replace(/\s*\(.*\)$/, "") : "";
};

/** O horário digitado: só os números, com os dois pontos antes dos minutos (0710 → 07:10, 7h10 → 7:10). */
export const typedTime = (v) => {
  const d = String(v || "").replace(/\D/g, "").slice(0, 4);
  return d.length > 2 ? `${d.slice(0, d.length - 2)}:${d.slice(-2)}` : d;
};
