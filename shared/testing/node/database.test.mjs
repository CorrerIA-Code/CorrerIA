// O banco SQLite (shared/database.js, igual nos apps em Node; o combinado dos 8 apps): os arquivos de antes passam para ele sem perder nada, também
// quando falta luz, espaço ou o cartão falha; e o que ele devolve é igual ao que entrou. Um app inventado, com dados inventados.
import { describe, it, afterEach } from "node:test";
import assert from "node:assert/strict";
import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const DATABASE_JS = new URL("../rootfs/app/shared/database.js", import.meta.url);
const { Database, DatabaseDamaged, columns } = await import(DATABASE_JS);
const { DatabaseSync } = process.getBuiltinModule("node:sqlite");

const FACTORY_DEFAULT = Object.fromEntries(["existsSync", "readFileSync", "writeFileSync", "renameSync"].map((k) => [k, fs[k]]));
const folders = [];
afterEach(() => {
  Object.assign(fs, FACTORY_DEFAULT);
  Database.espera = 5000;
  for (const d of folders.splice(0)) fs.rmSync(d, { recursive: true, force: true, maxRetries: 5 });
});
const folder = (prefix = "banco-") => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), prefix));
  folders.push(d);
  return d;
};
const error = (code) => Object.assign(new Error(`${code}: de mentira`), { code });

const DOCS = {
  dados: { arquivo: "casa.json", principal: true, listas: { itens: "itens", pessoas: "pessoas" }, mapas: { marcas: "marcas" }, nova: (d) => d.nova === true },
  historico: { arquivo: "historico.json", mapas: { dias: "dias" } },
  uso: { arquivo: "uso.json", listas: { ultimas: "pedidos" } },
};
const VIEW_MODES = { v_itens: columns("itens", [["nome", "$.nome"], ["preco", "$.preco"], ["caro", "coalesce(json_extract(dados, '$.preco') > 100, 0)"]]), v_dias: columns("dias", [["dia", "id"], ["folhas", "$.n"]]) };
/** Um banco da casa inventada; os avisos ficam em b.disse e o que perdeu em b.perdidos. */
function bank(dir, more = {}) {
  const said = [];
  const lostItems = [];
  const says = (m) => said.push(m);
  const b = new Database({ pasta: dir, app: "casa", docs: DOCS, visoes: VIEW_MODES, versao: "1.0.0", log: { info: says, warn: says, error: says }, perdeu: (t) => lostItems.push(JSON.parse(t)), ...more });
  return Object.assign(b, { disse: said, perdidos: lostItems });
}
const put = (dir, file, d, at = null) => {
  const target = path.join(dir, file);
  fs.writeFileSync(target, typeof d === "string" ? d : JSON.stringify(d));
  if (at) fs.utimesSync(target, at, at);
};
const has = (dir, sub = "") => fs.readdirSync(path.join(dir, sub)).sort();
const direct = (file, sql, ...v) => {
  const c = new DatabaseSync(file);
  try {
    return c.prepare(sql).all(...v).map((r) => ({ ...r }));
  } finally {
    c.close();
  }
};
const change = (file, sql) => {
  const c = new DatabaseSync(file);
  try {
    c.exec(sql);
  } finally {
    c.close();
  }
};
/** O disco enche de verdade: o SQLite não pode passar destas páginas. */
const fill = (b, pages = 1) => {
  const together = b._together;
  b._together = (c, make) => (c.exec(`PRAGMA max_page_count=${pages}`), together.call(b, c, make));
  return () => (b._together = together);
};

const OF_EVERYTHING = JSON.parse(`{
  "rev": 7, "nome": "Casa da Ana «São João» 🏠", "vazio": null, "sim": true, "0": "chave de número", "@itens": "uma chave que começa com arroba", "@@x": 1,
  "itens": [
    {"id": "a1", "nome": "Açaí\\nda \\"feira\\" \\\\ 100%", "preco": 12.345678901234567, "tags": ["é", "🥑"]},
    {"id": "a1", "nome": "o mesmo id"}, {"nome": "sem id"}, {"id": 7, "nome": "id de número", "preco": 1e21}, {"id": "7", "nome": "o mesmo, em texto"},
    {"id": "#8", "nome": "um id que parece lugar"}, {"id": "", "nome": "id vazio"}, {"id": true}, {"id": "a\\u0000b"}, {"id": "\\ud83d"}, "texto solto", 42, null, [1, [2]], {}
  ],
  "pessoas": [],
  "marcas": {"2026-12-27": {"n": 1}, "10": "número antes", "": "chave vazia", "__proto__": {"x": 1}, "constructor": [], "nada": null},
  "outra": {"itens": [{"id": "a1"}], "fundo": {"mais": [0.1, -0.5, 1e-7, 123456789012345680000]}}, "\\ud83d": "meio emoji na chave", "a\\u0000b": "zero"
}`);

