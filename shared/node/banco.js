// O banco SQLite do app: os dados que antes ficavam em arquivos JSON no /data. Igual nos apps em Node (tools/iguais.py); o banco.py é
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
function semOAviso(pegar) {
  const avisar = process.emitWarning;
  process.emitWarning = (aviso, tipo, ...resto) => {
    if (tipo !== "ExperimentalWarning" || !/sqlite/i.test(String(aviso))) avisar.call(process, aviso, tipo, ...resto);
  };
  try {
    return pegar();
  } finally {
    process.emitWarning = avisar;
  }
}
const { DatabaseSync } = semOAviso(() => process.getBuiltinModule("node:sqlite"));

const FORMATO = "1";
const NOME = /^[a-z][a-z0-9_]{0,40}$/;
const VISAO = /^v_[a-z0-9_]+$/;
const DELES = new Set(["meta", "docs", "geral"]);
const CHEIO = new Set(["ENOSPC", "EDQUOT"]);
// os erros do SQLite com o nome que o sistema dá aos de um arquivo; os outros são do disco (EIO)
const DO_SISTEMA = { 5: "EBUSY", 6: "EBUSY", 7: "ENOMEM", 8: "EROFS", 13: "ENOSPC", 14: "EACCES" };

/** O banco existe e não abre, ou o que está nele não é o que devia: o mesmo tipo de erro de um JSON cortado. */
export class Estragou extends SyntaxError {
  code = "BANCO_RUIM";
}

/** O erro do SQLite como o de um arquivo: Estragou, o conteúdo não presta; com o código do sistema, o disco não deixou. */
function comoArquivo(err) {
  if (err instanceof SyntaxError && !err.code) return new Estragou(`o banco estragou (${err.message})`); // o JSON de uma linha
  if (err.code !== "ERR_SQLITE_ERROR") return err;
  const n = err.errcode & 255;
  if (n === 11 || n === 26 || /no such (table|column)|malformed/.test(err.message)) return new Estragou(`o banco estragou (${err.message})`);
  return Object.assign(new Error(`o banco não respondeu (${err.message})`), { code: DO_SISTEMA[n] || "EIO", syscall: "sqlite" });
}

const naoHa = (o) => Object.assign(new Error(`${o} não existe`), { code: "ENOENT" });
const marca = (texto) => crypto.createHash("sha256").update(texto).digest("base64");
const p2 = (n) => String(n).padStart(2, "0");
/** AAAA-MM-DDTHH:MM:SS, na hora da casa. */
const horaDaCasa = (d = new Date()) => `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}T${p2(d.getHours())}:${p2(d.getMinutes())}:${p2(d.getSeconds())}`;
const carimbo = () => horaDaCasa().replace(/[-:]/g, "").replace("T", "-");
/**
 * O nome de uma chave do topo na tabela geral. Com @ na frente é uma que virou tabela; por isso, uma de verdade que já começa com @ ganha
 * outro, e uma que o SQLite não guardaria igual vai como texto do JSON, também com @.
 */
