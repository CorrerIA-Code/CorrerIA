// O banco SQLite do app: os dados que antes ficavam em arquivos JSON no /data. Igual nos apps em Node; o database.py é
// o mesmo combinado, nos apps em Python.
//
// Cada arquivo de antes é um «documento» com nome. As listas e os mapas dele que o app indica viram tabelas (uma linha por registro,
// com o registro inteiro em JSON na coluna dados); o resto fica na tabela geral. Ler devolve o mesmo objeto que foi gravado, e gravar
// só mexe nas linhas que mudaram. As visões (v_...) abrem os campos em colunas, para o Excel e o Power BI.
//
// Na primeira abertura, os arquivos de antes passam para o banco: monta ao lado, relê, compara e só então vale. Os arquivos vão para
// antes-do-sqlite/, e o app nunca os apaga. Se algo não bate, o app continua nos arquivos e tenta de novo ao reiniciar.
//
// O arquivo abre e fecha a cada vez, sem WAL: é um arquivo só, e o backup do Home Assistant copia a pasta com o app ligado.
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

/** O node:sqlite, sem o aviso de «experimental» dele (só o dele). */
function withoutTheNotice(getItem) {
  const notify = process.emitWarning;
  process.emitWarning = (notice, kind, ...rest) => {
    if (kind !== "ExperimentalWarning" || !/sqlite/i.test(String(notice))) notify.call(process, notice, kind, ...rest);
  };
  try {
    return getItem();
  } finally {
    process.emitWarning = notify;
  }
}
const { DatabaseSync } = withoutTheNotice(() => process.getBuiltinModule("node:sqlite"));

const FORMAT = "1";
const NAME = /^[a-z][a-z0-9_]{0,40}$/;
const VIEW_MODE = /^v_[a-z0-9_]+$/;
const THEIRS = new Set(["meta", "docs", "geral"]);
const FULL = new Set(["ENOSPC", "EDQUOT"]);
// os erros do SQLite com o nome que o sistema dá aos de um arquivo; os outros são do disco (EIO)
const OF_SYSTEM = { 5: "EBUSY", 6: "EBUSY", 7: "ENOMEM", 8: "EROFS", 13: "ENOSPC", 14: "EACCES" };

/** O banco existe e não abre, ou o que está nele não é o que devia: o mesmo tipo de erro de um JSON cortado. */
export class DatabaseDamaged extends SyntaxError {
  code = "BANCO_RUIM";
}

/** O erro do SQLite como o de um arquivo: Estragou, o conteúdo não presta; com o código do sistema, o disco não deixou. */
function asFile(err) {
  if (err instanceof SyntaxError && !err.code) return new DatabaseDamaged(`o banco estragou (${err.message})`); // o JSON de uma linha
  if (err.code !== "ERR_SQLITE_ERROR") return err;
  const n = err.errcode & 255;
  if (n === 11 || n === 26 || /no such (table|column)|malformed/.test(err.message)) return new DatabaseDamaged(`o banco estragou (${err.message})`);
  return Object.assign(new Error(`o banco não respondeu (${err.message})`), { code: OF_SYSTEM[n] || "EIO", syscall: "sqlite" });
}

const thereIsNo = (o) => Object.assign(new Error(`${o} não existe`), { code: "ENOENT" });
const brand = (text) => crypto.createHash("sha256").update(text).digest("base64");
const p2 = (n) => String(n).padStart(2, "0");
/** AAAA-MM-DDTHH:MM:SS, na hora da casa. */
const homeTime = (d = new Date()) => `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}T${p2(d.getHours())}:${p2(d.getMinutes())}:${p2(d.getSeconds())}`;
const stamp = () => homeTime().replace(/[-:]/g, "").replace("T", "-");
/**
 * O nome de uma chave do topo na tabela geral. Com @ na frente é uma que virou tabela; por isso, uma de verdade que já começa com @ ganha
 * outro, e uma que o SQLite não guardaria igual vai como texto do JSON, também com @.
 */
