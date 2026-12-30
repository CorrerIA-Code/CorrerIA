// As páginas de fora que a tela só abre, da tabela que fica no GitHub (tables/service-addresses.json). O domínio de cada uma fica aqui. Vazia: a página saiu do ar, e a tela tira o botão
// ou diz onde procurar.
export const TABLE = "service-addresses";
const PAGES = { esocial: "gov.br", ms365_calendar: "github.io", inmet_page: "inmet.gov.br" };
let now = {};

function isPage(value, domain) {
  if (typeof value !== "string" || value.length > 300 || !/^[\x21-\x7e]+$/.test(value) || !URL.canParse(value)) return false;
  const url = new URL(value);
  return url.protocol === "https:" && !url.username && !url.port && url.hostname.endsWith(`.${domain}`) && /^[a-z0-9.-]+$/.test(url.hostname);
}

/** Todas as daqui, cada uma no domínio de sempre ou vazia; lança na primeira que não. */
export function checkPages(data) {
  for (const [name, domain] of Object.entries(PAGES)) {
    const value = data && Object.hasOwn(data, name) ? data[name] : undefined;
    if (value !== "" && !isPage(value, domain)) throw new Error(`a página ${name}`);
  }
}

export function usePages(data) {
  now = Object.fromEntries(Object.keys(PAGES).map((name) => [name, data[name]]));
}

/** O endereço de uma; "" quando ela saiu do ar. */
export const outsidePage = (name) => now[name] || "";

/** Todas, para a tela. */
export const outsidePages = () => ({ ...now });
