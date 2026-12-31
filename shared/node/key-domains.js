// Para onde uma chave, uma senha ou um login pode ir: a lista única dos domínios (key-domains.json), a mesma dos oito módulos e do site (key_domains.py, o par em Python). Todo pedido
// que leva uma chave a um serviço de fora passa por aqui antes. Fora da lista, nada sai: nem por uma tabela trocada, nem por um redirecionamento.
import fs from "node:fs";

const FILE = [new URL("./key-domains.json", import.meta.url), new URL("../keys/key-domains.json", import.meta.url)].find((p) => fs.existsSync(p));
const LIST = JSON.parse(fs.readFileSync(FILE, "utf8"));
const HOST = /^(?:[a-z0-9-]+\.)+[a-z]{2,}$/;
const TRIAL = new Set(["127.0.0.1", "localhost"]); // o serviço de mentira dos testes

/** {nome: domínio} dos endereços da service-addresses que um módulo usa, para o checkAddresses. */
export const addresses = (...names) => Object.fromEntries(names.map((name) => [name, LIST.addresses[name] || missing(name)]));
const missing = (name) => {
  throw new Error(`key-domains.json: falta ${name}`);
};

/** Se a chave do serviço pode ir a este endereço: https, sem usuário nem porta, no domínio dele ou dentro dele. */
export function isAllowed(service, address) {
  const { domains } = LIST.keys[service] || missing(service);
  const url = URL.canParse(String(address)) ? new URL(String(address)) : null;
  if (!url || url.username || url.password || String(address).includes("\\")) return false;
  if (TRIAL.has(url.hostname)) return true; // a própria máquina: não sai de casa
  return url.protocol === "https:" && !url.port && HOST.test(url.hostname) && domains.some((d) => `.${url.hostname}`.endsWith(`.${d}`));
}

/** O endereço, se a chave do serviço pode ir a ele. Um erro: nada sai. */
export function to(service, address) {
  if (isAllowed(service, address)) return address;
  const url = URL.canParse(String(address)) ? new URL(String(address)).hostname : "o endereço";
  throw Object.assign(new Error(`A chave não saiu: ${url} não é de ${LIST.keys[service].name}.`), { code: "key_refused" });
}

/** O fetch de um pedido que leva a chave do serviço. O redirecionamento para fora do dono é recusado: quem segue é daqui, um passo por vez. */
export async function fetchWithKey(service, address, options = {}) {
  let url = String(to(service, address));
  for (let step = 0; step < 5; step++) {
    const answer = await fetch(url, { ...options, redirect: "manual" });
    const next = answer.status >= 300 && answer.status < 400 ? answer.headers.get("location") : null;
    if (!next) return answer;
    if (options.method && options.method !== "GET") throw new Error("o serviço mudou de endereço");
    const onward = new URL(next, url);
    if (TRIAL.has(onward.hostname) && !TRIAL.has(new URL(url).hostname)) throw Object.assign(new Error("A chave não saiu: o serviço mandou para dentro da casa."), { code: "key_refused" });
    url = String(to(service, onward.href));
  }
  throw new Error("o serviço manda de um endereço para outro sem parar");
}
