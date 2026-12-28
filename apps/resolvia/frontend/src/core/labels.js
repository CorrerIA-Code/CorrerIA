// O que o componente e as partes dele perguntam sobre as janelas: quais são largas, o ícone de cada título e o nome de um campo que
// fecha.
export const VERSION = typeof __APP_VERSION__ === "string" ? __APP_VERSION__ : "dev";

/* As janelas de adicionar e de editar (.sheet.larga, até 1280 px a partir de 1000 px); as confirmações, as listas curtas e a Conversa ficam como
   estão */
export const JANELAS_LARGAS = new Set(["item", "customize", "bulk", "lista", "import", "crono"]);
export const fieldKeyOf = (field) => {
  const l = field && field.querySelector(":scope > .flabel");
  return l ? l.textContent.trim().replace(/\s*\(.*\)$/, "").replace(/s$/, "") : "";
};
