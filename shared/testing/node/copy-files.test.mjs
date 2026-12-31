// Os arquivos de cópia dos três apps em Node: os backups da pasta share e o arquivo que chega no Importar (shared/node/backup-files.js), e as
// Versões anteriores (shared/node/store-base.js), numa pasta de verdade. Uma casa inventada. O mesmo teste nos três apps.
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { BackupFolder, diskError, receiveFile } from "../rootfs/app/shared/backup-files.js";
import { COPY_NUMBERS } from "../rootfs/app/shared/kept-copies.js";
import { StoreBase } from "../rootfs/app/shared/store-base.js";

let dir;
beforeEach(() => (dir = fs.mkdtempSync(path.join(os.tmpdir(), "copias-"))));
afterEach(() => {
  mock.restoreAll();
  mock.timers.reset();
  fs.rmSync(dir, { recursive: true, force: true, maxRetries: 5 });
});
const full = () => Object.assign(new Error("ENOSPC: no space left on device"), { code: "ENOSPC" });
/** Um .zip que se escreve em pedaços, como o do shared/zip.js. */
const zip = (...chunks) => ({
  async write(put) {
    for (const p of chunks) {
      if (p instanceof Error) throw p;
      await put(Buffer.from(p));
    }
  },
});
const folder = (o = {}) => new BackupFolder({ app: { nome: "CasaIA", chave: "casa" }, dir, ler: (file, name) => [name, fs.readFileSync(file, "utf8")], livre: () => 9e9, ...o });

describe("os backups na pasta share", () => {
  it("criar põe um arquivo inteiro na lista, e ele se lê de volta; dois no mesmo minuto não se trocam", async () => {
    mock.timers.enable({ apis: ["Date"], now: new Date(2026, 10, 20, 9, 5) });
    const p = folder();
    assert.deepEqual(await p.save(zip("um", "a")), { name: "casa-2026-11-20-0905.zip", folder: "share/casa" });
    assert.equal((await p.save(zip("dois"))).name, "casa-2026-11-20-0905-2.zip");
    assert.deepEqual(p.read("casa-2026-11-20-0905.zip"), ["casa-2026-11-20-0905.zip", "uma"]);
    const l = p.list();
    assert.deepEqual([l.available, l.backups.map((b) => b.size).sort()], [true, [3, 4]]);
  });

  it("ficam os dez últimos; o que não é um backup do app não aparece nem sai", async () => {
    for (let i = 1; i <= COPY_NUMBERS.backup_guardar.start + 2; i++) {
      const f = path.join(dir, `casa-velho-${i}.zip`);
      fs.writeFileSync(f, "x");
      fs.utimesSync(f, 1000 + i, 1000 + i);
    }
    fs.writeFileSync(path.join(dir, "fotos.zip"), "da pessoa");
    const { name } = await folder().save(zip("novo"));
    const names = folder().list().backups.map((b) => b.name);
    assert.deepEqual([names.length, names[0]], [COPY_NUMBERS.backup_guardar.start, name]);
    assert.ok(!names.includes("casa-velho-1.zip") && names.includes("casa-velho-12.zip"), "saem os mais velhos");
    assert.ok(fs.existsSync(path.join(dir, "fotos.zip")));
  });

  it("o disco que enche no meio: diz o que fazer, e não sobra um backup quebrado", async () => {
    await assert.rejects(folder().save(zip("meio", full())), { code: "no_space", message: /O disco do Home Assistant está cheio\. Apague backups antigos/ });
    assert.deepEqual(fs.readdirSync(dir), []);
    const other = new Error("outro erro");
    assert.equal(diskError(other), other);
  });

  it("o que a falta de luz cortou sai ao abrir", () => {
    fs.writeFileSync(path.join(dir, ".backup-0a1b2c3d.parte"), "meio");
    fs.writeFileSync(path.join(dir, "casa-1.zip"), "inteiro");
    folder().limpar();
    assert.deepEqual(fs.readdirSync(dir), ["casa-1.zip"]);
  });

  it("um nome para fora da pasta ou que já saiu é recusado", () => {
    for (const name of ["../casa-1.zip", "casa-1.json", "", null]) assert.throws(() => folder().read(name), { code: "invalid_format" });
    assert.throws(() => folder().read("casa-1.zip"), { code: "not_found", message: "Esse backup não existe mais." });
  });

  it("a pasta que não deixa gravar: a lista diz, e criar explica", async () => {
    fs.writeFileSync(path.join(dir, "arquivo"), "");
    const p = folder({ dir: path.join(dir, "arquivo", "share") });
    p.limpar();
    assert.deepEqual(p.list(), { available: false, folder: "share/casa", backups: [] });
    assert.equal(p.falta(), false);
    await assert.rejects(p.save(zip("x")), { code: "no_share", message: /reinicie o CasaIA/ });
  });

  it("o backup sozinho: um por semana, e espera com menos de 2 GB livres", async () => {
    const p = folder();
    assert.equal(p.falta(), true);
    await p.save(zip("x"));
    assert.deepEqual([p.falta(), p.falta(Date.now() + 8 * 86400000)], [false, true]);
    assert.equal(p.falta(Date.now() - 400 * 86400000), true, "o de data no futuro (o relógio estava adiantado) não conta");
    assert.equal(folder({ livre: () => 1e9 }).list().sem_espaco, true);
    const noResponse = () => {
      throw new Error("x");
    };
    assert.equal(folder({ livre: noResponse }).noSpace(), false);
    assert.equal(typeof folder({ livre: undefined }).noSpace(), "boolean");
  });
});

