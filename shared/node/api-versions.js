// A versão da API de cada serviço de fora, da tabela que fica no GitHub (tables/api-versions.json). O domínio e o caminho ficam no código: a tabela só troca o número, e nunca leva uma chave
// a outro site. O shared/python/api_versions.py é o mesmo dos módulos em Python.
import fs from "node:fs";

export const TABLE = "api-versions";
const STABLE = /^v\d{1,3}(?:\.\d{1,2})?$/, NUMBER = /^\d{1,3}(?:\.\d{1,2})?$/;
const WITHOUT_V = new Set(["openweather"]); // o serviço escreve só o número
let now = JSON.parse(fs.readFileSync(new URL(`../tables/${TABLE}.json`, import.meta.url), "utf8")).data;

/** Confere só os serviços de quem chama; lança se um não for uma versão. */
export const checkApiVersions = (services) => (data) => {
  if (!data || !services.every((name) => Object.hasOwn(data, name) && typeof data[name] === "string" && (WITHOUT_V.has(name) ? NUMBER : STABLE).test(data[name]))) throw new Error("as versões das APIs");
};

export function useApiVersions(data) {
  now = data;
}

/** A de agora. */
export const apiVersion = (service) => now[service];

/** O endereço com a versão de agora no lugar do {v}. */
export const apiAddress = (service, url) => url.replace("{v}", now[service]);
