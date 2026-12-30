/* O código de telefone de cada país e os DDDs do Brasil (tables/phone-codes.json), no servidor e na tela: a tela recebe do servidor o que usa. O país da casa vem do
   Home Assistant ou, no site, do lugar da casa. */
export const TABLE = "phone-codes";
const HOME = "BR"; // de onde é a casa quando ninguém disse
let countries = { [HOME]: "55" }, areas = [], home = HOME, told = "", codes = [];

export function checkPhoneCodes(data) {
  const rows = Object.entries((data && data.paises) || {});
  if (rows.length < 100 || rows.length > 400 || !rows.every(([k, v]) => /^[A-Z]{2}$/.test(k) && /^[1-9]\d{0,2}$/.test(v)) || data.paises[HOME] !== "55") throw new Error("os códigos dos países");
  if (!Array.isArray(data.ddds) || data.ddds.length < 50 || data.ddds.length > 99 || !data.ddds.every((x) => /^[1-9]\d$/.test(x))) throw new Error("os DDDs");
}

export function usePhoneCodes(data) {
  if (data.paises) countries = data.paises;
  if (data.ddds) areas = data.ddds;
}

/** O país da casa («BR»); o que a tabela não conhece fica como o Brasil. */
export function setCountry(code) {
  home = Object.hasOwn(countries, code) ? code : HOME;
}

/** Na tela: o código que o servidor disse. */
export function useHouseDial(dial) {
  told = /^[1-9]\d{0,2}$/.test(dial) ? dial : "";
}

export const houseDial = () => told || countries[home] || countries[HOME];
/** Os DDDs do Brasil; vazio enquanto a tabela não veio. */
export const areaCodes = () => areas;
/** O que a tela recebe, e como ela usa: {dial, ddds, paises (os códigos, sem repetir)}. */
export const phonesForScreen = () => ({ dial: houseDial(), ddds: areas, codigos: dialCodes() });
export function usePhones(sent) {
  if (!sent) return;
  useHouseDial(sent.dial);
  areas = Array.isArray(sent.ddds) ? sent.ddds : [];
  codes = Array.isArray(sent.codigos) ? sent.codigos : [];
}
/** Os códigos de todos os países, sem repetir. */
export const dialCodes = () => (codes.length ? codes : [...new Set(Object.values(countries))]);
export const countryCodes = () => Object.keys(countries);
/** O telefone com o código do país, só os números, para o WhatsApp: o que não tem um leva o da casa. */
export const wholePhone = (f) => (f[0] === "+" ? f.slice(1) : `${f.length <= 11 ? houseDial() : ""}${f}`);
