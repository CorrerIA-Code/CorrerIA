// Os arquivos de cópia dos três apps em Node: os backups da pasta share e o arquivo que chega no Importar (shared/node/backup-files.js), e as
// Versões anteriores (shared/node/store-base.js), numa pasta de verdade. Uma casa inventada. O mesmo teste nos três apps.
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { BackupFolder, MAX_BACKUPS, erroDoDisco, receberArquivo } from "../rootfs/app/shared/backup-files.js";
import { MAX_VERSIONS, StoreBase } from "../rootfs/app/shared/store-base.js";

let dir;
beforeEach(() => (dir = fs.mkdtempSync(path.join(os.tmpdir(), "copias-"))));
afterEach(() => {
  mock.restoreAll();
  mock.timers.reset();
  fs.rmSync(dir, { recursive: true, force: true, maxRetries: 5 });
});
const cheio = () => Object.assign(new Error("ENOSPC: no space left on device"), { code: "ENOSPC" });
/** Um .zip que se escreve em pedaços, como o do shared/zip.js. */
const zip = (...pedacos) => ({
  async write(poe) {
    for (const p of pedacos) {
      if (p instanceof Error) throw p;
      await poe(Buffer.from(p));
    }
  },
});
const pasta = (o = {}) => new BackupFolder({ app: { nome: "CasaIA", chave: "casa" }, dir, ler: (arq, nome) => [nome, fs.readFileSync(arq, "utf8")], livre: () => 9e9, ...o });

describe("os backups na pasta share", () => {
  it("criar põe um arquivo inteiro na lista, e ele se lê de volta; dois no mesmo minuto não se trocam", async () => {
    mock.timers.enable({ apis: ["Date"], now: new Date(2026, 10, 20, 9, 5) });
    const p = pasta();
    assert.deepEqual(await p.save(zip("um", "a")), { name: "casa-2026-11-20-0905.zip", folder: "share/casa" });
    assert.equal((await p.save(zip("dois"))).name, "casa-2026-11-20-0905-2.zip");
    assert.deepEqual(p.read("casa-2026-11-20-0905.zip"), ["casa-2026-11-20-0905.zip", "uma"]);
    const l = p.list();
    assert.deepEqual([l.available, l.backups.map((b) => b.size).sort()], [true, [3, 4]]);
  });

  it("ficam os dez últimos; o que não é um backup do app não aparece nem sai", async () => {
    for (let i = 1; i <= MAX_BACKUPS + 2; i++) {
      const f = path.join(dir, `casa-velho-${i}.zip`);
      fs.writeFileSync(f, "x");
      fs.utimesSync(f, 1000 + i, 1000 + i);
    }
    fs.writeFileSync(path.join(dir, "fotos.zip"), "da pessoa");
    const { name } = await pasta().save(zip("novo"));
    const nomes = pasta().list().backups.map((b) => b.name);
    assert.deepEqual([nomes.length, nomes[0]], [MAX_BACKUPS, name]);
    assert.ok(!nomes.includes("casa-velho-1.zip") && nomes.includes("casa-velho-12.zip"), "saem os mais velhos");
    assert.ok(fs.existsSync(path.join(dir, "fotos.zip")));
  });

  it("o disco que enche no meio: diz o que fazer, e não sobra um backup quebrado", async () => {
    await assert.rejects(pasta().save(zip("meio", cheio())), { code: "no_space", message: /O disco do Home Assistant está cheio\. Apague backups antigos/ });
    assert.deepEqual(fs.readdirSync(dir), []);
    const outro = new Error("outro erro");
    assert.equal(erroDoDisco(outro), outro);
  });

  it("o que a falta de luz cortou sai ao abrir", () => {
    fs.writeFileSync(path.join(dir, ".backup-0a1b2c3d.parte"), "meio");
    fs.writeFileSync(path.join(dir, "casa-1.zip"), "inteiro");
    pasta().limpar();
    assert.deepEqual(fs.readdirSync(dir), ["casa-1.zip"]);
  });

  it("um nome para fora da pasta ou que já saiu é recusado", () => {
    for (const nome of ["../casa-1.zip", "casa-1.json", "", null]) assert.throws(() => pasta().read(nome), { code: "invalid_format" });
    assert.throws(() => pasta().read("casa-1.zip"), { code: "not_found", message: "Esse backup não existe mais." });
  });

  it("a pasta que não deixa gravar: a lista diz, e criar explica", async () => {
    fs.writeFileSync(path.join(dir, "arquivo"), "");
    const p = pasta({ dir: path.join(dir, "arquivo", "share") });
    p.limpar();
    assert.deepEqual(p.list(), { available: false, folder: "share/casa", backups: [] });
    assert.equal(p.falta(), false);
    await assert.rejects(p.save(zip("x")), { code: "no_share", message: /reinicie o CasaIA/ });
  });

  it("o backup sozinho: um por semana, e espera com menos de 2 GB livres", async () => {
    const p = pasta();
    assert.equal(p.falta(), true);
    await p.save(zip("x"));
    assert.deepEqual([p.falta(), p.falta(Date.now() + 8 * 86400000)], [false, true]);
    assert.equal(pasta({ livre: () => 1e9 }).list().sem_espaco, true);
    const semResposta = () => {
      throw new Error("x");
    };
    assert.equal(pasta({ livre: semResposta }).semEspaco(), false);
    assert.equal(typeof pasta({ livre: undefined }).semEspaco(), "boolean");
  });
});

