// A mudança do app para o repositório novo (shared/node/moved-app.js): o antigo guarda tudo na pasta share, o novo recebe, confere e apaga a cópia. A
// casa é inventada. O mesmo teste nos três apps em Node; o formato igual ao do Python está em shared/tests/test_moved_app.py.
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { DatabaseSync } from "node:sqlite";
import { preparar, desistir, guardada, receber, ErroMudanca, GUARDA } from "../rootfs/app/shared/moved-app.js";

let base, antigo, novo, share, diz;
const escreve = (raiz, nome, texto) => {
  const c = path.join(raiz, ...nome.split("/"));
  fs.mkdirSync(path.dirname(c), { recursive: true });
  fs.writeFileSync(c, texto);
};
const ler = (raiz, nome) => fs.readFileSync(path.join(raiz, ...nome.split("/")), "utf8");
/** Os arquivos de uma pasta, pelo caminho com barras, sem o que é de cada instalação e sem as pastas do que já havia. */
const nomes = (raiz) =>
  fs
    .readdirSync(raiz, { recursive: true, withFileTypes: true })
    .filter((e) => e.isFile())
    .map((e) => path.relative(raiz, path.join(e.parentPath, e.name)).replaceAll("\\", "/"))
    .filter((n) => !["options.json", "mudanca-recebida.json"].includes(n) && !n.startsWith(GUARDA))
    .sort();
const ficha = () => path.join(share, "mudanca", "mudanca.json");
const recebe = (app = "casa") => receber(novo, share, app, (t) => diz.push(t));

beforeEach(() => {
  base = fs.mkdtempSync(path.join(os.tmpdir(), "mudanca-"));
  [antigo, novo, share] = ["antigo", "novo", "share"].map((d) => path.join(base, d));
  fs.mkdirSync(novo, { recursive: true });
  diz = [];
  escreve(antigo, "segredos.json", '{"chave":"inventada"}');
  escreve(antigo, "fotos/a/cão.jpg", Buffer.from(Array.from({ length: 5000 }, (_, i) => i % 256)));
  escreve(antigo, "vazio.txt", "");
  escreve(antigo, "options.json", "antigo");
  escreve(antigo, "x.json.tmp", "pela metade");
  escreve(antigo, ".chegando/resto.json", "de outra mudança");
  escreve(novo, "options.json", "novo");
});
afterEach(() => {
  mock.restoreAll();
  delete process.env.SUPERVISOR_TOKEN;
  fs.rmSync(base, { recursive: true, force: true, maxRetries: 5 });
});

