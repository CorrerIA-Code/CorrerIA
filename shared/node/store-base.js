// Os dados da casa nos três apps em Node: abrir (e o que fazer quando não abrem), gravar, a cópia do dia e as Versões
// anteriores. O que são os dados, e como se arrumam, é de cada app (data/store.js).
import fs from "node:fs";
import path from "node:path";
import { howMany } from "./kept-copies.js";
import { NoticeData, whenItWas, TRY_AGAIN, remove } from "./data-notice.js";

const VERSION_EVERY = 10 * 60 * 1000;

const pad = (n, k = 2) => String(n).padStart(k, "0");
/** 20261228-140501: o dia e a hora de uma versão; com os milésimos, 20261228-140501123. */
export const stamp = (d = new Date(), ms = false) =>
  `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}${ms ? pad(d.getMilliseconds(), 3) : ""}`;

export class StoreBase {
  /**
   * Abre os dados. banco: o appDatabase dele. -> {raw, nova, porque, ocupado}: o que há, se é casa nova, por que não abriu e se é
   * outro programa que segura o banco (que está bom: nada fica no lugar dele).
   */
  _opens(dir, log, key, openDatabase) {
    this.chave = key;
    this.versionsDir = path.join(dir, "versoes");
    this.log = log;
    this.timer = null;
    this.lastVersion = 0;
    fs.mkdirSync(dir, { recursive: true });
    this.banco = openDatabase(dir, log, (text) => this._leftOut(text));
    this.arquivo = new NoticeData(path.join(dir, `${key}.json`), log, this.banco); // os dados que não abrem, a gravação que falha e o recado na tela
    try {
      return { raw: this._read(), nova: false, porque: "", ocupado: false };
    } catch (err) {
      // o que não abria e sumiu antes de o app gravar a versão que voltou (faltou luz) também não é casa nova
      const newOne = err.code === "ENOENT" && !this.arquivo.voltou;
      return { raw: null, nova: newOne, porque: newOne ? "" : err.message, ocupado: err.code === "EBUSY" };
    }
  }

  /** Os dados do banco; se o cartão falhou uma vez, de novo. */
  _read() {
    try {
      return this.banco.ler("dados");
    } catch (err) {
      if (err.code === "ENOENT" || err instanceof SyntaxError) throw err;
      return this.banco.ler("dados");
    }
  }

  /** Os dados abriram, mas um pedaço do banco não presta: ele é refeito com eles. */
  _checkDatabase(rewrites = () => this.flush({ version: false })) {
    try {
      const bad = this.banco.conferir();
      if (!bad) return;
      this.arquivo.refazer(bad);
      rewrites();
    } catch (err) {
      this.log.warn(`Não consegui conferir o banco: ${err.message}`);
    }
  }

  /** Os dados de uma cópia, arrumados. */
  _tidies(data) {
    return data;
  }

  /**
   * O que há de mais novo que abre: uma versão anterior (/data/versoes) ou a cópia do dia do banco. {name, data, em}, ou null. A
   * versão que ficou de fora (de outra linha do tempo) só serve sem nenhuma outra. O que serve: _serve(dados), de cada app.
   */
  _lastGoodVersion() {
    const c = this.banco.goodBackup();
    const backup = c && this._serve(c.dados) ? { name: path.basename(this.banco.copia), data: this._tidies(c.dados), em: c.em } : null;
    const names = this._versionNames().reverse();
    const fromOutside = (f) => f.endsWith("-ficou-de-fora.json");
    for (const name of [...names.filter((f) => !fromOutside(f)), ...names.filter(fromOutside)]) {
      if (backup && (fromOutside(name) || backup.em > whenItWas(name))) return backup;
      try {
        const data = JSON.parse(fs.readFileSync(path.join(this.versionsDir, name), "utf8"));
        if (this._serve(data)) return { name, data: this._tidies(data), em: whenItWas(name) };
      } catch {
        /* esta também não abre: a de antes */
      }
    }
    return backup;
  }

  /** Os arquivos de /data/versoes, do mais velho para o mais novo. */
  _versionNames() {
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
    if (!this._versionTime(force)) return null;
    // o que não abre não vira versão (ele já está guardado ao lado e tiraria uma boa das 3)
    if (this.arquivo.ruim) return null;
    try {
      const name = this._storesVersion(reason, JSON.stringify({ ...this.banco.ler("dados"), ...extra }));
      this.lastVersion = Date.now();
      return name;
    } catch (err) {
      if (err.code !== "ENOENT") this.log.warn(`Não consegui guardar uma versão: ${err.message}`);
      return null;
    }
  }
  /** Já há dados gravados? O que não se conseguiu ler é sim: a cópia de antes é do que está na memória. */
  _hasData() {
    try {
      this.banco.ler("dados");
      return true;
    } catch (err) {
      return err.code !== "ENOENT";
    }
  }

