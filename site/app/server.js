// O site do CorrerIA fora do Home Assistant: o portão (a porta do site) e a ponte (o caminho até o Home Assistant), num processo só.
// Tudo o que muda de uma casa para outra vem das variáveis (o .env do compose).
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { Aparelhos } from "./lib/device.js";
import { RAIZ, montar } from "./lib/apps.js";
import { Avisos } from "./lib/notices.js";
import { Casa } from "./lib/house.js";
import { Demo } from "./lib/demo.js";
import { DoHomeAssistant } from "./lib/from-home-assistant.js";
import { Ligacao } from "./lib/connection.js";
import { Pessoas } from "./lib/people.js";
import { Ponte } from "./lib/bridge.js";
import { Portao } from "./lib/gate.js";
import { createTables, keepFresh } from "./lib/tables.js";

const log = (...t) => console.log(new Date().toLocaleString("sv-SE"), ...t);

/** Os logins do Home Assistant ([{id, nome, admin}]), guardados: a lista vale 1 minuto, e a última serve com ele fora do ar. */
export function criaLogins(comando, arq, { vale = 60000, agora = () => Date.now() } = {}) {
  let lista = null, em = -Infinity, lendo = null;
  try {
    lista = JSON.parse(fs.readFileSync(arq, "utf8"));
  } catch {
    /* a primeira vez */
  }
  const ler = async () => {
    const us = await comando({ type: "config/auth/list" });
    const ps = await comando({ type: "person/list" }).catch(() => null);
    const nomes = new Map([...((ps && ps.storage) || []), ...((ps && ps.config) || [])].filter((p) => p.user_id && p.name).map((p) => [p.user_id, p.name]));
    const nova = us
      .filter((u) => u && u.id && u.is_active !== false && !u.system_generated)
      .map((u) => ({ id: String(u.id), nome: String(nomes.get(u.id) || u.name || u.username || "Sem nome").slice(0, 60), admin: !!(u.is_owner || (u.group_ids || []).includes("system-admin")) }))
      .sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR"));
    if (JSON.stringify(nova) !== JSON.stringify(lista)) {
      fs.mkdirSync(path.dirname(arq), { recursive: true });
      fs.writeFileSync(`${arq}.novo`, JSON.stringify(nova), { mode: 0o600 });
      fs.renameSync(`${arq}.novo`, arq);
    }
    lista = nova;
  };
  const logins = async () => {
    if (agora() - em < (lista ? vale : 5000)) return lista;
    lendo ||= ler()
      .catch((e) => log("Não consegui ler os logins do Home Assistant:", e.message))
      .finally(() => {
        em = agora();
        lendo = null;
      });
    if (!lista) await lendo; // com a lista de antes, ninguém espera: a nova vale no próximo pedido
    return lista;
  };
  logins.esquecer = () => (em = -Infinity);
  return logins;
}

/** O que falta para o site abrir, em palavras; [] quando está tudo no lugar. */
export function falta(env) {
  const f = [];
  if (!/^https:\/\/[^/\s]+$/.test(env.SITE_ENDERECO || "") && !(env.SITE_SEM_HTTPS === "1" && env.SITE_ENDERECO)) f.push("SITE_ENDERECO: o endereço do site, como https://casa.exemplo.com");
  if (env.HA_ENDERECO && !/^https?:\/\/[^/\s]+$/.test(env.HA_ENDERECO)) f.push("HA_ENDERECO: o endereço do Home Assistant, como http://192.168.1.10:8123");
  if (String(env.SITE_CHAVE || "").length < 24) f.push("SITE_CHAVE: uma chave só deste site, com 24 letras ou mais");
  return f;
}

/** O cabeçalho com o endereço de quem chamou, conforme o que fica na frente do site: o túnel da Cloudflare ou o Caddy (o Caddyfile). */
const DE_QUEM = { casa: "cf-connecting-ip", servidor: "x-real-ip" };