const inGeneral = (k) => (!integer(k) ? `@${JSON.stringify(k)}` : k[0] === "@" ? `@${k}` : k);
const object = (v) => !!v && typeof v === "object" && !Array.isArray(v);
/** Um nome que o SQLite guarda e devolve igual (sem meio emoji nem o caractere zero). */
const integer = (s) => s.isWellFormed() && !s.includes("\0");
/** Faz o que dá; o que não der (uma pasta com esse nome, o Windows) fica para a próxima vez. */
const triesTo = (make) => {
  try {
    make();
  } catch {
    /* fica */
  }
};
/** O que foi escrito vai para o disco antes de seguir. */
function persist(file, mode) {
  const f = fs.openSync(file, mode);
  try {
    fs.fsyncSync(f);
  } finally {
    fs.closeSync(f);
  }
}

/**
 * O SELECT de uma visão: campos é uma lista de [nome da coluna, caminho no registro], como ["nome", "$.nome"]. Um caminho que não
 * começa com $ é uma conta do SQL.
 */
export function columns(table, fields, extra = "") {
  const chunks = fields.map(([name, c]) => `${c.startsWith("$") ? `json_extract(dados, '${c}')` : c} AS "${name}"`);
  return `SELECT ${chunks.join(", ")} FROM ${table} ${extra} ORDER BY ordem`;
}

export class Database {
  static espera = 5000; // ms, se outro programa estiver usando o banco

  /**
   * docs: {nome: {arquivo: "x.json", listas: {chave: tabela}, mapas: {chave: tabela}, principal: true, nova}}; nova(dados), só no
   * principal: é uma casa nova, em que ninguém mexeu? visoes: {v_nome: "SELECT ..."}. perdeu(texto): recebe o documento principal que
   * ficou de fora quando havia dois.
   */
  constructor({ pasta: folder, app, docs, visoes: overviews = {}, versao: version = "", log, perdeu: lost = () => {} }) {
    Object.assign(this, { pasta: folder, app, docs, visoes: overviews, versao: String(version), log, perdeu: lost });
    this.arquivo = path.join(folder, `${app}.db`);
    this.copia = path.join(folder, `${app}-copia.db`);
    this.paraBaixar = path.join(folder, `${app}-baixar.db`);
    this.antes = path.join(folder, "antes-do-sqlite");
    this.principal = Object.keys(docs).find((d) => docs[d].principal);
    this.tabelas = Object.keys(docs).flatMap((d) => Object.values(this._tables(d))).sort();
    if (new Set(this.tabelas).size !== this.tabelas.length || this.tabelas.some((t) => !NAME.test(t) || THEIRS.has(t)) || Object.keys(overviews).some((v) => !VIEW_MODE.test(v)))
      throw new Error("banco: nome de tabela ou de visão repetido ou inválido");
    this.marcas = new Map(); // o documento -> o que está no banco: {id, vez, tabelas: {tabela: Map(chave -> [ordem, marca])}}
    this.aoRefazer = []; // chamados quando o banco nasce de novo: quem tem o seu na memória, mais novo do que o da cópia do dia, grava
    this.falhou = ""; // os dados não passaram para o banco: "cheio" (o disco) ou "erro"; o app segue nos arquivos de antes
    this.olhou = false; // o banco já foi olhado desde que o app ligou
    this.semDesenho = false; // faltou pôr as tabelas e as visões desta versão
    this.ruim = ""; // o que há de errado com o banco: até ser refeito, ele não recebe mais nada
  }

  /** {chave do topo: tabela}, as listas e os mapas juntos. */
  _tables(doc) {
    return { ...this.docs[doc].listas, ...this.docs[doc].mapas };
  }

  // ---------------------------------------------------------------- abrir

  /** Uma ligação só para esta operação. O mode=rw nunca cria: um arquivo que sumiu dá erro, e não um banco vazio no lugar. */
  _with(file, make) {
    let c = null;
    try {
      const where = pathToFileURL(file);
      where.searchParams.set("mode", "rw");
      c = new DatabaseSync(where);
      // temp_store: o que o SQLite junta para ordenar fica na memória (a proteção do app não o deixa usar outra pasta)
      c.exec(`PRAGMA busy_timeout=${Database.espera}; PRAGMA synchronous=FULL; PRAGMA temp_store=MEMORY`);
      return make(c);
    } catch (err) {
      throw asFile(err);
    } finally {
      if (c) c.close();
    }
  }