  /** A cópia de antes do Restaurar, do Importar e do Começar do zero: sem ela (o disco cheio é o caso comum), nada é trocado nem apagado. */
  _versionBefore(reason, extra = null) {
    if (this.arquivo.ruim || !this._hasData() || this.version(reason, true, extra)) return;
    throw Object.assign(new Error("Não consegui guardar a cópia de antes. Confira se há espaço livre e tente de novo."), { code: "no_copy" });
  }

  _versionTime(force) {
    return force || Math.abs(Date.now() - this.lastVersion) >= VERSION_EVERY; // o relógio que voltou não segura a próxima
  }

  _versionName(reason) {
    return `${this.chave}-${stamp()}-${reason}.json`;
  }

  /** Uma versão a mais em /data/versoes; as mais velhas saem. O nome dela. */
  _storesVersion(reason, text) {
    fs.mkdirSync(this.versionsDir, { recursive: true });
    const name = this._versionName(reason);
    try {
      fs.writeFileSync(path.join(this.versionsDir, name), text, { mode: 0o600 });
      this.trimVersions(name);
      return name;
    } catch (err) {
      remove(path.join(this.versionsDir, name)); // cortada no meio, tiraria uma boa das 3
      throw err;
    }
  }
  _leftOut(text) {
    return this._storesVersion("ficou-de-fora", text);
  }

  /** As opções do app: no app dos dados ou, no ResolvIA, no prefs. */
  _options() {
    return ((this.prefs || this.data) || {}).app;
  }

  /** Quantas ficam de cada tipo, em /data/versoes. */
  _keptVersions() {
    return howMany(this._options(), "versoes_guardar", this.versionsDir);
  }

  /**
   * Os nomes do mais velho para o mais novo, com o que acabou de ser feito no fim: os de data depois dele são de quando o relógio estava adiantado, e são os
   * primeiros a sair. Os do mesmo segundo são de agora também.
   */
  _lastIs(names, made) {
    const i = names.indexOf(made);
    if (i < 0) return names;
    const second = (f) => (/-(\d{8}-\d{6})/.exec(f) || [])[1];
    const now = second(made);
    const { ahead = [], same = [], undated = [] } = Object.groupBy(names.slice(i + 1), (f) => (!second(f) ? "undated" : second(f) === now ? "same" : "ahead"));
    return [...ahead, ...names.slice(0, i), ...same, made, ...undated]; // a sem data no nome, de antes, fica onde estava
  }

  /** As automáticas e as de antes de importar, restaurar ou apagar contam à parte: uma automática nunca tira a de antes. made: a que acabou de ser feita. */
  trimVersions(made = "") {
    const all = this._versionNames();
    const keep = this._keptVersions();
    for (const auto of [true, false]) {
      const group = this._lastIs(all.filter((f) => f.endsWith("-auto.json") === auto), made);
      for (const old of group.slice(0, Math.max(0, group.length - keep))) fs.rmSync(path.join(this.versionsDir, old), { force: true });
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
    this._beforeWrite();
    // não gravou (o disco cheio): a tela diz, e o app tenta de novo; as versões boas ficam como estão até lá
    if (this.arquivo.gravar(this.data)) return this._wrote();
    if (this.arquivo.naoAbriu) return;
    this.timer = setTimeout(() => this.flush(), TRY_AGAIN);
    if (this.timer.unref) this.timer.unref();
  }
  _beforeWrite() {}
  _wrote() {}

  /** Uma vez por dia, a cópia do banco; e o banco que estragou com o app aberto é refeito com o que está na memória. */
  dailyBackup() {
    if (this.arquivo.naoAbriu) return;
    try {
      this.banco.dailyBackup();
    } catch (err) {
      this.log.warn(`Não consegui fazer a cópia do dia do banco: ${err.message}`);
    }
    if (this.banco.ruim) this.flush({ version: false });
  }

  /** The ids of the registry of Home Assistant ({id: todo.x}); a gone one leaves when another list takes its name. */
  setIds(ids) {
    const now = new Set(Object.values(ids));
    const before = this.data.ids || {};
    const next = { ...Object.fromEntries(Object.entries(before).filter(([k, id]) => !(k in ids) && !now.has(id))), ...ids };
    if (JSON.stringify(next) === JSON.stringify(before)) return;
    this.data.ids = next;
    this.save();
  }
}
