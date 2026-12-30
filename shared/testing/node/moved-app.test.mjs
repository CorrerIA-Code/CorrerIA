// A mudança do app para o repositório novo (shared/node/moved-app.js): o antigo guarda tudo na pasta share, o novo recebe, confere e apaga a cópia. A
// casa é inventada. O mesmo teste nos três apps em Node; o formato igual ao do Python está em shared/tests/test_moved_app.py.
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { DatabaseSync } from "node:sqlite";
import * as moved from "../rootfs/app/shared/moved-app.js";
import { oldApp } from "./_old-app.mjs";

const { receive, ChangeError, STORES } = moved;
const { prepare, giveUp, stored } = oldApp(moved);

let base, old, newItem, share, says;
const writesText = (root, name, text) => {
  const c = path.join(root, ...name.split("/"));
  fs.mkdirSync(path.dirname(c), { recursive: true });
  fs.writeFileSync(c, text);
};
const read = (root, name) => fs.readFileSync(path.join(root, ...name.split("/")), "utf8");
/** Os arquivos de uma pasta, pelo caminho com barras, sem o que é de cada instalação e sem as pastas do que já havia. */
const names = (root) =>
  fs
    .readdirSync(root, { recursive: true, withFileTypes: true })
    .filter((e) => e.isFile())
    .map((e) => path.relative(root, path.join(e.parentPath, e.name)).replaceAll("\\", "/"))
    .filter((n) => !["options.json", "mudanca-recebida.json"].includes(n) && !n.startsWith(STORES))
    .sort();
const infoCard = () => path.join(share, "mudanca", "mudanca.json");
const receives = (app = "casa") => receive(newItem, share, app, (t) => says.push(t));

beforeEach(() => {
  base = fs.mkdtempSync(path.join(os.tmpdir(), "mudanca-"));
  [old, newItem, share] = ["antigo", "novo", "share"].map((d) => path.join(base, d));
  fs.mkdirSync(newItem, { recursive: true });
  says = [];
  writesText(old, "segredos.json", '{"chave":"inventada"}');
  writesText(old, "fotos/a/cão.jpg", Buffer.from(Array.from({ length: 5000 }, (_, i) => i % 256)));
  writesText(old, "vazio.txt", "");
  writesText(old, "options.json", "antigo");
  writesText(old, "x.json.tmp", "pela metade");
  writesText(old, ".chegando/resto.json", "de outra mudança");
  writesText(newItem, "options.json", "novo");
});
afterEach(() => {
  mock.restoreAll();
  delete process.env.SUPERVISOR_TOKEN;
  fs.rmSync(base, { recursive: true, force: true, maxRetries: 5 });
});

