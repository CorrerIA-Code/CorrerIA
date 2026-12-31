// O nome que o Windows (e o Outlook) dá a cada fuso e o tempo de cada código do WeatherAPI.com, das tabelas que ficam no GitHub (tables/windows-zones.json e weather-codes.json).
import fs from "node:fs";

export const ZONES = "windows-zones", WEATHER = "weather-codes";
const ZONE = /^[A-Za-z]+(?:[/_+-][A-Za-z0-9]+)*$/, WINDOWS_NAME = /^[A-Za-z0-9.+ ()-]{3,60}$/, CODE = /^\d{4}$/;
/** O tempo como o Home Assistant escreve. */
const CONDITIONS = ["sunny", "partlycloudy", "cloudy", "fog", "rainy", "pouring", "lightning", "lightning-rainy", "snowy", "snowy-rainy", "hail", "windy"];
const bundled = (name) => JSON.parse(fs.readFileSync(new URL(`../tables/${name}.json`, import.meta.url), "utf8")).data;
let zones = bundled(ZONES).fusos, codes = bundled(WEATHER).weatherapi;

export function checkZones(data) {
  const rows = Object.entries((data && data.fusos) || {});
  if (rows.length < 100 || rows.length > 2000 || !rows.every(([k, v]) => ZONE.test(k) && typeof v === "string" && WINDOWS_NAME.test(v)) || !data.fusos["America/Sao_Paulo"]) throw new Error("os fusos do Windows");
}

export function checkWeather(data) {
  const rows = Object.entries((data && data.weatherapi) || {});
  if (rows.length < 20 || rows.length > 1000 || !rows.every(([k, v]) => CODE.test(k) && CONDITIONS.includes(v))) throw new Error("os códigos do WeatherAPI");
}

export function useZones(data) {
  zones = data.fusos;
}

export function useWeather(data) {
  codes = data.weatherapi;
}

/** O nome que a lista do CLDR usa para um fuso que mudou de nome (Asia/Kolkata é o Asia/Calcutta de lá): o Node traz os apelidos, os do mesmo CLDR. */
function cldrName(iana) {
  try {
    return new Intl.DateTimeFormat("en", { timeZone: iana }).resolvedOptions().timeZone;
  } catch {
    return iana; // não é um fuso
  }
}

/** O nome do Windows de um fuso, que o Exchange sempre conhece (a lista dele da IANA só tem São Paulo); o que a tabela não tem vai com o nome da IANA. */
export const windowsZone = (iana) => {
  const name = Object.hasOwn(zones, iana) ? iana : cldrName(iana);
  return Object.hasOwn(zones, name) ? zones[name] : iana;
};

/** O tempo de um código do WeatherAPI.com; um que a tabela ainda não tem fica como nublado. */
export const fromWeatherApi = (code) => (Object.hasOwn(codes, code) ? codes[code] : "cloudy");
