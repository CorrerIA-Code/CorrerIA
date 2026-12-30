// O site do CorrerIA fora do Home Assistant: o portão (a porta do site) e a ponte (o caminho até o Home Assistant), num processo só.
// Tudo o que muda de uma casa para outra vem das variáveis (o .env do compose).
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { Devices } from "./lib/device.js";
import { ROOT, build } from "./lib/apps.js";
import { Notices } from "./lib/notices.js";
import { Home } from "./lib/house.js";
import { Demo } from "./lib/demo.js";
import { FromHomeAssistant } from "./lib/from-home-assistant.js";
import { Connection } from "./lib/connection.js";
import { People } from "./lib/people.js";
import { Bridge } from "./lib/bridge.js";
import { Gate } from "./lib/gate.js";
import { createTables, keepFresh } from "./lib/tables.js";
import { NAME } from "./lib/text-sizes.js";

const log = (...t) => console.log(new Date().toLocaleString("sv-SE"), ...t);

/** Os logins do Home Assistant ([{id, nome, admin}]), guardados: a lista vale 1 minuto, e a última serve com ele fora do ar. */
export function createLogins(command, file, { vale: isValid = 60000, agora: now = () => Date.now() } = {}) {
  let itemList = null, at = -Infinity, isReading = null;
  try {
    itemList = JSON.parse(fs.readFileSync(file, "utf8"));
  } catch {
    /* a primeira vez */
  }
  const read = async () => {
    const us = await command({ type: "config/auth/list" });
    const ps = await command({ type: "person/list" }).catch(() => null);
    const names = new Map([...((ps && ps.storage) || []), ...((ps && ps.config) || [])].filter((p) => p.user_id && p.name).map((p) => [p.user_id, p.name]));
    const newOne = us
      .filter((u) => u && u.id && u.is_active !== false && !u.system_generated)
      .map((u) => ({ id: String(u.id), nome: String(names.get(u.id) || u.name || u.username || "Sem nome").slice(0, NAME), admin: !!(u.is_owner || (u.group_ids || []).includes("system-admin")) }))
      .sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR"));
    if (JSON.stringify(newOne) !== JSON.stringify(itemList)) {
      fs.mkdirSync(path.dirname(file), { recursive: true });
      fs.writeFileSync(`${file}.novo`, JSON.stringify(newOne), { mode: 0o600 });
      fs.renameSync(`${file}.novo`, file);
    }
    itemList = newOne;
  };
  const logins = async () => {
    if (now() - at < (itemList ? isValid : 5000)) return itemList;
    isReading ||= read()
      .catch((e) => log("Não consegui ler os logins do Home Assistant:", e.message))
      .finally(() => {
        at = now();
        isReading = null;
      });
    if (!itemList) await isReading; // com a lista de antes, ninguém espera: a nova vale no próximo pedido
    return itemList;
  };
  logins.esquecer = () => (at = -Infinity);
  return logins;
}

/** O que falta para o site abrir, em palavras; [] quando está tudo no lugar. */
export function missing(env) {
  const f = [];
  if (!/^https:\/\/[^/\s]+$/.test(env.SITE_ENDERECO || "") && !(env.SITE_SEM_HTTPS === "1" && env.SITE_ENDERECO)) f.push("SITE_ENDERECO: o endereço do site, como https://casa.exemplo.com");
  if (env.HA_ENDERECO && !/^https?:\/\/[^/\s]+$/.test(env.HA_ENDERECO)) f.push("HA_ENDERECO: o endereço do Home Assistant, como http://192.168.1.10:8123");
  if (String(env.SITE_CHAVE || "").length < 24) f.push("SITE_CHAVE: uma chave só deste site, com 24 letras ou mais");
  return f;
}

/** O cabeçalho com o endereço de quem chamou, conforme o que fica na frente do site: o túnel da Cloudflare ou o Caddy (o Caddyfile). */
const WHOSE = { casa: "cf-connecting-ip", servidor: "x-real-ip" };

