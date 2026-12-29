// A previsão do tempo sem o Home Assistant: três serviços, e a resposta de cada um nas palavras dele (sunny, rainy…), que os apps já leem.
// Cada um recebe só a posição, arredondada para perto de 1 km, e devolve
//   {agora: {cond, temp, sensacao, umidade, vento}, horas: [{datetime, condition, temperature, …}], dias: [{datetime, condition, temperature, templow, …}]}
import { recusa } from "./calendar.js";

const HORA = 3600;
export const FONTES = {
  "open-meteo": { nome: "Open-Meteo", site: "https://open-meteo.com/", base: "https://api.open-meteo.com", ler: openMeteo },
  openweather: { nome: "OpenWeather", site: "https://openweathermap.org/", chaves: "https://home.openweathermap.org/api_keys", base: "https://api.openweathermap.org", ler: openWeather },
  weatherapi: { nome: "WeatherAPI.com", site: "https://www.weatherapi.com/", chaves: "https://www.weatherapi.com/my/", base: "https://api.weatherapi.com", ler: weatherApi },
};

// O endereço de cada serviço de hoje, da tabela do GitHub (CorrerIA-Code/.github): quando um muda, a previsão volta sem versão nova. Só vale um endereço do domínio
// de sempre: a chave da pessoa vai nele. Sem a tabela, fica o que veio aqui.
const TABLE = `${process.env.TABELAS_URL || "https://raw.githubusercontent.com/CorrerIA-Code/.github/main/tables"}/service-addresses.json`;
const DOMAINS = { "open-meteo": ["open_meteo", "open-meteo.com"], openweather: ["openweather", "openweathermap.org"], weatherapi: ["weatherapi", "weatherapi.com"] };

/** {fonte: endereço}, dos que valem; lança um erro quando a tabela não veio. */
export async function readAddresses(get = fetch) {
  const r = await get(TABLE, { signal: AbortSignal.timeout(15000), redirect: "error" });
  if (!r.ok) throw new Error(`a tabela respondeu ${r.status}`);
  const { name, data } = await r.json(), found = {};
  if (name !== "service-addresses" || !data) throw new Error("não é esta tabela");
  for (const [source, [key, domain]] of Object.entries(DOMAINS)) {
    const u = URL.parse(String(data[key] || ""));
    if (u && u.protocol === "https:" && !u.username && !u.port && !u.search && (u.hostname === domain || u.hostname.endsWith(`.${domain}`))) found[source] = u.href.replace(/\/$/, "");
  }
  return found;
}

const num = (v) => (v === null || v === undefined || v === "" || !Number.isFinite(Number(v)) ? null : Number(v));
const uma = (v) => (num(v) === null ? null : Math.round(v * 10) / 10);
const iso = (s) => new Date(s * 1000).toISOString();
const perto = (v) => String(Math.round(v * 100) / 100);
const noite = (cond, dia) => (cond === "sunny" && !dia ? "clear-night" : cond);
/** O dia de um instante (em segundos) no fuso do lugar, e o meio-dia dele, como o Home Assistant diz o dia. */
const diaDe = (s, fuso) => new Date((s + fuso) * 1000).toISOString().slice(0, 10);
const meioDia = (dia) => `${dia}T12:00:00+00:00`;

/** O código da WMO. https://open-meteo.com/en/docs */
export function daWMO(c) {
  if (c <= 1) return "sunny";
  if (c === 2) return "partlycloudy";
  if (c === 3) return "cloudy";
  if (c === 45 || c === 48) return "fog";
  if ([66, 67].includes(c)) return "snowy-rainy";
  if ([65, 82].includes(c)) return "pouring";
  if ((c >= 71 && c <= 77) || c === 85 || c === 86) return "snowy";
  if (c >= 95) return "lightning-rainy";
  return "rainy";
}

