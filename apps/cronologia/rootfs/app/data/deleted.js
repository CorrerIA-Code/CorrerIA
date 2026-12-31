// O que a pessoa apaga pelo app (na tela, no
// Selecionar e pelo CorrerIA) fica no banco (data/tables.js) o prazo que a casa escolheu, como o calendário o mostrava: a série com os dias tirados e os mudados, só um
// dia dela, ou ela de um dia em diante. Os anexos da série inteira esperam em /data/apagados/<id>. O Trazer de volta cria de novo (data/bring-back.js),
// e as marcações, os pontos, os avisos e os anexos seguem para o evento novo, como numa troca (data/swap-event.js). O que o app apaga por conta própria
// (a cópia, a troca, as férias, o Começar do zero) não passa por aqui. Não vai no Exportar nem no backup. Um erro ao ler ou gravar só vai para o
// log: nunca segura nem derruba o pedido de apagar. O que não deu para ler nunca é gravado por cima.
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { foldText, parseKind } from "../services/kinds.js";
import { seriesOf, timesOf, ownerOf, compare, sameThing, onDay, msFrom, dayOf, turnDay } from "./series.js";
import { createSeries } from "./bring-back.js";
import { HA_DOWN } from "../shared/ha.js";
import { daysOf } from "../shared/kept-copies.js";

const DAY = 86400000;
const ORPHAN = 30 * DAY; // a pasta de anexos sem dono
const CREATE = 1; // o que o calendário deixa fazer (supported_features)
const error = (code, message) => Object.assign(new Error(message), { code });
const itemOk = (x) =>
  !!x && Number.isFinite(x.em) && ["id", "cal", "uid"].every((k) => typeof x[k] === "string" && x[k]) && Array.isArray(x.series) && x.series.length > 0 && x.series.every((s) => !!s && typeof s.start === "string" && typeof s.end === "string");
const sameName = (a, b) => foldText(a.summary) === foldText(b.summary);

export class Deleted {
  /**
   * dir: a pasta /data, com os anexos dos apagados; banco: o shared/database.js; home: a casa (os eventos lidos, os calendários e as trocas); arquivos: os anexos (data/attached-files.js); nome(id): o
   * nome do calendário; dizer(err): o erro como a pessoa o lê; agora: o relógio; espera (ms): quanto o Apagar espera pela leitura.
   */
  constructor({ dir, banco: bank, log, home, arquivos: files, nome: name = (id) => id, dizer: say = (err) => err.message, agora: now = () => Date.now(), espera: waits = 8000, options = () => ({}) }) {
    Object.assign(this, { banco: bank, log, home, arquivos: files, nome: name, dizer: say, agora: now, espera: waits, options, itens: [], faltaLer: true });
    this.pastas = path.join(dir, "apagados");
    bank.aoRefazer.push(() => this.gravar());
    try {
      this._read();
    } catch (err) {
      log.warn(`Não consegui ler os apagados: ${err.message}. Tento de novo antes de gravar.`);
    }
  }

  /** O que está no banco entra na memória, uma vez, atrás do que já estiver nela. */
  _read() {
    if (!this.faltaLer) return;
    const { itens: items } = this.banco.lerSe("apagados");
    this.itens.push(...(Array.isArray(items) ? items : []).filter((x) => itemOk(x) && !this.itens.some((y) => y.id === x.id)));
    this.faltaLer = false;
  }

  // ------------------------------------------------------------------ o que sai

  /**
   * Antes de apagar: o evento como está no calendário, na forma do arquivo; null: ninguém sabe como ele era. O que o app já tem lido
   * basta para um dia e para uma parte da série (o Selecionar apaga vários de uma vez); a série inteira é lida de novo, porque volta
   * também com o que passou, de um ano para cá. uid, rid e proximos: os do data/swap-event.js; raw: o evento como quem pediu o conhece.
   */
  async olha(o) {
    try {
      return await this._peek(o);
    } catch (err) {
      this.log.warn(`Apagados: não consegui ler ${o.uid} de ${o.cal}: ${err.message}`);
      return null;
    }
  }