  /** Tudo ou nada. */
  _together(c, make) {
    c.exec("BEGIN IMMEDIATE");
    try {
      const r = make();
      c.exec("COMMIT");
      return r;
    } catch (err) {
      triesTo(() => c.exec("ROLLBACK")); // às vezes o SQLite já desfez
      throw err;
    }
  }

  /** Um arquivo vazio, que só o app lê. */
  _empty(file) {
    fs.closeSync(fs.openSync(file, "wx", 0o600));
  }

  /** Um banco vazio neste caminho, com as tabelas e as visões. */
  _create(file) {
    this._empty(file);
    this._with(file, (c) => {
      c.exec("PRAGMA journal_mode=DELETE");
      this._together(c, () => {
        c.exec(`CREATE TABLE meta (chave TEXT PRIMARY KEY, valor TEXT NOT NULL) WITHOUT ROWID;
          CREATE TABLE docs (doc TEXT PRIMARY KEY, gravado_em TEXT NOT NULL, vez INTEGER NOT NULL) WITHOUT ROWID;
          CREATE TABLE geral (doc TEXT NOT NULL, chave TEXT NOT NULL, ordem INTEGER NOT NULL, dados TEXT NOT NULL, PRIMARY KEY (doc, chave)) WITHOUT ROWID`);
        this._meta(c, { formato: FORMAT, app: this.app, id: crypto.randomBytes(8).toString("hex"), criado_em: homeTime() });
      });
      this._drawing(c);
    });
  }

  _meta(c, values) {
    const p = c.prepare("INSERT OR REPLACE INTO meta VALUES (?, ?)");
    for (const [k, v] of Object.entries(values)) p.run(k, v);
  }

  /** O que o banco diz dele mesmo. Um formato que este app não conhece (o de uma versão mais nova) não se lê nem se muda. */
  _dele(c) {
    const m = Object.fromEntries(c.prepare("SELECT chave, valor FROM meta").all().map((r) => [r.chave, r.valor]));
    if (m.formato !== FORMAT) throw new DatabaseDamaged(`o banco é do formato ${m.formato}, e este módulo lê o ${FORMAT}`);
    return m;
  }

  /** As tabelas que faltam e as visões, quando esta versão do app tem outras. */
  _drawing(c) {
    const m = this._dele(c);
    const wants = brand(JSON.stringify([this.tabelas, Object.entries(this.visoes)]));
    if (m.visoes === wants && m.versao === this.versao) return;
    this._together(c, () => {
      for (const t of this.tabelas) c.exec(`CREATE TABLE IF NOT EXISTS ${t} (id TEXT PRIMARY KEY, ordem INTEGER NOT NULL, dados TEXT NOT NULL)`);
      for (const { name } of c.prepare("SELECT name FROM sqlite_master WHERE type = 'view' AND name LIKE 'v\\_%' ESCAPE '\\'").all()) c.exec(`DROP VIEW "${name}"`);
      for (const [v, sql] of Object.entries(this.visoes)) c.exec(`CREATE VIEW ${v} AS ${sql}`);
      this._meta(c, { visoes: wants, versao: this.versao });
    });
  }

  /** fazer(novo) monta um banco no .montando; pronto e no disco, ele toma o lugar do de agora. Deu erro: nada muda. */
  _buildBeside(make, to = this.arquivo) {
    const newItem = `${to}.montando`;
    try {
      this._remove(newItem);
      make(newItem);
      persist(newItem, "r+");
      fs.rmSync(`${to}-journal`, { force: true }); // o que sobrou de um banco que não está mais ali não pode mexer no novo
      fs.renameSync(newItem, to);
    } catch (err) {
      triesTo(() => this._remove(newItem));
      throw err;
    }
    this._persistFolder(path.dirname(to));
  }

  _remove(file) {
    for (const a of [file, `${file}-journal`]) fs.rmSync(a, { force: true });
  }

  /** A troca de nome gravada no disco: sem isto, faltar luz logo depois pode desfazê-la. O Windows não abre uma pasta assim. */
  _persistFolder(folder) {
    triesTo(() => persist(folder, "r"));
  }

  // ---------------------------------------------------------------- os arquivos de antes

  _old(doc) {
    return path.join(this.pasta, this.docs[doc].arquivo);
  }

  _olds() {
    return Object.keys(this.docs).filter((d) => fs.existsSync(this._old(d)));
  }