describe("o banco: guardar e devolver", () => {
  it("de tudo entra e volta igual, com a mesma ordem, e cada leitura é um objeto novo", () => {
    const b = bank(folder());
    b.gravar("dados", OF_EVERYTHING);
    const readData = b.ler("dados");
    assert.equal(JSON.stringify(readData), JSON.stringify(OF_EVERYTHING));
    readData.itens.push("a mais");
    assert.equal(b.ler("dados").itens.length, OF_EVERYTHING.itens.length);
    assert.deepEqual(direct(b.arquivo, "SELECT id FROM itens ORDER BY ordem").map((r) => r.id), ["a1", "#1", "#2", "7", "#4", "#8", "#6", "#7", "#8#", "#9", "#10", "#11", "#12", "#13", "#14"]);
    assert.deepEqual(has(b.pasta), ["casa.db"], "um arquivo só");
    if (process.platform !== "win32") assert.equal(fs.statSync(b.arquivo).mode & 0o777, 0o600);
  });

  it("uma lista que veio de outro tipo, um mapa que veio lista e um nome que não cabe ficam inteiros", () => {
    const b = bank(folder());
    for (const d of [{ itens: { a: 1 }, marcas: [1, 2] }, { itens: "texto", marcas: null }, { itens: [undefined, () => 1], marcas: { a: undefined, b: 1 }, fora: undefined }, { marcas: { "\ud83d": 1 } }, {}]) {
      b.gravar("dados", d);
      assert.equal(JSON.stringify(b.ler("dados")), JSON.stringify(d));
    }
  });

  it("o texto cortado no meio de um emoji volta igual, ao gravar, ao repor e vindo de um arquivo de antes, e sai em UTF-8", () => {
    const m = "\ud83d";
    const d = { rev: 1, nome: `Casa ${m}`, [`${m}x`]: m, itens: [{ id: `a${m}`, nome: `Sofá ${m}` }, { id: "b", tags: [m, { [m]: m }] }, `solto ${m}`], pessoas: [], marcas: { "2026-12-27": { n: m } } };
    const inMap = { ...d, marcas: { [`a${m}`]: { n: 1 }, b: `${m}` } };
    const stale = folder();
    put(stale, "casa.json", d);
    const fromBefore = bank(stale);
    fromBefore.ler("dados");
    assert.deepEqual(has(stale), ["antes-do-sqlite", "casa.db"], "passou");
    const written = bank(folder());
    written.gravar("dados", d);
    const mapData = bank(folder());
    mapData.gravar("dados", inMap);
    const restocked = bank(folder());
    restocked.gravar("dados", { rev: 0 });
    fs.writeFileSync(restocked.arquivo, "não é um banco");
    restocked.repor("dados", d);
    for (const [b, correct] of [[fromBefore, d], [written, d], [mapData, inMap], [restocked, d]]) {
      const again = bank(b.pasta); // o app abriu outra vez
      assert.deepEqual(again.ler("dados"), correct);
      const text = JSON.stringify(again.ler("dados"));
      assert.equal(text, JSON.stringify(correct));
      assert.deepEqual(JSON.parse(Buffer.from(text, "utf8").toString("utf8")), correct, "na resposta do servidor, igual");
      assert.equal(again.gravar("dados", correct), 0, "e não há nada a mudar");
      for (const { dados: data } of direct(b.arquivo, "SELECT dados FROM itens UNION ALL SELECT dados FROM marcas UNION ALL SELECT dados FROM geral")) assert.ok(data.isWellFormed(), "no banco, sempre escapado");
      for (const { id } of direct(b.arquivo, "SELECT id FROM itens UNION ALL SELECT id FROM marcas UNION ALL SELECT chave FROM geral")) assert.ok(id.isWellFormed() && !id.includes("\ufffd"), id);
      assert.equal(again.conferir(), "");
    }
  });

  it("uma lista maior que a memória que o SQLite separa para ordenar abre sem usar a pasta temporária, que a proteção do app barra", () => {
    const b = bank(folder());
    const d = { itens: Array.from({ length: 4000 }, (_, i) => ({ id: `i${i}`, nome: "x".repeat(1000) })) };
    const { TMP, TEMP } = process.env;
    if (process.platform === "win32") process.env.TMP = process.env.TEMP = path.join(b.pasta, "nao-existe"); // só aqui dá para tirar a pasta dele
    try {
      b.gravar("dados", d);
      assert.equal(JSON.stringify(b.ler("dados")), JSON.stringify(d));
      assert.equal(b._with(b.arquivo, (c) => c.prepare("PRAGMA temp_store").get().temp_store), 2);
    } finally {
      if (process.platform === "win32") Object.assign(process.env, { TMP, TEMP });
    }
  });

  it("gravar só mexe nas linhas que mudaram", () => {
    const b = bank(folder());
    const total = [];
    const together = b._together;
    b._together = (c, make) => {
      const n = () => c.prepare("SELECT total_changes() AS n").get().n;
      return together.call(b, c, () => {
        const before = n();
        const r = make();
        total.push(n() - before);
        return r;
      });
    };
    const rows = (d) => {
      total.length = 0;
      const hasTouched = b.gravar("dados", d);
      assert.equal(total.at(-1), hasTouched + 1, "e a linha do documento");
      return hasTouched;
    };
    const d = { rev: 1, itens: Array.from({ length: 50 }, (_, i) => ({ id: `i${i}`, nome: `Item ${i}` })), marcas: { a: 1 } };
    assert.equal(rows(d), 54);
    assert.equal(rows(d), 0, "nada mudou");
    d.itens[7].nome = "Outro";
    assert.equal(rows(d), 1);
    d.itens.push({ id: "novo" });
    assert.equal(rows(d), 1);
    d.itens.splice(48, 1);
    assert.equal(rows(d), 3, "um sai e dois andam");
    delete d.marcas;
    assert.equal(rows(d), 2);
    // outro banco aberto na mesma pasta gravou no meio: as marcas da memória não valem mais
    const other = bank(b.pasta);
    other.gravar("dados", { itens: [] });
    b.gravar("dados", d);
    assert.deepEqual(b.ler("dados"), d);
  });

  it("o que não foi gravado não existe, e perguntar não cria o banco", () => {
    const b = bank(path.join(folder(), "nova"));
    assert.throws(() => b.ler("dados"), { code: "ENOENT" });
    assert.deepEqual(b.lerSe("uso"), {});
    assert.equal(b.conferir(), "");
    assert.equal(b.goodBackup(), null);
    assert.equal(b.dailyBackup(), false);
    assert.ok(!fs.existsSync(b.pasta));
    b.gravar("uso", { a: 1 });
    assert.throws(() => b.ler("dados"), { code: "ENOENT" });
    assert.deepEqual(b.lerSe("uso"), { a: 1 });
  });

  it("um nome de tabela ou de visão que não serve é erro de quem escreveu o app", () => {
    const newItem = (docs, overviews = {}) => () => new Database({ pasta: "x", app: "casa", docs, visoes: overviews });
    assert.throws(newItem({ a: { arquivo: "a.json", listas: { x: "docs" } } }), /repetido ou inválido/);
    assert.throws(newItem({ a: { arquivo: "a.json", listas: { x: "t" }, mapas: { y: "t" } } }), /repetido ou inválido/);
    assert.throws(newItem({ a: { arquivo: "a.json", listas: { x: "t; DROP" } } }), /repetido ou inválido/);
    assert.throws(newItem({ a: { arquivo: "a.json" } }, { itens: "SELECT 1" }), /repetido ou inválido/);
  });

  it("uma pasta com acento, espaço, # e % não confunde o endereço do arquivo", () => {
    const d = path.join(folder(), "São João #1 100% e%20mais");
    fs.mkdirSync(d);
    put(d, "casa.json", OF_EVERYTHING);
    const b = bank(d);
    b.gravar("uso", { a: 1 });
    assert.equal(b.dailyBackup(), true);
    assert.deepEqual(has(d), ["antes-do-sqlite", "casa-copia.db", "casa.db"]);
    assert.ok(b.baixar().length > 4096);
  });

  it("o arquivo que some entre olhar e abrir dá erro, e nenhum banco vazio aparece no lugar", () => {
    const b = bank(folder());
    b.gravar("dados", { rev: 1 });
    const exists = fs.existsSync;
    fs.existsSync = (f) => exists(f) && (String(f).endsWith("casa.db") && fs.rmSync(f), true);
    assert.throws(() => b.ler("dados"), { code: "EACCES" });
    fs.existsSync = exists;
    assert.deepEqual(has(b.pasta), []);
    // e agora ele sabe que sumiu: não é uma casa nova, e só recebe dados depois de refeito
    assert.throws(() => b.ler("dados"), { code: "BANCO_RUIM", message: "o banco sumiu" });
    assert.throws(() => b.gravar("uso", {}), DatabaseDamaged);
    b.repor("dados", { rev: 1 });
    assert.deepEqual(b.ler("dados"), { rev: 1 });
  });

  it("o aviso de «experimental» do node:sqlite não vai para o log; os outros avisos vão", () => {
    const prog = `await import(${JSON.stringify(DATABASE_JS.href)}); process.emitWarning("outro", "ExperimentalWarning"); process.emitWarning("sqlite", "Aviso");`;
    const { stderr } = spawnSync(process.execPath, ["--input-type=module", "-e", prog], { encoding: "utf8" });
    assert.match(stderr, /ExperimentalWarning: outro/);
    assert.match(stderr, /Aviso: sqlite/);
    assert.doesNotMatch(stderr, /SQLite is an experimental/);
  });
});