describe("o arquivo que chega no Importar", () => {
  /** Um pedido com o arquivo aos pedaços. */
  const request = (...chunks) => ({
    parou: false,
    destroy() {
      this.parou = true;
    },
    async *[Symbol.asyncIterator]() {
      for (const p of chunks) {
        if (this.parou) return;
        yield Buffer.from(p);
      }
    },
  });
  const where = () => path.join(dir, "chegou.zip");

  it("vai direto para o disco; o que passa do máximo não é guardado, e o que não acaba é cortado", async () => {
    assert.equal(await receiveFile(request("abc", "de"), where(), 10), 5);
    assert.equal(fs.readFileSync(where(), "utf8"), "abcde");
    assert.equal(await receiveFile(request("abc", "defg", "hi"), where(), 5), 9, "diz o tamanho todo, para a tela explicar");
    assert.equal(fs.readFileSync(where(), "utf8"), "abc");
    const noEnd = request(...Array(50).fill("xxxxx"));
    await receiveFile(noEnd, where(), 5);
    assert.equal(noEnd.parou, true);
  });

  it("sem lugar no disco, o motivo", async () => {
    await assert.rejects(receiveFile(request("a"), path.join(dir, "sumiu", "x.zip"), 5), { code: "ENOENT" });
    const src = fs.promises.open;
    mock.method(fs.promises, "open", async (...a) => {
      const fh = await src(...a);
      return { appendFile: async () => Promise.reject(full()), close: () => fh.close() };
    });
    await assert.rejects(receiveFile(request("a", "b"), where(), 5), { code: "no_space" });
  });
});