  /** {d, sha}: o que está no arquivo de antes e a conta dos bytes dele. */
  _openOld(doc) {
    const bytes = fs.readFileSync(this._old(doc));
    const d = JSON.parse(bytes.toString("utf8"));
    if (!object(d)) throw new SyntaxError(`o ${this.docs[doc].arquivo} não tem os dados do módulo`);
    return { d, sha: crypto.createHash("sha256").update(bytes).digest("hex") };
  }

  /** O arquivo de antes, quando ainda é ele que vale. Um secundário que não abre sai do caminho, inteiro, e aquele começa do vazio. */
  _readOld(doc) {
    try {
      return this._openOld(doc).d;
    } catch (err) {
      if (doc === this.principal || err.code) throw err;
      this._bad(doc, err);
      this._storeOld(doc);
      throw thereIsNo(doc);
    }
  }

  _bad(doc, err) {
    this.log.warn(`Banco: o ${this.docs[doc].arquivo} não abriu (${err.message}) e fica guardado como está, em antes-do-sqlite.`);
  }

  _writeOld(doc, d) {
    const file = this._old(doc);
    const tmp = `${file}.tmp`;
    fs.mkdirSync(this.pasta, { recursive: true });
    try {
      fs.writeFileSync(tmp, JSON.stringify(d), { mode: 0o600 });
      persist(tmp, "r+");
      fs.renameSync(tmp, file);
    } catch (err) {
      triesTo(() => fs.rmSync(tmp, { force: true }));
      throw err;
    }
    this._persistFolder(this.pasta);
  }

  /** O arquivo de antes vai para antes-do-sqlite/, com a data no nome quando já há um lá. */
  _storeOld(doc) {
    fs.renameSync(this._old(doc), this._placeInBefore(doc));
    this._persistFolder(this.antes);
  }

  _placeInBefore(doc) {
    fs.mkdirSync(this.antes, { recursive: true });
    const { name, ext } = path.parse(this.docs[doc].arquivo);
    let to = path.join(this.antes, name + ext);
    for (let n = 1; fs.existsSync(to); n++) to = path.join(this.antes, `${name}-${stamp()}${n > 1 ? `-${n}` : ""}${ext}`);
    return to;
  }

  /** O banco já vale; o arquivo que não sair do lugar agora sai na próxima abertura. */
  _removeFromThere(docs) {
    try {
      for (const doc of docs) this._storeOld(doc);
    } catch (err) {
      this._stayed(err);
    }
  }

  _stayed(err) {
    this.log.warn(`Banco: um arquivo de antes ficou no lugar até reiniciar (${err.message}).`);
  }

  /** Onde estão os dados agora: "banco", "arquivos" (os de antes) ou "nada" (uma casa nova). */
  _where() {
    if (fs.existsSync(this.arquivo)) {
      if (!this.olhou) this._look();
      return "banco";
    }
    if (this.falhou) return "arquivos";
    if (this._olds().length) return this._pass() ? "banco" : "arquivos";
    // a cópia do dia ou os arquivos de antes estão ali: o banco sumiu, e isto não é uma casa nova
    if (this.olhou || fs.existsSync(this.copia) || fs.existsSync(this.antes)) throw new DatabaseDamaged("o banco sumiu");
    return "nada";
  }

  /** A primeira vez que o app usa o banco desde que ligou. */
  _look() {
    this._with(this.arquivo, (c) => {
      this._dele(c);
      try {
        this._drawing(c);
        this.semDesenho = false;
      } catch (err) {
        // o disco cheio ao trocar de versão do app: ler dá, e quem grava tenta de novo
        this.semDesenho = true;
        this.log.warn(`Banco: as visões ficam para depois (${err.message}).`);
      }
    });
    this.olhou = true;
    for (const rest of [`${this.arquivo}.montando`, `${this.copia}.montando`, this.paraBaixar]) triesTo(() => this._remove(rest)); // faltou luz no meio
    this._leftovers();
  }

  /** Antes de um banco montado ao lado valer: ele está inteiro, e cada documento volta igual. */
  _checkNew(newItem, docs) {
    const bad = this.conferir(newItem);
    if (bad) throw new Error(bad);
    this._with(newItem, (c) => docs.forEach(({ doc, d }) => this._checkSame(c, doc, d)));
  }

