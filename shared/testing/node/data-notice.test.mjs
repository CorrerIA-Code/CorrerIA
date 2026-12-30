// O arquivo dos dados que não abre e a gravação que falha: o app volta sozinho à última versão boa e diz a que dia voltou; sem nenhuma, nada é
// gravado por cima; com o disco cheio, a tela diz até a gravação voltar. Antes, a casa via os dados de ontem (ou nenhum) sem saber por quê, e o que
// se escrevia com o disco cheio parecia guardado e sumia ao reiniciar. O mesmo arquivo nos três.
import { describe, it, mock, afterEach } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { APP_NAME } from "./_source.mjs";
import os from "node:os";
import path from "node:path";
import { EventEmitter } from "node:events";
import { newPage, textOf, buttonsOf } from "./_page.mjs";

newPage(); // o Lit procura o document quando carrega
await import("../frontend/src/shared/site-apps.js"); // o appsDoSite.casa: a página do app sempre o tem
const name = APP_NAME;
const { Store } = await import("../rootfs/app/data/store.js");
// no app que já guarda no banco SQLite (data/tables.js), os dados estão nele; nos outros, no arquivo
const { appDatabase = null } = fs.existsSync(new URL("../rootfs/app/data/tables.js", import.meta.url)) ? await import("../rootfs/app/data/tables.js") : {};
const { NoticeData, DID_NOT_OPEN, TRY_AGAIN, noDisco, whenItWas, remove } = await import("../rootfs/app/shared/data-notice.js");
const { html } = await import("../frontend/vendor/lit-all.min.js");
const { NoticeDataMixin, noticeDataStyles, dayAndTime } = await import("../frontend/src/shared/data-notice.js");

const writesText = fs.writeFileSync;
const backup = fs.copyFileSync;
const move = fs.renameSync;
const folders = [];
afterEach(() => {
  Object.assign(fs, { writeFileSync: writesText, copyFileSync: backup, renameSync: move });
  mock.timers.reset();
  for (const d of folders.splice(0)) fs.rmSync(d, { recursive: true, force: true });
});

const folder = () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), `${name}-dados-`));
  folders.push(d);
  return d;
};
const log = () => {
  const rows = [];
  return { linhas: rows, info: (m) => rows.push(["info", m]), warn: (m) => rows.push(["warn", m]), error: (m) => rows.push(["error", m]), debug() {}, de: (t) => rows.filter((l) => l[0] === t).map((l) => l[1]) };
};
const FILE_PATH = `${name}.json`;
/** As opções do app, onde cada um as guarda, para pôr uma marca nos dados (a cor do app). */
const options = (s) => (name === "resolvia" ? s.data.prefs.app : s.data.app);
/** O texto de uma casa boa, com a cor dada. */
const home = (color) => {
  const d = folder();
  const s = new Store(d, log());
  options(s).accent = color;
  s.flush({ version: false });
  return JSON.stringify(stored(d));
};
const stored = (d) => (appDatabase ? appDatabase(d, log()).ler("dados") : JSON.parse(fs.readFileSync(path.join(d, FILE_PATH), "utf8")));
/** Onde os dados desta pasta estão agora. */
const where = (d) => [`${name}.db`, FILE_PATH].map((f) => path.join(d, f)).find((f) => fs.existsSync(f));
const colorOf = (raw) => (name === "resolvia" ? raw.prefs.app : raw.app).accent;
const bad = (d) => fs.readdirSync(d).filter((f) => f.startsWith(`${FILE_PATH}.ilegivel-`) || f.startsWith(`${name}.db.ruim-`));
/** Uma casa com o arquivo cortado ao meio e as versões {nome: texto}. */
const spoiled = (versions = {}) => {
  const d = folder();
  fs.writeFileSync(path.join(d, FILE_PATH), '{"cortado": [1, 2');
  fs.mkdirSync(path.join(d, "versoes"));
  for (const [v, text] of Object.entries(versions)) fs.writeFileSync(path.join(d, "versoes", `${name}-${v}.json`), text);
  return d;
};
/** Uma tela aberta: o websocket dela, com o que ouviu. */
class Screen extends EventEmitter {
  ouviu = [];
  send(text) {
    this.ouviu.push(JSON.parse(text));
  }
}
const enters = (s) => {
  const t = new Screen();
  s.arquivo.avisar(t);
  return t;
};
const full = () => {
  throw Object.assign(new Error("ENOSPC: no space left on device, write"), { code: "ENOSPC" });
};
/** O disco enche: gravar os dados falha, até o que isto devolve ser chamado. */
const fill = (s, make = full) => {
  fs.writeFileSync = (f, ...r) => (String(f).endsWith(".tmp") || String(f).includes("versoes") ? make() : writesText(f, ...r));
  if (s.banco) s.banco._together = make;
  return () => {
    fs.writeFileSync = writesText;
    if (s.banco) delete s.banco._together;
  };
};

