// O que o Docker liga: as pastas dos dados, o compose.yml com os 8 apps no nome e na rede que eles esperam, e o que vem do .env.
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { APPS, maquina } from "../app/lib/apps.js";
import { arrumar } from "../app/folders.js";
import { abrir } from "../app/server.js";

const ler = (nome) => fs.readFileSync(new URL(`../${nome}`, import.meta.url), "utf8").replaceAll("\r", "");

test("as pastas dos dados, com o options.json de cada app, sem mexer no que já existe", (t) => {
  const raiz = fs.mkdtempSync(path.join(os.tmpdir(), "pastas-"));
  t.after(() => fs.rmSync(raiz, { recursive: true, force: true }));
  arrumar(raiz);
  assert.deepEqual(fs.readdirSync(raiz).sort(), [...APPS.map((a) => a.id), "media", "share", "site"].sort());
  fs.writeFileSync(path.join(raiz, "gerencia", "options.json"), '{"a":1}');
  arrumar(raiz);
  assert.equal(fs.readFileSync(path.join(raiz, "gerencia", "options.json"), "utf8"), '{"a":1}');
  assert.equal(fs.readFileSync(path.join(raiz, "economia", "options.json"), "utf8"), "{}\n");
});

test("o compose.yml liga os 8, cada um no nome que o site procura, com a pasta dele", () => {
  const yml = ler("compose.yml");
  for (const a of APPS) {
    const nome = maquina(a), pedaco = new RegExp(`\n  ${nome}:.*\n((?:    .*\n)+)`).exec(yml);
    assert.ok(pedaco, nome);
    const image = /^image: (\S+)$/m.exec(ler(`../apps/${a.address || a.id}/config.yaml`))[1]; // a mesma imagem que o Home Assistant usa
    assert.ok(pedaco[1].includes(`image: ${image}:latest\n`) && pedaco[1].includes(`hostname: ${nome}\n`) && pedaco[1].includes(`"./dados/${a.id}:/data"`), a.nome);
    // o s6 das imagens do Home Assistant é o próprio init; nas outras, o do Docker (como o config.yaml de cada uma diz)
    assert.equal(/init: true/.test(pedaco[1]), !["cronologia", "resolvia", "memoria", "economia"].includes(a.id), a.nome);
  }
  assert.match(yml, /ipv4_address: 172\.30\.32\.2\n\s+aliases: \[supervisor\]/);
});

test("nenhum contêiner tem poder de sobra, e o que vem de fora tem a versão escrita", () => {
  const yml = ler("compose.yml"), servicos = yml.slice(yml.indexOf("\nservices:"), yml.indexOf("\nnetworks:\n")).split(/\n(?= {2}[a-z-]+:)/).slice(1);
  assert.equal(servicos.length, APPS.length + 6);
  for (const s of servicos) {
    const nome = s.trim().split(":")[0];
    assert.match(s, /cap_drop: \[ALL\]|<<: \*(app|limites|pastas)\n/, nome);
    const imagem = /image: (\S+)/.exec(s)?.[1] || "correria-site";
    if (!/^(correria-site|ghcr\.io\/correria-code\/)/.test(imagem)) assert.match(imagem, /:\d+\.\d+\.\d+(-alpine)?$/, nome);
  }
  assert.match(yml, /x-limites: &limites\n {2}cap_drop: \[ALL\]\n {2}cap_add: \[CHOWN, DAC_OVERRIDE, FOWNER, FSETID\]\n/);
  assert.match(yml, /x-app: &app\n {2}<<: \[\*comum, \*limites\]\n/);
});

test("o MCP Brasil só liga com o perfil dele, e das pastas da casa só vê a dele", () => {
  const servico = /\n {2}correria-mcp-brasil:\n((?: {4}.*\n)+)/.exec(ler("compose.yml"))[1], linha = (nome) => new RegExp(`^ {4}${nome}: (.*?)(?: #.*)?$`, "m").exec(servico)?.[1];
  const ficha = ler("../extras/mcp-brasil/config.yaml");
  assert.equal(linha("profiles"), "[brasil]");
  assert.equal(linha("image"), `${/^image: (\S+)$/m.exec(ficha)[1]}:latest`);
  assert.equal(linha("volumes"), '["./dados/share/mcp_brasil:/share/mcp_brasil"]');
  assert.deepEqual([linha("networks"), linha("read_only"), linha("cap_add")], ["[casa]", "true", "[CHOWN, SETUID, SETGID, KILL]"]);
  assert.ok(!/ports:|SITE_CHAVE|SUPERVISOR_TOKEN/.test(servico), "sem porta aberta e sem a chave dos módulos");
  assert.match(ler(".env.example"), /casa,brasil/);
});

test("tudo o que o compose.yml pede ao .env está no exemplo", () => {
  const pede = new Set([...ler("compose.yml").matchAll(/\$\{([A-Z_]+):\?/g)].map((m) => m[1])), tem = new Set([...ler(".env.example").matchAll(/^([A-Z_]+)=/gm)].map((m) => m[1]));
  assert.deepEqual([...pede].filter((x) => !tem.has(x)), []);
  assert.ok(tem.has("TUNEL_TOKEN") && tem.has("COMPOSE_PROFILES"));
  assert.ok(![...pede, ...tem].some((x) => /^HA_/.test(x)), "o Home Assistant se liga na tela");
});

test("quem chamou vem do cabeçalho do que está na frente: o túnel em casa, o Caddy no servidor", async (t) => {
  for (const [perfil, cabecalho] of [["casa", "cf-connecting-ip"], ["servidor", "x-real-ip"], ["", ""]]) {
    const raiz = fs.mkdtempSync(path.join(os.tmpdir(), "perfil-"));
    const s = abrir({ SITE_DADOS: raiz, SITE_SHARE: raiz, SITE_MIDIA: raiz, SITE_ENDERECO: "https://casa.exemplo", HA_ENDERECO: "http://127.0.0.1:9", HA_TOKEN: "x", SITE_CHAVE: "x".repeat(24), SITE_PORTA: "0", SITE_PORTA_PONTE: "0", SITE_ESCUTA: "127.0.0.1", SITE_PERFIL: perfil });
    t.after(() => (s.fechar(), fs.rmSync(raiz, { recursive: true, force: true })));
    await s.pronto;
    assert.equal(s.portao.ipDe, cabecalho);
    const r = await fetch(`http://127.0.0.1:${s.portao.servidor.address().port}/correria/-/vivo`);
    assert.deepEqual([r.status, await r.text()], [200, "ok"], "aberto, mesmo com o Home Assistant fora do ar");
  }
});
