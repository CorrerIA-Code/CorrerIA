// shared/correria.js (o mesmo no ResolvIA, na CronologIA e na MemorIA; este teste também é igual nos três): o que cada app
// põe a mais no share/<app>/correria.json (o extra: a tela e os novos do «Adicionar pelo CorrerIA») e o endereço da tela
// no navegador, que vem do cabeçalho X-Ingress-Path do ingress e fica no /data/tela.txt (600).
import { describe, it, after } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const { Correria, rememberScreen, storedScreen, SCREEN_RE, ROUTE } = await import(pathToFileURL(path.join(ROOT, "rootfs", "app", "shared", "correria.js")).href);

// as pastas temporárias saem no fim, também quando um teste falha (nada fica na pasta Temp)
const folders = [];
const folder = () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), "correria-extra-"));
  folders.push(d);
  return d;
};
after(() => {
  for (const d of folders) fs.rmSync(d, { recursive: true, force: true, maxRetries: 5 });
});
const mode = (f) => fs.statSync(f).mode & 0o777;
const winWithoutMode = process.platform === "win32"; // o Windows não guarda o 600
function log() {
  const rows = [];
  return { linhas: rows, info: (m) => rows.push(["info", m]), warn: (m) => rows.push(["warn", m]), error: (m) => rows.push(["error", m]) };
}
const ABOUT = { app: "ana", nome: "AnaIA", assunto: "um app inventado para o teste" };
function make(extra) {
  const dir = folder();
  const logger = log();
  const c = new Correria({ about: ABOUT, dir: path.join(dir, "share", "ana"), dataDir: path.join(dir, "data"), port: 8099, version: "1.2.3", log: logger,
    enabled: () => true, host: () => "a0d7b954-ana", ip: () => "172.30.33.9", ...(extra ? { extra } : {}) });
  const read = () => JSON.parse(fs.readFileSync(path.join(dir, "share", "ana", "correria.json"), "utf8"));
  return { c, log: logger, ler: read, dir };
}
const TOKEN = "/api/hassio_ingress/Ab3_x-Yz9QwErTyUiOp";

describe("correria.json: o extra de cada app", () => {
  it("sem extra, o arquivo de sempre (os campos e a ordem do contrato)", () => {
    const { c, ler: read } = make();
    assert.equal(c.publish(), true);
    assert.deepEqual(Object.keys(read()), ["app", "nome", "assunto", "url", "ip_url", "chave", "versao", "ferramentas", "gravado_em"]);
    assert.equal(read().ferramentas, ROUTE);
  });

  it("o extra entra depois do endereço e antes da chave, lido de novo a cada vez que grava", () => {
    let newOnes = [{ tipo: "folha", nome: "Folha", ic: "file-text" }];
    const { c, ler: read } = make(() => ({ tela: TOKEN, novos: newOnes }));
    c.publish();
    const j = read();
    assert.deepEqual(Object.keys(j), ["app", "nome", "assunto", "url", "ip_url", "tela", "novos", "chave", "versao", "ferramentas", "gravado_em"]);
    assert.equal(j.tela, TOKEN);
    assert.deepEqual(j.novos, newOnes);
    newOnes = [];
    c.publish();
    assert.deepEqual(read().novos, [], "o que muda no app vai na próxima gravação");
  });

  it("o extra não troca os campos fixos, e o que vem sem valor (a tela ainda sem saber) fica de fora", () => {
    const { c, ler: read } = make(() => ({ app: "beto", nome: "Beto", url: "http://outro", ip_url: "x", chave: "roubada", versao: "0", ferramentas: "/x", gravado_em: "ontem", assunto: "?", tela: undefined, novos: [] }));
    c.publish();
    const j = read();
    assert.equal(j.app, "ana");
    assert.equal(j.nome, "AnaIA");
    assert.equal(j.assunto, ABOUT.assunto);
    assert.equal(j.url, "http://a0d7b954-ana:8099");
    assert.equal(j.ip_url, "http://172.30.33.9:8099");
    assert.equal(j.chave, c.chave());
    assert.equal(j.versao, "1.2.3");
    assert.equal(j.ferramentas, ROUTE);
    assert.match(j.gravado_em, /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$/);
    assert.equal("tela" in j, false, "sem a tela, sem a chave tela");
    assert.deepEqual(j.novos, []);
  });

  it("um extra que não é um objeto não põe nada; um que falha grava o de sempre e avisa uma vez só", () => {
    for (const bad of [() => null, () => "texto", () => 7]) {
      const { c, ler: read } = make(bad);
      assert.equal(c.publish(), true);
      assert.equal(Object.keys(read()).length, 9);
    }
    let failure = true;
    const { c, ler: read, log } = make(() => {
      if (failure) throw new Error("sem as opções");
      return { novos: [{ tipo: "folha", nome: "Folha", ic: "file-text" }] };
    });
    assert.equal(c.publish(), true, "o arquivo sai assim mesmo");
    assert.equal(c.publish(), true);
    assert.equal(read().novos, undefined);
    assert.equal(log.linhas.filter((l) => l[0] === "warn").length, 1);
    assert.match(log.linhas[0][1], /CorrerIA: não consegui montar o que vai a mais .*sem as opções/);
    failure = false;
    c.publish();
    assert.equal(read().novos.length, 1, "voltou a dar certo");
    failure = true;
    c.publish();
    assert.equal(log.linhas.filter((l) => l[0] === "warn").length, 2, "depois de dar certo, avisa de novo");
  });
});