  async _peek({ cal, uid, rid = "", proximos: upcoming = false, raw = null }) {
    const home = this.home.trocas.casa();
    const dele = (itemList) => itemList.filter((e) => ownerOf(e) === uid);
    const has = (itemList) => itemList.some((e) => !rid || e.recurrence_id === rid);
    let times = dele(this.home.eventosDe(cal));
    const whole = !rid && [raw, ...times].some((e) => e && e.rrule);
    if (whole || !has(times)) {
      const day = raw ? dayOf(raw.start) : turnDay(rid);
      const readItems = dele(await this.onTime(home.perto(cal, day ? [day] : [], whole || upcoming || !day)));
      if (has(readItems)) times = readItems;
    }
    if (!has(times)) times = raw ? [{ ...raw, uid, ...(rid ? { recurrence_id: rid } : {}) }] : [];
    if (!times.length) return null;
    const cutoff = rid ? times.find((e) => e.recurrence_id === rid) : null;
    if (cutoff) times = upcoming ? times.filter((e) => msFrom(e.start) >= msFrom(cutoff.start)) : [{ ...cutoff, rrule: "" }];
    // (o que o app tem lido vai mais longe do que a conta dos dias tirados)
    const near = times.filter((e) => dayOf(e.start) <= home.ate);
    const seriesList = seriesOf(near.length ? near : times, near.length ? { ate: home.ate } : {});
    return {
      cal,
      uid,
      ...(cutoff ? { rid, escopo: upcoming ? "proximos" : "vez" } : {}),
      ...(!rid && this.home.store.data.vez[`${cal}|${uid}`] ? { vez: this.home.store.data.vez[`${cal}|${uid}`] } : {}), // De quem é a vez (o Revezar)
      ...(!rid && (this.home.store.data.folhas || {})[`${cal}|${uid}`] ? { folha: this.home.store.data.folhas[`${cal}|${uid}`] } : {}), // O Como se faz
      series: [...seriesList.filter((s) => s.rrule), ...seriesList.filter((s) => !s.rrule)].map(({ uid: _, ...s }) => s),
    };
  }

  /** O que o calendário respondeu a tempo; sem resposta, nada. */
  async onTime(reading) {
    let clock;
    const tookLong = new Promise((r) => (clock = setTimeout(r, this.espera, [])));
    try {
      return await Promise.race([reading.catch(() => []), tookLong]);
    } finally {
      clearTimeout(clock);
    }
  }

  /** Saiu do calendário: fica aqui por 30 dias, com os anexos da série inteira (os de uma parte continuam com ela). Devolve o id. */
  saiu(x) {
    const id = crypto.randomBytes(6).toString("hex");
    let attachments = null;
    try {
      if (!x.rid && this.arquivos) attachments = this.arquivos.tirarPara(`${x.cal}|${x.uid}`, this.pasta(id));
    } catch (err) {
      this.log.warn(`Apagados: os anexos de «${x.series[0].summary}» não vieram: ${err.message}`);
    }
    this.itens = [{ id, em: this.agora(), nome: this.nome(x.cal), ...x, ...(attachments ? { anexos: attachments } : {}) }, ...this.itens];
    this.gravar();
    return id;
  }

  // ------------------------------------------------------------------ o que volta

  /** Os que estão no prazo que a casa escolheu, o mais novo primeiro. */
  validItems() {
    const limit = this.agora() - daysOf(this.options(), "apagados_dias") * DAY;
    return this.itens.filter((x) => x.em > limit);
  }

  /** O calendário existe e deixa criar (sem a lista deles, o Home Assistant acabou de abrir: não se sabe). */
  isAccepted(cal) {
    return !this.home.calState().size || !!(this.home.features(cal) & CREATE);
  }

  /** Para a tela e o CorrerIA. sem: o calendário dele não existe mais, ou não deixa criar; escopo: "vez" (só um dia da série) ou "proximos". */
  lista() {
    return this.validItems().map((x) => {
      const [s] = x.series;
      const isAccepted = this.isAccepted(x.cal);
      return {
        id: x.id,
        em: x.em,
        cal: x.cal,
        calendario: isAccepted ? this.nome(x.cal) : x.nome || x.cal,
        ...(isAccepted ? {} : { sem: true }),
        tipo: (parseKind(s.description) || {}).kind || "evento",
        ...(x.escopo ? { escopo: x.escopo } : {}),
        summary: s.summary,
        start: s.start,
        end: s.end,
        ...(s.rrule ? { rrule: s.rrule } : {}),
      };
    });
  }