describe("a mudança inteira", () => {
  it("tudo chega igual, as opções de cada um ficam, e a cópia com as chaves sai da pasta share", () => {
    const r = prepare(old, share, "casa", "1.2.3");
    assert.deepEqual(r, { arquivos: 3, tamanho: 5000 + 21 });
    const { em: at, ...g } = stored(share);
    assert.deepEqual(g, { versao: "1.2.3", ...r });
    assert.ok(Date.parse(at));
    assert.equal(receives().versao, "1.2.3");
    assert.deepEqual(names(newItem), ["fotos/a/cão.jpg", "segredos.json", "vazio.txt"]);
    assert.ok(fs.readFileSync(path.join(newItem, "fotos", "a", "cão.jpg")).equals(fs.readFileSync(path.join(old, "fotos", "a", "cão.jpg"))));
    assert.equal(read(newItem, "options.json"), "novo");
    assert.deepEqual([fs.readdirSync(share), stored(share)], [[], null]);
    assert.match(says[0], /^Mudança: 3 arquivos do módulo antigo \(1\.2\.3\) recebidos e conferidos\./);
    assert.equal(receives(), null, "de novo: nada a receber");
    assert.equal(says.length, 1);
    assert.ok(read(old, "segredos.json"), "o antigo fica como estava");
  });

  it("o banco em uso vai inteiro, também o que ainda está ao lado dele", () => {
    const b = new DatabaseSync(path.join(old, "casa.db"));
    b.exec("PRAGMA journal_mode=WAL; CREATE TABLE itens (nome TEXT); INSERT INTO itens VALUES ('Cafeteira da Ana'), ('Bicicleta do Beto')");
    try {
      prepare(old, share, "casa", "1");
    } finally {
      b.close();
    }
    receives();
    const n = new DatabaseSync(path.join(newItem, "casa.db"));
    assert.deepEqual(n.prepare("SELECT nome FROM itens ORDER BY nome").all().map((x) => x.nome), ["Bicicleta do Beto", "Cafeteira da Ana"]);
    n.close();
    assert.ok(!names(newItem).some((x) => /-wal|-shm|\.parte/.test(x)));
  });

  it("o que o app novo já tinha fica numa pasta ao lado, também duas vezes no mesmo segundo", () => {
    mock.timers.enable({ apis: ["Date"], now: new Date("2026-11-20T12:00:00Z") });
    try {
      for (const occasion of ["primeira", "segunda"]) {
        writesText(newItem, "casa.json", occasion);
        prepare(old, share, "casa", "1");
        assert.ok(receives());
      }
    } finally {
      mock.timers.reset();
    }
    const sides = fs.readdirSync(newItem).filter((n) => n.startsWith(STORES));
    assert.deepEqual(sides, [`${STORES}-20261120120000`, `${STORES}-20261120120000-2`]);
    assert.deepEqual(sides.map((d) => read(newItem, `${d}/casa.json`)), ["primeira", "segunda"]);
  });

  it("a luz que cai no meio da troca: ao ligar de novo, continua de onde parou, em qualquer ponto", () => {
    const real = fs.renameSync;
    for (let cuts = 1; cuts < 7; cuts++) {
      fs.rmSync(newItem, { recursive: true });
      writesText(newItem, "velho.json", "do novo");
      prepare(old, share, "casa", "1");
      let n = 0;
      const falls = mock.method(fs, "renameSync", (a, b) => {
        if (++n === cuts) throw new Error("sem luz");
        return real(a, b);
      });
      receive(newItem, share, "casa", () => {});
      falls.mock.restore();
      receive(newItem, share, "casa", () => {});
      assert.deepEqual(names(newItem), ["fotos/a/cão.jpg", "segredos.json", "vazio.txt"], `parou na troca ${cuts}`);
      assert.deepEqual(fs.readdirSync(share), []);
      assert.ok(fs.readdirSync(newItem).some((d) => d.startsWith(STORES) && fs.existsSync(path.join(newItem, d, "velho.json"))), "o que ele tinha não se perde");
    }
  });
});