describe("a mudança inteira", () => {
  it("tudo chega igual, as opções de cada um ficam, e a cópia com as chaves sai da pasta share", () => {
    const r = preparar(antigo, share, "casa", "1.2.3");
    assert.deepEqual(r, { arquivos: 3, tamanho: 5000 + 21 });
    const { em, ...g } = guardada(share);
    assert.deepEqual(g, { versao: "1.2.3", ...r });
    assert.ok(Date.parse(em));
    assert.equal(recebe().versao, "1.2.3");
    assert.deepEqual(nomes(novo), ["fotos/a/cão.jpg", "segredos.json", "vazio.txt"]);
    assert.ok(fs.readFileSync(path.join(novo, "fotos", "a", "cão.jpg")).equals(fs.readFileSync(path.join(antigo, "fotos", "a", "cão.jpg"))));
    assert.equal(ler(novo, "options.json"), "novo");
    assert.deepEqual([fs.readdirSync(share), guardada(share)], [[], null]);
    assert.match(diz[0], /^Mudança: 3 arquivos do módulo antigo \(1\.2\.3\) recebidos e conferidos\./);
    assert.equal(recebe(), null, "de novo: nada a receber");
    assert.equal(diz.length, 1);
    assert.ok(ler(antigo, "segredos.json"), "o antigo fica como estava");
  });

  it("o banco em uso vai inteiro, também o que ainda está ao lado dele", () => {
    const b = new DatabaseSync(path.join(antigo, "casa.db"));
    b.exec("PRAGMA journal_mode=WAL; CREATE TABLE itens (nome TEXT); INSERT INTO itens VALUES ('Cafeteira da Ana'), ('Bicicleta do Beto')");
    try {
      preparar(antigo, share, "casa", "1");
    } finally {
      b.close();
    }
    recebe();
    const n = new DatabaseSync(path.join(novo, "casa.db"));
    assert.deepEqual(n.prepare("SELECT nome FROM itens ORDER BY nome").all().map((x) => x.nome), ["Bicicleta do Beto", "Cafeteira da Ana"]);
    n.close();
    assert.ok(!nomes(novo).some((x) => /-wal|-shm|\.parte/.test(x)));
  });

  it("o que o app novo já tinha fica numa pasta ao lado, também duas vezes no mesmo segundo", () => {
    mock.timers.enable({ apis: ["Date"], now: new Date("2026-11-20T12:00:00Z") });
    try {
      for (const vez of ["primeira", "segunda"]) {
        escreve(novo, "casa.json", vez);
        preparar(antigo, share, "casa", "1");
        assert.ok(recebe());
      }
    } finally {
      mock.timers.reset();
    }
    const lados = fs.readdirSync(novo).filter((n) => n.startsWith(GUARDA));
    assert.deepEqual(lados, [`${GUARDA}-20261120120000`, `${GUARDA}-20261120120000-2`]);
    assert.deepEqual(lados.map((d) => ler(novo, `${d}/casa.json`)), ["primeira", "segunda"]);
  });

  it("a luz que cai no meio da troca: ao ligar de novo, continua de onde parou, em qualquer ponto", () => {
    const real = fs.renameSync;
    for (let corta = 1; corta < 7; corta++) {
      fs.rmSync(novo, { recursive: true });
      escreve(novo, "velho.json", "do novo");
      preparar(antigo, share, "casa", "1");
      let n = 0;
      const cai = mock.method(fs, "renameSync", (a, b) => {
        if (++n === corta) throw new Error("sem luz");
        return real(a, b);
      });
      receber(novo, share, "casa", () => {});
      cai.mock.restore();
      receber(novo, share, "casa", () => {});
      assert.deepEqual(nomes(novo), ["fotos/a/cão.jpg", "segredos.json", "vazio.txt"], `parou na troca ${corta}`);
      assert.deepEqual(fs.readdirSync(share), []);
      assert.ok(fs.readdirSync(novo).some((d) => d.startsWith(GUARDA) && fs.existsSync(path.join(novo, d, "velho.json"))), "o que ele tinha não se perde");
    }
  });
});

