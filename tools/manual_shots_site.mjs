// O site de verdade (a pasta site) para as fotos do manual (manual_shots_site.py), com os módulos da demonstração e a casa inventada: a Ana administra e o
// Beto entra com a senha dele. Nada sai para a internet: a previsão do tempo e o Home Assistant são os de mentira dos testes do site.
//   node tools/manual_shots_site.mjs <pasta dos dados> <porta> <pasta da demonstração>
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { APPS } from "../site/app/lib/addresses.js";
import { open } from "../site/app/server.js";
import { connectHA } from "../site/tests/_ha.mjs";
import { enableWeather } from "../site/tests/_weather.mjs";

const [data, port, demo] = process.argv.slice(2), SITE = "http://casa.exemplo.com";
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".woff2": "font/woff2" };

/** Um servidor que responde com o que `answer` devolve: [tipo, corpo], ou nada para um 404. */
const serve = (answer) => new Promise((ok) => {
  const server = http.createServer((req, res) => {
    const found = answer(new URL(req.url, "http://x"));
    res.writeHead(found ? 200 : 404, { "Content-Type": found ? found[0] : "text/plain" }).end(found ? found[1] : "");
  }).listen(0, "127.0.0.1", () => ok(`http://127.0.0.1:${server.address().port}`));
});
const startModule = async (app) => [app.id, await serve(({ pathname }) => {
  const root = path.join(demo, "apps", app.id), file = path.join(root, path.extname(pathname) ? pathname : "index.html");
  return file.startsWith(root) && fs.existsSync(file) && [TYPES[path.extname(file)] || "application/octet-stream", fs.readFileSync(file)];
})];

for (const folder of ["dados", "share", "media"]) fs.mkdirSync(path.join(data, folder), { recursive: true });
const site = open({ SITE_DADOS: path.join(data, "dados"), SITE_SHARE: path.join(data, "share"), SITE_MIDIA: path.join(data, "media"), SITE_ENDERECO: SITE, SITE_SEM_HTTPS: "1", SITE_CHAVE: "chave-inventada-com-mais-de-24", SITE_PORTA: port,
  SITE_PORTA_PONTE: "0", SITE_ESCUTA: "127.0.0.1", SITE_APPS: JSON.stringify(Object.fromEntries(await Promise.all(APPS.map(startModule)))) });
await site.pronto;
const { acervo: collection } = site.portao, weather = await enableWeather();
const cities = await serve(() => ["application/json", JSON.stringify({ results: [["Cidade Exemplo", "São Paulo"], ["Cidade Exemplo do Sul", "Paraná"]].map(([name, admin1], n) => ({ name, admin1, country: "Brasil", country_code: "BR", latitude: -23 - n, longitude: -47 - n })) })]);
Object.assign(collection.lugar, { bases: weather.bases, cidades: cities });
console.log(`HA ${(await connectHA()).url}`);
console.log("READY");