export function abrir(env = process.env) {
  const dados = env.SITE_DADOS || "/data", semHttps = env.SITE_SEM_HTTPS === "1", site = String(env.SITE_ENDERECO || "").replace(/\/+$/, "");
  const versao = JSON.parse(fs.readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), "version.json"), "utf8")).versao;
  const pessoas = new Pessoas(dados);
  const apps = montar({ segredo: pessoas.segredo, enderecos: JSON.parse(env.SITE_APPS || "{}"), quais: env.SITE_QUAIS ? env.SITE_QUAIS.split(",").map((x) => x.trim()) : null });
  const tables = createTables(dados, log);
  const acervo = new Casa(dados, { modo: () => ponte.modo(), gente: () => pessoas.d.daqui, site, fora: { log, version: tables.apiVersion }, lugar: { log } });
  const ponte = new Ponte({ chave: env.SITE_CHAVE, site, midia: env.SITE_MIDIA || "/media", apps, ip: env.SITE_IP || "", casa: acervo, log });
  acervo.doHA = new DoHomeAssistant({ ponte, casa: acervo, log });
  const doHA = criaLogins((m) => ponte.comando(m), path.join(dados, "logins.json"));
  const casa = new Ligacao(dados, { endereco: env.HA_ENDERECO || "", token: env.HA_TOKEN || "", ponte, mudou: () => doHA.esquecer() });
  /** Os logins do Home Assistant e as pessoas cadastradas só no site (daqui); com a base no site, só elas. */
  const logins = async () => {
    const l = ponte.base === "site" ? [] : await doHA();
    return l && [...l, ...pessoas.d.daqui.map((p) => ({ ...p, daqui: true }))].sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR"));
  };
  const avisos = (acervo.avisos = new Avisos(dados, { pessoas, isPushService: tables.isPushService, admins: async () => ((await logins()) || []).filter((u) => u.admin).map((u) => u.id), mudou: () => acervo.mudouGente(), emitir: (...x) => acervo.emitir(...x), log }));
  acervo.aparelho = new Aparelhos(dados, { pessoas, casa: acervo });
  avisos.idDe = (sessao) => acervo.aparelho.idDe(sessao);
  const perfis = String(env.SITE_PERFIL || "").split(",").map((x) => x.trim());
  const pasta = env.SITE_DEMO_PASTA || path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "demonstracao"), querDemo = perfis.includes("demo");
  const demo = querDemo && Demo.veio(pasta) ? new Demo({ pasta, apps: montar({ segredo: pessoas.segredo, demo: true }) }) : null;
  if (querDemo && !demo) log("A casa demo não abre: as páginas dela não vieram. Monte o site de novo com internet (docker compose up -d --build).");
  const portao = new Portao({ demo, apps, pessoas, logins, share: env.SITE_SHARE || "/share", tunel: env.SITE_TUNEL || "http://correria-correria:8444", site, casa, acervo, avisos, haNaTela: env.HA_NA_TELA, ipDe: String(env.SITE_IP_DE || perfis.map((x) => DE_QUEM[x]).find(Boolean) || "").toLowerCase(), semHttps, versao, log });
  if (pessoas.vazio()) log(`O primeiro acesso, de quem administra: ${site}${RAIZ}/-/convite/${pessoas.convidar()}`);
  const porta = Number(env.SITE_PORTA || 8080), portaPonte = Number(env.SITE_PORTA_PONTE || 80), onde = env.SITE_ESCUTA || "0.0.0.0", ondePonte = env.SITE_ESCUTA_PONTE || onde;
  const pronto = Promise.all([[portao.servidor, porta, onde], [ponte.servidor, portaPonte, ondePonte]].map(([s, p, o]) => new Promise((ok, erro) => s.once("error", erro).listen(p, o, ok))));
  pronto.then(() => log(`Site ${versao} aberto: ${site}${RAIZ}, com ${apps.length} módulos`));
  const fechar = () => {
    acervo.fechar();
    for (const s of [portao.servidor, ponte.servidor]) {
      s.close();
      s.closeAllConnections();
    }
    for (const l of portao.ligadas) l.socket.destroy();
  };
  return { portao, ponte, pessoas, avisos, tables, apps, logins, pronto, fechar };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const f = falta(process.env);
  if (f.length) {
    log(`Falta preencher no arquivo .env:\n  - ${f.join("\n  - ")}`);
    process.exit(1);
  }
  const s = abrir();
  s.pronto.catch((e) => {
    log("O site não abriu:", e.message);
    process.exit(1);
  });
  keepFresh(s.tables);
  for (const sinal of ["SIGTERM", "SIGINT"]) process.on(sinal, () => (s.fechar(), process.exit(0)));
}
