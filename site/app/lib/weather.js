// A previsão do tempo sem o Home Assistant: três serviços, e a resposta de cada um nas palavras dele (sunny, rainy…), que os apps já leem.
// Cada um recebe só a posição, arredondada para perto de 1 km, e devolve
//   {agora: {cond, temp, sensacao, umidade, vento}, horas: [{datetime, condition, temperature, …}], dias: [{datetime, condition, temperature, templow, …}]}
import { apiVersion } from "./api-versions.js";
import { refusal } from "./calendar.js";

const HOUR = 3600;
export const SOURCES = {
  "open-meteo": { nome: "Open-Meteo", site: "https://open-meteo.com/", base: "https://api.open-meteo.com", ler: openMeteo },
  openweather: { nome: "OpenWeather", site: "https://openweathermap.org/", chaves: "https://home.openweathermap.org/api_keys", base: "https://api.openweathermap.org", ler: openWeather },
  weatherapi: { nome: "WeatherAPI.com", site: "https://www.weatherapi.com/", chaves: "https://www.weatherapi.com/my/", base: "https://api.weatherapi.com", ler: weatherApi },
};

// O endereço de cada serviço de hoje, da tabela do GitHub (CorrerIA-Code/.github): quando um muda, a previsão volta sem versão nova. Só vale um endereço do domínio
// de sempre: a chave da pessoa vai nele. Sem a tabela, fica o que veio aqui.
const TABLE = `${process.env.TABELAS_URL || "https://raw.githubusercontent.com/CorrerIA-Code/.github/main/tables"}/service-addresses.json`;
const DOMAINS = { "open-meteo": ["open_meteo", "open-meteo.com"], cities: ["open_meteo_geocoding", "open-meteo.com"], openweather: ["openweather", "openweathermap.org"], weatherapi: ["weatherapi", "weatherapi.com"] };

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
const single = (v) => (num(v) === null ? null : Math.round(v * 10) / 10);
const iso = (s) => new Date(s * 1000).toISOString();
const near = (v) => String(Math.round(v * 100) / 100);
const nightTime = (cond, day) => (cond === "sunny" && !day ? "clear-night" : cond);
/** O dia de um instante (em segundos) no fuso do lugar, e o meio-dia dele, como o Home Assistant diz o dia. */
const dayOf = (s, timezone) => new Date((s + timezone) * 1000).toISOString().slice(0, 10);
const noon = (day) => `${day}T12:00:00+00:00`;