  /**
   * Trazer de volta: cria de novo no calendário de antes, ou em para (o de antes não existe mais, e a pessoa escolheu outro). O que já
   * está lá não entra em dobro. Devolve {voltaram, haviam: os que já estavam lá, calendario: o nome do último, cals: [os que mudaram],
   * falhas: [{nome, erro}], faltou: os dias de uma série que ficaram como os outros, ou a mais, como no data/bring-back.js}.
   */
  async goBack(ids, to = "") {
    const whichOnes = this.validItems().filter((x) => [].concat(ids).includes(x.id));
    if (!whichOnes.length) throw error("not_found", "Já voltou, ou passou dos 30 dias.");
    const out = { voltaram: 0, haviam: 0, calendario: "", cals: [], falhas: [], faltou: [] };
    for (const cal of new Set(whichOnes.map((x) => to || x.cal))) {
      const theirs = whichOnes.filter((x) => (to || x.cal) === cal);
      try {
        await this._goBack(cal, theirs, out);
      } catch (err) {
        const text = this.dizer(err);
        out.falhas.push(...theirs.filter((x) => this.itens.includes(x)).map((x) => ({ nome: x.series[0].summary, erro: text })));
      }
    }
    return out;
  }

  async _goBack(cal, theirs, out) {
    if (!this.isAccepted(cal)) throw error("sem_calendario", `O calendário ${theirs[0].cal === cal ? theirs[0].nome || cal : this.nome(cal)} não está mais aqui. Escolha outro.`);
    const home = this.home.trocas.casa();
    const readSet = await home.ler(cal, Math.min(...theirs.flatMap((x) => x.series).map((s) => msFrom(s.start))));
    const current = seriesOf(readSet, { ate: home.ate });
    const were = out.voltaram;
    const isReady = (x, la, times) => {
      this.segue(x, cal, la, times, readSet);
      this.itens = this.itens.filter((i) => i !== x);
      this.gravar();
      if (!out.cals.includes(cal)) out.cals.push(cal);
      Object.assign(out, { voltaram: out.voltaram + 1, calendario: this.nome(cal) });
    };
    const stillMissing = theirs.filter((x) => {
      const la = this.alreadyThere(x, readSet, current);
      if (la) out.haviam++, isReady(x, la, timesOf(readSet, ownerOf(la)));
      return !la;
    });
    if (stillMissing.length) {
      const { criadas: created, iguais: equal, aMais: extra, erro: why } = await createSeries(cal, stillMissing.flatMap((x) => x.series), home, { lidos: readSet, chaves: true });
      for (const x of stillMissing) {
        const [main, ...otherOnes] = x.series.map((s) => created.find((c) => c.serie === s));
        if (!main) out.falhas.push({ nome: x.series[0].summary, erro: this.dizer(why || error("ha_error", HA_DOWN)) });
        else {
          // (o dia solto que não se soube de qual era: um evento à parte, com a marca do dia dele)
          for (const c of otherOnes) if (c && c.la && !main.vezes.has(dayOf(c.serie.start))) main.vezes.set(dayOf(c.serie.start), { uid: ownerOf(c.la), vez: c.la.start });
          isReady(x, main.la, main.vezes);
        }
      }
      for (const [reason, days] of [["dia_igual", equal], ["dia_a_mais", extra]]) if (days.length) out.faltou.push({ nome: this.nome(cal), eventos: days.length, motivo: reason, quais: days.slice(0, 3).map((d) => d.summary) });
    }
    if (theirs.some((x) => parseKind(x.series[0].description))) this.home.noteCalendar(cal);
    this.home.refreshCalendar(cal);
    this.home.changed();
    this.log.info(`Apagados: ${out.voltaram - were} de ${theirs.length} de volta em ${cal}`);
  }

  /** O mesmo, já no calendário: um backup o trouxe, ou alguém o criou de novo. */
  alreadyThere(x, readSet, current) {
    const [s] = x.series;
    if (x.escopo === "vez") return readSet.find((e) => msFrom(e.start) === msFrom(s.start) && sameThing(e, s)) || null;
    return compare([{ ...s, uid: x.rid ? "" : x.uid }], current)[0].la;
  }