describe("o arquivo que chega no Importar", () => {
  /** Um pedido com o arquivo aos pedaços. */
  const pedido = (...pedacos) => ({
    parou: false,
    destroy() {
      this.parou = true;
    },
    async *[Symbol.asyncIterator]() {
      for (const p of pedacos) {
        if (this.parou) return;
        yield Buffer.from(p);
      }
    },
  });
  const onde = () => path.join(dir, "chegou.zip");

  it("vai direto para o disco; o que passa do máximo não é guardado, e o que não acaba é cortado", async () => {
    assert.equal(await receberArquivo(pedido("abc", "de"), onde(), 10), 5);
    assert.equal(fs.readFileSync(onde(), "utf8"), "abcde");
    assert.equal(await receberArquivo(pedido("abc", "defg", "hi"), onde(), 5), 9, "diz o tamanho todo, para a tela explicar");
    assert.equal(fs.readFileSync(onde(), "utf8"), "abc");
    const sem_fim = pedido(...Array(50).fill("xxxxx"));
    await receberArquivo(sem_fim, onde(), 5);
    assert.equal(sem_fim.parou, true);
  });

  it("sem lugar no disco, o motivo", async () => {
    await assert.rejects(receberArquivo(pedido("a"), path.join(dir, "sumiu", "x.zip"), 5), { code: "ENOENT" });
    const de = fs.promises.open;
    mock.method(fs.promises, "open", async (...a) => {
      const fh = await de(...a);
      return { appendFile: async () => Promise.reject(cheio()), close: () => fh.close() };
    });
    await assert.rejects(receberArquivo(pedido("a", "b"), onde(), 5), { code: "no_space" });
  });
});

describe("as Versões anteriores", () => {
  function casa(dados = { itens: ["Café"] }) {
    const avisos = [];
    const s = new StoreBase();
    const ler = () => {
      if (dados instanceof Error) throw dados;
      return dados;
    };
    return Object.assign(s, { chave: "casa", versionsDir: path.join(dir, "versoes"), lastVersion: 0, avisos, log: { warn: (t) => avisos.push(t) }, banco: { ler }, arquivo: { ruim: null } });
  }
  const guardadas = () => (fs.existsSync(path.join(dir, "versoes")) ? fs.readdirSync(path.join(dir, "versoes")) : []);

  it("no máximo uma automática a cada dez minutos; a pedida, na hora", () => {
    mock.timers.enable({ apis: ["Date"], now: new Date(2026, 10, 20, 9, 5, 7) });
    const s = casa();
    assert.equal(s.version(), "casa-20261120-090507-auto.json");
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(dir, "versoes", guardadas()[0]), "utf8")), { itens: ["Café"] });
    mock.timers.tick(9 * 60000);
    assert.equal(s.version(), null);
    assert.ok(s.version("antes-de-importar", true, { fotos: 2 }).endsWith("-antes-de-importar.json"));
    mock.timers.tick(10 * 60000);
    assert.ok(s.version());
    assert.equal(guardadas().length, 3);
  });

  it("ficam três de cada tipo: uma automática nunca tira a de antes de importar", () => {
    mock.timers.enable({ apis: ["Date"], now: new Date(2026, 10, 20, 9, 0) });
    const s = casa();
    s.version("antes-de-importar", true);
    for (let i = 0; i < MAX_VERSIONS + 2; i++) {
      mock.timers.tick(11 * 60000);
      s.version();
    }
    assert.equal(guardadas().filter((f) => f.endsWith("-auto.json")).length, MAX_VERSIONS);
    assert.equal(guardadas().filter((f) => f.endsWith("-antes-de-importar.json")).length, 1);
    assert.ok(s._ficouDeFora('{"itens":[]}').endsWith("-ficou-de-fora.json"));
  });

  it("os dados que não abrem não viram versão; sem conseguir gravar, avisa no Registro e não deixa uma cortada", () => {
    const s = casa();
    s.arquivo.ruim = "casa.json.ruim";
    assert.equal(s.version("auto", true), null);
    s.arquivo.ruim = null;
    const real = fs.writeFileSync;
    mock.method(fs, "writeFileSync", (f, ...a) => {
      real(f, "cort");
      throw cheio();
    });
    assert.equal(s.version("auto", true), null);
    assert.deepEqual([guardadas(), s.avisos.length], [[], 1]);
    assert.match(s.avisos[0], /^Não consegui guardar uma versão: /);
    mock.restoreAll();
    const vazia = casa(Object.assign(new Error("x"), { code: "ENOENT" }));
    assert.deepEqual([vazia.version("auto", true), vazia.avisos], [null, []], "uma casa nova não tem o que guardar");
  });
});