  _checkSame(c, doc, d) {
    if (this._build(c, doc) !== JSON.stringify(d)) throw new Error(`o que está no banco não é igual ao que devia (${doc})`);
  }

  /** A primeira abertura: os arquivos de antes viram o banco. Devolve se passou. */
  _pass() {
    const readSet = [];
    const bad = [];
    try {
      for (const doc of this._olds()) {
        try {
          readSet.push({ doc, ...this._openOld(doc) });
        } catch (err) {
          if (doc === this.principal) return false; // quem sabe voltar a uma versão boa é o app; depois disso, passa
          if (err.code && err.code !== "EISDIR") throw err; // o cartão não leu desta vez
          bad.push(doc);
          this._bad(doc, err);
        }
      }
      this._buildBeside((newItem) => {
        this._create(newItem);
        this._write(newItem, readSet);
        this._checkNew(newItem, readSet);
      });
    } catch (err) {
      this.falhou = FULL.has(err.code) ? "cheio" : "erro";
      this.log.error(`Banco: os dados não passaram, e o módulo segue nos arquivos de antes (${err.message}).`);
      return false;
    }
    this.olhou = true;
    this._removeFromThere([...readSet.map((x) => x.doc), ...bad]);
    this.log.info(`Banco: os dados passaram para o ${path.basename(this.arquivo)} (${readSet.map((x) => x.doc).join(", ")}). Os arquivos de antes estão em antes-do-sqlite.`);
    return true;
  }

  /** Quantos registros há nas listas e nos mapas do documento principal. */
  _howMany(d) {
    return Object.keys(this._tables(this.principal)).reduce((n, k) => n + Object.keys(object(d[k]) || Array.isArray(d[k]) ? d[k] : {}).length, 0);
  }

  /**
   * O banco e um arquivo de antes ao mesmo tempo. O mesmo que já passou: faltou só tirar dali (faltou luz). Um documento que o banco não
   * tem: entra. Outro: a pessoa usou uma versão antiga do app depois; vale o mais novo, se alguém mexeu nele e ele tem ao menos metade
   * dos registros (uma casa vazia não toma o lugar da cheia). O que perde fica em antes-do-sqlite/, e o app o põe nas Versões anteriores.
   */
  _leftovers() {
    const olds = this._olds();
    if (!olds.length) return;
    const p = this.principal;
    try {
      const [dele, when] = this._with(this.arquivo, (c) => [this._dele(c), new Map(c.prepare("SELECT doc, gravado_em FROM docs").all().map((r) => [r.doc, r.gravado_em]))]);
      const newOnes = [];
      for (const doc of olds) {
        try {
          const x = this._openOld(doc);
          if (dele[`antes:${doc}`] !== x.sha) newOnes.push({ doc, ...x });
        } catch (err) {
          if (err.code) throw err;
          this._bad(doc, err);
        }
      }
      const stale = newOnes.find((x) => x.doc === p);
      const { nova: newOne = () => false } = this.docs[p];
      let isValid = false;
      if (stale && when.has(p) && !newOne(stale.d)) {
        const current = this.ler(p);
        isValid = homeTime(fs.statSync(this._old(p)).mtime) > when.get(p) && this._howMany(stale.d) * 2 >= this._howMany(current);
        this.perdeu(JSON.stringify(isValid ? current : stale.d));
      }
      const enterAll = newOnes.filter((x) => isValid || !when.has(x.doc));
      if (enterAll.length) {
        // o que estava no banco e sai dele também fica guardado, ao lado dos arquivos de antes
        for (const { doc } of enterAll) if (when.has(doc)) fs.writeFileSync(this._placeInBefore(doc), JSON.stringify(this.ler(doc)), { mode: 0o600 });
        this._write(this.arquivo, enterAll);
        this.log.info(`Banco: entrou no banco o que estava num arquivo mais novo (${enterAll.map((x) => x.doc).join(", ")}).`);
      }
    } catch (err) {
      return this._stayed(err); // o banco segue como está; se é ele que não presta, a leitura diz
    }
    this._removeFromThere(olds);
  }

  // ---------------------------------------------------------------- ler e gravar