describe("o arquivo dos dados que não abre", () => {
  it("volta à última versão boa, guarda o ruim ao lado e diz a que dia voltou, também depois de reiniciar", () => {
    const d = spoiled({ "20261221-100000-auto": home("azul"), "20261222-221000-auto": home("verde"), "20261222-222000-auto": "{ cortada também" });
    const logger = log();
    const s = new Store(d, logger);
    assert.equal(options(s).accent, "verde");
    assert.equal(colorOf(stored(d)), "verde", "já no lugar do arquivo ruim");
    assert.equal(bad(d).length, 1);
    assert.equal(fs.readFileSync(path.join(d, bad(d)[0]), "utf8"), '{"cortado": [1, 2', "inteiro");
    assert.match(logger.de("warn")[0], new RegExp(`^Não consegui ler .*${name}\\.json: .*Ele ficou guardado em ${name}\\.json\\.ilegivel-\\d{8}-\\d{6}\\. Abri a versão anterior ${name}-20261222-221000-auto\\.json\\.$`));
    const at = new Date(2026, 11, 22, 22, 10).toISOString();
    assert.deepEqual(enters(s).ouviu, [{ type: "dados", voltou: at, nao_abriu: false, falha: "" }]);
    assert.doesNotThrow(() => s.arquivo.conferir(), "o Criar backup guarda a casa que voltou");
    // reiniciou: o recado continua, até alguém tocar em Entendi
    const log2 = log();
    const s2 = new Store(d, log2);
    assert.deepEqual(log2.linhas, []);
    const ana = enters(s2);
    const beto = enters(s2);
    assert.equal(ana.ouviu[0].voltou, at);
    s2.arquivo.entendi();
    assert.deepEqual([ana.ouviu.at(-1).voltou, beto.ouviu.at(-1).voltou], ["", ""], "sai de todas as telas");
    assert.deepEqual(enters(new Store(d, log())).ouviu, [], "e não volta");
  });

  it("sem nenhuma versão boa, nada é gravado por cima até alguém restaurar ou importar", () => {
    const d = spoiled({ "20261222-222000-auto": "{ cortada", "20261222-223000-auto": "null" });
    const logger = log();
    const s = new Store(d, logger);
    assert.match(logger.de("warn")[0], /Nenhuma versão anterior abre: nada é gravado por cima até restaurar um backup, importar ou começar do zero\.$/);
    const ana = enters(s);
    assert.deepEqual(ana.ouviu, [{ type: "dados", voltou: "", nao_abriu: true, falha: "" }]);
    options(s).accent = "rosa";
    s.flush();
    assert.equal(s.timer, null, "nem tenta de novo");
    assert.equal(s.version("teste", true), null, "nem vira versão");
    assert.equal(fs.readFileSync(path.join(d, FILE_PATH), "utf8"), '{"cortado": [1, 2');
    assert.deepEqual(fs.readdirSync(d).sort(), [FILE_PATH, "versoes"].sort());
    assert.throws(() => s.arquivo.conferir(), { code: "nao_abriu", message: DID_NOT_OPEN });
    s.replaceAll(JSON.parse(home("menta")), "antes-de-restaurar");
    assert.equal(colorOf(stored(d)), "menta");
    assert.equal(bad(d).length, 1, "e o ruim continua guardado");
    assert.deepEqual(ana.ouviu.at(-1), { type: "dados", voltou: "", nao_abriu: false, falha: "" });
    assert.doesNotThrow(() => s.arquivo.conferir());
    assert.deepEqual(enters(new Store(d, log())).ouviu, []);
  });

  it("um arquivo que não é o do app não abre; a casa sem arquivo é uma casa nova, sem recado", () => {
    for (const text of ["null", "42", "[1, 2]", ""]) {
      const d = folder();
      fs.writeFileSync(path.join(d, FILE_PATH), text);
      assert.equal(new Store(d, log()).arquivo.naoAbriu, true, text || "vazio");
    }
    assert.deepEqual(enters(new Store(folder(), log())).ouviu, []);
  });

  it("restaurar outra versão tira o recado; a tela que fechou não ouve mais", () => {
    const s = new Store(spoiled({ "20261222-221000-auto": home("verde") }), log());
    const ana = enters(s);
    const beto = enters(s);
    beto.emit("close");
    s.replaceAll(JSON.parse(home("azul")), "antes-de-restaurar");
    assert.equal(ana.ouviu.at(-1).voltou, "");
    assert.equal(beto.ouviu.length, 1);
  });

  it("sem conseguir copiar o arquivo ruim, move; sem conseguir mover, nada é gravado por cima, e tenta de novo", () => {
    const noCopy = () => {
      throw Object.assign(new Error("sem permissão"), { code: "EACCES" });
    };
    const good = home("verde");
    fs.copyFileSync = noCopy;
    const d = spoiled({ "20261222-221000-auto": good });
    assert.equal(colorOf((new Store(d, log()), stored(d))), "verde");
    assert.equal(bad(d).length, 1, "movido");
    // dois no mesmo segundo: o segundo ganha um número
    fs.writeFileSync(where(d), "{ de novo");
    new Store(d, log());
    assert.equal(bad(d).length, 2);

    mock.timers.enable({ apis: ["setTimeout"] });
    const stuck = spoiled({ "20261222-221000-auto": good });
    fs.renameSync = (a, b) => (String(a).endsWith(FILE_PATH) ? noCopy() : move(a, b));
    const logger = log();
    const s = new Store(stuck, logger);
    assert.match(logger.de("warn")[0], /Não deu para guardar uma cópia dele: nada é salvo por cima\. Abri a versão anterior /);
    assert.match(logger.de("error")[0], /^Não consegui salvar .*: o arquivo que não abre ainda não foi guardado\. Tento de novo a cada 30 segundos\.$/);
    assert.equal(enters(s).ouviu[0].falha, "erro");
    assert.equal(fs.readFileSync(path.join(stuck, FILE_PATH), "utf8"), '{"cortado": [1, 2');
    Object.assign(fs, { copyFileSync: backup, renameSync: move });
    mock.timers.tick(TRY_AGAIN);
    assert.equal(colorOf(stored(stuck)), "verde");
    assert.equal(bad(stuck).length, 1);
  });

  it("sem conseguir gravar o recado ele vale até reiniciar; um recado que não abre não diz nada", () => {
    const d = spoiled({ "20261222-221000-auto": home("verde") });
    fs.mkdirSync(path.join(d, "voltou.json"));
    const s = new Store(d, log());
    assert.ok(enters(s).ouviu[0].voltou);
    assert.doesNotThrow(() => s.arquivo.entendi());
    const other = folder();
    fs.writeFileSync(path.join(other, "voltou.json"), '{"em": "ontem"}');
    assert.equal(new NoticeData(path.join(other, FILE_PATH), log()).voltou, "");
  });

  it("quando foi: pelo nome da versão, com ou sem os milésimos; outro nome, nada", () => {
    assert.equal(whenItWas(`${name}-20261222-221005-auto.json`), new Date(2026, 11, 22, 22, 10, 5).toISOString());
    assert.equal(whenItWas(`${name}-20261222-221005123-antes-de-apagar.json`), new Date(2026, 11, 22, 22, 10, 5, 123).toISOString());
    assert.equal(whenItWas("outra-coisa.json"), "");
    assert.equal(whenItWas(), "");
    // uma versão com outro nome: o recado diz a hora de agora
    const a = new NoticeData(path.join(spoiled(), FILE_PATH), log());
    assert.equal(a.broke("cortado", { name: "de-outro-jeito.json" }), true);
    assert.ok(Date.now() - Date.parse(a.voltou) < 5000);
  });
});