async function openMeteo({ base, lat, lon, pedir }) {
  const q = new URLSearchParams({
    latitude: perto(lat), longitude: perto(lon), timezone: "auto", timeformat: "unixtime", forecast_days: "7",
    current: "temperature_2m,relative_humidity_2m,apparent_temperature,is_day,weather_code,wind_speed_10m",
    hourly: "temperature_2m,precipitation_probability,precipitation,weather_code,is_day",
    daily: "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max",
  });
  const d = await pedir(`${base}/v1/forecast?${q}`), a = d.current, h = d.hourly, s = d.daily;
  return {
    agora: { cond: noite(daWMO(a.weather_code), a.is_day), temp: uma(a.temperature_2m), sensacao: uma(a.apparent_temperature), umidade: num(a.relative_humidity_2m), vento: uma(a.wind_speed_10m) },
    horas: h.time.map((t, i) => ({
      t, datetime: iso(t), condition: noite(daWMO(h.weather_code[i]), h.is_day[i]), temperature: uma(h.temperature_2m[i]),
      precipitation_probability: num(h.precipitation_probability[i]), precipitation: uma(h.precipitation[i]),
    })),
    dias: s.time.map((t, i) => {
      const chuva = uma(s.precipitation_sum[i]), c = daWMO(s.weather_code[i]);
      return {
        // o código do dia é o do pior momento: uma garoa que mal molha não faz um dia de chuva
        datetime: meioDia(diaDe(t, d.utc_offset_seconds)), condition: c === "rainy" && chuva < 1 ? "partlycloudy" : c, temperature: uma(s.temperature_2m_max[i]), templow: uma(s.temperature_2m_min[i]),
        precipitation_probability: num(s.precipitation_probability_max[i]), precipitation: chuva,
      };
    }),
  };
}

/** O número da condição do OpenWeather. https://openweathermap.org/weather-conditions */
export function doOpenWeather(id) {
  if (id < 300) return id >= 210 && id <= 221 ? "lightning" : "lightning-rainy";
  if ([502, 503, 504, 522].includes(id)) return "pouring";
  if (id === 511 || (id >= 611 && id <= 616)) return "snowy-rainy";
  if (id < 600) return "rainy";
  if (id < 700) return "snowy";
  if (id === 771 || id === 781) return "windy";
  if (id < 800) return "fog";
  return id === 800 ? "sunny" : id <= 802 ? "partlycloudy" : "cloudy";
}

/** O agora e os dias que o plano tem, de 3 em 3 horas: o dia sai da conta dos pedaços dele. */
async function openWeather({ base, lat, lon, chave, pedir }) {
  const q = new URLSearchParams({ lat: perto(lat), lon: perto(lon), units: "metric", appid: chave });
  const [a, f] = await Promise.all([pedir(`${base}/data/2.5/weather?${q}`), pedir(`${base}/data/2.5/forecast?${q}`)]), fuso = num(f.city && f.city.timezone) || 0, dias = new Map();
  const horas = f.list.map((x) => {
    const cond = doOpenWeather(x.weather[0].id), chuva = (num((x.rain || {})["3h"]) || 0) + (num((x.snow || {})["3h"]) || 0), dia = diaDe(x.dt, fuso), pop = Math.round((num(x.pop) || 0) * 100);
    if (!dias.has(dia)) dias.set(dia, { max: -Infinity, min: Infinity, chuva: 0, pop: 0, partes: [] });
    const d = dias.get(dia);
    Object.assign(d, { max: Math.max(d.max, x.main.temp_max), min: Math.min(d.min, x.main.temp_min), chuva: d.chuva + chuva, pop: Math.max(d.pop, pop) });
    d.partes.push({ cond, chuva, longe: Math.abs(((x.dt + fuso) % (24 * HORA)) - 13 * HORA) });
    return { t: x.dt, datetime: iso(x.dt), condition: noite(cond, x.sys && x.sys.pod === "d"), temperature: uma(x.main.temp), precipitation_probability: pop, precipitation: uma(chuva) };
  });
  return {
    agora: {
      cond: noite(doOpenWeather(a.weather[0].id), String(a.weather[0].icon).endsWith("d")), temp: uma(a.main.temp), sensacao: uma(a.main.feels_like), umidade: num(a.main.humidity),
      vento: uma((num(a.wind && a.wind.speed) || 0) * 3.6),
    },
    horas,
    // num dia de chuva, o pedaço que mais choveu; num dia seco, o começo da tarde
    dias: [...dias].map(([dia, d]) => ({
      datetime: meioDia(dia), condition: d.partes.sort((x, y) => (d.chuva >= 1 ? y.chuva - x.chuva : 0) || x.longe - y.longe)[0].cond, temperature: uma(d.max), templow: uma(d.min),
      precipitation_probability: d.pop, precipitation: uma(d.chuva),
    })),
  };
}

