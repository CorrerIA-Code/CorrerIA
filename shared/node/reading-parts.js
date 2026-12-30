/* A leitura com IA em partes: numa resposta só, a IA para no meio de um texto comprido ou de muitas fotos. As partes vão uma por vez, e o que cada uma traz se junta. */
export const PHOTOS_A_REQUEST = 6;
const LINES = 120, CHARS = 12000;

/** O texto em partes, sem cortar uma linha; a linha comprida demais (tudo separado por vírgulas) se parte numa vírgula ou num espaço. */
export function textParts(text, { linhas: lines = LINES, letras: chars = CHARS } = {}) {
  const rows = [];
  for (let row of String(text || "").split("\n")) {
    while (row.length > chars) {
      const cut = row.lastIndexOf(",", chars - 1) + 1 || row.lastIndexOf(" ", chars - 1) + 1 || chars;
      rows.push(row.slice(0, cut));
      row = row.slice(cut);
    }
    rows.push(row);
  }
  const parts = [[]];
  let size = 0;
  for (const row of rows) {
    if (parts.at(-1).length >= lines || (size && size + row.length > chars)) {
      parts.push([]);
      size = 0;
    }
    parts.at(-1).push(row);
    size += row.length + 1;
  }
  return parts.map((p) => p.join("\n").trim()).filter(Boolean);
}

/**
 * Lê tudo, uma parte por vez: ler({texto, fotos}) -> o que veio. Falhou a primeira, o erro sobe; falhou outra, volta o que já foi lido com o que falta:
 * {partes: [o que veio de cada uma], resto: o texto por ler, fotosResto: quantas fotos do fim faltam}.
 */
export async function readInParts({ texto: text = "", fotos: photos = [] }, read, size) {
  const texts = text ? textParts(text, size) : [];
  const turns = Math.max(1, texts.length, Math.ceil(photos.length / PHOTOS_A_REQUEST));
  const parts = [];
  for (let n = 0; n < turns; n++) {
    try {
      parts.push(await read({ texto: texts[n] || "", fotos: photos.slice(n * PHOTOS_A_REQUEST, (n + 1) * PHOTOS_A_REQUEST) }));
    } catch (err) {
      if (!n) throw err;
      return { partes: parts, resto: texts.slice(n).join("\n"), fotosResto: Math.max(0, photos.length - n * PHOTOS_A_REQUEST) };
    }
  }
  return { partes: parts, resto: "", fotosResto: 0 };
}