describe("o disco cheio", () => {
  it("a tela diz, as versões boas ficam, e em 30 segundos o app tenta de novo sozinho", () => {
    mock.timers.enable({ apis: ["setTimeout"] });
    const d = folder();
    const logger = log();
    const s = new Store(d, logger);
    s.flush();
    const ana = enters(s);
    const emptyOut = fill(s);
    options(s).accent = "verde";
    s.save();
    mock.timers.tick(600);
    assert.deepEqual(ana.ouviu, [{ type: "dados", voltou: "", nao_abriu: false, falha: "cheio" }]);
    assert.equal(enters(s).ouviu[0].falha, "cheio", "e a quem abre agora");
    assert.match(logger.de("error")[0], /^Não consegui salvar .*: ENOSPC.*Tento de novo a cada 30 segundos\.$/);
    assert.notEqual(colorOf(stored(d)), "verde");
    const versions = () => (fs.existsSync(path.join(d, "versoes")) ? fs.readdirSync(path.join(d, "versoes")).length : 0);
    const before = versions();
    s.lastVersion = 0;
    mock.timers.tick(TRY_AGAIN * 3);
    assert.equal(versions(), before, "tentar de novo não tira uma versão boa");
    assert.equal(ana.ouviu.length, 1, "dito uma vez");
    assert.equal(logger.de("error").length, 1);
    emptyOut(); // apagaram backups antigos
    mock.timers.tick(TRY_AGAIN);
    assert.equal(colorOf(stored(d)), "verde", "nada do que mudou se perdeu");
    assert.equal(ana.ouviu.at(-1).falha, "");
    assert.match(logger.de("info").at(-1), /: a gravação voltou\.$/);
    assert.equal(s.timer, null);
  });

  it("outro erro ao gravar tem a frase dele; a versão cortada no meio não fica no lugar de uma boa", () => {
    const d = folder();
    const s = new Store(d, log());
    s.flush();
    fill(s, () => {
      throw Object.assign(new Error("EIO: i/o error"), { code: "EIO" });
    });
    s.flush();
    clearTimeout(s.timer);
    assert.equal(enters(s).ouviu[0].falha, "erro");
    // a versão é uma cópia do arquivo ou, com o banco, o texto dele
    fs.copyFileSync = fs.writeFileSync = (a, b) => {
      writesText(appDatabase ? a : b, "metade");
      full();
    };
    assert.equal(s.version("antes-de-importar", true), null);
    const vdir = path.join(d, "versoes");
    assert.deepEqual((fs.existsSync(vdir) ? fs.readdirSync(vdir) : []).filter((f) => f.includes("antes-de-importar")), []);
  });

  it("tirar: o que não dá para apagar fica, sem erro", () => {
    const d = folder();
    assert.doesNotThrow(() => remove(path.join(d, "não existe")));
    assert.doesNotThrow(() => remove(d));
    assert.ok(fs.existsSync(d));
  });
});