const [NEVE, NEVE_E_CHUVA, TEMPORAL] = [[1066, 1114, 1117, 1210, 1213, 1216, 1219, 1222, 1225, 1255, 1258, 1279, 1282], [1069, 1072, 1168, 1171, 1198, 1201, 1204, 1207, 1249, 1252], [1192, 1195, 1243, 1246]];
/** O código do WeatherAPI.com. https://www.weatherapi.com/docs/weather_conditions.json */
export function doWeatherApi(c) {
  if (c === 1000) return "sunny";
  if (c === 1003) return "partlycloudy";
  if (c === 1006 || c === 1009) return "cloudy";
  if (c < 1063 || c === 1135 || c === 1147) return "fog";
  if (c === 1087) return "lightning";
  if (c === 1273 || c === 1276) return "lightning-rainy";
  if ([1237, 1261, 1264].includes(c)) return "hail";
  if (NEVE.includes(c)) return "snowy";
  if (NEVE_E_CHUVA.includes(c)) return "snowy-rainy";
  return TEMPORAL.includes(c) ? "pouring" : "rainy";
}

/** De hora em hora. Pede o máximo, e o plano da pessoa manda os dias que tem. */
async function weatherApi({ base, lat, lon, chave, pedir }) {
  const d = await pedir(`${base}/v1/forecast.json?${new URLSearchParams({ key: chave, q: `${perto(lat)},${perto(lon)}`, days: "14", aqi: "no", alerts: "no" })}`), a = d.current;
  const maior = (x, y) => Math.max(num(x) || 0, num(y) || 0);
  return {
    agora: { cond: noite(doWeatherApi(a.condition.code), a.is_day), temp: uma(a.temp_c), sensacao: uma(a.feelslike_c), umidade: num(a.humidity), vento: uma(a.wind_kph) },
    horas: d.forecast.forecastday.flatMap((x) => x.hour || []).map((h) => ({
      t: h.time_epoch, datetime: iso(h.time_epoch), condition: noite(doWeatherApi(h.condition.code), h.is_day), temperature: uma(h.temp_c), precipitation_probability: maior(h.chance_of_rain, h.chance_of_snow),
      precipitation: uma(h.precip_mm),
    })),
    dias: d.forecast.forecastday.map(({ date, day }) => ({
      datetime: meioDia(date), condition: doWeatherApi(day.condition.code), temperature: uma(day.maxtemp_c), templow: uma(day.mintemp_c),
      precipitation_probability: maior(day.daily_chance_of_rain, day.daily_chance_of_snow), precipitation: uma(day.totalprecip_mm),
    })),
  };
}

/** Lê a previsão de uma fonte. O endereço do pedido leva a chave e o lugar: nunca vai para um erro nem para o registro. */
export async function lerTempo(fonte, { lat, lon, chave = "", bases = {}, buscar = fetch }) {
  const f = FONTES[fonte], mudo = () => recusa("tempo_mudo", `${f.nome} não respondeu. O site tenta de novo em alguns minutos.`);
  const pedir = async (url) => {
    let r;
    try {
      r = await buscar(url, { signal: AbortSignal.timeout(15000), redirect: "error" });
      if (r.ok) return await r.json();
      await r.arrayBuffer();
    } catch {
      throw mudo();
    }
    if (r.status === 401 || r.status === 403) throw recusa("tempo_chave", `${f.nome} não aceitou a chave. ${fonte === "openweather" ? "Uma chave nova leva até 2 horas para valer." : "Confira se ela foi copiada inteira."}`);
    if (r.status === 429) throw recusa("tempo_limite", `${f.nome} atingiu o limite de consultas do plano grátis.`);
    throw mudo();
  };
  const d = await f.ler({ base: bases[fonte] || f.base, lat, lon, chave, pedir }).catch((e) => {
    throw e.codigo ? e : mudo(); // uma resposta de outro formato
  });
  return d;
}

/** As cidades com este nome: [{nome, lat, lon}]. https://open-meteo.com/en/docs/geocoding-api */
export async function acharCidade(texto, { base = "https://geocoding-api.open-meteo.com", buscar = fetch } = {}) {
  let d;
  try {
    const r = await buscar(`${base}/v1/search?${new URLSearchParams({ name: texto, count: "8", language: "pt", format: "json" })}`, { signal: AbortSignal.timeout(15000), redirect: "error" });
    if (!r.ok) throw new Error(String(r.status));
    d = await r.json();
  } catch {
    throw recusa("tempo_mudo", "A busca de cidades não respondeu. Tente de novo daqui a pouco.");
  }
  return (Array.isArray(d.results) ? d.results : []).map((x) => ({ nome: [...new Set([x.name, x.admin1, x.country_code === "BR" ? "" : x.country].filter(Boolean))].join(", "), lat: x.latitude, lon: x.longitude }));
}