describe("as Versões anteriores", () => {
  function home(data = { itens: ["Café"] }) {
    const notices = [];
    const s = new StoreBase();
    const read = () => {
      if (data instanceof Error) throw data;
      return data;
    };
    return Object.assign(s, { chave: "casa", versionsDir: path.join(dir, "versoes"), lastVersion: 0, avisos: notices, log: { warn: (t) => notices.push(t) }, banco: { ler: read }, arquivo: { ruim: null } });
  }
  const storedList = () => (fs.existsSync(path.join(dir, "versoes")) ? fs.readdirSync(path.join(dir, "versoes")) : []);

  it("no máximo uma automática a cada dez minutos; a pedida, na hora", () => {
    mock.timers.enable({ apis: ["Date"], now: new Date(2026, 10, 20, 9, 5, 7) });
    const s = home();
    assert.equal(s.version(), "casa-20261120-090507-auto.json");
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(dir, "versoes", storedList()[0]), "utf8")), { itens: ["Café"] });
    mock.timers.tick(9 * 60000);
    assert.equal(s.version(), null);
    assert.ok(s.version("antes-de-importar", true, { fotos: 2 }).endsWith("-antes-de-importar.json"));
    mock.timers.tick(10 * 60000);
    assert.ok(s.version());
    assert.equal(storedList().length, 3);
  });

  it("ficam três de cada tipo: uma automática nunca tira a de antes de importar", () => {
    mock.timers.enable({ apis: ["Date"], now: new Date(2026, 10, 20, 9, 0) });
    const s = home();
    s.version("antes-de-importar", true);
    for (let i = 0; i < COPY_NUMBERS.versoes_guardar.start + 2; i++) {
      mock.timers.tick(11 * 60000);
      s.version();
    }
    assert.equal(storedList().filter((f) => f.endsWith("-auto.json")).length, COPY_NUMBERS.versoes_guardar.start);
    assert.equal(storedList().filter((f) => f.endsWith("-antes-de-importar.json")).length, 1);
    assert.ok(s._leftOut('{"itens":[]}').endsWith("-ficou-de-fora.json"));
  });

  it("o relógio estava adiantado e foi acertado: as feitas agora ficam, e as do futuro são as primeiras a sair", () => {
    mock.timers.enable({ apis: ["Date"], now: new Date(2028, 0, 1, 9, 0) });
    const s = home();
    for (let i = 0; i < COPY_NUMBERS.versoes_guardar.start; i++) {
      s.version();
      mock.timers.tick(11 * 60000);
    }
    mock.timers.reset();
    mock.timers.enable({ apis: ["Date"], now: new Date(2026, 10, 20, 9, 0) });
    const names = [s.version()];
    mock.timers.tick(11 * 60000);
    names.push(s.version());
    assert.ok(names.every(Boolean), "sem esperar o relógio chegar a 2028");
    assert.deepEqual(storedList().filter((f) => f.includes("-2026")).sort(), names);
    assert.equal(storedList().length, COPY_NUMBERS.versoes_guardar.start);
  });

  it("a casa que escolheu quantas guardar fica com esse tanto, e com o Todas nenhuma sai", () => {
    mock.timers.enable({ apis: ["Date"], now: new Date(2026, 10, 20, 9, 0) });
    const s = home();
    for (const [chosen, stays] of [[5, 5], [0, 12]]) {
      s._options = () => ({ versoes_guardar: chosen });
      for (let i = 0; i < 7; i++) {
        mock.timers.tick(11 * 60000);
        s.version();
      }
      assert.equal(storedList().filter((f) => f.endsWith("-auto.json")).length, stays);
    }
  });

  it("os dados que não abrem não viram versão; sem conseguir gravar, avisa no Registro e não deixa uma cortada", () => {
    const s = home();
    s.arquivo.ruim = "casa.json.ruim";
    assert.equal(s.version("auto", true), null);
    s.arquivo.ruim = null;
    const real = fs.writeFileSync;
    mock.method(fs, "writeFileSync", (f, ...a) => {
      real(f, "cort");
      throw full();
    });
    assert.equal(s.version("auto", true), null);
    assert.deepEqual([storedList(), s.avisos.length], [[], 1]);
    assert.match(s.avisos[0], /^Não consegui guardar uma versão: /);
    mock.restoreAll();
    const blank = home(Object.assign(new Error("x"), { code: "ENOENT" }));
    assert.deepEqual([blank.version("auto", true), blank.avisos], [null, []], "uma casa nova não tem o que guardar");
  });
});