describe("a tela: o X-Ingress-Path guardado", () => {
  it("só /api/hassio_ingress/<token> (letras, números, _ e -)", () => {
    assert.equal(SCREEN_RE.test(TOKEN), true);
    for (const bad of ["", "/", "/api/hassio_ingress/", "/api/hassio_ingress/a/b", "/api/hassio_ingress/a b", "/api/hassio_ingress/a.b", "http://x/api/hassio_ingress/abc", "/api/hassio_ingress/abc?x=1", "/api/other/abc"]) {
      assert.equal(SCREEN_RE.test(bad), false, bad);
    }
  });

  it("a primeira vez grava (600) e diz que mudou; o mesmo de novo não grava; outro token grava de novo", () => {
    const dir = folder();
    const file = path.join(dir, "data", "tela.txt");
    assert.equal(storedScreen(file), "", "nunca aberto");
    assert.deepEqual(rememberScreen({ "x-ingress-path": TOKEN }, file), { tela: TOKEN, mudou: true });
    assert.equal(fs.readFileSync(file, "utf8"), TOKEN);
    if (!winWithoutMode) assert.equal(mode(file), 0o600);
    assert.deepEqual(fs.readdirSync(path.dirname(file)), ["tela.txt"], "sem arquivo temporário");
    const before = fs.statSync(file).mtimeMs;
    assert.deepEqual(rememberScreen({ "x-ingress-path": TOKEN + "/" }, file), { tela: TOKEN, mudou: false }, "a barra do fim não conta");
    assert.equal(fs.statSync(file).mtimeMs, before, "não gravou de novo");
    const other = "/api/hassio_ingress/Novo_Token-2";
    assert.deepEqual(rememberScreen({ "x-ingress-path": other }, file), { tela: other, mudou: true });
    assert.equal(storedScreen(file), other);
  });

  it("o cabeçalho novo do Home Assistant (X-Forwarded-Prefix) vale quando o de sempre não vem", () => {
    const file = path.join(folder(), "tela.txt");
    assert.deepEqual(rememberScreen({ "x-forwarded-prefix": TOKEN + "/" }, file), { tela: TOKEN, mudou: true });
    const other = "/api/hassio_ingress/Novo_Token-3";
    assert.deepEqual(rememberScreen({ "x-ingress-path": TOKEN, "x-forwarded-prefix": other }, file), { tela: TOKEN, mudou: false }, "com os dois, o de sempre");
    assert.deepEqual(rememberScreen({ "x-forwarded-prefix": "/outro" }, file), { tela: TOKEN, mudou: false });
  });

  it("um pedido sem o cabeçalho, ou com outro caminho, não muda nada e devolve o que já sabia", () => {
    const dir = folder();
    const file = path.join(dir, "tela.txt");
    assert.deepEqual(rememberScreen({}, file), { tela: "", mudou: false });
    assert.deepEqual(rememberScreen(null, file), { tela: "", mudou: false });
    assert.deepEqual(rememberScreen({ "x-ingress-path": "/api/hassio_ingress/../../etc" }, file), { tela: "", mudou: false });
    assert.equal(fs.existsSync(file), false, "nada gravado");
    rememberScreen({ "x-ingress-path": TOKEN }, file);
    assert.deepEqual(rememberScreen({ "x-ingress-path": "/outro" }, file), { tela: TOKEN, mudou: false });
    assert.deepEqual(rememberScreen({}, file), { tela: TOKEN, mudou: false });
  });

  it("depois de reiniciar: o guardado vale (e o mesmo token não grava de novo); um arquivo estragado não vale", () => {
    const dir = folder();
    const file = path.join(dir, "tela.txt");
    fs.writeFileSync(file, TOKEN + "\n");
    assert.equal(storedScreen(file), TOKEN);
    assert.deepEqual(rememberScreen({}, file), { tela: TOKEN, mudou: false });
    assert.deepEqual(rememberScreen({ "x-ingress-path": TOKEN }, file), { tela: TOKEN, mudou: false });
    const spoiled = path.join(dir, "estragado.txt");
    fs.writeFileSync(spoiled, "/api/hassio_ingress/a b c");
    assert.equal(storedScreen(spoiled), "");
    assert.deepEqual(rememberScreen({ "x-ingress-path": TOKEN }, spoiled), { tela: TOKEN, mudou: true });
    assert.equal(storedScreen(spoiled), TOKEN, "trocado pelo certo");
  });

  it("uma pasta /data que não grava: a tela vale assim mesmo até reiniciar", () => {
    const dir = folder();
    fs.writeFileSync(path.join(dir, "arquivo"), "não é uma pasta");
    const file = path.join(dir, "arquivo", "tela.txt");
    assert.deepEqual(rememberScreen({ "x-ingress-path": TOKEN }, file), { tela: TOKEN, mudou: true });
    assert.deepEqual(rememberScreen({ "x-ingress-path": TOKEN }, file), { tela: TOKEN, mudou: false }, "não tenta gravar a cada pedido");
    assert.equal(storedScreen(file), "");
  });

  it("com o extra: a tela lembrada vai no correria.json", () => {
    const { c, ler: read, dir } = make(() => {
      const t = storedScreen(path.join(dir, "data", "tela.txt"));
      return t ? { tela: t } : {};
    });
    c.publish();
    assert.equal("tela" in read(), false);
    if (rememberScreen({ "x-ingress-path": TOKEN }, path.join(dir, "data", "tela.txt")).mudou) c.publish();
    assert.equal(read().tela, TOKEN);
  });
});