describe("a primeira abertura", () => {
  it("os arquivos de antes passam, conferidos, e ficam inteiros em antes-do-sqlite", () => {
    const d = folder();
    const original = JSON.stringify(OF_EVERYTHING, null, 2);
    put(d, "casa.json", original);
    put(d, "historico.json", { dias: { "2026-12-27": { n: 3 } } });
    put(d, "casa.db.montando", "o resto de uma tentativa");
    put(d, "casa.db-journal", "o de um banco que não existe mais");
    const b = bank(d);
    assert.equal(b.caminho(), path.join(d, "casa.json"));
    assert.equal(JSON.stringify(b.ler("dados")), JSON.stringify(JSON.parse(original)));
    assert.equal(b.caminho(), b.arquivo);
    assert.deepEqual(has(d), ["antes-do-sqlite", "casa.db"]);
    assert.deepEqual(has(d, "antes-do-sqlite"), ["casa.json", "historico.json"]);
    assert.equal(fs.readFileSync(path.join(d, "antes-do-sqlite", "casa.json"), "utf8"), original);
    assert.deepEqual(b.ler("historico"), { dias: { "2026-12-27": { n: 3 } } });
    assert.match(b.disse[0], /os dados passaram para o casa\.db \(dados, historico\)/);
    const b2 = bank(d);
    assert.deepEqual(b2.ler("historico"), b.ler("historico"));
    assert.deepEqual([b2.disse, b2.falhou], [[], ""], "a segunda abertura não tem o que passar");
  });

  for (const [how, lineBreak, failed] of [
    ["o disco enche", (b) => fill(b), "cheio"],
    ["a comparação não bate", (b) => (b._checkSame = () => { throw new Error("diferente"); }), "erro"],
    ["o banco novo não confere", (b) => (b.conferir = () => "página 3 solta"), "erro"],
    ["a troca de nome não vai", () => (fs.renameSync = () => { throw error("EACCES"); }), "erro"],
  ])
    it(`${how}: o módulo segue nos arquivos de antes, inteiros, e passa na próxima abertura`, () => {
      const d = folder();
      put(d, "casa.json", OF_EVERYTHING);
      put(d, "uso.json", { ultimas: [1] });
      const b = bank(d);
      const back = lineBreak(b);
      assert.equal(JSON.stringify(b.ler("dados")), JSON.stringify(JSON.parse(fs.readFileSync(path.join(d, "casa.json"), "utf8"))));
      assert.equal(b.falhou, failed);
      Object.assign(fs, FACTORY_DEFAULT);
      if (failed === "cheio") back();
      assert.deepEqual(has(d), ["casa.json", "uso.json"], "nenhum resto do banco");
      b.gravar("dados", { rev: 8, itens: [] });
      b.gravar("historico", { dias: {} });
      assert.deepEqual(JSON.parse(fs.readFileSync(path.join(d, "casa.json"), "utf8")), { rev: 8, itens: [] });
      assert.deepEqual(b.ler("dados"), { rev: 8, itens: [] });
      assert.equal(b.dailyBackup(), false);
      assert.deepEqual(has(d), ["casa.json", "historico.json", "uso.json"]);
      assert.equal(b.disse.length, 1, "dito uma vez");
      assert.ok(b.baixar().length, "o Baixar banco de dados monta um na hora");
      const b2 = bank(d);
      assert.deepEqual(b2.ler("dados"), { rev: 8, itens: [] });
      assert.deepEqual([b2.falhou, has(d)], ["", ["antes-do-sqlite", "casa.db"]]);
    });

  it("sem espaço também no arquivo de antes, o erro sobe e o que estava lá fica", () => {
    const d = folder();
    put(d, "casa.json", { rev: 1 });
    const b = bank(d);
    fill(b);
    b.ler("dados");
    fs.writeFileSync = () => { throw error("ENOSPC"); };
    assert.throws(() => b.gravar("dados", { rev: 2 }), { code: "ENOSPC" });
    Object.assign(fs, FACTORY_DEFAULT);
    assert.deepEqual([b.ler("dados"), has(d)], [{ rev: 1 }, ["casa.json"]]);
  });

  it("um documento secundário que não abre não segura os outros: vai como está para antes-do-sqlite e começa do vazio", () => {
    const d = folder();
    put(d, "casa.json", { rev: 1 });
    put(d, "historico.json", '{"dias": {"2026');
    fs.mkdirSync(path.join(d, "uso.json"));
    const b = bank(d);
    assert.deepEqual([b.ler("dados"), b.lerSe("historico"), b.lerSe("uso")], [{ rev: 1 }, {}, {}]);
    assert.equal(fs.readFileSync(path.join(d, "antes-do-sqlite", "historico.json"), "utf8"), '{"dias": {"2026');
    assert.deepEqual(has(d), ["antes-do-sqlite", "casa.db"]);
    assert.equal(b.disse.filter((m) => /não abriu/.test(m)).length, 2);
  });

  it("o cartão que não leu um deles segura a passagem: nada começa do vazio", () => {
    const d = folder();
    put(d, "casa.json", { rev: 1 });
    put(d, "historico.json", { dias: { a: { n: 1 } } });
    const read = fs.readFileSync;
    fs.readFileSync = (f, ...r) => { if (String(f).endsWith("historico.json")) throw error("EIO"); return read(f, ...r); };
    const b = bank(d);
    assert.deepEqual([b.ler("dados"), b.falhou], [{ rev: 1 }, "erro"]);
    assert.throws(() => b.lerSe("historico"), { code: "EIO" });
    fs.readFileSync = read;
    assert.deepEqual(bank(d).ler("historico"), { dias: { a: { n: 1 } } });
  });

  it("o principal que não abre espera o app escolher uma versão boa; depois, passa", () => {
    for (const text of ['{"rev": 1, "itens": [', "", "null", "[1]"]) {
      const d = folder();
      put(d, "casa.json", text);
      put(d, "historico.json", "{ cortado");
      put(d, "uso.json", { ultimas: [1] });
      const b = bank(d);
      assert.throws(() => b.ler("dados"), (e) => e instanceof SyntaxError && e.code === undefined);
      assert.deepEqual([b.ler("uso"), b.lerSe("historico")], [{ ultimas: [1] }, {}]);
      assert.deepEqual([b.falhou, b.ruim, fs.readFileSync(path.join(d, "casa.json"), "utf8")], ["", "", text]);
      b.gravar("dados", { rev: 2 }); // o app já guardou o ruim ao lado
      assert.deepEqual([b.ler("dados"), b.ler("uso"), has(d)], [{ rev: 2 }, { ultimas: [1] }, ["antes-do-sqlite", "casa.db"]]);
    }
  });
});