  /** O que é dele vai para o evento novo (la), como numa troca; o calendário que ainda não o mostrou diz o uid numa das próximas leituras. */
  segue(x, cal, la, times, readSet) {
    const { trocas: swaps } = this.home;
    const [s] = x.series;
    const src = x.rid ? swaps.atual(x.cal, x.uid) : { cal: x.cal, uid: x.uid }; // a série de onde o dia saiu pode ter outro uid agora
    if (x.vez) this.home.store.setVez(`${x.cal}|${x.uid}`, x.vez); // e segue com o resto para o evento novo
    if (x.folha) this.home.como.put(`${x.cal}|${x.uid}`, x.folha);
    try {
      if (x.anexos) this.arquivos.porDe(this.pasta(x.id), x.anexos, la ? `${cal}|${ownerOf(la)}` : `${src.cal}|${src.uid}`);
    } catch (err) {
      this.log.warn(`Apagados: os anexos de «${s.summary}» não voltaram: ${err.message}`);
    }
    if (la && src.cal === cal && src.uid === ownerOf(la)) return; // voltou por fora daqui, o mesmo
    const t = {
      em: new Date(this.agora()).toISOString(),
      ...src,
      para: cal,
      antes: x.escopo === "vez" ? { ...s, start: onDay(s.start, turnDay(x.rid) || dayOf(s.start)) } : s,
      depois: s,
      passo: "seguir",
      ...(x.rid ? { rid: x.rid } : {}),
      ...(x.escopo === "proximos" ? { proximos: true } : {}),
    };
    if (la) swaps.segue(t, la, times);
    else swaps.lista.push({ ...t, novo: "", havia: [...new Set([src.uid, ...readSet.filter((e) => sameName(e, s)).map(ownerOf)])] });
    swaps.grava();
  }

  // ------------------------------------------------------------------ o arquivo

  pasta(id) {
    return path.join(this.pastas, id);
  }

  /** O Restaurar e o Importar trouxeram (trocas: as do data/bring-back.js, de cada uid de antes para o novo): saem daqui. */
  voltou(swaps) {
    this.stays((x) => x.rid || !swaps.has(`${x.cal}|${x.uid}`));
  }

  /** Os que fizeram 30 dias saem, com os anexos. */
  limpa() {
    const ok = new Set(this.validItems());
    this.stays((x) => ok.has(x));
  }

  /** Começar do zero: a lista, até a que não deu para ler, e todas as pastas. */
  zerar() {
    const existed = this.itens.length || this.faltaLer;
    Object.assign(this, { itens: [], faltaLer: false });
    if (existed) this.gravar();
    this._removeFolders(() => true);
  }

  /**
   * Só os que ficam, e as pastas deles. Uma sem dono é de um pedido que parou no meio ou de uma lista que se perdeu (o banco estragou, e
   * a cópia dele é de ontem): essa espera 30 dias.
   */
  stays(who) {
    const theyLeave = new Set(this.itens.filter((x) => !who(x)).map((x) => x.id));
    if (theyLeave.size) {
      this.itens = this.itens.filter((x) => !theyLeave.has(x.id));
      if (!this.gravar()) return; // a lista de antes ainda está no banco: as pastas esperam
    }
    const ids = new Set(this.itens.map((x) => x.id));
    const stale = (d) => this.agora() - fs.statSync(this.pasta(d)).ctimeMs > ORPHAN;
    if (!this.faltaLer) this._removeFolders((d) => !ids.has(d) && (theyLeave.has(d) || stale(d)));
  }

  _removeFolders(leaves) {
    try {
      if (fs.existsSync(this.pastas)) for (const d of fs.readdirSync(this.pastas)) if (leaves(d)) fs.rmSync(this.pasta(d), { recursive: true, force: true });
    } catch (err) {
      this.log.warn(`Apagados: a limpeza falhou: ${err.message}`);
    }
  }

  /** Devolve se gravou. */
  gravar() {
    try {
      this._read();
      this.banco.gravar("apagados", { versao: 1, itens: this.itens });
      return true;
    } catch (err) {
      this.log.warn(`Não consegui gravar os apagados: ${err.message}`);
      return false;
    }
  }
}
