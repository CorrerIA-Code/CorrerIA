// O banco SQLite (shared/banco.js, igual nos apps em Node; o combinado dos 8 apps): os arquivos de antes passam para ele sem perder nada, também
// quando falta luz, espaço ou o cartão falha; e o que ele devolve é igual ao que entrou. Um app inventado, com dados inventados.
import { describe, it, afterEach } from "node:test";
import assert from "node:assert/strict";
import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";

const nome = ["resolvia", "cronologia", "memoria"].find((a) => fs.existsSync(new URL(`../${a}/rootfs/app/server.js`, import.meta.url)));
const BANCO_JS = new URL(`../${nome}/rootfs/app/shared/banco.js`, import.meta.url);
const { Banco, Estragou, colunas } = await import(BANCO_JS);
const { DatabaseSync } = process.getBuiltinModule("node:sqlite");

const DE_FABRICA = Object.fromEntries(["existsSync", "readFileSync", "writeFileSync", "renameSync"].map((k) => [k, fs[k]]));
const pastas = [];
afterEach(() => {
  Object.assign(fs, DE_FABRICA);
  Banco.espera = 5000;
  for (const d of pastas.splice(0)) fs.rmSync(d, { recursive: true, force: true, maxRetries: 5 });
});
const pasta = (prefixo = "banco-") => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), prefixo));
  pastas.push(d);
  return d;
};
const erro = (code) => Object.assign(new Error(`${code}: de mentira`), { code });

const DOCS = {
  dados: { arquivo: "casa.json", principal: true, listas: { itens: "itens", pessoas: "pessoas" }, mapas: { marcas: "marcas" }, nova: (d) => d.nova === true },
  historico: { arquivo: "historico.json", mapas: { dias: "dias" } },
  uso: { arquivo: "uso.json", listas: { ultimas: "pedidos" } },
};
const VISOES = { v_itens: colunas("itens", [["nome", "$.nome"], ["preco", "$.preco"], ["caro", "coalesce(json_extract(dados, '$.preco') > 100, 0)"]]), v_dias: colunas("dias", [["dia", "id"], ["folhas", "$.n"]]) };
/** Um banco da casa inventada; os avisos ficam em b.disse e o que perdeu em b.perdidos. */
function banco(dir, mais = {}) {
  const disse = [];
  const perdidos = [];
  const diz = (m) => disse.push(m);
  const b = new Banco({ pasta: dir, app: "casa", docs: DOCS, visoes: VISOES, versao: "1.0.0", log: { info: diz, warn: diz, error: diz }, perdeu: (t) => perdidos.push(JSON.parse(t)), ...mais });
  return Object.assign(b, { disse, perdidos });
}
const poe = (dir, arq, d, em = null) => {
  const alvo = path.join(dir, arq);
  fs.writeFileSync(alvo, typeof d === "string" ? d : JSON.stringify(d));
  if (em) fs.utimesSync(alvo, em, em);
};
const tem = (dir, sub = "") => fs.readdirSync(path.join(dir, sub)).sort();
const direto = (arq, sql, ...v) => {
  const c = new DatabaseSync(arq);
  try {
    return c.prepare(sql).all(...v).map((r) => ({ ...r }));
  } finally {
    c.close();
  }
};
const muda = (arq, sql) => {
  const c = new DatabaseSync(arq);
  try {
    c.exec(sql);
  } finally {
    c.close();
  }
};
/** O disco enche de verdade: o SQLite não pode passar destas páginas. */
const encher = (b, paginas = 1) => {
  const junto = b._junto;
  b._junto = (c, fazer) => (c.exec(`PRAGMA max_page_count=${paginas}`), junto.call(b, c, fazer));
  return () => (b._junto = junto);
};