describe("o banco e um arquivo de antes ao mesmo tempo", () => {
  const yesterday = new Date(Date.now() - 86400000);
  const tomorrow = new Date(Date.now() + 86400000);
  const fullScreen = (n, more = {}) => ({ ...more, itens: Array.from({ length: n }, (_, i) => ({ id: `i${i}` })) });
  /** Uma casa com 10 itens já no banco. */
  const home = () => {
    const d = folder();
    put(d, "casa.json", fullScreen(10));
    put(d, "uso.json", { ultimas: ["do banco"] });
    bank(d).ler("dados");
    return d;
  };

  it("o mesmo que já passou (faltou luz antes de tirar dali): só sai do lugar", () => {
    const d = home();
    fs.copyFileSync(path.join(d, "antes-do-sqlite", "casa.json"), path.join(d, "casa.json"));
    fs.utimesSync(path.join(d, "casa.json"), tomorrow, tomorrow);
    const b = bank(d);
    assert.equal(b.ler("dados").itens.length, 10);
    assert.deepEqual([b.perdidos, b.disse], [[], []]);
    assert.equal(has(d, "antes-do-sqlite").length, 3, "com a data no nome, ao lado do outro");
    assert.deepEqual(has(d), ["antes-do-sqlite", "casa.db"]);
  });

  it("mais novo e com ao menos metade dos registros: vale o arquivo, e o que estava no banco fica guardado", () => {
    const d = home();
    put(d, "casa.json", fullScreen(5, { de: "versão antiga" }), tomorrow);
    put(d, "uso.json", { ultimas: ["da versão antiga"] }, tomorrow);
    put(d, "historico.json", { dias: { a: { n: 1 } } }, tomorrow);
    const b = bank(d);
    assert.equal(b.ler("dados").de, "versão antiga");
    assert.deepEqual([b.ler("uso"), b.ler("historico")], [{ ultimas: ["da versão antiga"] }, { dias: { a: { n: 1 } } }]);
    assert.deepEqual(b.perdidos, [fullScreen(10)]);
    const before = has(d, "antes-do-sqlite").map((f) => JSON.parse(fs.readFileSync(path.join(d, "antes-do-sqlite", f), "utf8")));
    assert.equal(before.filter((x) => JSON.stringify(x) === JSON.stringify(fullScreen(10))).length, 2, "o de antes e o que estava no banco");
    assert.ok(before.some((x) => x.ultimas && x.ultimas[0] === "do banco"));
    assert.deepEqual(bank(d).ler("dados").de, "versão antiga", "e continua valendo");
  });

  for (const [how, d2, at, lostItems] of [
    ["mais velho", fullScreen(12), yesterday, [fullScreen(12)]],
    ["mais novo, mas quase vazio", fullScreen(4), tomorrow, [fullScreen(4)]],
    ["o de uma casa nova, em que ninguém mexeu", fullScreen(20, { nova: true }), tomorrow, []],
    ["que não abre", '{"itens": [', tomorrow, []],
  ])
    it(`${how}: vale o banco, e o arquivo fica guardado`, () => {
      const d = home();
      put(d, "casa.json", d2, at);
      const b = bank(d);
      assert.deepEqual(b.ler("dados"), fullScreen(10));
      assert.deepEqual(b.perdidos, lostItems);
      assert.deepEqual(has(d), ["antes-do-sqlite", "casa.db"]);
      const text = typeof d2 === "string" ? d2 : JSON.stringify(d2);
      assert.ok(has(d, "antes-do-sqlite").some((f) => fs.readFileSync(path.join(d, "antes-do-sqlite", f), "utf8") === text));
    });

  it("um documento que o banco não tem entra nele (uma versão nova passou a guardar mais um)", () => {
    const d = home();
    put(d, "historico.json", { dias: { a: { n: 1 } } }, yesterday);
    const b = bank(d);
    assert.deepEqual([b.ler("historico"), b.ler("dados"), b.perdidos], [{ dias: { a: { n: 1 } } }, fullScreen(10), []]);
    assert.deepEqual(has(d), ["antes-do-sqlite", "casa.db"]);
  });

  it("sem conseguir guardar o que perde, nada muda de lugar até a próxima abertura", () => {
    const d = home();
    put(d, "casa.json", fullScreen(9), tomorrow);
    const b = bank(d, { perdeu: () => { throw error("ENOSPC"); } });
    assert.deepEqual(b.ler("dados"), fullScreen(10));
    assert.match(b.disse[0], /ficou no lugar até reiniciar/);
    assert.deepEqual(has(d), ["antes-do-sqlite", "casa.db", "casa.json"]);
    assert.deepEqual(bank(d).ler("dados"), fullScreen(9));
  });

  it("sem conseguir tirar o arquivo dali, o banco já vale, e ele sai na próxima abertura", () => {
    const d = folder();
    put(d, "casa.json", fullScreen(3));
    const b = bank(d);
    b._placeInBefore = () => { throw error("EACCES"); };
    assert.deepEqual(b.ler("dados"), fullScreen(3));
    b.gravar("dados", fullScreen(4));
    assert.deepEqual(has(d), ["casa.db", "casa.json"]);
    assert.deepEqual(bank(d).ler("dados"), fullScreen(4));
    assert.deepEqual(has(d), ["antes-do-sqlite", "casa.db"]);
  });
});

