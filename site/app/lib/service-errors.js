// Os motivos (reason) com que o Google recusa um pedido, em grupos, da tabela que fica no GitHub (tables/service-errors.json), a mesma do CorrerIA. A frase de cada grupo fica em quem usa.
import fs from "node:fs";

export const TABLE = "service-errors";
const GROUPS = ["limite", "desligada", "permissao"]; // os que o site explica
const REASON = /^[A-Za-z][A-Za-z_]{3,60}$/;
let groups = JSON.parse(fs.readFileSync(new URL(`../tables/${TABLE}.json`, import.meta.url), "utf8")).data.google;

/** Confere os grupos do Google; lança no primeiro erro. */
export function checkServiceErrors(data) {
  const google = data && data.google;
  for (const name of GROUPS) {
    const reasons = google && google[name];
    if (!Array.isArray(reasons) || !reasons.length || reasons.length > 60 || !reasons.every((x) => typeof x === "string" && REASON.test(x))) throw new Error(`os códigos de erro: ${name}`);
  }
}

export function useServiceErrors(data) {
  groups = data.google;
}

/** O grupo da recusa ("" quando a tabela não a conhece). error: o error da resposta, com o motivo no code, no status, no errors ou no details. */
export function refusalGroup(error) {
  const rows = [...(Array.isArray(error.errors) ? error.errors : []), ...(Array.isArray(error.details) ? error.details : [])];
  const reasons = [error.code, error.status, ...rows.map((x) => x && x.reason)];
  return GROUPS.find((name) => groups[name].some((x) => reasons.includes(x))) || "";
}
