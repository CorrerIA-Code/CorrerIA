// Os dados da casa nos três apps em Node: abrir (e o que fazer quando não abrem), gravar, a cópia do dia e as Versões
// anteriores. O que são os dados, e como se arrumam, é de cada app (data/store.js).
import fs from "node:fs";
import path from "node:path";
import { DadosAviso, quandoFoi, TENTAR_DE_NOVO, tirar } from "./dados-aviso.js";

export const MAX_VERSIONS = 3; // de cada tipo, em /data/versoes
const VERSION_EVERY = 10 * 60 * 1000;

const pad = (n, k = 2) => String(n).padStart(k, "0");
/** 20261228-140501: o dia e a hora de uma versão; com os milésimos, 20261228-140501123. */
export const stamp = (d = new Date(), ms = false) =>
  `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}${ms ? pad(d.getMilliseconds(), 3) : ""}`;

export class StoreBase {
  /**
   * Abre os dados. banco: o bancoDoApp dele. -> {raw, nova, porque, ocupado}: o que há, se é casa nova, por que não abriu e se é
   * outro programa que segura o banco (que está bom: nada fica no lugar dele).
   */
  _abre(dir, log, chave, abreBanco) {
    this.chave = chave;
    this.versionsDir = path.join(dir, "versoes");
    this.log = log;
    this.timer = null;
    this.lastVersion = 0;
    fs.mkdirSync(dir, { recursive: true });
    this.banco = abreBanco(dir, log, (texto) => this._ficouDeFora(texto));
    this.arquivo = new DadosAviso(path.join(dir, `${chave}.json`), log, this.banco); // os dados que não abrem, a gravação que falha e o recado na tela
    try {
      return { raw: this._ler(), nova: false, porque: "", ocupado: false };
    } catch (err) {
      // o que não abria e sumiu antes de o app gravar a versão que voltou (faltou luz) também não é casa nova
      const nova = err.code === "ENOENT" && !this.arquivo.voltou;
      return { raw: null, nova, porque: nova ? "" : err.message, ocupado: err.code === "EBUSY" };
    }
  }

  /** Os dados do banco; se o cartão falhou uma vez, de novo. */
  _ler() {
    try {
      return this.banco.ler("dados");
    } catch (err) {
      if (err.code === "ENOENT" || err instanceof SyntaxError) throw err;
      return this.banco.ler("dados");
    }
  }

  /** Os dados abriram, mas um pedaço do banco não presta: ele é refeito com eles. */
  _conferirBanco(regrava = () => this.flush({ version: false })) {
    try {
      const ruim = this.banco.conferir();
      if (!ruim) return;
      this.arquivo.refazer(ruim);
      regrava();
    } catch (err) {
      this.log.warn(`Não consegui conferir o banco: ${err.message}`);
    }
  }

  /** Os dados de uma cópia, arrumados. */
  _arruma(dados) {
    return dados;
  }

  /**
   * O que há de mais novo que abre: uma versão anterior (/data/versoes) ou a cópia do dia do banco. {name, data, em}, ou null. A
   * versão que ficou de fora (de outra linha do tempo) só serve sem nenhuma outra. O que serve: _serve(dados), de cada app.
   */
  _lastGoodVersion() {
    const c = this.banco.copiaBoa();
    const copia = c && this._serve(c.dados) ? { name: path.basename(this.banco.copia), data: this._arruma(c.dados), em: c.em } : null;
    const nomes = this._nomesDasVersoes().reverse();
    const deFora = (f) => f.endsWith("-ficou-de-fora.json");
    for (const name of [...nomes.filter((f) => !deFora(f)), ...nomes.filter(deFora)]) {
      if (copia && (deFora(name) || copia.em > quandoFoi(name))) return copia;
      try {
        const data = JSON.parse(fs.readFileSync(path.join(this.versionsDir, name), "utf8"));
        if (this._serve(data)) return { name, data: this._arruma(data), em: quandoFoi(name) };
      } catch {
        /* esta também não abre: a de antes */
      }
    }
    return copia;
  }