  /** O arquivo em que o documento principal está agora (ou vai ficar). */
  caminho() {
    const old = this._old(this.principal);
    return !fs.existsSync(this.arquivo) && fs.existsSync(old) ? old : this.arquivo;
  }

  /** O documento inteiro, um objeto novo a cada vez. ENOENT: não há; SyntaxError: estragou; outro código: o disco não leu. */
  ler(doc) {
    return this._watcher(() => {
      const where = this._where();
      if (where === "nada") throw thereIsNo(this.arquivo);
      return where === "banco" ? this._readFrom(this.arquivo, doc) : this._readOld(doc);
    });
  }

  /** O documento, ou {} quando não há. Os outros erros sobem: quem não leu não pode gravar por cima. */
  lerSe(doc) {
    try {
      return this.ler(doc);
    } catch (err) {
      if (err.code === "ENOENT") return {};
      throw err;
    }
  }

  _readFrom(file, doc) {
    return this._with(file, (c) => {
      c.exec("BEGIN");
      return JSON.parse(this._build(c, doc));
    });
  }

  _watcher(make) {
    try {
      return make();
    } catch (err) {
      if (err.code === "BANCO_RUIM") this.ruim = err.message;
      throw err;
    }
  }

  /** O texto do documento, montado das linhas dele. */
  _build(c, doc) {
    if (!c.prepare("SELECT 1 FROM docs WHERE doc = ?").get(doc)) throw thereIsNo(`${doc}, no ${path.basename(this.arquivo)},`);
    const tables = this._tables(doc);
    const chunks = c.prepare("SELECT chave, dados FROM geral WHERE doc = ? ORDER BY ordem").all(doc).map(({ chave: key, dados: data }) => {
      if (key[0] !== "@") return `${JSON.stringify(key)}:${data}`;
      const name = key.slice(1);
      if (name[0] === "@" || name[0] === '"') return `${name[0] === "@" ? JSON.stringify(name) : name}:${data}`;
      if (!Object.hasOwn(tables, name)) throw new DatabaseDamaged(`o banco guarda «${name}» de um jeito que este módulo não conhece`);
      const rows = c.prepare(`SELECT id, dados FROM ${tables[name]} ORDER BY ordem`).all();
      return `${JSON.stringify(name)}:${this._isList(doc, name) ? `[${rows.map((l) => l.dados).join(",")}]` : `{${rows.map((l) => `${JSON.stringify(l.id)}:${l.dados}`).join(",")}}`}`;
    });
    return `{${chunks.join(",")}}`;
  }

  _isList(doc, key) {
    return Object.hasOwn(this.docs[doc].listas || {}, key);
  }

  /** {tabela: Map(chave -> [ordem, texto])} do documento; geral é o resto do topo. */
  _rows(doc, d) {
    const tables = this._tables(doc);
    const out = { geral: new Map(), ...Object.fromEntries(Object.values(tables).map((t) => [t, new Map()])) };
    Object.entries(d).forEach(([k, v], place) => {
      const text = JSON.stringify(v);
      if (text === undefined) return; // o JSON também deixa de fora
      const itemList = this._isList(doc, k);
      if (!Object.hasOwn(tables, k) || (itemList ? !Array.isArray(v) : !object(v) || !Object.keys(v).every(integer))) {
        out.geral.set(inGeneral(k), [place, text]);
        return;
      }
      const table = tables[k];
      const rows = out[table];
      out.geral.set(`@${k}`, [place, JSON.stringify({ tabela: table })]);
      if (itemList)
        v.forEach((x, n) => {
          let id = object(x) && (typeof x.id === "string" || typeof x.id === "number") ? String(x.id) : "";
          if (!id || !integer(id) || rows.has(id)) for (id = `#${n}`; rows.has(id); ) id += "#";
          rows.set(id, [n, JSON.stringify(x) ?? "null"]);
        });
      else Object.entries(v).forEach(([ch, x], n) => x !== undefined && rows.set(ch, [n, JSON.stringify(x)]));
    });
    return out;
  }

