// A versão da API das contas de fora, da tabela que fica no GitHub (tables/api-versions.json), a mesma do CorrerIA. O domínio fica no código: a tabela só troca o número.
import fs from "node:fs";

export const TABLE = "api-versions";
const SERVICES = ["google_calendar", "google_tasks", "microsoft_graph"]; // as que o site usa
const VERSION = /^v\d{1,3}(?:\.\d{1,2})?$/;
const BUNDLED = JSON.parse(fs.readFileSync(new URL(`../tables/${TABLE}.json`, import.meta.url), "utf8")).data;

/** Confere as que o site usa; lança se uma não for «v» e o número. */
export function checkApiVersions(data) {
  if (!data || !SERVICES.every((name) => Object.hasOwn(data, name) && typeof data[name] === "string" && VERSION.test(data[name]))) throw new Error("as versões das APIs");
}

/** A que veio com o site. */
export const bundledVersion = (service) => BUNDLED[service];
