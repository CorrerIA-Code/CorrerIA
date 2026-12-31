// Quanto cabe num pedido da tela. O Home Assistant corta o de mais de 16 MB que vai a um módulo em Python, e a resposta não diz o porquê: o que passa
// disso vai em mais de um pedido ou, numa mensagem só, é dito antes de mandar.
const MOST = 15 * 1024 * 1024; // com folga para o resto do pedido
const sizeOf = (file) => String((file && (file.b64 || file.data)) || file || "").length;

/** Os arquivos em grupos que cabem num pedido; um grande demais sozinho fica no grupo dele. */
export function inRequests(files, most = MOST) {
  const groups = [[]];
  let size = 0;
  for (const file of files) {
    const n = sizeOf(file);
    if (groups.at(-1).length && size + n > most) {
      groups.push([]);
      size = 0;
    }
    groups.at(-1).push(file);
    size += n;
  }
  return groups;
}

/** A frase de quando não cabem num pedido só; "" se cabem. */
export const tooMuch = (files, most = MOST) =>
  inRequests(files, most).length > 1 ? "Os arquivos juntos passam do que cabe numa mensagem. Mande em duas ou mais." : "";