/** O código da WMO. https://open-meteo.com/en/docs */
export function fromWMO(c) {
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

async function openMeteo({ base, lat, lon, pedir: askFor }) {
  const q = new URLSearchParams({
    latitude: near(lat), longitude: near(lon), timezone: "auto", timeformat: "unixtime", forecast_days: "7",
    current: "temperature_2m,relative_humidity_2m,apparent_temperature,is_day,weather_code,wind_speed_10m",
    hourly: "temperature_2m,precipitation_probability,precipitation,weather_code,is_day",
    daily: "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max",
  });
  const d = await askFor(`${base}/${apiVersion("open_meteo")}/forecast?${q}`), a = d.current, h = d.hourly, s = d.daily;
  return {
    agora: { cond: nightTime(fromWMO(a.weather_code), a.is_day), temp: single(a.temperature_2m), sensacao: single(a.apparent_temperature), umidade: num(a.relative_humidity_2m), vento: single(a.wind_speed_10m) },
    horas: h.time.map((t, i) => ({
      t, datetime: iso(t), condition: nightTime(fromWMO(h.weather_code[i]), h.is_day[i]), temperature: single(h.temperature_2m[i]),
      precipitation_probability: num(h.precipitation_probability[i]), precipitation: single(h.precipitation[i]),
    })),
    dias: s.time.map((t, i) => {
      const rain = single(s.precipitation_sum[i]), c = fromWMO(s.weather_code[i]);
      return {
        // o código do dia é o do pior momento: uma garoa que mal molha não faz um dia de chuva
        datetime: noon(dayOf(t, d.utc_offset_seconds)), condition: c === "rainy" && rain < 1 ? "partlycloudy" : c, temperature: single(s.temperature_2m_max[i]), templow: single(s.temperature_2m_min[i]),
        precipitation_probability: num(s.precipitation_probability_max[i]), precipitation: rain,
      };
    }),
  };
}

/** O número da condição do OpenWeather. https://openweathermap.org/weather-conditions */
export function fromOpenWeather(id) {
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
async function openWeather({ base, lat, lon, chave: key, pedir: askFor }) {
  const q = new URLSearchParams({ lat: near(lat), lon: near(lon), units: "metric", appid: key });
  const data = `${base}/data/${apiVersion("openweather")}`;
  const [a, f] = await Promise.all([askFor(`${data}/weather?${q}`), askFor(`${data}/forecast?${q}`)]), timezone = num(f.city && f.city.timezone) || 0, days = new Map();
  const hourList = f.list.map((x) => {
    const cond = fromOpenWeather(x.weather[0].id), rain = (num((x.rain || {})["3h"]) || 0) + (num((x.snow || {})["3h"]) || 0), day = dayOf(x.dt, timezone), pop = Math.round((num(x.pop) || 0) * 100);
    if (!days.has(day)) days.set(day, { max: -Infinity, min: Infinity, chuva: 0, pop: 0, partes: [] });
    const d = days.get(day);
    Object.assign(d, { max: Math.max(d.max, x.main.temp_max), min: Math.min(d.min, x.main.temp_min), chuva: d.chuva + rain, pop: Math.max(d.pop, pop) });
    d.partes.push({ cond, chuva: rain, longe: Math.abs(((x.dt + timezone) % (24 * HOUR)) - 13 * HOUR) });
    return { t: x.dt, datetime: iso(x.dt), condition: nightTime(cond, x.sys && x.sys.pod === "d"), temperature: single(x.main.temp), precipitation_probability: pop, precipitation: single(rain) };
  });
  return {
    agora: {
      cond: nightTime(fromOpenWeather(a.weather[0].id), String(a.weather[0].icon).endsWith("d")), temp: single(a.main.temp), sensacao: single(a.main.feels_like), umidade: num(a.main.humidity),
      vento: single((num(a.wind && a.wind.speed) || 0) * 3.6),
    },
    horas: hourList,
    // num dia de chuva, o pedaço que mais choveu; num dia seco, o começo da tarde
    dias: [...days].map(([day, d]) => ({
      datetime: noon(day), condition: d.partes.sort((x, y) => (d.chuva >= 1 ? y.chuva - x.chuva : 0) || x.longe - y.longe)[0].cond, temperature: single(d.max), templow: single(d.min),
      precipitation_probability: d.pop, precipitation: single(d.chuva),
    })),
  };
}

const [SNOW, SNOW_AND_RAIN, STORM] = [[1066, 1114, 1117, 1210, 1213, 1216, 1219, 1222, 1225, 1255, 1258, 1279, 1282], [1069, 1072, 1168, 1171, 1198, 1201, 1204, 1207, 1249, 1252], [1192, 1195, 1243, 1246]];
/** O código do WeatherAPI.com. https://www.weatherapi.com/docs/weather_conditions.json */
export function fromWeatherApi(c) {
  if (c === 1000) return "sunny";
  if (c === 1003) return "partlycloudy";
  if (c === 1006 || c === 1009) return "cloudy";
  if (c < 1063 || c === 1135 || c === 1147) return "fog";
  if (c === 1087) return "lightning";
  if (c === 1273 || c === 1276) return "lightning-rainy";
  if ([1237, 1261, 1264].includes(c)) return "hail";
  if (SNOW.includes(c)) return "snowy";
  if (SNOW_AND_RAIN.includes(c)) return "snowy-rainy";
  return STORM.includes(c) ? "pouring" : "rainy";
}

/** De hora em hora. Pede o máximo, e o plano da pessoa manda os dias que tem. */
async function weatherApi({ base, lat, lon, chave: key, pedir: askFor }) {
  const d = await askFor(`${base}/${apiVersion("weatherapi")}/forecast.json?${new URLSearchParams({ key: key, q: `${near(lat)},${near(lon)}`, days: "14", aqi: "no", alerts: "no" })}`), a = d.current;
  const larger = (x, y) => Math.max(num(x) || 0, num(y) || 0);
  return {
    agora: { cond: nightTime(fromWeatherApi(a.condition.code), a.is_day), temp: single(a.temp_c), sensacao: single(a.feelslike_c), umidade: num(a.humidity), vento: single(a.wind_kph) },
    horas: d.forecast.forecastday.flatMap((x) => x.hour || []).map((h) => ({
      t: h.time_epoch, datetime: iso(h.time_epoch), condition: nightTime(fromWeatherApi(h.condition.code), h.is_day), temperature: single(h.temp_c), precipitation_probability: larger(h.chance_of_rain, h.chance_of_snow),
      precipitation: single(h.precip_mm),
    })),
    dias: d.forecast.forecastday.map(({ date, day }) => ({
      datetime: noon(date), condition: fromWeatherApi(day.condition.code), temperature: single(day.maxtemp_c), templow: single(day.mintemp_c),
      precipitation_probability: larger(day.daily_chance_of_rain, day.daily_chance_of_snow), precipitation: single(day.totalprecip_mm),
    })),
  };
}

/** Lê a previsão de uma fonte. O endereço do pedido leva a chave e o lugar: nunca vai para um erro nem para o registro. */
export async function readWeather(source, { lat, lon, chave: key = "", bases = {}, buscar: fetchData = fetch }) {
  const f = SOURCES[source], isMuted = () => refusal("tempo_mudo", `${f.nome} não respondeu. O site tenta de novo em alguns minutos.`);
  const askFor = async (url) => {
    let r;
    try {
      r = await fetchData(url, { signal: AbortSignal.timeout(15000), redirect: "error" });
      if (r.ok) return await r.json();
      await r.arrayBuffer();
    } catch {
      throw isMuted();
    }
    if (r.status === 401 || r.status === 403) throw refusal("tempo_chave", `${f.nome} não aceitou a chave. ${source === "openweather" ? "Uma chave nova leva até 2 horas para valer." : "Confira se ela foi copiada inteira."}`);
    if (r.status === 429) throw refusal("tempo_limite", `${f.nome} atingiu o limite de consultas do plano grátis.`);
    throw isMuted();
  };
  const d = await f.ler({ base: bases[source] || f.base, lat, lon, chave: key, pedir: askFor }).catch((e) => {
    throw e.codigo ? e : isMuted(); // uma resposta de outro formato
  });
  return d;
}

/** As cidades com este nome: [{nome, lat, lon}]. https://open-meteo.com/en/docs/geocoding-api */
export async function findCity(text, { base = "https://geocoding-api.open-meteo.com", buscar: fetchData = fetch } = {}) {
  let d;
  try {
    const r = await fetchData(`${base}/${apiVersion("open_meteo_geocoding")}/search?${new URLSearchParams({ name: text, count: "8", language: "pt", format: "json" })}`, { signal: AbortSignal.timeout(15000), redirect: "error" });
    if (!r.ok) throw new Error(String(r.status));
    d = await r.json();
  } catch {
    throw refusal("tempo_mudo", "A busca de cidades não respondeu. Tente de novo daqui a pouco.");
  }
  return (Array.isArray(d.results) ? d.results : []).map((x) => ({ nome: [...new Set([x.name, x.admin1, x.country_code === "BR" ? "" : x.country].filter(Boolean))].join(", "), lat: x.latitude, lon: x.longitude }));
}