describe("o banco que estraga", () => {
  const big = { itens: Array.from({ length: 400 }, (_, i) => ({ id: `i${i}`, nome: `Item ${i}`, texto: "x".repeat(200) })), rev: 1 };
  const home = () => {
    const d = folder();
    const b = bank(d);
    b.gravar("dados", big);
    b.gravar("historico", { dias: { a: { n: 1 } } });
    return b;
  };
  const WAYS = {
    "outra coisa no lugar": (b) => fs.writeFileSync(b.arquivo, "não é um banco, e tem mais de cem letras".repeat(5)),
    "vazio": (b) => fs.writeFileSync(b.arquivo, ""),
    "cortado ao meio": (b) => fs.truncateSync(b.arquivo, 40960),
    "uma tabela a menos": (b) => change(b.arquivo, "DROP TABLE itens"),
    "o texto de uma linha cortado": (b) => change(b.arquivo, `UPDATE itens SET dados = '{"id": "i3", "no' WHERE id = 'i3'`),
    "um formato de outra versão": (b) => change(b.arquivo, "UPDATE meta SET valor = '2' WHERE chave = 'formato'"),
    "uma chave que este app não conhece": (b) => change(b.arquivo, "INSERT INTO geral VALUES ('dados', '@festas', 9, '{}')"),
  };
  for (const [how, spoils] of Object.entries(WAYS))
    it(`${how}: é erro de dado, nada entra nele, e ele é refeito de uma vez`, () => {
      const b = home();
      spoils(b);
      const b2 = bank(b.pasta);
      assert.throws(() => b2.ler("dados"), (e) => e instanceof DatabaseDamaged && e instanceof SyntaxError);
      assert.notEqual(b2.ruim, "");
      const before = fs.readFileSync(b2.arquivo);
      assert.throws(() => b2.gravar("uso", { a: 1 }), DatabaseDamaged);
      assert.deepEqual(fs.readFileSync(b2.arquivo), before, "o ruim fica como está");
      assert.notEqual(b2.conferir(), "");
      let didNotify = 0;
      b2.aoRefazer.push(() => didNotify++);
      b2.repor("dados", { rev: 9, itens: [{ id: "bom" }] });
      assert.deepEqual([b2.ler("dados"), b2.conferir(), b2.ruim, didNotify], [{ rev: 9, itens: [{ id: "bom" }] }, "", "", 1]);
      b2.gravar("uso", { a: 1 });
      assert.deepEqual(has(b.pasta), ["casa.db"]);
    });

  it("repor: o banco que só falhou uma vez não é refeito, só recebe o documento; numa casa nova, também", () => {
    const b = home();
    b.dailyBackup();
    b.gravar("historico", { dias: { a: { n: 9 } } });
    const id = () => direct(b.arquivo, "SELECT valor FROM meta WHERE chave = 'id'")[0].valor;
    const before = id();
    b.ruim = "falhou uma vez";
    b.aoRefazer.push(() => assert.fail("não era para refazer"));
    b.repor("dados", { rev: 2 });
    assert.deepEqual([b.ler("dados"), b.ler("historico"), id(), b.ruim], [{ rev: 2 }, { dias: { a: { n: 9 } } }, before, ""]);
    const with_ = b._with;
    b._with = () => {
      b._with = with_;
      throw Object.assign(new Error("o banco não respondeu (disk I/O error)"), { code: "EIO", syscall: "sqlite" });
    };
    b.repor("dados", { rev: 2 });
    assert.deepEqual([b._with === with_, id(), b.ler("historico"), b.ruim], [true, before, { dias: { a: { n: 9 } } }, ""], "o cartão não leu uma vez");
    const newOne = bank(folder());
    newOne.repor("dados", { rev: 1 });
    assert.deepEqual(newOne.ler("dados"), { rev: 1 });
    const d = folder();
    put(d, "casa.json", { rev: 1 });
    const isFollowing = bank(d);
    isFollowing._checkSame = () => { throw new Error("diferente"); };
    isFollowing.repor("dados", { rev: 2 });
    assert.deepEqual([has(d), isFollowing.ler("dados")], [["casa.json"], { rev: 2 }], "nos arquivos de antes, o mesmo");
    // e o ocupado não é ruim: o erro sobe, e nada muda
    Database.espera = 1;
    const other = new DatabaseSync(b.arquivo);
    other.exec("BEGIN EXCLUSIVE");
    assert.throws(() => b.repor("dados", { rev: 3 }), { code: "EBUSY" });
    other.close();
    assert.deepEqual([b.ler("dados"), id()], [{ rev: 2 }, before]);
  });

  it("repor: o que se monta também é conferido antes de valer", () => {
    const b = home();
    change(b.arquivo, "UPDATE dias SET dados = '{'");
    const before = fs.readFileSync(b.arquivo);
    b._checkSame = () => { throw new Error("diferente"); };
    assert.throws(() => b.repor("dados", { rev: 2 }), /diferente/);
    assert.deepEqual([fs.readFileSync(b.arquivo), has(b.pasta)], [before, ["casa.db"]]);
  });

  it("repor: os outros documentos vêm do banco ruim, os que ainda abrem; os que não, da cópia do dia", () => {
    const b = home();
    b.gravar("uso", { ultimas: ["de ontem"] });
    assert.equal(b.dailyBackup(), true);
    b.gravar("historico", { dias: { a: { n: 2 } } });
    b.gravar("uso", { ultimas: ["de hoje"] });
    change(b.arquivo, `UPDATE pedidos SET dados = '{' `);
    const b2 = bank(b.pasta);
    assert.deepEqual(b2.ler("dados"), big);
    assert.match(b2.conferir(), /JSON/);
    b2.repor("dados", b2.ler("dados"));
    assert.deepEqual([b2.ler("dados"), b2.ler("historico"), b2.ler("uso")], [big, { dias: { a: { n: 2 } } }, { ultimas: ["de ontem"] }]);
    // as marcas de antes não servem para o banco novo: gravar o mesmo de novo acerta tudo
    b.ruim = "";
    b.gravar("uso", { ultimas: ["de hoje"] });
    assert.deepEqual(b2.ler("uso"), { ultimas: ["de hoje"] });
  });

  it("repor sem espaço: o erro sobe, e o ruim continua no lugar", () => {
    const b = home();
    change(b.arquivo, "UPDATE pessoas SET dados = '{'; DELETE FROM meta WHERE chave = 'formato'");
    const before = fs.readFileSync(b.arquivo);
    fill(b, 3);
    assert.throws(() => b.repor("dados", { rev: 2 }), { code: "ENOSPC" });
    assert.deepEqual([fs.readFileSync(b.arquivo), has(b.pasta)], [before, ["casa.db"]]);
  });

  it("o banco que sumiu, com a cópia do dia ou os arquivos de antes ali, não é uma casa nova", () => {
    const b = home();
    b.dailyBackup();
    fs.rmSync(b.arquivo);
    assert.throws(() => bank(b.pasta).ler("dados"), DatabaseDamaged);
    const d = folder();
    put(d, "casa.json", { rev: 1 });
    const b2 = bank(d);
    b2.ler("dados");
    fs.rmSync(b2.arquivo);
    assert.throws(() => bank(d).ler("dados"), DatabaseDamaged);
  });

  it("ocupado por outro programa não é estragado; o disco cheio e o banco só de leitura também não", () => {
    const b = home();
    const with_ = b._with;
    Database.espera = 1;
    const other = new DatabaseSync(b.arquivo);
    other.exec("BEGIN EXCLUSIVE");
    assert.throws(() => b.ler("dados"), { code: "EBUSY" });
    assert.throws(() => b.gravar("dados", {}), { code: "EBUSY" });
    assert.throws(() => b.conferir(), { code: "EBUSY" });
    other.close();
    assert.equal(b.ruim, "");
    const back = fill(b);
    assert.throws(() => b.gravar("dados", { ...big, mais: "y".repeat(90000) }), { code: "ENOSPC", syscall: "sqlite" });
    back();
    assert.deepEqual([b.ler("dados"), b.conferir()], [big, ""], "a gravação que não coube voltou inteira");
    b._with = (file, make) => with_.call(b, file, (c) => (c.exec("PRAGMA query_only=1"), make(c)));
    assert.throws(() => b.gravar("dados", { rev: 3 }), { code: "EROFS" });
    b._with = () => { throw Object.assign(new Error("disk I/O error"), { code: "EIO" }); };
    assert.throws(() => b.gravar("dados", { rev: 3 }), { code: "EIO" });
    assert.equal(b.ruim, "");
  });
});