describe("o que não confere não entra, e nada se perde", () => {
  it("um arquivo trocado, cortado ou que falta", () => {
    preparar(antigo, share, "casa", "1");
    const arq = path.join(share, "mudanca", "dados", "segredos.json");
    for (const texto of ['{"chave":"trocada!!"}', ""]) {
      fs.writeFileSync(arq, texto);
      assert.equal(recebe(), null);
      assert.match(diz.at(-1), /o arquivo segredos\.json não confere\)\. A cópia continua em/);
      assert.deepEqual(fs.readdirSync(novo), ["options.json"], "nada pela metade");
      assert.ok(guardada(share));
    }
    fs.rmSync(arq);
    assert.equal(recebe(), null);
    assert.deepEqual(fs.readdirSync(novo), ["options.json"]);
  });

  it("a cópia de outro app, um caminho para fora da pasta e uma ficha estragada", () => {
    preparar(antigo, share, "casa", "1");
    assert.equal(recebe("outro"), null);
    assert.match(diz.at(-1), /a cópia é do casa/);
    const certa = JSON.parse(fs.readFileSync(ficha(), "utf8"));
    for (const ruim of ["../fora.txt", "/etc/passwd", "a/../../b", "C:/x", "a\\b", "", "a//b", "./a"]) {
      fs.writeFileSync(ficha(), JSON.stringify({ ...certa, arquivos: { [ruim]: { tamanho: 0, sha256: "" } } }));
      assert.equal(recebe(), null, ruim);
      assert.match(diz.at(-1), /nome de arquivo estranho/, ruim);
    }
    for (const texto of ["{", "[]", "null", '{"app":"casa"}']) {
      fs.writeFileSync(ficha(), texto);
      assert.equal(recebe(), null, texto);
    }
    assert.equal(guardada(share), null, "a ficha sem os arquivos não é uma cópia pronta");
    assert.ok(!fs.existsSync(path.join(base, "fora.txt")));
  });

  it("o sino do Home Assistant avisa quando não chegam, e o aviso sai quando chegam", async () => {
    process.env.SUPERVISOR_TOKEN = "inventado";
    const pedidos = [];
    let cancelou = 0;
    mock.method(globalThis, "fetch", async (url, o) => (pedidos.push([url.split("/").at(-1), JSON.parse(o.body), o.headers.authorization]), { body: { cancel: () => cancelou++ } }));
    preparar(antigo, share, "casa", "1");
    recebe("outro");
    recebe();
    await new Promise((ok) => setImmediate(ok));
    assert.deepEqual(pedidos.map(([s, b, a]) => [s, b.notification_id, a]), [["create", "mudanca-outro", "Bearer inventado"], ["dismiss", "mudanca-casa", "Bearer inventado"]]);
    assert.match(pedidos[0][1].message, /\*\*Nada se perdeu\*\*: a cópia continua guardada\..*não desinstale o módulo antigo\.$/);
    assert.equal(pedidos[1][1].message, undefined);
    assert.equal(cancelou, 2);
    mock.method(globalThis, "fetch", async () => Promise.reject(new Error("sem rede")));
    preparar(antigo, share, "casa", "1");
    assert.equal(recebe("outro"), null, "sem o sino, o app abre do mesmo jeito");
    await new Promise((ok) => setImmediate(ok));
  });
});

describe("no app antigo, quando não dá para guardar", () => {
  const recusa = (re, fn) => assert.throws(fn, (e) => e instanceof ErroMudanca && re.test(e.message));

  it("sem dados, sem espaço e sem a pasta share: a frase para a tela", () => {
    fs.rmSync(antigo, { recursive: true });
    escreve(antigo, "options.json", "só as opções");
    recusa(/^Este módulo ainda não tem dados para levar\.$/, () => preparar(antigo, share, "casa", "1"));
    escreve(antigo, "a.json", "{}");
    mock.method(fs, "statfsSync", () => ({ bavail: 10n, bsize: 1048576n }));
    recusa(/^Falta espaço no Home Assistant: a cópia precisa de 200 MB, e há 10 MB livres\.$/, () => preparar(antigo, share, "casa", "1"));
    mock.restoreAll();
    escreve(base, "arquivo", "não é uma pasta");
    recusa(/^Não consegui abrir a pasta share do Home Assistant \(/, () => preparar(antigo, path.join(base, "arquivo", "share"), "casa", "1"));
  });

  it("o disco que falha no meio: a cópia de antes continua inteira; desistir apaga as duas", () => {
    preparar(antigo, share, "casa", "1");
    mock.method(fs, "fsyncSync", () => {
      throw new Error("disco cheio");
    });
    recusa(/^Não consegui guardar a cópia \(disco cheio\)\. Nada mudou neste módulo\.$/, () => preparar(antigo, share, "casa", "2"));
    mock.restoreAll();
    assert.deepEqual([fs.readdirSync(share), guardada(share).versao], [["mudanca"], "1"]);
    fs.mkdirSync(path.join(share, "mudanca.parte"));
    desistir(share);
    assert.deepEqual(fs.readdirSync(share), []);
  });

  it("um arquivo que some enquanto copia fica de fora, e o resto vai", () => {
    const real = fs.openSync;
    mock.method(fs, "openSync", (p, ...o) => {
      if (String(p).endsWith("vazio.txt")) throw Object.assign(new Error("sumiu"), { code: "ENOENT" });
      return real(p, ...o);
    });
    assert.equal(preparar(antigo, share, "casa", "1").arquivos, 2);
  });
});
