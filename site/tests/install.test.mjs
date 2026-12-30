// O que o Docker liga: as pastas dos dados, o compose.yml com os 8 apps no nome e na rede que eles esperam, e o que vem do .env.
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { APPS, machine } from "../app/lib/apps.js";
import { tidy } from "../app/folders.js";
import { open } from "../app/server.js";

const read = (name) => fs.readFileSync(new URL(`../${name}`, import.meta.url), "utf8").replaceAll("\r", "");

test("as pastas dos dados, com o options.json de cada app, sem mexer no que já existe", (t) => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "pastas-"));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  tidy(root);
  assert.deepEqual(fs.readdirSync(root).sort(), [...APPS.map((a) => a.id), "media", "share", "site"].sort());
  fs.writeFileSync(path.join(root, "gerencia", "options.json"), '{"a":1}');
  tidy(root);
  assert.equal(fs.readFileSync(path.join(root, "gerencia", "options.json"), "utf8"), '{"a":1}');
  assert.equal(fs.readFileSync(path.join(root, "economia", "options.json"), "utf8"), "{}\n");
});

test("o compose.yml liga os 8, cada um no nome que o site procura, com a pasta dele", () => {
  const yml = read("compose.yml");
  for (const a of APPS) {
    const name = machine(a), chunk = new RegExp(`\n  ${name}:.*\n((?:    .*\n)+)`).exec(yml);
    assert.ok(chunk, name);
    const image = /^image: (\S+)$/m.exec(read(`../apps/${a.address || a.id}/config.yaml`))[1]; // a mesma imagem que o Home Assistant usa
    assert.ok(chunk[1].includes(`image: ${image}:latest\n`) && chunk[1].includes(`hostname: ${name}\n`) && chunk[1].includes(`"./dados/${a.id}:/data"`), a.nome);
    // o s6 das imagens do Home Assistant é o próprio init; nas outras, o do Docker (como o config.yaml de cada uma diz)
    assert.equal(/init: true/.test(chunk[1]), !["cronologia", "resolvia", "memoria", "economia"].includes(a.id), a.nome);
  }
  assert.match(yml, /ipv4_address: 172\.30\.32\.2\n\s+aliases: \[supervisor\]/);
});

test("nenhum contêiner tem poder de sobra, e o que vem de fora tem a versão escrita", () => {
  const yml = read("compose.yml"), serviceList = yml.slice(yml.indexOf("\nservices:"), yml.indexOf("\nnetworks:\n")).split(/\n(?= {2}[a-z-]+:)/).slice(1);
  assert.equal(serviceList.length, APPS.length + 6);
  for (const s of serviceList) {
    const name = s.trim().split(":")[0];
    assert.match(s, /cap_drop: \[ALL\]|<<: \*(app|limites|pastas)\n/, name);
    const image = /image: (\S+)/.exec(s)?.[1] || "correria-site";
    if (!/^(correria-site|ghcr\.io\/correria-code\/)/.test(image)) assert.match(image, /:\d+\.\d+\.\d+(-alpine)?$/, name);
  }
  assert.match(yml, /x-limites: &limites\n {2}cap_drop: \[ALL\]\n {2}cap_add: \[CHOWN, DAC_OVERRIDE, FOWNER, FSETID\]\n/);
  assert.match(yml, /x-app: &app\n {2}<<: \[\*comum, \*limites\]\n/);
});

test("o MCP Brasil só liga com o perfil dele, e das pastas da casa só vê a dele", () => {
  const service = /\n {2}correria-mcp-brasil:\n((?: {4}.*\n)+)/.exec(read("compose.yml"))[1], row = (name) => new RegExp(`^ {4}${name}: (.*?)(?: #.*)?$`, "m").exec(service)?.[1];
  const infoCard = read("../extras/mcp-brasil/config.yaml");
  assert.equal(row("profiles"), "[brasil]");
  assert.equal(row("image"), `${/^image: (\S+)$/m.exec(infoCard)[1]}:latest`);
  assert.equal(row("volumes"), '["./dados/share/mcp_brasil:/share/mcp_brasil"]');
  assert.deepEqual([row("networks"), row("read_only"), row("cap_add")], ["[casa]", "true", "[CHOWN, SETUID, SETGID, KILL]"]);
  assert.ok(!/ports:|SITE_CHAVE|SUPERVISOR_TOKEN/.test(service), "sem porta aberta e sem a chave dos módulos");
  assert.match(read(".env.example"), /casa,brasil/);
});

test("tudo o que o compose.yml pede ao .env está no exemplo", () => {
  const asks = new Set([...read("compose.yml").matchAll(/\$\{([A-Z_]+):\?/g)].map((m) => m[1])), has = new Set([...read(".env.example").matchAll(/^([A-Z_]+)=/gm)].map((m) => m[1]));
  assert.deepEqual([...asks].filter((x) => !has.has(x)), []);
  assert.ok(has.has("TUNEL_TOKEN") && has.has("COMPOSE_PROFILES"));
  assert.ok(![...asks, ...has].some((x) => /^HA_/.test(x)), "o Home Assistant se liga na tela");
});

test("quem chamou vem do cabeçalho do que está na frente: o túnel em casa, o Caddy no servidor", async (t) => {
  for (const [profile, header] of [["casa", "cf-connecting-ip"], ["servidor", "x-real-ip"], ["", ""]]) {
    const root = fs.mkdtempSync(path.join(os.tmpdir(), "perfil-"));
    const s = open({ SITE_DADOS: root, SITE_SHARE: root, SITE_MIDIA: root, SITE_ENDERECO: "https://casa.exemplo", HA_ENDERECO: "http://127.0.0.1:9", HA_TOKEN: "x", SITE_CHAVE: "x".repeat(24), SITE_PORTA: "0", SITE_PORTA_PONTE: "0", SITE_ESCUTA: "127.0.0.1", SITE_PERFIL: profile });
    t.after(() => (s.fechar(), fs.rmSync(root, { recursive: true, force: true })));
    await s.pronto;
    assert.equal(s.portao.ipDe, header);
    const r = await fetch(`http://127.0.0.1:${s.portao.servidor.address().port}/correria/-/vivo`);
    assert.deepEqual([r.status, await r.text()], [200, "ok"], "aberto, mesmo com o Home Assistant fora do ar");
  }
});
