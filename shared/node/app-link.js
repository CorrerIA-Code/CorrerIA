// O arquivo em que outro módulo diz como se fala com ele: share/<app>/integracao.json, com o endereço, a chave e o que ele oferece.
import fs from "node:fs";

/** O arquivo já lido, ou null: não existe, está estragado ou não tem o que o accepts pede (sem ele, o endereço e a chave). */
export function readLink(file, accepts = (j) => j.url && j.chave) {
  try {
    const j = JSON.parse(fs.readFileSync(file, "utf8"));
    return j && accepts(j) ? j : null;
  } catch {
    return null;
  }
}
