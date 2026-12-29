// Os três serviços do tempo e a busca de cidades, de mentira, no formato de cada um. pedidos: o que chegou; muda: o que responder no lugar
// (um status ou um corpo). A hora da casa é a de São Paulo (−3).
import http from "node:http";

export const CHAVE = { openweather: "chave-inventada-de-teste-um", weatherapi: "chave-inventada-de-teste-dois" };
const HORA = 3600, FUSO = -3 * HORA;
const CIDADES = [
  { name: "Campinas", admin1: "São Paulo", country: "Brasil", country_code: "BR", latitude: -22.90556, longitude: -47.06083 },
  { name: "Campinas", admin1: "Campinas", country: "Espanha", country_code: "ES", latitude: 40.1, longitude: -3.2 },
];

export async function ligarTempo({ agora = () => Date.now() } = {}) {
  const t = { pedidos: [], muda: {} };
  const hoje = () => Math.floor((agora() / 1000 + FUSO) / 86400) * 86400 - FUSO, hora = () => Math.floor(agora() / 1000 / HORA) * HORA; // a meia-noite de hoje na casa; a hora cheia
  const conta = (n, f) => Array.from({ length: n }, (_, i) => f(i)), data = (s) => new Date((s + FUSO) * 1000).toISOString().slice(0, 10);
  const daqui = {
    "/v1/forecast": () => ({
      utc_offset_seconds: FUSO, current: { temperature_2m: 23.44, relative_humidity_2m: 61, apparent_temperature: 24.1, is_day: 0, weather_code: 0, wind_speed_10m: 7.3 },
      hourly: { time: conta(168, (i) => hoje() + i * HORA), temperature_2m: conta(168, (i) => 18 + (i % 12)), precipitation_probability: conta(168, () => 40), precipitation: conta(168, () => 0.2), weather_code: conta(168, () => 61), is_day: conta(168, (i) => Number(i % 24 > 5 && i % 24 < 18)) },
      daily: { time: conta(7, (i) => hoje() + i * 86400), weather_code: [61, 51, 95, 3, 0, 65, 2], temperature_2m_max: conta(7, (i) => 28 + i), temperature_2m_min: conta(7, (i) => 16 + i), precipitation_sum: [5.2, 0.3, 12, 0, 0, 30, 0], precipitation_probability_max: [80, 20, 90, 5, 0, 100, null] },
    }),
    "/data/2.5/weather": () => ({ weather: [{ id: 800, icon: "01d" }], main: { temp: 25.31, feels_like: 26, humidity: 50 }, wind: { speed: 5 } }),
    "/data/2.5/forecast": () => ({
      city: { timezone: FUSO },
      list: conta(16, (i) => ({ dt: hoje() + 15 * HORA + i * 3 * HORA, main: { temp: 20 + (i % 5), temp_max: 21 + (i % 5), temp_min: 19 + (i % 5) }, weather: [{ id: i === 4 ? 502 : 801 }], pop: i === 4 ? 0.9 : 0.1, ...(i === 4 ? { rain: { "3h": 9 } } : {}), sys: { pod: i % 8 < 1 ? "d" : "n" } })),
    }),
    "/v1/forecast.json": () => ({
      current: { temp_c: 22, feelslike_c: 22.4, humidity: 70, wind_kph: 11, is_day: 1, condition: { code: 1003 } },
      forecast: { forecastday: conta(3, (d) => ({ date: data(hoje() + d * 86400), day: { maxtemp_c: 27 + d, mintemp_c: 15, totalprecip_mm: d * 3, daily_chance_of_rain: d * 40, daily_chance_of_snow: 0, condition: { code: d ? 1189 : 1000 } },
        hour: conta(24, (h) => ({ time_epoch: hoje() + d * 86400 + h * HORA, temp_c: 15 + h / 2, chance_of_rain: 10, chance_of_snow: 0, precip_mm: 0, is_day: Number(h > 5 && h < 18), condition: { code: 1000 } })) })) },
    }),
    "/v1/search": (q) => (q.get("name").toLowerCase().startsWith("camp") ? { results: q.get("name").includes("SP") ? CIDADES.slice(0, 1) : CIDADES } : {}),
  };
  t.servidor = http.createServer((req, res) => {
    const u = new URL(req.url, "http://x"), q = u.searchParams, muda = t.muda[u.pathname];
    t.pedidos.push({ rota: u.pathname, q: Object.fromEntries(q) });
    const recusado = (u.pathname.startsWith("/data") && q.get("appid") !== CHAVE.openweather) || (u.pathname === "/v1/forecast.json" && q.get("key") !== CHAVE.weatherapi);
    const status = typeof muda === "number" ? muda : recusado ? 401 : 200;
    res.writeHead(status, { "content-type": "application/json" }).end(JSON.stringify(status === 200 ? (muda ?? daqui[u.pathname](q)) : {}));
  });
  await new Promise((ok) => t.servidor.listen(0, "127.0.0.1", ok));
  t.url = `http://127.0.0.1:${t.servidor.address().port}`;
  t.bases = { "open-meteo": t.url, openweather: t.url, weatherapi: t.url };
  t.hora = hora;
  t.fechar = () => (t.servidor.close(), t.servidor.closeAllConnections());
  return t;
}