const naGeral = (k) => (!inteiro(k) ? `@${JSON.stringify(k)}` : k[0] === "@" ? `@${k}` : k);
const objeto = (v) => !!v && typeof v === "object" && !Array.isArray(v);
/** Um nome que o SQLite guarda e devolve igual (sem meio emoji nem o caractere zero). */
const inteiro = (s) => s.isWellFormed() && !s.includes("\0");
/** Faz o que dá; o que não der (uma pasta com esse nome, o Windows) fica para a próxima vez. */
const tenta = (fazer) => {
  try {
    fazer();
  } catch {
    /* fica */
  }
};
/** O que foi escrito vai para o disco antes de seguir. */
function firmar(arq, modo) {
  const f = fs.openSync(arq, modo);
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
export function colunas(tabela, campos, extra = "") {
  const pedacos = campos.map(([nome, c]) => `${c.startsWith("$") ? `json_extract(dados, '${c}')` : c} AS "${nome}"`);
  return `SELECT ${pedacos.join(", ")} FROM ${tabela} ${extra} ORDER BY ordem`;
}

export class Banco {
  static espera = 5000; // ms, se outro programa estiver usando o banco

  /**
   * docs: {nome: {arquivo: "x.json", listas: {chave: tabela}, mapas: {chave: tabela}, principal: true, nova}}; nova(dados), só no
   * principal: é uma casa nova, em que ninguém mexeu? visoes: {v_nome: "SELECT ..."}. perdeu(texto): recebe o documento principal que
   * ficou de fora quando havia dois.
   */
  constructor({ pasta, app, docs, visoes = {}, versao = "", log, perdeu = () => {} }) {
    Object.assign(this, { pasta, app, docs, visoes, versao: String(versao), log, perdeu });
    this.arquivo = path.join(pasta, `${app}.db`);
    this.copia = path.join(pasta, `${app}-copia.db`);
    this.paraBaixar = path.join(pasta, `${app}-baixar.db`);
    this.antes = path.join(pasta, "antes-do-sqlite");
    this.principal = Object.keys(docs).find((d) => docs[d].principal);
    this.tabelas = Object.keys(docs).flatMap((d) => Object.values(this._tabelas(d))).sort();
    if (new Set(this.tabelas).size !== this.tabelas.length || this.tabelas.some((t) => !NOME.test(t) || DELES.has(t)) || Object.keys(visoes).some((v) => !VISAO.test(v)))
      throw new Error("banco: nome de tabela ou de visão repetido ou inválido");
    this.marcas = new Map(); // o documento -> o que está no banco: {id, vez, tabelas: {tabela: Map(chave -> [ordem, marca])}}
    this.aoRefazer = []; // chamados quando o banco nasce de novo: quem tem o seu na memória, mais novo do que o da cópia do dia, grava
    this.falhou = ""; // os dados não passaram para o banco: "cheio" (o disco) ou "erro"; o app segue nos arquivos de antes
    this.olhou = false; // o banco já foi olhado desde que o app ligou
    this.semDesenho = false; // faltou pôr as tabelas e as visões desta versão
    this.ruim = ""; // o que há de errado com o banco: até ser refeito, ele não recebe mais nada
  }

  /** {chave do topo: tabela}, as listas e os mapas juntos. */
  _tabelas(doc) {
    return { ...this.docs[doc].listas, ...this.docs[doc].mapas };
  }

  // ---------------------------------------------------------------- abrir

  /** Uma ligação só para esta operação. O mode=rw nunca cria: um arquivo que sumiu dá erro, e não um banco vazio no lugar. */
  _com(arq, fazer) {
    let c = null;
    try {
      const onde = pathToFileURL(arq);
      onde.searchParams.set("mode", "rw");
      c = new DatabaseSync(onde);
      // temp_store: o que o SQLite junta para ordenar fica na memória (a proteção do app não o deixa usar outra pasta)
      c.exec(`PRAGMA busy_timeout=${Banco.espera}; PRAGMA synchronous=FULL; PRAGMA temp_store=MEMORY`);
      return fazer(c);
    } catch (err) {
      throw comoArquivo(err);
    } finally {
      if (c) c.close();
    }
  }

  /** Tudo ou nada. */
  _junto(c, fazer) {
    c.exec("BEGIN IMMEDIATE");
    try {
      const r = fazer();
      c.exec("COMMIT");
      return r;
    } catch (err) {
      tenta(() => c.exec("ROLLBACK")); // às vezes o SQLite já desfez
      throw err;
    }
  }

  /** Um arquivo vazio, que só o app lê. */
  _vazio(arq) {
    fs.closeSync(fs.openSync(arq, "wx", 0o600));
  }

  /** Um banco vazio neste caminho, com as tabelas e as visões. */
  _criar(arq) {
    this._vazio(arq);
    this._com(arq, (c) => {
      c.exec("PRAGMA journal_mode=DELETE");
      this._junto(c, () => {
        c.exec(`CREATE TABLE meta (chave TEXT PRIMARY KEY, valor TEXT NOT NULL) WITHOUT ROWID;
          CREATE TABLE docs (doc TEXT PRIMARY KEY, gravado_em TEXT NOT NULL, vez INTEGER NOT NULL) WITHOUT ROWID;
          CREATE TABLE geral (doc TEXT NOT NULL, chave TEXT NOT NULL, ordem INTEGER NOT NULL, dados TEXT NOT NULL, PRIMARY KEY (doc, chave)) WITHOUT ROWID`);
        this._meta(c, { formato: FORMATO, app: this.app, id: crypto.randomBytes(8).toString("hex"), criado_em: horaDaCasa() });
      });
      this._desenho(c);
    });
  }

  _meta(c, valores) {
    const p = c.prepare("INSERT OR REPLACE INTO meta VALUES (?, ?)");
    for (const [k, v] of Object.entries(valores)) p.run(k, v);
  }

  /** O que o banco diz dele mesmo. Um formato que este app não conhece (o de uma versão mais nova) não se lê nem se muda. */
  _dele(c) {
    const m = Object.fromEntries(c.prepare("SELECT chave, valor FROM meta").all().map((r) => [r.chave, r.valor]));
    if (m.formato !== FORMATO) throw new Estragou(`o banco é do formato ${m.formato}, e este módulo lê o ${FORMATO}`);
    return m;
  }

  /** As tabelas que faltam e as visões, quando esta versão do app tem outras. */
  _desenho(c) {
    const m = this._dele(c);
    const quer = marca(JSON.stringify([this.tabelas, Object.entries(this.visoes)]));
    if (m.visoes === quer && m.versao === this.versao) return;
    this._junto(c, () => {
      for (const t of this.tabelas) c.exec(`CREATE TABLE IF NOT EXISTS ${t} (id TEXT PRIMARY KEY, ordem INTEGER NOT NULL, dados TEXT NOT NULL)`);
      for (const { name } of c.prepare("SELECT name FROM sqlite_master WHERE type = 'view' AND name LIKE 'v\\_%' ESCAPE '\\'").all()) c.exec(`DROP VIEW "${name}"`);
      for (const [v, sql] of Object.entries(this.visoes)) c.exec(`CREATE VIEW ${v} AS ${sql}`);
      this._meta(c, { visoes: quer, versao: this.versao });
    });
  }

  /** fazer(novo) monta um banco no .montando; pronto e no disco, ele toma o lugar do de agora. Deu erro: nada muda. */
  _montarAoLado(fazer, para = this.arquivo) {
    const novo = `${para}.montando`;
    try {
      this._tirar(novo);
      fazer(novo);
      firmar(novo, "r+");
      fs.rmSync(`${para}-journal`, { force: true }); // o que sobrou de um banco que não está mais ali não pode mexer no novo
      fs.renameSync(novo, para);
    } catch (err) {
      tenta(() => this._tirar(novo));
      throw err;
    }
    this._firmarPasta(path.dirname(para));
  }

  _tirar(arq) {
    for (const a of [arq, `${arq}-journal`]) fs.rmSync(a, { force: true });
  }

  /** A troca de nome gravada no disco: sem isto, faltar luz logo depois pode desfazê-la. O Windows não abre uma pasta assim. */
  _firmarPasta(pasta) {
    tenta(() => firmar(pasta, "r"));
  }

  // ---------------------------------------------------------------- os arquivos de antes

  _antigo(doc) {
    return path.join(this.pasta, this.docs[doc].arquivo);
  }

  _antigos() {
    return Object.keys(this.docs).filter((d) => fs.existsSync(this._antigo(d)));
  }

  /** {d, sha}: o que está no arquivo de antes e a conta dos bytes dele. */
  _abrirAntigo(doc) {
    const bytes = fs.readFileSync(this._antigo(doc));
    const d = JSON.parse(bytes.toString("utf8"));
    if (!objeto(d)) throw new SyntaxError(`o ${this.docs[doc].arquivo} não tem os dados do módulo`);
    return { d, sha: crypto.createHash("sha256").update(bytes).digest("hex") };
  }

  /** O arquivo de antes, quando ainda é ele que vale. Um secundário que não abre sai do caminho, inteiro, e aquele começa do vazio. */
  _lerAntigo(doc) {
    try {
      return this._abrirAntigo(doc).d;
    } catch (err) {
      if (doc === this.principal || err.code) throw err;
      this._ruim(doc, err);
      this._guardarAntigo(doc);
      throw naoHa(doc);
    }
  }

  _ruim(doc, err) {
    this.log.warn(`Banco: o ${this.docs[doc].arquivo} não abriu (${err.message}) e fica guardado como está, em antes-do-sqlite.`);
  }

  _gravarAntigo(doc, d) {
    const arq = this._antigo(doc);
    const tmp = `${arq}.tmp`;
    fs.mkdirSync(this.pasta, { recursive: true });
    try {
      fs.writeFileSync(tmp, JSON.stringify(d), { mode: 0o600 });
      firmar(tmp, "r+");
      fs.renameSync(tmp, arq);
    } catch (err) {
      tenta(() => fs.rmSync(tmp, { force: true }));
      throw err;
    }
    this._firmarPasta(this.pasta);
  }

  /** O arquivo de antes vai para antes-do-sqlite/, com a data no nome quando já há um lá. */
  _guardarAntigo(doc) {
    fs.renameSync(this._antigo(doc), this._lugarEmAntes(doc));
    this._firmarPasta(this.antes);
  }

  _lugarEmAntes(doc) {
    fs.mkdirSync(this.antes, { recursive: true });
    const { name, ext } = path.parse(this.docs[doc].arquivo);
    let para = path.join(this.antes, name + ext);
    for (let n = 1; fs.existsSync(para); n++) para = path.join(this.antes, `${name}-${carimbo()}${n > 1 ? `-${n}` : ""}${ext}`);
    return para;
  }

  /** O banco já vale; o arquivo que não sair do lugar agora sai na próxima abertura. */
  _tirarDali(docs) {
    try {
      for (const doc of docs) this._guardarAntigo(doc);
    } catch (err) {
      this._ficou(err);
    }
  }

  _ficou(err) {
    this.log.warn(`Banco: um arquivo de antes ficou no lugar até reiniciar (${err.message}).`);
  }

  /** Onde estão os dados agora: "banco", "arquivos" (os de antes) ou "nada" (uma casa nova). */
  _onde() {
    if (fs.existsSync(this.arquivo)) {
      if (!this.olhou) this._olhar();
      return "banco";
    }
    if (this.falhou) return "arquivos";
    if (this._antigos().length) return this._passar() ? "banco" : "arquivos";
    // a cópia do dia ou os arquivos de antes estão ali: o banco sumiu, e isto não é uma casa nova
    if (this.olhou || fs.existsSync(this.copia) || fs.existsSync(this.antes)) throw new Estragou("o banco sumiu");
    return "nada";
  }

  /** A primeira vez que o app usa o banco desde que ligou. */
  _olhar() {
    this._com(this.arquivo, (c) => {
      this._dele(c);
      try {
        this._desenho(c);
        this.semDesenho = false;
      } catch (err) {
        // o disco cheio ao trocar de versão do app: ler dá, e quem grava tenta de novo
        this.semDesenho = true;
        this.log.warn(`Banco: as visões ficam para depois (${err.message}).`);
      }
    });
    this.olhou = true;
    for (const resto of [`${this.arquivo}.montando`, `${this.copia}.montando`, this.paraBaixar]) tenta(() => this._tirar(resto)); // faltou luz no meio
    this._sobras();
  }

  /** Antes de um banco montado ao lado valer: ele está inteiro, e cada documento volta igual. */
  _conferirNovo(novo, docs) {
    const ruim = this.conferir(novo);
    if (ruim) throw new Error(ruim);
    this._com(novo, (c) => docs.forEach(({ doc, d }) => this._conferirIgual(c, doc, d)));
  }

  _conferirIgual(c, doc, d) {
    if (this._montar(c, doc) !== JSON.stringify(d)) throw new Error(`o que está no banco não é igual ao que devia (${doc})`);
  }

  /** A primeira abertura: os arquivos de antes viram o banco. Devolve se passou. */
  _passar() {
    const lidos = [];
    const ruins = [];
    try {
      for (const doc of this._antigos()) {
        try {
          lidos.push({ doc, ...this._abrirAntigo(doc) });
        } catch (err) {
          if (doc === this.principal) return false; // quem sabe voltar a uma versão boa é o app; depois disso, passa
          if (err.code && err.code !== "EISDIR") throw err; // o cartão não leu desta vez
          ruins.push(doc);
          this._ruim(doc, err);
        }
      }
      this._montarAoLado((novo) => {
        this._criar(novo);
        this._escrever(novo, lidos);
        this._conferirNovo(novo, lidos);
      });
    } catch (err) {
      this.falhou = CHEIO.has(err.code) ? "cheio" : "erro";
      this.log.error(`Banco: os dados não passaram, e o módulo segue nos arquivos de antes (${err.message}).`);
      return false;
    }
    this.olhou = true;
    this._tirarDali([...lidos.map((x) => x.doc), ...ruins]);
    this.log.info(`Banco: os dados passaram para o ${path.basename(this.arquivo)} (${lidos.map((x) => x.doc).join(", ")}). Os arquivos de antes estão em antes-do-sqlite.`);
    return true;
  }

  /** Quantos registros há nas listas e nos mapas do documento principal. */
  _quantos(d) {
    return Object.keys(this._tabelas(this.principal)).reduce((n, k) => n + Object.keys(objeto(d[k]) || Array.isArray(d[k]) ? d[k] : {}).length, 0);
  }

  /**
   * O banco e um arquivo de antes ao mesmo tempo. O mesmo que já passou: faltou só tirar dali (faltou luz). Um documento que o banco não
   * tem: entra. Outro: a pessoa usou uma versão antiga do app depois; vale o mais novo, se alguém mexeu nele e ele tem ao menos metade
   * dos registros (uma casa vazia não toma o lugar da cheia). O que perde fica em antes-do-sqlite/, e o app o põe nas Versões anteriores.
   */
  _sobras() {
    const antigos = this._antigos();
    if (!antigos.length) return;
    const p = this.principal;
    try {
      const [dele, quando] = this._com(this.arquivo, (c) => [this._dele(c), new Map(c.prepare("SELECT doc, gravado_em FROM docs").all().map((r) => [r.doc, r.gravado_em]))]);
      const novos = [];
      for (const doc of antigos) {
        try {
          const x = this._abrirAntigo(doc);
          if (dele[`antes:${doc}`] !== x.sha) novos.push({ doc, ...x });
        } catch (err) {
          if (err.code) throw err;
          this._ruim(doc, err);
        }
      }
      const velho = novos.find((x) => x.doc === p);
      const { nova = () => false } = this.docs[p];
      let vale = false;
      if (velho && quando.has(p) && !nova(velho.d)) {
        const atual = this.ler(p);
        vale = horaDaCasa(fs.statSync(this._antigo(p)).mtime) > quando.get(p) && this._quantos(velho.d) * 2 >= this._quantos(atual);
        this.perdeu(JSON.stringify(vale ? atual : velho.d));
      }
      const entram = novos.filter((x) => vale || !quando.has(x.doc));
      if (entram.length) {
        // o que estava no banco e sai dele também fica guardado, ao lado dos arquivos de antes
        for (const { doc } of entram) if (quando.has(doc)) fs.writeFileSync(this._lugarEmAntes(doc), JSON.stringify(this.ler(doc)), { mode: 0o600 });
        this._escrever(this.arquivo, entram);
        this.log.info(`Banco: entrou no banco o que estava num arquivo mais novo (${entram.map((x) => x.doc).join(", ")}).`);
      }
    } catch (err) {
      return this._ficou(err); // o banco segue como está; se é ele que não presta, a leitura diz
    }
    this._tirarDali(antigos);
  }

  // ---------------------------------------------------------------- ler e gravar

  /** O arquivo em que o documento principal está agora (ou vai ficar). */
  caminho() {
    const antigo = this._antigo(this.principal);
    return !fs.existsSync(this.arquivo) && fs.existsSync(antigo) ? antigo : this.arquivo;
  }

  /** O documento inteiro, um objeto novo a cada vez. ENOENT: não há; SyntaxError: estragou; outro código: o disco não leu. */
  ler(doc) {
    return this._vigia(() => {
      const onde = this._onde();
      if (onde === "nada") throw naoHa(this.arquivo);
      return onde === "banco" ? this._lerDe(this.arquivo, doc) : this._lerAntigo(doc);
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

  _lerDe(arq, doc) {
    return this._com(arq, (c) => {
      c.exec("BEGIN");
      return JSON.parse(this._montar(c, doc));
    });
  }

  _vigia(fazer) {
    try {
      return fazer();
    } catch (err) {
      if (err.code === "BANCO_RUIM") this.ruim = err.message;
      throw err;
    }
  }

  /** O texto do documento, montado das linhas dele. */
  _montar(c, doc) {
    if (!c.prepare("SELECT 1 FROM docs WHERE doc = ?").get(doc)) throw naoHa(`${doc}, no ${path.basename(this.arquivo)},`);
    const tabelas = this._tabelas(doc);
    const pedacos = c.prepare("SELECT chave, dados FROM geral WHERE doc = ? ORDER BY ordem").all(doc).map(({ chave, dados }) => {
      if (chave[0] !== "@") return `${JSON.stringify(chave)}:${dados}`;
      const nome = chave.slice(1);
      if (nome[0] === "@" || nome[0] === '"') return `${nome[0] === "@" ? JSON.stringify(nome) : nome}:${dados}`;
      if (!Object.hasOwn(tabelas, nome)) throw new Estragou(`o banco guarda «${nome}» de um jeito que este módulo não conhece`);
      const linhas = c.prepare(`SELECT id, dados FROM ${tabelas[nome]} ORDER BY ordem`).all();
      return `${JSON.stringify(nome)}:${this._eLista(doc, nome) ? `[${linhas.map((l) => l.dados).join(",")}]` : `{${linhas.map((l) => `${JSON.stringify(l.id)}:${l.dados}`).join(",")}}`}`;
    });
    return `{${pedacos.join(",")}}`;
  }

  _eLista(doc, chave) {
    return Object.hasOwn(this.docs[doc].listas || {}, chave);
  }

  /** {tabela: Map(chave -> [ordem, texto])} do documento; geral é o resto do topo. */
  _linhas(doc, d) {
    const tabelas = this._tabelas(doc);
    const out = { geral: new Map(), ...Object.fromEntries(Object.values(tabelas).map((t) => [t, new Map()])) };
    Object.entries(d).forEach(([k, v], lugar) => {
      const texto = JSON.stringify(v);
      if (texto === undefined) return; // o JSON também deixa de fora
      const lista = this._eLista(doc, k);
      if (!Object.hasOwn(tabelas, k) || (lista ? !Array.isArray(v) : !objeto(v) || !Object.keys(v).every(inteiro))) {
        out.geral.set(naGeral(k), [lugar, texto]);
        return;
      }
      const tabela = tabelas[k];
      const linhas = out[tabela];
      out.geral.set(`@${k}`, [lugar, JSON.stringify({ tabela })]);
      if (lista)
        v.forEach((x, n) => {
          let id = objeto(x) && (typeof x.id === "string" || typeof x.id === "number") ? String(x.id) : "";
          if (!id || !inteiro(id) || linhas.has(id)) for (id = `#${n}`; linhas.has(id); ) id += "#";
          linhas.set(id, [n, JSON.stringify(x) ?? "null"]);
        });
      else Object.entries(v).forEach(([ch, x], n) => x !== undefined && linhas.set(ch, [n, JSON.stringify(x)]));
    });
    return out;
  }

  /** Põe estes documentos ([{doc, d, sha}]; sha: o do arquivo de onde veio) no banco, juntos, e só o que mudou. Devolve quantas linhas mexeu. */
  _escrever(arq, docs) {
    const daqui = arq === this.arquivo;
    const marcas = new Map();
    const mexeu = this._com(arq, (c) => {
      if (daqui && this.semDesenho) {
        this._desenho(c);
        this.semDesenho = false;
      }
      return this._junto(c, () => {
        const { id } = this._dele(c);
        let n = 0;
        for (const { doc, d, sha } of docs) {
          n += this._por(c, doc, d, id, marcas);
          if (!sha) continue;
          this._conferirIgual(c, doc, d);
          this._meta(c, { [`antes:${doc}`]: sha });
        }
        return n;
      });
    });
    if (daqui) for (const [doc, m] of marcas) this.marcas.set(doc, m);
    return mexeu;
  }

  _por(c, doc, d, id, marcas) {
    const linhas = this._linhas(doc, d);
    const { vez = 0 } = c.prepare("SELECT vez FROM docs WHERE doc = ?").get(doc) || {};
    const m = this.marcas.get(doc);
    const antes = m && m.id === id && m.vez === vez ? m.tabelas : this._reler(c, doc, Object.keys(linhas));
    const agora = {};
    let mexeu = 0;
    for (const [t, novas] of Object.entries(linhas)) {
      const geral = t === "geral";
      const onde = geral ? "doc = ? AND chave = ?" : "id = ?";
      const pre = geral ? [doc] : [];
      const sai = c.prepare(`DELETE FROM ${t} WHERE ${onde}`);
      const anda = c.prepare(`UPDATE ${t} SET ordem = ? WHERE ${onde}`);
      const entra = c.prepare(`INSERT OR REPLACE INTO ${t} VALUES (${geral ? "?, " : ""}?, ?, ?)`);
      agora[t] = new Map();
      for (const k of antes[t].keys()) {
        if (novas.has(k)) continue;
        sai.run(...pre, k);
        mexeu++;
      }
      for (const [k, [ordem, texto]] of novas) {
        const [ordemDeAntes, marcaDeAntes] = antes[t].get(k) || [];
        const nova = marca(texto);
        agora[t].set(k, [ordem, nova]);
        if (ordemDeAntes === ordem && marcaDeAntes === nova) continue;
        if (marcaDeAntes === nova) anda.run(ordem, ...pre, k);
        else entra.run(...pre, k, ordem, texto);
        mexeu++;
      }
    }
    c.prepare("INSERT OR REPLACE INTO docs VALUES (?, ?, ?)").run(doc, horaDaCasa(), vez + 1);
    marcas.set(doc, { id, vez: vez + 1, tabelas: agora });
    return mexeu;
  }

  /** O que está no banco agora, como as marcas da memória. */
  _reler(c, doc, tabelas) {
    const linhas = (t) => (t === "geral" ? c.prepare("SELECT chave AS k, ordem, dados FROM geral WHERE doc = ?").all(doc) : c.prepare(`SELECT id AS k, ordem, dados FROM ${t}`).all());
    return Object.fromEntries(tabelas.map((t) => [t, new Map(linhas(t).map((r) => [r.k, [r.ordem, marca(r.dados)]]))]));
  }

  /** Guarda o documento. Devolve quantas linhas mudaram. */
  gravar(doc, d) {
    return this._vigia(() => {
      if (this.ruim) throw new Estragou(this.ruim);
      const onde = this._onde();
      if (onde === "arquivos") {
        this._gravarAntigo(doc, d);
        return 1;
      }
      if (onde === "nada") {
        // uma casa nova: o banco vazio, montado ao lado (nunca um arquivo pela metade)
        fs.mkdirSync(this.pasta, { recursive: true });
        this._montarAoLado((novo) => this._criar(novo));
        this.olhou = true;
      }
      return this._escrever(this.arquivo, [{ doc, d }]);
    });
  }

  // ---------------------------------------------------------------- conferir, voltar e copiar

  /**
   * "" quando o banco está inteiro e todos os documentos abrem (ou não há banco); senão, o que há de errado. Ocupado por outro programa não
   * é estragado: dá erro.
   */
  conferir(arq = this.arquivo) {
    if (!fs.existsSync(arq)) return "";
    let ruim = "";
    try {
      this._com(arq, (c) => {
        this._dele(c);
        const r = c.prepare("PRAGMA quick_check(1)").get().quick_check;
        if (r !== "ok") throw new Estragou(r);
        for (const { doc } of c.prepare("SELECT doc FROM docs").all()) if (Object.hasOwn(this.docs, doc)) JSON.parse(this._montar(c, doc));
      });
    } catch (err) {
      if (err.code === "EBUSY") throw err;
      ruim = err.message.slice(0, 200);
    }
    if (arq === this.arquivo) this.ruim = ruim;
    return ruim;
  }

  /** A cópia do dia, quando está inteira: {em (ISO), dados: o documento principal dela}; senão, null. */
  copiaBoa() {
    if (!fs.existsSync(this.copia) || this.conferir(this.copia)) return null;
    try {
      return { em: fs.statSync(this.copia).mtime.toISOString(), dados: this._lerDe(this.copia, this.principal) };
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
    let ruim = "";
    try {
      ruim = this.conferir();
      if (ruim) ruim = this.conferir(); // o cartão que não leu uma vez não é um banco estragado
      if (!ruim) this._onde();
    } catch (err) {
      if (err.code !== "BANCO_RUIM") throw err;
      ruim = err.message;
    }
    return ruim ? this._refazer(doc, d) : this.gravar(doc, d);
  }

  /** Os outros documentos vêm do banco ruim, os que ainda se leem inteiros; os que não, da cópia do dia. */
  _refazer(oNovo, d) {
    const docs = [{ doc: oNovo, d }];
    for (const doc of Object.keys(this.docs)) if (doc !== oNovo) tenta(() => docs.push({ doc, d: this._lerDe(this.arquivo, doc) }));
    this._montarAoLado((novo) => {
      if (fs.existsSync(this.copia) && !this.conferir(this.copia)) {
        fs.copyFileSync(this.copia, novo);
        fs.chmodSync(novo, 0o600);
        this._com(novo, (c) => {
          this._meta(c, { id: crypto.randomBytes(8).toString("hex") }); // outro banco: nenhuma marca da memória serve por engano
          this._desenho(c);
        });
      } else this._criar(novo);
      this._escrever(novo, docs);
      this._conferirNovo(novo, docs);
    });
    Object.assign(this, { olhou: true, semDesenho: false, ruim: "" });
    for (const avisar of this.aoRefazer) avisar();
  }

  /** Uma cópia inteira do banco, feita pelo próprio SQLite. */
  _copiar(novo) {
    this._vazio(novo);
    this._com(this.arquivo, (c) => c.prepare("VACUUM INTO ?").run(novo));
  }

  /** Uma vez por dia, o <app>-copia.db. Só com o banco inteiro (senão, Estragou): a boa nunca é trocada por uma ruim. Devolve se copiou. */
  copiaDoDia(horas = 24) {
    if (this._vigia(() => this._onde()) !== "banco") return false;
    if (fs.existsSync(this.copia) && Math.abs(Date.now() - fs.statSync(this.copia).mtimeMs) < horas * 3600000) return false;
    if (this.conferir()) throw new Estragou(this.ruim);
    this._montarAoLado((novo) => this._copiar(novo), this.copia);
    return true;
  }

  /**
   * Os bytes de uma cópia do banco, para abrir em outro programa. filtro(doc, dados): o documento como ele vai na cópia (null: não vai);
   * a cópia nasce só com o que ele deixou, e nada do resto fica nela.
   */
  baixar(filtro = null) {
    const arq = this.paraBaixar;
    this._tirar(arq);
    try {
      if (!filtro && this._onde() === "banco") this._copiar(arq);
      else {
        const docs = Object.keys(this.docs)
          .map((doc) => ({ doc, d: this.lerSe(doc) }))
          .filter((x) => Object.keys(x.d).length)
          .map(({ doc, d }) => ({ doc, d: filtro ? filtro(doc, d) : d }));
        this._criar(arq);
        this._escrever(arq, docs.filter((x) => x.d));
      }
      return fs.readFileSync(arq);
    } finally {
      this._tirar(arq);
    }
  }
}