describe("a cópia do dia e o Baixar banco de dados", () => {
  it("uma cópia por dia, inteira; o relógio que voltou também conta; a boa nunca dá lugar a uma ruim", () => {
    const b = bank(folder());
    b.gravar("dados", { rev: 1, itens: [{ id: "a" }] });
    assert.equal(b.dailyBackup(), true);
    b.gravar("dados", { rev: 2 });
    assert.equal(b.dailyBackup(), false, "a de hoje já está feita");
    assert.deepEqual(b.goodBackup().dados, { rev: 1, itens: [{ id: "a" }] });
    for (const days of [-2, 2]) {
      const at = new Date(Date.now() + days * 86400000);
      fs.utimesSync(b.copia, at, at);
      assert.equal(b.goodBackup().em, at.toISOString());
      assert.equal(b.dailyBackup(), true);
    }
    assert.deepEqual([b.goodBackup().dados, has(b.pasta)], [{ rev: 2 }, ["casa-copia.db", "casa.db"]]);
    if (process.platform !== "win32") assert.equal(fs.statSync(b.copia).mode & 0o777, 0o600);
    change(b.arquivo, "UPDATE geral SET dados = '{'");
    assert.throws(() => b.dailyBackup(0), DatabaseDamaged);
    assert.deepEqual(b.goodBackup().dados, { rev: 2 });
    fs.writeFileSync(b.copia, "não é um banco");
    assert.equal(b.goodBackup(), null);
    const so = bank(folder());
    so.gravar("uso", {});
    so.dailyBackup();
    assert.equal(so.goodBackup(), null, "sem o documento principal");
  });

  it("sem espaço para a cópia, a de antes fica", () => {
    const b = bank(folder());
    b.gravar("dados", { rev: 1 });
    b.dailyBackup();
    b._copy = (newItem) => { fs.writeFileSync(newItem, "metade"); throw error("ENOSPC"); };
    assert.throws(() => b.dailyBackup(0), { code: "ENOSPC" });
    assert.deepEqual([b.goodBackup().dados, has(b.pasta)], [{ rev: 1 }, ["casa-copia.db", "casa.db"]]);
  });

  it("baixar: uma cópia inteira, ou só o que o filtro deixou, e nada do resto fica nela", () => {
    const d = folder();
    const b = bank(d);
    b.gravar("dados", { senha: "segredo-da-ana", itens: [{ id: "a", nome: "Pão", preco: 120 }, { id: "b", nome: "só da Carla" }] });
    b.gravar("uso", { ultimas: [1] });
    const opens = (bytes, sql) => {
      const f = path.join(folder(), "baixado.db");
      fs.writeFileSync(f, bytes);
      return direct(f, sql);
    };
    assert.deepEqual(opens(b.baixar(), "SELECT nome, preco, caro FROM v_itens"), [{ nome: "Pão", preco: 120, caro: 1 }, { nome: "só da Carla", preco: null, caro: 0 }]);
    const bytes = b.baixar((doc, { senha: password, ...x }) => (doc === "uso" ? null : { ...x, itens: x.itens.filter((i) => i.id === "a") }));
    assert.deepEqual(opens(bytes, "SELECT nome FROM v_itens"), [{ nome: "Pão" }]);
    assert.deepEqual(opens(bytes, "SELECT doc FROM docs"), [{ doc: "dados" }]);
    assert.ok(!bytes.includes("segredo-da-ana") && !bytes.includes("só da Carla"));
    assert.ok(b.baixar().includes("segredo-da-ana"));
    assert.deepEqual(has(d), ["casa.db"]);
    b._create = () => { throw error("ENOSPC"); };
    assert.throws(() => b.baixar((_, x) => x), { code: "ENOSPC" });
    assert.deepEqual(b.ler("uso"), { ultimas: [1] });
  });

  it("o resto de um Baixar banco de dados ou de uma cópia que a falta de luz cortou sai ao abrir", () => {
    const b = bank(folder());
    b.gravar("dados", { rev: 1 });
    for (const f of ["casa-baixar.db", "casa-copia.db.montando", "casa.db.montando", "casa.db.montando-journal"]) fs.writeFileSync(path.join(b.pasta, f), "x");
    bank(b.pasta).ler("dados");
    assert.deepEqual(has(b.pasta), ["casa.db"]);
  });
});