describe("o que não confere não entra, e nada se perde", () => {
  it("um arquivo trocado, cortado ou que falta", () => {
    prepare(old, share, "casa", "1");
    const file = path.join(share, "mudanca", "dados", "segredos.json");
    for (const text of ['{"chave":"trocada!!"}', ""]) {
      fs.writeFileSync(file, text);
      assert.equal(receives(), null);
      assert.match(says.at(-1), /o arquivo segredos\.json não confere\)\. A cópia continua em/);
      assert.deepEqual(fs.readdirSync(newItem), ["options.json"], "nada pela metade");
      assert.ok(stored(share));
    }
    fs.rmSync(file);
    assert.equal(receives(), null);
    assert.deepEqual(fs.readdirSync(newItem), ["options.json"]);
  });

  it("a cópia de outro app, um caminho para fora da pasta e uma ficha estragada", () => {
    prepare(old, share, "casa", "1");
    assert.equal(receives("outro"), null);
    assert.match(says.at(-1), /a cópia é do casa/);
    const right = JSON.parse(fs.readFileSync(infoCard(), "utf8"));
    for (const bad of ["../fora.txt", "/etc/passwd", "a/../../b", "C:/x", "a\\b", "", "a//b", "./a"]) {
      fs.writeFileSync(infoCard(), JSON.stringify({ ...right, arquivos: { [bad]: { tamanho: 0, sha256: "" } } }));
      assert.equal(receives(), null, bad);
      assert.match(says.at(-1), /nome de arquivo estranho/, bad);
    }
    for (const text of ["{", "[]", "null", '{"app":"casa"}']) {
      fs.writeFileSync(infoCard(), text);
      assert.equal(receives(), null, text);
    }
    assert.equal(stored(share), null, "a ficha sem os arquivos não é uma cópia pronta");
    assert.ok(!fs.existsSync(path.join(base, "fora.txt")));
  });

  it("o sino do Home Assistant avisa quando não chegam, e o aviso sai quando chegam", async () => {
    process.env.SUPERVISOR_TOKEN = "inventado";
    const requests = [];
    let didCancel = 0;
    mock.method(globalThis, "fetch", async (url, o) => (requests.push([url.split("/").at(-1), JSON.parse(o.body), o.headers.authorization]), { body: { cancel: () => didCancel++ } }));
    prepare(old, share, "casa", "1");
    receives("outro");
    receives();
    await new Promise((ok) => setImmediate(ok));
    assert.deepEqual(requests.map(([s, b, a]) => [s, b.notification_id, a]), [["create", "mudanca-outro", "Bearer inventado"], ["dismiss", "mudanca-casa", "Bearer inventado"]]);
    assert.match(requests[0][1].message, /\*\*Nada se perdeu\*\*: a cópia continua guardada\..*não desinstale o módulo antigo\.$/);
    assert.equal(requests[1][1].message, undefined);
    assert.equal(didCancel, 2);
    mock.method(globalThis, "fetch", async () => Promise.reject(new Error("sem rede")));
    prepare(old, share, "casa", "1");
    assert.equal(receives("outro"), null, "sem o sino, o app abre do mesmo jeito");
    await new Promise((ok) => setImmediate(ok));
  });
});

describe("no app antigo, quando não dá para guardar", () => {
  const refusal = (re, fn) => assert.throws(fn, (e) => e instanceof ChangeError && re.test(e.message));

  it("sem dados, sem espaço e sem a pasta share: a frase para a tela", () => {
    fs.rmSync(old, { recursive: true });
    writesText(old, "options.json", "só as opções");
    refusal(/^Este módulo ainda não tem dados para levar\.$/, () => prepare(old, share, "casa", "1"));
    writesText(old, "a.json", "{}");
    mock.method(fs, "statfsSync", () => ({ bavail: 10n, bsize: 1048576n }));
    refusal(/^Falta espaço no Home Assistant: a cópia precisa de 200 MB, e há 10 MB livres\.$/, () => prepare(old, share, "casa", "1"));
    mock.restoreAll();
    writesText(base, "arquivo", "não é uma pasta");
    refusal(/^Não consegui abrir a pasta share do Home Assistant \(/, () => prepare(old, path.join(base, "arquivo", "share"), "casa", "1"));
  });

  it("o disco que falha no meio: a cópia de antes continua inteira; desistir apaga as duas", () => {
    prepare(old, share, "casa", "1");
    mock.method(fs, "fsyncSync", () => {
      throw new Error("disco cheio");
    });
    refusal(/^Não consegui guardar a cópia \(disco cheio\)\. Nada mudou neste módulo\.$/, () => prepare(old, share, "casa", "2"));
    mock.restoreAll();
    assert.deepEqual([fs.readdirSync(share), stored(share).versao], [["mudanca"], "1"]);
    fs.mkdirSync(path.join(share, "mudanca.parte"));
    giveUp(share);
    assert.deepEqual(fs.readdirSync(share), []);
  });

  it("um arquivo que some enquanto copia fica de fora, e o resto vai", () => {
    const real = fs.openSync;
    mock.method(fs, "openSync", (p, ...o) => {
      if (String(p).endsWith("vazio.txt")) throw Object.assign(new Error("sumiu"), { code: "ENOENT" });
      return real(p, ...o);
    });
    assert.equal(prepare(old, share, "casa", "1").arquivos, 2);
  });
});
