// Um texto sem acento e em minúsculas, para comparar dois nomes escritos de jeitos diferentes. Não usa nada do Node: a tela também importa.

/** Sem acento e em minúsculas, com os espaços como vieram. */
export const foldKeepSpaces = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

/** O mesmo, sem os espaços das pontas. */
export const foldTrim = (s) => foldKeepSpaces(s).trim();

/** O mesmo, com um espaço só entre as palavras. */
export const fold = (s) => foldKeepSpaces(s).replace(/\s+/g, " ").trim();