export function open(env = process.env) {
  const data = env.SITE_DADOS || "/data", noHttps = env.SITE_SEM_HTTPS === "1", site = String(env.SITE_ENDERECO || "").replace(/\/+$/, "");
  const version = JSON.parse(fs.readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), "version.json"), "utf8")).versao;
  const peopleList = new People(data);
  const apps = build({ segredo: peopleList.segredo, enderecos: JSON.parse(env.SITE_APPS || "{}"), quais: env.SITE_QUAIS ? env.SITE_QUAIS.split(",").map((x) => x.trim()) : null });
  const tables = createTables(data, log);
  const collection = new Home(data, { modo: () => bridge.modo(), gente: () => peopleList.d.daqui, site, fora: { log }, lugar: { log } });
  const bridge = new Bridge({ chave: env.SITE_CHAVE, site, midia: env.SITE_MIDIA || "/media", apps, ip: env.SITE_IP || "", casa: collection, log });
  collection.doHA = new FromHomeAssistant({ ponte: bridge, casa: collection, log });
  const ofHA = createLogins((m) => bridge.command(m), path.join(data, "logins.json"));
  const home = new Connection(data, { endereco: env.HA_ENDERECO || "", token: env.HA_TOKEN || "", ponte: bridge, mudou: () => ofHA.esquecer() });
  /** Os logins do Home Assistant e as pessoas cadastradas só no site (daqui); com a base no site, só elas. */
  const logins = async () => {
    const l = bridge.base === "site" ? [] : await ofHA();
    return l && [...l, ...peopleList.d.daqui.map((p) => ({ ...p, daqui: true }))].sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR"));
  };
  const notices = (collection.avisos = new Notices(data, { pessoas: peopleList, isPushService: tables.isPushService, admins: async () => ((await logins()) || []).filter((u) => u.admin).map((u) => u.id), mudou: () => collection.folksChanged(), emitir: (...x) => collection.emitir(...x), log }));
  collection.aparelho = new Devices(data, { pessoas: peopleList, casa: collection });
  notices.idOf = (session) => collection.aparelho.idOf(session);
  const profiles = String(env.SITE_PERFIL || "").split(",").map((x) => x.trim());
  const folder = env.SITE_DEMO_PASTA || path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "demonstracao"), wantsDemo = profiles.includes("demo");
  const demo = wantsDemo && Demo.veio(folder) ? new Demo({ pasta: folder, apps: build({ segredo: peopleList.segredo, demo: true }) }) : null;
  if (wantsDemo && !demo) log("A casa demo não abre: as páginas dela não vieram. Monte o site de novo com internet (docker compose up -d --build).");
  const gate = new Gate({ demo, apps, pessoas: peopleList, logins, share: env.SITE_SHARE || "/share", tunel: env.SITE_TUNEL || "http://correria-correria:8444", site, casa: home, acervo: collection, avisos: notices, haNaTela: env.HA_NA_TELA, ipDe: String(env.SITE_IP_DE || profiles.map((x) => WHOSE[x]).find(Boolean) || "").toLowerCase(), semHttps: noHttps, versao: version, log });
  if (peopleList.vazio()) log(`O primeiro acesso, de quem administra: ${site}${ROOT}/-/convite/${peopleList.convidar()}`);
  const port = Number(env.SITE_PORTA || 8080), bridgePort = Number(env.SITE_PORTA_PONTE || 80), where = env.SITE_ESCUTA || "0.0.0.0", bridgeWhere = env.SITE_ESCUTA_PONTE || where;
  const isReady = Promise.all([[gate.servidor, port, where], [bridge.servidor, bridgePort, bridgeWhere]].map(([s, p, o]) => new Promise((ok, error) => s.once("error", error).listen(p, o, ok))));
  isReady.then(() => log(`Site ${version} aberto: ${site}${ROOT}, com ${apps.length} módulos`));
  const close = () => {
    collection.fechar();
    for (const s of [gate.servidor, bridge.servidor]) {
      s.close();
      s.closeAllConnections();
    }
    for (const l of gate.ligadas) l.socket.destroy();
  };
  return { portao: gate, ponte: bridge, pessoas: peopleList, avisos: notices, tables, apps, logins, pronto: isReady, fechar: close };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const f = missing(process.env);
  if (f.length) {
    log(`Falta preencher no arquivo .env:\n  - ${f.join("\n  - ")}`);
    process.exit(1);
  }
  const s = open();
  s.pronto.catch((e) => {
    log("O site não abriu:", e.message);
    process.exit(1);
  });
  keepFresh(s.tables);
  for (const signal of ["SIGTERM", "SIGINT"]) process.on(signal, () => (s.fechar(), process.exit(0)));
}