  /** Põe estes documentos ([{doc, d, sha}]; sha: o do arquivo de onde veio) no banco, juntos, e só o que mudou. Devolve quantas linhas mexeu. */
  _write(file, docs) {
    const fromHere = file === this.arquivo;
    const brands = new Map();
    const hasTouched = this._with(file, (c) => {
      if (fromHere && this.semDesenho) {
        this._drawing(c);
        this.semDesenho = false;
      }
      return this._together(c, () => {
        const { id } = this._dele(c);
        let n = 0;
        for (const { doc, d, sha } of docs) {
          n += this._by(c, doc, d, id, brands);
          if (!sha) continue;
          this._checkSame(c, doc, d);
          this._meta(c, { [`antes:${doc}`]: sha });
        }
        return n;
      });
    });
    if (fromHere) for (const [doc, m] of brands) this.marcas.set(doc, m);
    return hasTouched;
  }

  _by(c, doc, d, id, brands) {
    const rows = this._rows(doc, d);
    const { vez: occasion = 0 } = c.prepare("SELECT vez FROM docs WHERE doc = ?").get(doc) || {};
    const m = this.marcas.get(doc);
    const before = m && m.id === id && m.vez === occasion ? m.tabelas : this._reread(c, doc, Object.keys(rows));
    const now = {};
    let hasTouched = 0;
    for (const [t, newList] of Object.entries(rows)) {
      const general = t === "geral";
      const where = general ? "doc = ? AND chave = ?" : "id = ?";
      const pre = general ? [doc] : [];
      const leaves = c.prepare(`DELETE FROM ${t} WHERE ${where}`);
      const advances = c.prepare(`UPDATE ${t} SET ordem = ? WHERE ${where}`);
      const enters = c.prepare(`INSERT OR REPLACE INTO ${t} VALUES (${general ? "?, " : ""}?, ?, ?)`);
      now[t] = new Map();
      for (const k of before[t].keys()) {
        if (newList.has(k)) continue;
        leaves.run(...pre, k);
        hasTouched++;
      }
      for (const [k, [order, text]] of newList) {
        const [previousOrder, previousMark] = before[t].get(k) || [];
        const newOne = brand(text);
        now[t].set(k, [order, newOne]);
        if (previousOrder === order && previousMark === newOne) continue;
        if (previousMark === newOne) advances.run(order, ...pre, k);
        else enters.run(...pre, k, order, text);
        hasTouched++;
      }
    }
    c.prepare("INSERT OR REPLACE INTO docs VALUES (?, ?, ?)").run(doc, homeTime(), occasion + 1);
    brands.set(doc, { id, vez: occasion + 1, tabelas: now });
    return hasTouched;
  }

  /** O que está no banco agora, como as marcas da memória. */
  _reread(c, doc, tables) {
    const rows = (t) => (t === "geral" ? c.prepare("SELECT chave AS k, ordem, dados FROM geral WHERE doc = ?").all(doc) : c.prepare(`SELECT id AS k, ordem, dados FROM ${t}`).all());
    return Object.fromEntries(tables.map((t) => [t, new Map(rows(t).map((r) => [r.k, [r.ordem, brand(r.dados)]]))]));
  }

  /** Guarda o documento. Devolve quantas linhas mudaram. */
  gravar(doc, d) {
    return this._watcher(() => {
      if (this.ruim) throw new DatabaseDamaged(this.ruim);
      const where = this._where();
      if (where === "arquivos") {
        this._writeOld(doc, d);
        return 1;
      }
      if (where === "nada") {
        // uma casa nova: o banco vazio, montado ao lado (nunca um arquivo pela metade)
        fs.mkdirSync(this.pasta, { recursive: true });
        this._buildBeside((newItem) => this._create(newItem));
        this.olhou = true;
      }
      return this._write(this.arquivo, [{ doc, d }]);
    });
  }

  // ---------------------------------------------------------------- conferir, voltar e copiar

  /**
   * "" quando o banco está inteiro e todos os documentos abrem (ou não há banco); senão, o que há de errado. Ocupado por outro programa não
   * é estragado: dá erro.
   */
  conferir(file = this.arquivo) {
    if (!fs.existsSync(file)) return "";
    let bad = "";
    try {
      this._with(file, (c) => {
        this._dele(c);
        const r = c.prepare("PRAGMA quick_check(1)").get().quick_check;
        if (r !== "ok") throw new DatabaseDamaged(r);
        for (const { doc } of c.prepare("SELECT doc FROM docs").all()) if (Object.hasOwn(this.docs, doc)) JSON.parse(this._build(c, doc));
      });
    } catch (err) {
      if (err.code === "EBUSY") throw err;
      bad = err.message.slice(0, 200);
    }
    if (file === this.arquivo) this.ruim = bad;
    return bad;
  }

