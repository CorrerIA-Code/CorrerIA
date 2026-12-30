// O tamanho que os serviços de fora aceitam, da tabela service-limits: aqui, só o do texto que vai ao Gemini Notebook. A mesma tabela que o CorrerIA lê.
export const TABLE = "service-limits";
const TEXT_BYTES = [50_000, 20_000_000]; // entre que valores o número faz sentido

/** Confere a tabela; lança um erro. */
export function checkTable(data) {
  const value = data && data.notebook && data.notebook.texto_bytes;
  if (!Number.isInteger(value) || value < TEXT_BYTES[0] || value > TEXT_BYTES[1]) throw new Error("o limite notebook.texto_bytes");
}

/** Quantos bytes cabem numa fonte de texto do Gemini Notebook. */
export const notebookTextMax = (tables) => tables.data(TABLE).notebook.texto_bytes;