describe("as visões e a versão do app", () => {
  it("abrem em outro programa e batem com os dados", () => {
    const b = bank(folder());
    b.gravar("dados", OF_EVERYTHING);
    b.gravar("historico", { dias: { "2026-12-26": { n: 2 }, "2026-12-27": { n: 5 } } });
    assert.deepEqual(direct(b.arquivo, "SELECT * FROM v_dias"), [{ dia: "2026-12-26", folhas: 2 }, { dia: "2026-12-27", folhas: 5 }]);
    const rows = direct(b.arquivo, "SELECT * FROM v_itens WHERE nome IS NOT NULL");
    assert.deepEqual(rows.map((l) => l.nome), OF_EVERYTHING.itens.filter((x) => x && x.nome).map((x) => x.nome));
    assert.equal(rows[0].preco, OF_EVERYTHING.itens[0].preco);
  });

  it("outra versão do app: as visões são refeitas, e a tabela que falta entra", () => {
    const b = bank(folder());
    b.gravar("dados", { rev: 1, festas: [{ id: "f1", nome: "Natal" }] });
    const docs = { ...DOCS, dados: { ...DOCS.dados, listas: { ...DOCS.dados.listas, festas: "festas" } } };
    const overviews = { v_festas: columns("festas", [["nome", "$.nome"]]) };
    const newItem = bank(b.pasta, { docs, visoes: overviews, versao: "2.0.0" });
    const d = newItem.ler("dados");
    assert.deepEqual(d.festas, [{ id: "f1", nome: "Natal" }]);
    newItem.gravar("dados", d);
    assert.deepEqual(direct(b.arquivo, "SELECT * FROM v_festas"), [{ nome: "Natal" }]);
    assert.deepEqual(direct(b.arquivo, "SELECT name FROM sqlite_master WHERE type = 'view'"), [{ name: "v_festas" }]);
    assert.deepEqual(direct(b.arquivo, "SELECT valor FROM meta WHERE chave = 'versao'"), [{ valor: "2.0.0" }]);
    assert.deepEqual([newItem.ler("dados"), newItem.conferir()], [d, ""]);
  });

  it("sem espaço para trocar as visões, ler funciona, e elas entram quando der", () => {
    const b = bank(folder());
    b.gravar("dados", { rev: 1 });
    const newItem = bank(b.pasta, { visoes: { v_itens: columns("itens", [["texto", "$.t"]]) }, versao: "2.0.0" });
    const back = fill(newItem);
    const together = newItem._together;
    newItem._together = () => { throw error("ENOSPC"); };
    assert.deepEqual(newItem.ler("dados"), { rev: 1 });
    assert.match(newItem.disse[0], /as visões ficam para depois/);
    assert.throws(() => newItem.gravar("dados", { rev: 2 }), { code: "ENOSPC" });
    assert.equal(newItem.ruim, "");
    newItem._together = together;
    back();
    newItem.gravar("dados", { rev: 2 });
    assert.deepEqual(direct(b.arquivo, "SELECT sql LIKE '%texto%' AS sim FROM sqlite_master WHERE type = 'view'"), [{ sim: 1 }]);
  });
});