describe("o que a tela conta", () => {
  class Base {
    pedidos = [];
    avisos = [];
    desenhos = 0;
    api = { dadosEntendi: async () => this.pedidos.push("entendi") };
    requestUpdate() {
      this.desenhos++;
    }
    _secHead(ic, title, text) {
      return html`<h2>${title}</h2><p>${text}</p>`;
    }
    _openBackups() {
      this.pedidos.push("backups");
    }
    _openVersions() {
      this.pedidos.push("versões");
    }
    _showToast(t) {
      this.avisos.push(t);
    }
  }
  const screen = (d) => {
    const t = new (NoticeDataMixin(Base))();
    if (d) t._dataChanged(d);
    return t;
  };
  const plays = (v) => buttonsOf(v, "click").forEach((b) => b.fn());

  it("sem nada a contar: nem faixa, nem cartão, nem desenho à toa", () => {
    const t = screen();
    t._dataChanged(null);
    assert.equal(t.desenhos, 0);
    assert.deepEqual([textOf(t._dataRange()), textOf(t._cardData()), textOf(t._cardData(true)), t._dataFailedToOpen()], ["", "", "", false]);
    t._dataChanged({ voltou: "", nao_abriu: false, falha: "cheio" });
    t._dataChanged(null);
    assert.equal(t.desenhos, 2, "o recado saiu com a conexão nova");
    assert.equal(textOf(t._dataRange()), "");
  });

  it("a faixa: o disco cheio, outro erro e os dados que não abriram", () => {
    const band = (d) => textOf(screen(d)._dataRange());
    assert.equal(band({ falha: "cheio" }), "O disco do Home Assistant está cheio: o que você mudar agora não fica guardado. Apague backups antigos em Configurações › Sistema › Backups.");
    assert.equal(band({ falha: "erro" }), "Não consegui guardar o que mudou. Tento de novo sozinho.");
    assert.equal(band({ nao_abriu: true, falha: "" }), "O que você mudar agora não fica guardado: os dados não abriram.");
    assert.equal(band({ voltou: new Date().toISOString() }), "", "voltou sozinho: só o cartão");
  });

  it("o cartão de quem voltou: a que dia, Entendi e Ver versões", async () => {
    const t = screen({ voltou: new Date(2026, 11, 22, 22, 10).toISOString(), nao_abriu: false, falha: "" });
    assert.equal(textOf(t._cardData()), "Os dados não abriram O arquivo dos dados estragou. Voltei à versão de 22/12/2026, 22:10. O que mudou depois dela se perdeu. Entendi Ver versões");
    assert.equal(textOf(t._cardData(true)), "", "na aba Dados, só o que desliga os botões");
    plays(t._cardData());
    assert.deepEqual(t.pedidos, ["entendi", "versões"]);
    t.api.dadosEntendi = async () => {
      throw new Error("Sem conexão");
    };
    await t._dataGotIt();
    assert.deepEqual(t.avisos, ["Sem conexão"]);
  });

  it("o cartão de quem não abriu: Ver backups no Agora e, na aba Dados, por que os botões estão desligados", () => {
    const t = screen({ voltou: "", nao_abriu: true, falha: "" });
    assert.equal(t._dataFailedToOpen(), true);
    assert.equal(textOf(t._cardData()), "Os dados não abriram Não consegui abrir os dados guardados. Nada foi apagado. Restaure um backup ou importe um arquivo. Ver backups");
    plays(t._cardData());
    assert.deepEqual(t.pedidos, ["backups"]);
    assert.equal(textOf(t._cardData(true)), "Os dados não abriram Não consegui abrir os dados guardados. Nada foi apagado. Restaure um backup ou importe um arquivo. Até lá, o Exportar e o Criar backup ficam desligados, para não guardar uma casa vazia.");
    assert.equal(dayAndTime("2026-01-05T12:00:00.000Z").length, "05/01/2026, 00:00".length);
    assert.match(noticeDataStyles, /min-height: 50px/);
  });

  it("os dados que não passaram para o banco: só na aba Dados, e o que fazer", () => {
    const t = screen({ voltou: "", nao_abriu: false, falha: "", sem_banco: true });
    assert.deepEqual([textOf(t._dataRange()), textOf(t._cardData()), t._dataFailedToOpen()], ["", "", false]);
    const sentence = (name) => `Os dados não mudaram de lugar Não consegui atualizar onde os dados ficam guardados. Nada se perdeu. Confira o espaço livre e reinicie o ${name}.`;
    assert.equal(textOf(t._cardData(true)), sentence({ resolvia: "ResolvIA", cronologia: "CronologIA", memoria: "MemorIA" }[name]));
    t._appData = () => "ResolvIA";
    assert.equal(textOf(t._cardData(true)), sentence("ResolvIA"));
    t._dataChanged({ ...t._dados, nao_abriu: true });
    assert.match(textOf(t._cardData(true)), /^Os dados não abriram /, "um cartão só");
  });

  it("quem não administra lê quem pode restaurar, sem os botões que levam às cópias", () => {
    const beto = (d) => Object.assign(screen(d), { _manages: () => false });
    const outside = beto({ voltou: "", nao_abriu: true, falha: "" });
    const sentence = "Os dados não abriram Não consegui abrir os dados guardados. Nada foi apagado. Quem administra pode restaurar uma versão.";
    assert.equal(textOf(outside._cardData()), sentence);
    assert.equal(textOf(outside._cardData(true)), `${sentence} Até lá, o Exportar e o Criar backup ficam desligados, para não guardar uma casa vazia.`);
    assert.deepEqual(buttonsOf(outside._cardData(), "click"), []);
    const cameBack = beto({ voltou: new Date(2026, 11, 22, 22, 10).toISOString(), nao_abriu: false, falha: "" });
    assert.equal(textOf(cameBack._cardData()), "Os dados não abriram O arquivo dos dados estragou. Voltei à versão de 22/12/2026, 22:10. O que mudou depois dela se perdeu. Entendi");
    plays(cameBack._cardData());
    assert.deepEqual(cameBack.pedidos, ["entendi"], "o recado, qualquer um tira");
    assert.equal(screen()._manages(), true, "sem saber quem é, sim: quem decide é o servidor");
  });
});