  /** A cópia do dia, quando está inteira: {em (ISO), dados: o documento principal dela}; senão, null. */
  goodBackup() {
    if (!fs.existsSync(this.copia) || this.conferir(this.copia)) return null;
    try {
      return { em: fs.statSync(this.copia).mtime.toISOString(), dados: this._readFrom(this.copia, this.principal) };
    } catch {
      return null; // sem o documento principal
    }
  }

  /**
   * O documento que veio de outro lugar (uma versão anterior, um backup, a memória, o Começar do zero), quando o de agora não abriu e a
   * cópia do ruim já ficou ao lado (quem guarda é o app). O banco que só falhou uma vez não é refeito: recebe o documento. O estragado (ou
   * que sumiu) dá lugar a outro, de uma vez, com ele dentro; sem espaço no meio, o ruim continua no lugar.
   */
  repor(doc, d) {
    let bad = "";
    try {
      bad = this.conferir();
      if (bad) bad = this.conferir(); // o cartão que não leu uma vez não é um banco estragado
      if (!bad) this._where();
    } catch (err) {
      if (err.code !== "BANCO_RUIM") throw err;
      bad = err.message;
    }
    return bad ? this._redo(doc, d) : this.gravar(doc, d);
  }

  /** Os outros documentos vêm do banco ruim, os que ainda se leem inteiros; os que não, da cópia do dia. */
  _redo(theNew, d) {
    const docs = [{ doc: theNew, d }];
    for (const doc of Object.keys(this.docs)) if (doc !== theNew) triesTo(() => docs.push({ doc, d: this._readFrom(this.arquivo, doc) }));
    this._buildBeside((newItem) => {
      if (fs.existsSync(this.copia) && !this.conferir(this.copia)) {
        fs.copyFileSync(this.copia, newItem);
        fs.chmodSync(newItem, 0o600);
        this._with(newItem, (c) => {
          this._meta(c, { id: crypto.randomBytes(8).toString("hex") }); // outro banco: nenhuma marca da memória serve por engano
          this._drawing(c);
        });
      } else this._create(newItem);
      this._write(newItem, docs);
      this._checkNew(newItem, docs);
    });
    Object.assign(this, { olhou: true, semDesenho: false, ruim: "" });
    for (const notify of this.aoRefazer) notify();
  }

  /** Uma cópia inteira do banco, feita pelo próprio SQLite. */
  _copy(newItem) {
    this._empty(newItem);
    this._with(this.arquivo, (c) => c.prepare("VACUUM INTO ?").run(newItem));
  }

  /** Uma vez por dia, o <app>-copia.db. Só com o banco inteiro (senão, Estragou): a boa nunca é trocada por uma ruim. Devolve se copiou. */
  dailyBackup(hourList = 24) {
    if (this._watcher(() => this._where()) !== "banco") return false;
    if (fs.existsSync(this.copia) && Math.abs(Date.now() - fs.statSync(this.copia).mtimeMs) < hourList * 3600000) return false;
    if (this.conferir()) throw new DatabaseDamaged(this.ruim);
    this._buildBeside((newItem) => this._copy(newItem), this.copia);
    return true;
  }

  /**
   * Os bytes de uma cópia do banco, para abrir em outro programa. filtro(doc, dados): o documento como ele vai na cópia (null: não vai);
   * a cópia nasce só com o que ele deixou, e nada do resto fica nela.
   */
  baixar(filterSel = null) {
    const file = this.paraBaixar;
    this._remove(file);
    try {
      if (!filterSel && this._where() === "banco") this._copy(file);
      else {
        const docs = Object.keys(this.docs)
          .map((doc) => ({ doc, d: this.lerSe(doc) }))
          .filter((x) => Object.keys(x.d).length)
          .map(({ doc, d }) => ({ doc, d: filterSel ? filterSel(doc, d) : d }));
        this._create(file);
        this._write(file, docs.filter((x) => x.d));
      }
      return fs.readFileSync(file);
    } finally {
      this._remove(file);
    }
  }
}