describe("a falta de luz em qualquer ponto", () => {
  // o programa morre de verdade antes do passo N (um pedido ao sistema ou ao SQLite), e o app abre de novo: nada pode faltar
  const PROGRAM = `
    import fs from "node:fs";
    import { Database } from ${JSON.stringify(DATABASE_JS.href)};
    const [folder, whatItIs, until] = process.argv.slice(2);
    let n = 0;
    const step = () => { if (++n === Number(until)) process.kill(process.pid, "SIGKILL"); };
    for (const k of ["openSync", "fsyncSync", "closeSync", "renameSync", "rmSync", "mkdirSync", "copyFileSync", "writeFileSync", "chmodSync"]) { const f = fs[k]; fs[k] = (...a) => (step(), f(...a)); }
    const { DatabaseSync, StatementSync } = process.getBuiltinModule("node:sqlite");
    for (const [c, k] of [[DatabaseSync, "exec"], [StatementSync, "run"]]) { const f = c.prototype[k]; c.prototype[k] = function (...a) { step(); return f.apply(this, a); }; }
    const log = { info() {}, warn() {}, error() {} };
    const b = new Database({ pasta: folder, app: "casa", docs: ${JSON.stringify(DOCS)}, versao: "1", log });
    const thousand = (v) => ({ v, itens: Array.from({ length: 12 }, (_, i) => ({ id: "i" + i, v })) });
    if (whatItIs === "passar") b.ler("dados");
    if (whatItIs === "gravar") b.gravar("dados", thousand(2));
    if (whatItIs === "repor") b.repor("dados", thousand(2));
    if (whatItIs === "copiar") b.dailyBackup(0);
    console.log("passos:" + n);
  `;
  const thousand = (v) => ({ v, itens: Array.from({ length: 12 }, (_, i) => ({ id: "i" + i, v })) });
  const USAGE = { ultimas: ["um", "dois"] };
  const CASES = {
    passar: (d) => (put(d, "casa.json", thousand(1)), put(d, "uso.json", USAGE)),
    gravar: (d) => { const b = bank(d); b.gravar("dados", thousand(1)); b.gravar("uso", USAGE); },
    repor: (d) => { const b = bank(d); b.gravar("dados", thousand(1)); b.gravar("uso", USAGE); b.gravar("historico", { dias: { a: {} } }); change(b.arquivo, "UPDATE dias SET dados = '{'"); },
    copiar: (d) => { const b = bank(d); b.gravar("dados", thousand(1)); b.gravar("uso", USAGE); b.dailyBackup(); },
  };
  for (const [whatItIs, prepares] of Object.entries(CASES))
    it(`${whatItIs}: o app abre de novo com tudo, o de antes ou o de depois, nunca metade`, { timeout: 240000 }, async () => {
      const root = folder(`queda-${whatItIs}-`);
      const prog = path.join(root, "prog.mjs");
      fs.writeFileSync(prog, PROGRAM);
      const runs = (n) =>
        new Promise((ok, no) => {
          const d = path.join(root, String(n));
          fs.mkdirSync(d);
          prepares(d);
          const p = spawn(process.execPath, [prog, d, whatItIs, String(n)], { stdio: ["ignore", "pipe", "pipe"] });
          let exit = "";
          for (const s of [p.stdout, p.stderr]) s.on("data", (x) => (exit += x));
          p.once("error", no);
          p.once("close", () => ok({ n, d, saida: exit }));
        });
      const { saida: exit } = await runs(0);
      const steps = Number(/passos:(\d+)/.exec(exit)?.[1]);
      assert.ok(steps > 15, exit);
      for (let i = 1; i <= steps; i += 8) {
        for (const { n, d, saida: s } of await Promise.all(Array.from({ length: Math.min(8, steps - i + 1) }, (_, k) => runs(i + k)))) {
          assert.equal(s, "", `morreu no passo ${n}`);
          const b = bank(d);
          const data = b.ler("dados");
          assert.ok([JSON.stringify(thousand(1)), JSON.stringify(thousand(2))].includes(JSON.stringify(data)), `passo ${n}: ${JSON.stringify(data)}`);
          assert.deepEqual(b.ler("uso"), USAGE, `passo ${n}`);
          if (whatItIs === "repor" && b.conferir()) b.repor("dados", data); // o ruim continuava no lugar
          assert.deepEqual([b.conferir(), b.ler("uso")], ["", USAGE], `passo ${n}`);
          if (whatItIs === "copiar") assert.deepEqual(b.goodBackup().dados, thousand(1), `passo ${n}`);
          if (whatItIs === "passar") assert.deepEqual(has(d), ["antes-do-sqlite", "casa.db"], `passo ${n}`);
          b.gravar("dados", thousand(3));
          assert.deepEqual(bank(d).ler("dados"), thousand(3));
        }
      }
    });
});