describe("a falta de luz logo depois de salvar", () => {
  const opens = fs.promises.open;
  afterEach(() => { fs.promises.open = opens; });

  it("o arquivo e a pasta vão para o disco, um pedido por vez, e o app não espera", async () => {
    const d = folder(), file = path.join(d, FILE_PATH), requests = [], drop = [];
    fs.promises.open = async (target, mode) => {
      if (!target.startsWith(d)) return opens(target, mode); // a gravação de um teste de antes, que não acabou de ir para o disco
      requests.push([path.relative(d, target), mode]);
      return { sync: () => new Promise((ok) => drop.push(ok)), close: async () => {} };
    };
    const disco = noDisco(file, "linux");
    for (let i = 0; i < 2; i++) {
      while (!drop[i]) await new Promise((ok) => setImmediate(ok));
      drop[i]();
    }
    await disco;
    assert.deepEqual(requests, [[FILE_PATH, "r"], ["", "r"]]);
    await noDisco(file, "win32");
    assert.equal(requests.length, 2, "no Windows dos testes, nada");
  });

  it("o que o disco recusa não vira erro", async () => {
    const d = folder();
    let closed = 0;
    fs.promises.open = async (target, mode) => {
      if (!target.startsWith(d)) return opens(target, mode);
      if (target.endsWith(FILE_PATH)) throw Object.assign(new Error("sumiu"), { code: "ENOENT" });
      return { sync: async () => { throw new Error("EINVAL"); }, close: async () => { closed++; throw new Error("EBADF"); } };
    };
    await noDisco(path.join(d, FILE_PATH), "linux");
    assert.equal(closed, 1, "a pasta fecha mesmo assim");
  });

  it("várias gravações seguidas: um pedido para a primeira e um só para as outras", async () => {
    const d = folder(), a = new NoticeData(path.join(d, FILE_PATH), log());
    for (const color of ["um", "dois", "tres"]) assert.equal(a.gravar(color), true);
    assert.equal(fs.readFileSync(a.file, "utf8"), "tres", "o arquivo já está trocado, sem esperar o disco");
    assert.ok(a.pedindo);
    await a.pedindo;
    assert.equal(a.pedindo, null);
    assert.equal(a.gravar("quatro"), true);
    await a.pedindo;
    assert.equal(fs.readFileSync(a.file, "utf8"), "quatro");
  });
});
