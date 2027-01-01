// A linha comprida que vira tarefa: o nome vai até 255 letras, sem partir uma palavra, e o resto vai para as observações. O servidor e a tela usam a mesma.
import { TEXT } from "../shared/text-sizes.js";

export const NAME_MAX = 255;
/** O maior texto de uma linha: o nome e as observações cheios. */
export const LINE_MAX = NAME_MAX + TEXT;

/** {name, rest}: rest é "" quando tudo coube no nome. */
export function splitLong(text) {
  const all = String(text ?? "").trim();
  if (all.length <= NAME_MAX) return { name: all, rest: "" };
  const space = all.slice(0, NAME_MAX + 1).search(/\s\S*$/);
  // sem nenhum espaço, parte na letra, mas nunca no meio de um emoji
  const at = space > 0 ? space : NAME_MAX - (/[\uD800-\uDBFF]/.test(all[NAME_MAX - 1]) ? 1 : 0);
  return { name: all.slice(0, at).trimEnd(), rest: all.slice(at).trimStart() };
}