  /** Os arquivos de /data/versoes, do mais velho para o mais novo. */
  _nomesDasVersoes() {
    try {
      return fs
        .readdirSync(this.versionsDir)
        .filter((f) => f.startsWith(`${this.chave}-`) && f.endsWith(".json"))
        .sort();
    } catch {
      return []; // nenhuma ainda
    }
  }

  /** Copies the data as they are in the banco to /data/versoes (at most every 10 min unless forced); `extra` is added to the copy. */
  version(reason = "auto", force = false, extra = null) {
    if (!this._horaDeVersao(force)) return null;
    // o que não abre não vira versão (ele já está guardado ao lado e tiraria uma boa das 3)
    if (this.arquivo.ruim) return null;
    try {
      const name = this._guardaVersao(reason, JSON.stringify({ ...this.banco.ler("dados"), ...extra }));
      this.lastVersion = Date.now();
      return name;
    } catch (err) {
      if (err.code !== "ENOENT") this.log.warn(`Não consegui guardar uma versão: ${err.message}`);
      return null;
    }
  }
  _horaDeVersao(force) {
    return force || Date.now() - this.lastVersion >= VERSION_EVERY;
  }

  _nomeDaVersao(reason) {
    return `${this.chave}-${stamp()}-${reason}.json`;
  }

  /** Uma versão a mais em /data/versoes; as mais velhas saem. O nome dela. */
  _guardaVersao(reason, texto) {
    fs.mkdirSync(this.versionsDir, { recursive: true });
    const name = this._nomeDaVersao(reason);
    try {
      fs.writeFileSync(path.join(this.versionsDir, name), texto, { mode: 0o600 });
      this.trimVersions();
      return name;
    } catch (err) {
      tirar(path.join(this.versionsDir, name)); // cortada no meio, tiraria uma boa das 3
      throw err;
    }
  }
  _ficouDeFora(texto) {
    return this._guardaVersao("ficou-de-fora", texto);
  }

  /** As automáticas e as de antes de importar, restaurar ou apagar contam à parte: uma automática nunca tira a de antes. */
  trimVersions() {
    const all = this._nomesDasVersoes();
    for (const auto of [true, false]) {
      const grupo = all.filter((f) => f.endsWith("-auto.json") === auto);
      for (const old of grupo.slice(0, Math.max(0, grupo.length - MAX_VERSIONS))) fs.rmSync(path.join(this.versionsDir, old), { force: true });
    }
  }

  /** Grava daqui a pouco: o que muda em seguida vai junto. */
  save(ms = 400) {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.flush(), ms);
  }

  flush({ version = true } = {}) {
    clearTimeout(this.timer);
    this.timer = null;
    if (version && !this.arquivo.falha) this.version("auto");
    this._antesDeGravar();
    // não gravou (o disco cheio): a tela diz, e o app tenta de novo; as versões boas ficam como estão até lá
    if (this.arquivo.gravar(this.data)) return this._gravou();
    if (this.arquivo.naoAbriu) return;
    this.timer = setTimeout(() => this.flush(), TENTAR_DE_NOVO);
    if (this.timer.unref) this.timer.unref();
  }
  _antesDeGravar() {}
  _gravou() {}

  /** Uma vez por dia, a cópia do banco; e o banco que estragou com o app aberto é refeito com o que está na memória. */
  copiaDoDia() {
    if (this.arquivo.naoAbriu) return;
    try {
      this.banco.copiaDoDia();
    } catch (err) {
      this.log.warn(`Não consegui fazer a cópia do dia do banco: ${err.message}`);
    }
    if (this.banco.ruim) this.flush({ version: false });
  }

  /** The ids of the registry of Home Assistant ({id: todo.x}); a gone one leaves when another list takes its name. */
  setIds(ids) {
    const agora = new Set(Object.values(ids));
    const antes = this.data.ids || {};
    const next = { ...Object.fromEntries(Object.entries(antes).filter(([k, id]) => !(k in ids) && !agora.has(id))), ...ids };
    if (JSON.stringify(next) === JSON.stringify(antes)) return;
    this.data.ids = next;
    this.save();
  }
}