const DE_TUDO = JSON.parse(`{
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
    const b = banco(pasta());
    b.gravar("dados", DE_TUDO);
    const lido = b.ler("dados");
    assert.equal(JSON.stringify(lido), JSON.stringify(DE_TUDO));
    lido.itens.push("a mais");
    assert.equal(b.ler("dados").itens.length, DE_TUDO.itens.length);
    assert.deepEqual(direto(b.arquivo, "SELECT id FROM itens ORDER BY ordem").map((r) => r.id), ["a1", "#1", "#2", "7", "#4", "#8", "#6", "#7", "#8#", "#9", "#10", "#11", "#12", "#13", "#14"]);
    assert.deepEqual(tem(b.pasta), ["casa.db"], "um arquivo só");
    if (process.platform !== "win32") assert.equal(fs.statSync(b.arquivo).mode & 0o777, 0o600);
  });

  it("uma lista que veio de outro tipo, um mapa que veio lista e um nome que não cabe ficam inteiros", () => {
    const b = banco(pasta());
    for (const d of [{ itens: { a: 1 }, marcas: [1, 2] }, { itens: "texto", marcas: null }, { itens: [undefined, () => 1], marcas: { a: undefined, b: 1 }, fora: undefined }, { marcas: { "\ud83d": 1 } }, {}]) {
      b.gravar("dados", d);
      assert.equal(JSON.stringify(b.ler("dados")), JSON.stringify(d));
    }
  });

  it("o texto cortado no meio de um emoji volta igual, ao gravar, ao repor e vindo de um arquivo de antes, e sai em UTF-8", () => {
    const m = "\ud83d";
    const d = { rev: 1, nome: `Casa ${m}`, [`${m}x`]: m, itens: [{ id: `a${m}`, nome: `Sofá ${m}` }, { id: "b", tags: [m, { [m]: m }] }, `solto ${m}`], pessoas: [], marcas: { "2026-12-27": { n: m } } };
    const noMapa = { ...d, marcas: { [`a${m}`]: { n: 1 }, b: `${m}` } };
    const velho = pasta();
    poe(velho, "casa.json", d);
    const daAntes = banco(velho);
    daAntes.ler("dados");
    assert.deepEqual(tem(velho), ["antes-do-sqlite", "casa.db"], "passou");
    const gravado = banco(pasta());
    gravado.gravar("dados", d);
    const mapa = banco(pasta());
    mapa.gravar("dados", noMapa);
    const reposto = banco(pasta());
    reposto.gravar("dados", { rev: 0 });
    fs.writeFileSync(reposto.arquivo, "não é um banco");
    reposto.repor("dados", d);
    for (const [b, certo] of [[daAntes, d], [gravado, d], [mapa, noMapa], [reposto, d]]) {
      const deNovo = banco(b.pasta); // o app abriu outra vez
      assert.deepEqual(deNovo.ler("dados"), certo);
      const texto = JSON.stringify(deNovo.ler("dados"));
      assert.equal(texto, JSON.stringify(certo));
      assert.deepEqual(JSON.parse(Buffer.from(texto, "utf8").toString("utf8")), certo, "na resposta do servidor, igual");
      assert.equal(deNovo.gravar("dados", certo), 0, "e não há nada a mudar");
      for (const { dados } of direto(b.arquivo, "SELECT dados FROM itens UNION ALL SELECT dados FROM marcas UNION ALL SELECT dados FROM geral")) assert.ok(dados.isWellFormed(), "no banco, sempre escapado");
      for (const { id } of direto(b.arquivo, "SELECT id FROM itens UNION ALL SELECT id FROM marcas UNION ALL SELECT chave FROM geral")) assert.ok(id.isWellFormed() && !id.includes("\ufffd"), id);
      assert.equal(deNovo.conferir(), "");
    }
  });

  it("uma lista maior que a memória que o SQLite separa para ordenar abre sem usar a pasta temporária, que a proteção do app barra", () => {
    const b = banco(pasta());
    const d = { itens: Array.from({ length: 4000 }, (_, i) => ({ id: `i${i}`, nome: "x".repeat(1000) })) };
    const { TMP, TEMP } = process.env;
    if (process.platform === "win32") process.env.TMP = process.env.TEMP = path.join(b.pasta, "nao-existe"); // só aqui dá para tirar a pasta dele
    try {
      b.gravar("dados", d);
      assert.equal(JSON.stringify(b.ler("dados")), JSON.stringify(d));
      assert.equal(b._com(b.arquivo, (c) => c.prepare("PRAGMA temp_store").get().temp_store), 2);
    } finally {
      if (process.platform === "win32") Object.assign(process.env, { TMP, TEMP });
    }
  });

  it("gravar só mexe nas linhas que mudaram", () => {
    const b = banco(pasta());
    const total = [];
    const junto = b._junto;
    b._junto = (c, fazer) => {
      const n = () => c.prepare("SELECT total_changes() AS n").get().n;
      return junto.call(b, c, () => {
        const antes = n();
        const r = fazer();
        total.push(n() - antes);
        return r;
      });
    };
    const linhas = (d) => {
      total.length = 0;
      const mexeu = b.gravar("dados", d);
      assert.equal(total.at(-1), mexeu + 1, "e a linha do documento");
      return mexeu;
    };
    const d = { rev: 1, itens: Array.from({ length: 50 }, (_, i) => ({ id: `i${i}`, nome: `Item ${i}` })), marcas: { a: 1 } };
    assert.equal(linhas(d), 54);
    assert.equal(linhas(d), 0, "nada mudou");
    d.itens[7].nome = "Outro";
    assert.equal(linhas(d), 1);
    d.itens.push({ id: "novo" });
    assert.equal(linhas(d), 1);
    d.itens.splice(48, 1);
    assert.equal(linhas(d), 3, "um sai e dois andam");
    delete d.marcas;
    assert.equal(linhas(d), 2);
    // outro banco aberto na mesma pasta gravou no meio: as marcas da memória não valem mais
    const outro = banco(b.pasta);
    outro.gravar("dados", { itens: [] });
    b.gravar("dados", d);
    assert.deepEqual(b.ler("dados"), d);
  });

  it("o que não foi gravado não existe, e perguntar não cria o banco", () => {
    const b = banco(path.join(pasta(), "nova"));
    assert.throws(() => b.ler("dados"), { code: "ENOENT" });
    assert.deepEqual(b.lerSe("uso"), {});
    assert.equal(b.conferir(), "");
    assert.equal(b.copiaBoa(), null);
    assert.equal(b.copiaDoDia(), false);
    assert.ok(!fs.existsSync(b.pasta));
    b.gravar("uso", { a: 1 });
    assert.throws(() => b.ler("dados"), { code: "ENOENT" });
    assert.deepEqual(b.lerSe("uso"), { a: 1 });
  });

  it("um nome de tabela ou de visão que não serve é erro de quem escreveu o app", () => {
    const novo = (docs, visoes = {}) => () => new Banco({ pasta: "x", app: "casa", docs, visoes });
    assert.throws(novo({ a: { arquivo: "a.json", listas: { x: "docs" } } }), /repetido ou inválido/);
    assert.throws(novo({ a: { arquivo: "a.json", listas: { x: "t" }, mapas: { y: "t" } } }), /repetido ou inválido/);
    assert.throws(novo({ a: { arquivo: "a.json", listas: { x: "t; DROP" } } }), /repetido ou inválido/);
    assert.throws(novo({ a: { arquivo: "a.json" } }, { itens: "SELECT 1" }), /repetido ou inválido/);
  });

  it("uma pasta com acento, espaço, # e % não confunde o endereço do arquivo", () => {
    const d = path.join(pasta(), "São João #1 100% e%20mais");
    fs.mkdirSync(d);
    poe(d, "casa.json", DE_TUDO);
    const b = banco(d);
    b.gravar("uso", { a: 1 });
    assert.equal(b.copiaDoDia(), true);
    assert.deepEqual(tem(d), ["antes-do-sqlite", "casa-copia.db", "casa.db"]);
    assert.ok(b.baixar().length > 4096);
  });

  it("o arquivo que some entre olhar e abrir dá erro, e nenhum banco vazio aparece no lugar", () => {
    const b = banco(pasta());
    b.gravar("dados", { rev: 1 });
    const existe = fs.existsSync;
    fs.existsSync = (f) => existe(f) && (String(f).endsWith("casa.db") && fs.rmSync(f), true);
    assert.throws(() => b.ler("dados"), { code: "EACCES" });
    fs.existsSync = existe;
    assert.deepEqual(tem(b.pasta), []);
    // e agora ele sabe que sumiu: não é uma casa nova, e só recebe dados depois de refeito
    assert.throws(() => b.ler("dados"), { code: "BANCO_RUIM", message: "o banco sumiu" });
    assert.throws(() => b.gravar("uso", {}), Estragou);
    b.repor("dados", { rev: 1 });
    assert.deepEqual(b.ler("dados"), { rev: 1 });
  });

  it("o aviso de «experimental» do node:sqlite não vai para o log; os outros avisos vão", () => {
    const prog = `await import(${JSON.stringify(BANCO_JS.href)}); process.emitWarning("outro", "ExperimentalWarning"); process.emitWarning("sqlite", "Aviso");`;
    const { stderr } = spawnSync(process.execPath, ["--input-type=module", "-e", prog], { encoding: "utf8" });
    assert.match(stderr, /ExperimentalWarning: outro/);
    assert.match(stderr, /Aviso: sqlite/);
    assert.doesNotMatch(stderr, /SQLite is an experimental/);
  });
});

describe("a primeira abertura", () => {
  it("os arquivos de antes passam, conferidos, e ficam inteiros em antes-do-sqlite", () => {
    const d = pasta();
    const original = JSON.stringify(DE_TUDO, null, 2);
    poe(d, "casa.json", original);
    poe(d, "historico.json", { dias: { "2026-12-27": { n: 3 } } });
    poe(d, "casa.db.montando", "o resto de uma tentativa");
    poe(d, "casa.db-journal", "o de um banco que não existe mais");
    const b = banco(d);
    assert.equal(b.caminho(), path.join(d, "casa.json"));
    assert.equal(JSON.stringify(b.ler("dados")), JSON.stringify(JSON.parse(original)));
    assert.equal(b.caminho(), b.arquivo);
    assert.deepEqual(tem(d), ["antes-do-sqlite", "casa.db"]);
    assert.deepEqual(tem(d, "antes-do-sqlite"), ["casa.json", "historico.json"]);
    assert.equal(fs.readFileSync(path.join(d, "antes-do-sqlite", "casa.json"), "utf8"), original);
    assert.deepEqual(b.ler("historico"), { dias: { "2026-12-27": { n: 3 } } });
    assert.match(b.disse[0], /os dados passaram para o casa\.db \(dados, historico\)/);
    const b2 = banco(d);
    assert.deepEqual(b2.ler("historico"), b.ler("historico"));
    assert.deepEqual([b2.disse, b2.falhou], [[], ""], "a segunda abertura não tem o que passar");
  });

  for (const [como, quebra, falhou] of [
    ["o disco enche", (b) => encher(b), "cheio"],
    ["a comparação não bate", (b) => (b._conferirIgual = () => { throw new Error("diferente"); }), "erro"],
    ["o banco novo não confere", (b) => (b.conferir = () => "página 3 solta"), "erro"],
    ["a troca de nome não vai", () => (fs.renameSync = () => { throw erro("EACCES"); }), "erro"],
  ])
    it(`${como}: o app segue nos arquivos de antes, inteiros, e passa na próxima abertura`, () => {
      const d = pasta();
      poe(d, "casa.json", DE_TUDO);
      poe(d, "uso.json", { ultimas: [1] });
      const b = banco(d);
      const volta = quebra(b);
      assert.equal(JSON.stringify(b.ler("dados")), JSON.stringify(JSON.parse(fs.readFileSync(path.join(d, "casa.json"), "utf8"))));
      assert.equal(b.falhou, falhou);
      Object.assign(fs, DE_FABRICA);
      if (falhou === "cheio") volta();
      assert.deepEqual(tem(d), ["casa.json", "uso.json"], "nenhum resto do banco");
      b.gravar("dados", { rev: 8, itens: [] });
      b.gravar("historico", { dias: {} });
      assert.deepEqual(JSON.parse(fs.readFileSync(path.join(d, "casa.json"), "utf8")), { rev: 8, itens: [] });
      assert.deepEqual(b.ler("dados"), { rev: 8, itens: [] });
      assert.equal(b.copiaDoDia(), false);
      assert.deepEqual(tem(d), ["casa.json", "historico.json", "uso.json"]);
      assert.equal(b.disse.length, 1, "dito uma vez");
      assert.ok(b.baixar().length, "o Baixar banco monta um na hora");
      const b2 = banco(d);
      assert.deepEqual(b2.ler("dados"), { rev: 8, itens: [] });
      assert.deepEqual([b2.falhou, tem(d)], ["", ["antes-do-sqlite", "casa.db"]]);
    });

  it("sem espaço também no arquivo de antes, o erro sobe e o que estava lá fica", () => {
    const d = pasta();
    poe(d, "casa.json", { rev: 1 });
    const b = banco(d);
    encher(b);
    b.ler("dados");
    fs.writeFileSync = () => { throw erro("ENOSPC"); };
    assert.throws(() => b.gravar("dados", { rev: 2 }), { code: "ENOSPC" });
    Object.assign(fs, DE_FABRICA);
    assert.deepEqual([b.ler("dados"), tem(d)], [{ rev: 1 }, ["casa.json"]]);
  });

  it("um documento secundário que não abre não segura os outros: vai como está para antes-do-sqlite e começa do vazio", () => {
    const d = pasta();
    poe(d, "casa.json", { rev: 1 });
    poe(d, "historico.json", '{"dias": {"2026');
    fs.mkdirSync(path.join(d, "uso.json"));
    const b = banco(d);
    assert.deepEqual([b.ler("dados"), b.lerSe("historico"), b.lerSe("uso")], [{ rev: 1 }, {}, {}]);
    assert.equal(fs.readFileSync(path.join(d, "antes-do-sqlite", "historico.json"), "utf8"), '{"dias": {"2026');
    assert.deepEqual(tem(d), ["antes-do-sqlite", "casa.db"]);
    assert.equal(b.disse.filter((m) => /não abriu/.test(m)).length, 2);
  });

  it("o cartão que não leu um deles segura a passagem: nada começa do vazio", () => {
    const d = pasta();
    poe(d, "casa.json", { rev: 1 });
    poe(d, "historico.json", { dias: { a: { n: 1 } } });
    const ler = fs.readFileSync;
    fs.readFileSync = (f, ...r) => { if (String(f).endsWith("historico.json")) throw erro("EIO"); return ler(f, ...r); };
    const b = banco(d);
    assert.deepEqual([b.ler("dados"), b.falhou], [{ rev: 1 }, "erro"]);
    assert.throws(() => b.lerSe("historico"), { code: "EIO" });
    fs.readFileSync = ler;
    assert.deepEqual(banco(d).ler("historico"), { dias: { a: { n: 1 } } });
  });

  it("o principal que não abre espera o app escolher uma versão boa; depois, passa", () => {
    for (const texto of ['{"rev": 1, "itens": [', "", "null", "[1]"]) {
      const d = pasta();
      poe(d, "casa.json", texto);
      poe(d, "historico.json", "{ cortado");
      poe(d, "uso.json", { ultimas: [1] });
      const b = banco(d);
      assert.throws(() => b.ler("dados"), (e) => e instanceof SyntaxError && e.code === undefined);
      assert.deepEqual([b.ler("uso"), b.lerSe("historico")], [{ ultimas: [1] }, {}]);
      assert.deepEqual([b.falhou, b.ruim, fs.readFileSync(path.join(d, "casa.json"), "utf8")], ["", "", texto]);
      b.gravar("dados", { rev: 2 }); // o app já guardou o ruim ao lado
      assert.deepEqual([b.ler("dados"), b.ler("uso"), tem(d)], [{ rev: 2 }, { ultimas: [1] }, ["antes-do-sqlite", "casa.db"]]);
    }
  });
});

describe("o banco e um arquivo de antes ao mesmo tempo", () => {
  const ontem = new Date(Date.now() - 86400000);
  const amanha = new Date(Date.now() + 86400000);
  const cheia = (n, mais = {}) => ({ ...mais, itens: Array.from({ length: n }, (_, i) => ({ id: `i${i}` })) });
  /** Uma casa com 10 itens já no banco. */
  const casa = () => {
    const d = pasta();
    poe(d, "casa.json", cheia(10));
    poe(d, "uso.json", { ultimas: ["do banco"] });
    banco(d).ler("dados");
    return d;
  };

  it("o mesmo que já passou (faltou luz antes de tirar dali): só sai do lugar", () => {
    const d = casa();
    fs.copyFileSync(path.join(d, "antes-do-sqlite", "casa.json"), path.join(d, "casa.json"));
    fs.utimesSync(path.join(d, "casa.json"), amanha, amanha);
    const b = banco(d);
    assert.equal(b.ler("dados").itens.length, 10);
    assert.deepEqual([b.perdidos, b.disse], [[], []]);
    assert.equal(tem(d, "antes-do-sqlite").length, 3, "com a data no nome, ao lado do outro");
    assert.deepEqual(tem(d), ["antes-do-sqlite", "casa.db"]);
  });

  it("mais novo e com ao menos metade dos registros: vale o arquivo, e o que estava no banco fica guardado", () => {
    const d = casa();
    poe(d, "casa.json", cheia(5, { de: "versão antiga" }), amanha);
    poe(d, "uso.json", { ultimas: ["da versão antiga"] }, amanha);
    poe(d, "historico.json", { dias: { a: { n: 1 } } }, amanha);
    const b = banco(d);
    assert.equal(b.ler("dados").de, "versão antiga");
    assert.deepEqual([b.ler("uso"), b.ler("historico")], [{ ultimas: ["da versão antiga"] }, { dias: { a: { n: 1 } } }]);
    assert.deepEqual(b.perdidos, [cheia(10)]);
    const antes = tem(d, "antes-do-sqlite").map((f) => JSON.parse(fs.readFileSync(path.join(d, "antes-do-sqlite", f), "utf8")));
    assert.equal(antes.filter((x) => JSON.stringify(x) === JSON.stringify(cheia(10))).length, 2, "o de antes e o que estava no banco");
    assert.ok(antes.some((x) => x.ultimas && x.ultimas[0] === "do banco"));
    assert.deepEqual(banco(d).ler("dados").de, "versão antiga", "e continua valendo");
  });

  for (const [como, d2, em, perdidos] of [
    ["mais velho", cheia(12), ontem, [cheia(12)]],
    ["mais novo, mas quase vazio", cheia(4), amanha, [cheia(4)]],
    ["o de uma casa nova, em que ninguém mexeu", cheia(20, { nova: true }), amanha, []],
    ["que não abre", '{"itens": [', amanha, []],
  ])
    it(`${como}: vale o banco, e o arquivo fica guardado`, () => {
      const d = casa();
      poe(d, "casa.json", d2, em);
      const b = banco(d);
      assert.deepEqual(b.ler("dados"), cheia(10));
      assert.deepEqual(b.perdidos, perdidos);
      assert.deepEqual(tem(d), ["antes-do-sqlite", "casa.db"]);
      const texto = typeof d2 === "string" ? d2 : JSON.stringify(d2);
      assert.ok(tem(d, "antes-do-sqlite").some((f) => fs.readFileSync(path.join(d, "antes-do-sqlite", f), "utf8") === texto));
    });

  it("um documento que o banco não tem entra nele (uma versão nova passou a guardar mais um)", () => {
    const d = casa();
    poe(d, "historico.json", { dias: { a: { n: 1 } } }, ontem);
    const b = banco(d);
    assert.deepEqual([b.ler("historico"), b.ler("dados"), b.perdidos], [{ dias: { a: { n: 1 } } }, cheia(10), []]);
    assert.deepEqual(tem(d), ["antes-do-sqlite", "casa.db"]);
  });

  it("sem conseguir guardar o que perde, nada muda de lugar até a próxima abertura", () => {
    const d = casa();
    poe(d, "casa.json", cheia(9), amanha);
    const b = banco(d, { perdeu: () => { throw erro("ENOSPC"); } });
    assert.deepEqual(b.ler("dados"), cheia(10));
    assert.match(b.disse[0], /ficou no lugar até reiniciar/);
    assert.deepEqual(tem(d), ["antes-do-sqlite", "casa.db", "casa.json"]);
    assert.deepEqual(banco(d).ler("dados"), cheia(9));
  });

  it("sem conseguir tirar o arquivo dali, o banco já vale, e ele sai na próxima abertura", () => {
    const d = pasta();
    poe(d, "casa.json", cheia(3));
    const b = banco(d);
    b._lugarEmAntes = () => { throw erro("EACCES"); };
    assert.deepEqual(b.ler("dados"), cheia(3));
    b.gravar("dados", cheia(4));
    assert.deepEqual(tem(d), ["casa.db", "casa.json"]);
    assert.deepEqual(banco(d).ler("dados"), cheia(4));
    assert.deepEqual(tem(d), ["antes-do-sqlite", "casa.db"]);
  });
});

describe("o banco que estraga", () => {
  const grande = { itens: Array.from({ length: 400 }, (_, i) => ({ id: `i${i}`, nome: `Item ${i}`, texto: "x".repeat(200) })), rev: 1 };
  const casa = () => {
    const d = pasta();
    const b = banco(d);
    b.gravar("dados", grande);
    b.gravar("historico", { dias: { a: { n: 1 } } });
    return b;
  };
  const JEITOS = {
    "outra coisa no lugar": (b) => fs.writeFileSync(b.arquivo, "não é um banco, e tem mais de cem letras".repeat(5)),
    "vazio": (b) => fs.writeFileSync(b.arquivo, ""),
    "cortado ao meio": (b) => fs.truncateSync(b.arquivo, 40960),
    "uma tabela a menos": (b) => muda(b.arquivo, "DROP TABLE itens"),
    "o texto de uma linha cortado": (b) => muda(b.arquivo, `UPDATE itens SET dados = '{"id": "i3", "no' WHERE id = 'i3'`),
    "um formato de outra versão": (b) => muda(b.arquivo, "UPDATE meta SET valor = '2' WHERE chave = 'formato'"),
    "uma chave que este app não conhece": (b) => muda(b.arquivo, "INSERT INTO geral VALUES ('dados', '@festas', 9, '{}')"),
  };
  for (const [como, estraga] of Object.entries(JEITOS))
    it(`${como}: é erro de dado, nada entra nele, e ele é refeito de uma vez`, () => {
      const b = casa();
      estraga(b);
      const b2 = banco(b.pasta);
      assert.throws(() => b2.ler("dados"), (e) => e instanceof Estragou && e instanceof SyntaxError);
      assert.notEqual(b2.ruim, "");
      const antes = fs.readFileSync(b2.arquivo);
      assert.throws(() => b2.gravar("uso", { a: 1 }), Estragou);
      assert.deepEqual(fs.readFileSync(b2.arquivo), antes, "o ruim fica como está");
      assert.notEqual(b2.conferir(), "");
      let avisou = 0;
      b2.aoRefazer.push(() => avisou++);
      b2.repor("dados", { rev: 9, itens: [{ id: "bom" }] });
      assert.deepEqual([b2.ler("dados"), b2.conferir(), b2.ruim, avisou], [{ rev: 9, itens: [{ id: "bom" }] }, "", "", 1]);
      b2.gravar("uso", { a: 1 });
      assert.deepEqual(tem(b.pasta), ["casa.db"]);
    });

  it("repor: o banco que só falhou uma vez não é refeito, só recebe o documento; numa casa nova, também", () => {
    const b = casa();
    b.copiaDoDia();
    b.gravar("historico", { dias: { a: { n: 9 } } });
    const id = () => direto(b.arquivo, "SELECT valor FROM meta WHERE chave = 'id'")[0].valor;
    const antes = id();
    b.ruim = "falhou uma vez";
    b.aoRefazer.push(() => assert.fail("não era para refazer"));
    b.repor("dados", { rev: 2 });
    assert.deepEqual([b.ler("dados"), b.ler("historico"), id(), b.ruim], [{ rev: 2 }, { dias: { a: { n: 9 } } }, antes, ""]);
    const com = b._com;
    b._com = () => {
      b._com = com;
      throw Object.assign(new Error("o banco não respondeu (disk I/O error)"), { code: "EIO", syscall: "sqlite" });
    };
    b.repor("dados", { rev: 2 });
    assert.deepEqual([b._com === com, id(), b.ler("historico"), b.ruim], [true, antes, { dias: { a: { n: 9 } } }, ""], "o cartão não leu uma vez");
    const nova = banco(pasta());
    nova.repor("dados", { rev: 1 });
    assert.deepEqual(nova.ler("dados"), { rev: 1 });
    const d = pasta();
    poe(d, "casa.json", { rev: 1 });
    const seguindo = banco(d);
    seguindo._conferirIgual = () => { throw new Error("diferente"); };
    seguindo.repor("dados", { rev: 2 });
    assert.deepEqual([tem(d), seguindo.ler("dados")], [["casa.json"], { rev: 2 }], "nos arquivos de antes, o mesmo");
    // e o ocupado não é ruim: o erro sobe, e nada muda
    Banco.espera = 1;
    const outro = new DatabaseSync(b.arquivo);
    outro.exec("BEGIN EXCLUSIVE");
    assert.throws(() => b.repor("dados", { rev: 3 }), { code: "EBUSY" });
    outro.close();
    assert.deepEqual([b.ler("dados"), id()], [{ rev: 2 }, antes]);
  });

  it("repor: o que se monta também é conferido antes de valer", () => {
    const b = casa();
    muda(b.arquivo, "UPDATE dias SET dados = '{'");
    const antes = fs.readFileSync(b.arquivo);
    b._conferirIgual = () => { throw new Error("diferente"); };
    assert.throws(() => b.repor("dados", { rev: 2 }), /diferente/);
    assert.deepEqual([fs.readFileSync(b.arquivo), tem(b.pasta)], [antes, ["casa.db"]]);
  });

  it("repor: os outros documentos vêm do banco ruim, os que ainda abrem; os que não, da cópia do dia", () => {
    const b = casa();
    b.gravar("uso", { ultimas: ["de ontem"] });
    assert.equal(b.copiaDoDia(), true);
    b.gravar("historico", { dias: { a: { n: 2 } } });
    b.gravar("uso", { ultimas: ["de hoje"] });
    muda(b.arquivo, `UPDATE pedidos SET dados = '{' `);
    const b2 = banco(b.pasta);
    assert.deepEqual(b2.ler("dados"), grande);
    assert.match(b2.conferir(), /JSON/);
    b2.repor("dados", b2.ler("dados"));
    assert.deepEqual([b2.ler("dados"), b2.ler("historico"), b2.ler("uso")], [grande, { dias: { a: { n: 2 } } }, { ultimas: ["de ontem"] }]);
    // as marcas de antes não servem para o banco novo: gravar o mesmo de novo acerta tudo
    b.ruim = "";
    b.gravar("uso", { ultimas: ["de hoje"] });
    assert.deepEqual(b2.ler("uso"), { ultimas: ["de hoje"] });
  });

  it("repor sem espaço: o erro sobe, e o ruim continua no lugar", () => {
    const b = casa();
    muda(b.arquivo, "UPDATE pessoas SET dados = '{'; DELETE FROM meta WHERE chave = 'formato'");
    const antes = fs.readFileSync(b.arquivo);
    encher(b, 3);
    assert.throws(() => b.repor("dados", { rev: 2 }), { code: "ENOSPC" });
    assert.deepEqual([fs.readFileSync(b.arquivo), tem(b.pasta)], [antes, ["casa.db"]]);
  });

  it("o banco que sumiu, com a cópia do dia ou os arquivos de antes ali, não é uma casa nova", () => {
    const b = casa();
    b.copiaDoDia();
    fs.rmSync(b.arquivo);
    assert.throws(() => banco(b.pasta).ler("dados"), Estragou);
    const d = pasta();
    poe(d, "casa.json", { rev: 1 });
    const b2 = banco(d);
    b2.ler("dados");
    fs.rmSync(b2.arquivo);
    assert.throws(() => banco(d).ler("dados"), Estragou);
  });

  it("ocupado por outro programa não é estragado; o disco cheio e o banco só de leitura também não", () => {
    const b = casa();
    const com = b._com;
    Banco.espera = 1;
    const outro = new DatabaseSync(b.arquivo);
    outro.exec("BEGIN EXCLUSIVE");
    assert.throws(() => b.ler("dados"), { code: "EBUSY" });
    assert.throws(() => b.gravar("dados", {}), { code: "EBUSY" });
    assert.throws(() => b.conferir(), { code: "EBUSY" });
    outro.close();
    assert.equal(b.ruim, "");
    const volta = encher(b);
    assert.throws(() => b.gravar("dados", { ...grande, mais: "y".repeat(90000) }), { code: "ENOSPC", syscall: "sqlite" });
    volta();
    assert.deepEqual([b.ler("dados"), b.conferir()], [grande, ""], "a gravação que não coube voltou inteira");
    b._com = (arq, fazer) => com.call(b, arq, (c) => (c.exec("PRAGMA query_only=1"), fazer(c)));
    assert.throws(() => b.gravar("dados", { rev: 3 }), { code: "EROFS" });
    b._com = () => { throw Object.assign(new Error("disk I/O error"), { code: "EIO" }); };
    assert.throws(() => b.gravar("dados", { rev: 3 }), { code: "EIO" });
    assert.equal(b.ruim, "");
  });
});

describe("a cópia do dia e o Baixar banco", () => {
  it("uma cópia por dia, inteira; o relógio que voltou também conta; a boa nunca dá lugar a uma ruim", () => {
    const b = banco(pasta());
    b.gravar("dados", { rev: 1, itens: [{ id: "a" }] });
    assert.equal(b.copiaDoDia(), true);
    b.gravar("dados", { rev: 2 });
    assert.equal(b.copiaDoDia(), false, "a de hoje já está feita");
    assert.deepEqual(b.copiaBoa().dados, { rev: 1, itens: [{ id: "a" }] });
    for (const dias of [-2, 2]) {
      const em = new Date(Date.now() + dias * 86400000);
      fs.utimesSync(b.copia, em, em);
      assert.equal(b.copiaBoa().em, em.toISOString());
      assert.equal(b.copiaDoDia(), true);
    }
    assert.deepEqual([b.copiaBoa().dados, tem(b.pasta)], [{ rev: 2 }, ["casa-copia.db", "casa.db"]]);
    if (process.platform !== "win32") assert.equal(fs.statSync(b.copia).mode & 0o777, 0o600);
    muda(b.arquivo, "UPDATE geral SET dados = '{'");
    assert.throws(() => b.copiaDoDia(0), Estragou);
    assert.deepEqual(b.copiaBoa().dados, { rev: 2 });
    fs.writeFileSync(b.copia, "não é um banco");
    assert.equal(b.copiaBoa(), null);
    const so = banco(pasta());
    so.gravar("uso", {});
    so.copiaDoDia();
    assert.equal(so.copiaBoa(), null, "sem o documento principal");
  });

  it("sem espaço para a cópia, a de antes fica", () => {
    const b = banco(pasta());
    b.gravar("dados", { rev: 1 });
    b.copiaDoDia();
    b._copiar = (novo) => { fs.writeFileSync(novo, "metade"); throw erro("ENOSPC"); };
    assert.throws(() => b.copiaDoDia(0), { code: "ENOSPC" });
    assert.deepEqual([b.copiaBoa().dados, tem(b.pasta)], [{ rev: 1 }, ["casa-copia.db", "casa.db"]]);
  });

  it("baixar: uma cópia inteira, ou só o que o filtro deixou, e nada do resto fica nela", () => {
    const d = pasta();
    const b = banco(d);
    b.gravar("dados", { senha: "segredo-da-ana", itens: [{ id: "a", nome: "Pão", preco: 120 }, { id: "b", nome: "só da Carla" }] });
    b.gravar("uso", { ultimas: [1] });
    const abre = (bytes, sql) => {
      const f = path.join(pasta(), "baixado.db");
      fs.writeFileSync(f, bytes);
      return direto(f, sql);
    };
    assert.deepEqual(abre(b.baixar(), "SELECT nome, preco, caro FROM v_itens"), [{ nome: "Pão", preco: 120, caro: 1 }, { nome: "só da Carla", preco: null, caro: 0 }]);
    const bytes = b.baixar((doc, { senha, ...x }) => (doc === "uso" ? null : { ...x, itens: x.itens.filter((i) => i.id === "a") }));
    assert.deepEqual(abre(bytes, "SELECT nome FROM v_itens"), [{ nome: "Pão" }]);
    assert.deepEqual(abre(bytes, "SELECT doc FROM docs"), [{ doc: "dados" }]);
    assert.ok(!bytes.includes("segredo-da-ana") && !bytes.includes("só da Carla"));
    assert.ok(b.baixar().includes("segredo-da-ana"));
    assert.deepEqual(tem(d), ["casa.db"]);
    b._criar = () => { throw erro("ENOSPC"); };
    assert.throws(() => b.baixar((_, x) => x), { code: "ENOSPC" });
    assert.deepEqual(b.ler("uso"), { ultimas: [1] });
  });

  it("o resto de um Baixar banco ou de uma cópia que a falta de luz cortou sai ao abrir", () => {
    const b = banco(pasta());
    b.gravar("dados", { rev: 1 });
    for (const f of ["casa-baixar.db", "casa-copia.db.montando", "casa.db.montando", "casa.db.montando-journal"]) fs.writeFileSync(path.join(b.pasta, f), "x");
    banco(b.pasta).ler("dados");
    assert.deepEqual(tem(b.pasta), ["casa.db"]);
  });
});

describe("as visões e a versão do app", () => {
  it("abrem em outro programa e batem com os dados", () => {
    const b = banco(pasta());
    b.gravar("dados", DE_TUDO);
    b.gravar("historico", { dias: { "2026-12-26": { n: 2 }, "2026-12-27": { n: 5 } } });
    assert.deepEqual(direto(b.arquivo, "SELECT * FROM v_dias"), [{ dia: "2026-12-26", folhas: 2 }, { dia: "2026-12-27", folhas: 5 }]);
    const linhas = direto(b.arquivo, "SELECT * FROM v_itens WHERE nome IS NOT NULL");
    assert.deepEqual(linhas.map((l) => l.nome), DE_TUDO.itens.filter((x) => x && x.nome).map((x) => x.nome));
    assert.equal(linhas[0].preco, DE_TUDO.itens[0].preco);
  });

  it("outra versão do app: as visões são refeitas, e a tabela que falta entra", () => {
    const b = banco(pasta());
    b.gravar("dados", { rev: 1, festas: [{ id: "f1", nome: "Natal" }] });
    const docs = { ...DOCS, dados: { ...DOCS.dados, listas: { ...DOCS.dados.listas, festas: "festas" } } };
    const visoes = { v_festas: colunas("festas", [["nome", "$.nome"]]) };
    const novo = banco(b.pasta, { docs, visoes, versao: "2.0.0" });
    const d = novo.ler("dados");
    assert.deepEqual(d.festas, [{ id: "f1", nome: "Natal" }]);
    novo.gravar("dados", d);
    assert.deepEqual(direto(b.arquivo, "SELECT * FROM v_festas"), [{ nome: "Natal" }]);
    assert.deepEqual(direto(b.arquivo, "SELECT name FROM sqlite_master WHERE type = 'view'"), [{ name: "v_festas" }]);
    assert.deepEqual(direto(b.arquivo, "SELECT valor FROM meta WHERE chave = 'versao'"), [{ valor: "2.0.0" }]);
    assert.deepEqual([novo.ler("dados"), novo.conferir()], [d, ""]);
  });

  it("sem espaço para trocar as visões, ler funciona, e elas entram quando der", () => {
    const b = banco(pasta());
    b.gravar("dados", { rev: 1 });
    const novo = banco(b.pasta, { visoes: { v_itens: colunas("itens", [["texto", "$.t"]]) }, versao: "2.0.0" });
    const volta = encher(novo);
    const junto = novo._junto;
    novo._junto = () => { throw erro("ENOSPC"); };
    assert.deepEqual(novo.ler("dados"), { rev: 1 });
    assert.match(novo.disse[0], /as visões ficam para depois/);
    assert.throws(() => novo.gravar("dados", { rev: 2 }), { code: "ENOSPC" });
    assert.equal(novo.ruim, "");
    novo._junto = junto;
    volta();
    novo.gravar("dados", { rev: 2 });
    assert.deepEqual(direto(b.arquivo, "SELECT sql LIKE '%texto%' AS sim FROM sqlite_master WHERE type = 'view'"), [{ sim: 1 }]);
  });
});

describe("a falta de luz em qualquer ponto", () => {
  // o programa morre de verdade antes do passo N (um pedido ao sistema ou ao SQLite), e o app abre de novo: nada pode faltar
  const PROGRAMA = `
    import fs from "node:fs";
    import { Banco } from ${JSON.stringify(BANCO_JS.href)};
    const [pasta, oQue, ate] = process.argv.slice(2);
    let n = 0;
    const passo = () => { if (++n === Number(ate)) process.kill(process.pid, "SIGKILL"); };
    for (const k of ["openSync", "fsyncSync", "closeSync", "renameSync", "rmSync", "mkdirSync", "copyFileSync", "writeFileSync", "chmodSync"]) { const f = fs[k]; fs[k] = (...a) => (passo(), f(...a)); }
    const { DatabaseSync, StatementSync } = process.getBuiltinModule("node:sqlite");
    for (const [c, k] of [[DatabaseSync, "exec"], [StatementSync, "run"]]) { const f = c.prototype[k]; c.prototype[k] = function (...a) { passo(); return f.apply(this, a); }; }
    const log = { info() {}, warn() {}, error() {} };
    const b = new Banco({ pasta, app: "casa", docs: ${JSON.stringify(DOCS)}, versao: "1", log });
    const mil = (v) => ({ v, itens: Array.from({ length: 12 }, (_, i) => ({ id: "i" + i, v })) });
    if (oQue === "passar") b.ler("dados");
    if (oQue === "gravar") b.gravar("dados", mil(2));
    if (oQue === "repor") b.repor("dados", mil(2));
    if (oQue === "copiar") b.copiaDoDia(0);
    console.log("passos:" + n);
  `;
  const mil = (v) => ({ v, itens: Array.from({ length: 12 }, (_, i) => ({ id: "i" + i, v })) });
  const USO = { ultimas: ["um", "dois"] };
  const CASOS = {
    passar: (d) => (poe(d, "casa.json", mil(1)), poe(d, "uso.json", USO)),
    gravar: (d) => { const b = banco(d); b.gravar("dados", mil(1)); b.gravar("uso", USO); },
    repor: (d) => { const b = banco(d); b.gravar("dados", mil(1)); b.gravar("uso", USO); b.gravar("historico", { dias: { a: {} } }); muda(b.arquivo, "UPDATE dias SET dados = '{'"); },
    copiar: (d) => { const b = banco(d); b.gravar("dados", mil(1)); b.gravar("uso", USO); b.copiaDoDia(); },
  };
  for (const [oQue, prepara] of Object.entries(CASOS))
    it(`${oQue}: o app abre de novo com tudo, o de antes ou o de depois, nunca metade`, { timeout: 240000 }, async () => {
      const raiz = pasta(`queda-${oQue}-`);
      const prog = path.join(raiz, "prog.mjs");
      fs.writeFileSync(prog, PROGRAMA);
      const roda = (n) =>
        new Promise((ok, nao) => {
          const d = path.join(raiz, String(n));
          fs.mkdirSync(d);
          prepara(d);
          const p = spawn(process.execPath, [prog, d, oQue, String(n)], { stdio: ["ignore", "pipe", "pipe"] });
          let saida = "";
          for (const s of [p.stdout, p.stderr]) s.on("data", (x) => (saida += x));
          p.once("error", nao);
          p.once("close", () => ok({ n, d, saida }));
        });
      const { saida } = await roda(0);
      const passos = Number(/passos:(\d+)/.exec(saida)?.[1]);
      assert.ok(passos > 15, saida);
      for (let i = 1; i <= passos; i += 8) {
        for (const { n, d, saida: s } of await Promise.all(Array.from({ length: Math.min(8, passos - i + 1) }, (_, k) => roda(i + k)))) {
          assert.equal(s, "", `morreu no passo ${n}`);
          const b = banco(d);
          const dados = b.ler("dados");
          assert.ok([JSON.stringify(mil(1)), JSON.stringify(mil(2))].includes(JSON.stringify(dados)), `passo ${n}: ${JSON.stringify(dados)}`);
          assert.deepEqual(b.ler("uso"), USO, `passo ${n}`);
          if (oQue === "repor" && b.conferir()) b.repor("dados", dados); // o ruim continuava no lugar
          assert.deepEqual([b.conferir(), b.ler("uso")], ["", USO], `passo ${n}`);
          if (oQue === "copiar") assert.deepEqual(b.copiaBoa().dados, mil(1), `passo ${n}`);
          if (oQue === "passar") assert.deepEqual(tem(d), ["antes-do-sqlite", "casa.db"], `passo ${n}`);
          b.gravar("dados", mil(3));
          assert.deepEqual(banco(d).ler("dados"), mil(3));
        }
      }
    });
});
