// Os pontos do placar: quem ganha, os extras, os deméritos, os das tarefas do ResolvIA e a virada do período (as contas estão no score.js).
import { foldText, formatMoney, awayOn, ymdOf, everyLabel } from "./kinds.js";
import { scoreSettings, periodOf, tally, winnerOf } from "./score.js";
import { asActor } from "../helpers/actor.js";
import { toIsoDay } from "../shared/dates.js";
import { coded } from "./home-values.js";
import { ofApp } from "./phone-notices.js";
import { POINTS_MAX } from "../helpers/plenty.js";
import { NAME } from "../shared/text-sizes.js";
import { personByName } from "../shared/people-colors.js";

const HOUR = 3600000;
const MIRROR = /^espelho\|(todo\.[a-z0-9_]+)\|([^|]{1,300})$/; // os pontos de uma tarefa levada para a lista do ResolvIA
// Quem fez "*" (ou "todos"): cada pessoa do placar ganha os pontos inteiros (a primeira na chave do feito; as outras na chave com "|+N", que o
// Desfazer tira junto)
export const ALL = "*";
const isAllOfThem = (who) => who === ALL || foldText(who || "") === "todos";

export const Points = (Base) => class extends Base {
  /**
   * What the other apps (ResolvIA) need to give points: whether the scoreboard
   * is on, who plays, and which Home Assistant user is which player.
   */
  scoreboardInfo() {
    const st = scoreSettings(this.store.data.app);
    const on = !!st.enabled && st.participants.length > 0;
    const users = {};
    if (on) {
      for (const p of this.persons.values()) {
        const who = p.user_id && this.participant(p.name);
        if (who) users[p.user_id] = who;
      }
    }
    return { ativo: on, periodo: st.period, ...(st.every ? { cada: everyLabel(st.every) } : {}), participantes: on ? st.participants : [], usuarios: users };
  }

  /** cronologia_pontos, do ResolvIA (em: quando ele mandou). */
  ofResolvia(data, at) {
    return asActor({ by: this.participant(String((data && data.quem) || "")), via: "ResolvIA" }, () => this.onPoints(data, at));
  }

  /** Se já dá para fazer o que o ResolvIA mandou: o de uma tarefa levada, com o calendário dela lido. */
  canFromResolvia(data) {
    const esp = MIRROR.exec(String((data && data.chave) || ""));
    const [, r] = (esp && this.mirror && this.mirror.find(esp[1], esp[2])) || [];
    return !r || !r.cal || this.leu(r.cal);
  }

  /** Um evento para o ResolvIA; com ele fechado, espera (shared/app-messages.js). */
  paraResolvia(event, data) {
    return this.ha.send({ type: "fire_event", event_type: event, event_data: this.recados ? this.recados.guardar(event, data) : data }).catch(() => {});
  }

  /**
   * A chave dos pontos leva o dia. Concluída às 23h50 e reaberta à 0h10, os pontos estão na de ontem: por uma hora (como no ResolvIA), é ela que o
   * reabrir tira, se a de hoje não deu nada.
   */
  givenKey(key, at = Date.now()) {
    const before = key.replace(/\d{4}-\d{2}-\d{2}$/, toIsoDay(new Date(at - HOUR)));
    const e = !this.store.pointsByKey(key) && this.store.pointsByKey(before);
    return e && at - Date.parse(e.at) < HOUR ? before : key;
  }

  /**
   * Points for a to-do task, from the ResolvIA (event cronologia_pontos): {acao: somar | desfazer | trocar, chave: "resolvia|todo.x|uid|YYYY-MM-DD",
   * quem, pontos, titulo}. The same task on the same day counts once, even if it was marked here too. Em is when it was sent (with this app closed,
   * it waited: shared/app-messages.js).
   */
  onPoints(data, at = Date.now()) {
    const d = data || {};
    // Mais › Configurações › Integrações › Tarefas do ResolvIA off: nothing from there counts
    if (this.store.data.app.resolvia_on !== true) return;
    const key = String(d.chave || "");
    // a maintenance or routine taken to the ResolvIA list (Levar para o ResolvIA)
    const esp = MIRROR.exec(key);
    if (esp) {
      if (!this.mirror) return;
      const action = String(d.acao || "somar");
      const who = action === "desfazer" || action === "feita" ? "" : this.participant(String(d.quem || ""));
      if (!who && !["desfazer", "feita"].includes(action)) return this.log.warn(`Feito pelo ResolvIA por quem não está no placar: ${String(d.quem || "").slice(0, 40)}`);
      return this.mirror.onPoints(action, esp[1], esp[2], who, at).catch((err) => this.log.warn(`Levar para o ResolvIA: ${err.message}`));
    }
    if (!/^resolvia\|todo\.[a-z0-9_]+\|[^|]{1,300}\|\d{4}-\d{2}-\d{2}$/.test(key)) return this.log.warn(`Pontos com chave inválida: ${key.slice(0, 80)}`);
    const action = String(d.acao || "somar");
    if (action === "desfazer") {
      if (this.store.removePoints(this.givenKey(key, at))) this.changed();
      return;
    }
    const who = this.participant(String(d.quem || ""));
    if (!who) return this.log.warn(`Pontos para quem não está no placar: ${String(d.quem || "").slice(0, 40)}`);
    if (action === "trocar") {
      const e = this.store.pointsByKey(key);
      if (e) {
        this.store.addPoints({ ...e, who });
        this.changed();
      }
      return;
    }
    const n = Math.round(Number(d.pontos) || 0);
    if (n < 1 || n > POINTS_MAX || this.store.pointsByKey(key)) return;
    const title = String(d.titulo || "Tarefa").trim().slice(0, NAME) || "Tarefa";
    this.store.addPoints({ key, who, points: n, title, kind: "tarefa", ...this.onItsDay(at) });
    this.log.info(`+${n} para ${who}: ${title} (ResolvIA)`);
    this.changed();
  }

  /** A hora dos pontos do que esperou este app abrir (em): a em que foi feito ou, com o período daquele dia já fechado, a de agora. */
  onItsDay(at) {
    const p = this.store.data.score.current;
    const day = at ? toIsoDay(new Date(at)) : "";
    return p && day >= p.start && day < p.end ? { at: new Date(at).toISOString() } : {};
  }

  /** A to-do task marked here (Tarefas com prazo): its ResolvIA points, same key as there. */
  todoPoints(list, uid, summary, points, done, who) {
    const key = `resolvia|${list}|${uid}|${toIsoDay(new Date())}`;
    if (!done) {
      if (this.store.removePoints(this.givenKey(key))) this.changed();
      return null;
    }
    // Todos dá os pontos inteiros a cada pessoa do placar, como numa rotina (o darPontos: a primeira na chave, as outras em "chave|+N")
    const person = points > 0 ? this.whoWins(who) : [];
    if (!person.length || this.store.pointsByKey(key)) return null;
    this.darPontos({ key, points, title: String(summary || "Tarefa").slice(0, NAME), kind: "tarefa" }, who);
    this.changed();
    return { key, who: isAllOfThem(who) ? ALL : person[0], points };
  }

  /** The participant with this name (accents and case ignored), or "". */
  participant(name) {
    const st = scoreSettings(this.store.data.app);
    if (!st.enabled || !name) return "";
    return (personByName(st.participants.map((nome) => ({ nome })), name) || {}).nome || "";
  }

  /** Who gets the points of a done: the participant, or (Todos) every participant on the placar. */
  whoWins(who) {
    if (!isAllOfThem(who)) {
      const p = this.participant(who);
      return p ? [p] : [];
    }
    const st = scoreSettings(this.store.data.app);
    return st.enabled ? [...st.participants] : [];
  }

  /** Who did it, as the check keeps it: the participant, «Todos», or "" (then the name of who marked it). */
  quemFez(who) {
    return isAllOfThem(who) ? "Todos" : this.participant(who);
  }

  /**
   * The points of a done (`e`: key, points, title, kind): to who did it, or (Todos) to each participant, the whole
   * points each (the first on the key, the others on "key|+N"). Nobody or no points: the points of that key go.
   */
  darPontos(e, who) {
    const person = e.points > 0 ? this.whoWins(who) : [];
    // what a done of before gave to others (a Todos marked again by one person) goes
    this.store.removeExtras(e.key);
    if (!person.length) return this.store.removePoints(e.key) && false;
    person.forEach((p, i) => this.store.addPoints({ ...e, key: i ? `${e.key}|+${i}` : e.key, who: p }));
    return true;
  }

  /** Gives a point entry to someone else ("Foi a Aurora"). */
  reassign(key, who) {
    const person = this.participant(who);
    if (!person) throw coded("invalid_format", "Essa pessoa não está no placar");
    const e = this.store.pointsByKey(key);
    if (e) this.store.addPoints({ ...e, who: person });
    const c = this.store.data.checks[key];
    if (c) this.store.setCheck(key, { ...c, by: person });
    this.changed();
  }

  /** Points for something that is not in the calendar ("lavou o carro"). */
  extraPoints(who, points, title) {
    // Modo férias: no points by hand either (the buttons are off there)
    if (awayOn(this.store.data.app.away, ymdOf(new Date()))) throw coded("away", `${this.store.data.app.away.ferias ? "De férias" : "Ninguém em casa"}: os pontos estão pausados`);
    // Todos dá os pontos inteiros a cada pessoa do placar (a primeira na chave, as outras em "chave|+N", como o darPontos e o demerit)
    const person = this.whoWins(who);
    if (!person.length) throw coded("invalid_format", "Escolha quem fez");
    const n = Math.round(Number(points) || 0);
    if (!n || Math.abs(n) > POINTS_MAX) throw coded("invalid_format", "Pontos inválidos");
    const t = String(title || "").trim();
    if (!t) throw coded("invalid_format", "Diga o que foi feito");
    const key = `extra|${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
    person.forEach((p, i) => this.store.addPoints({ key: i ? `${key}|+${i}` : key, who: p, points: n, title: t, kind: "extra" }));
    this.changed();
  }

  /** Recompensas › Deméritos: one of the list, against someone. Not on vacation (Modo férias): paused, like the routines. */
  demerit(id, who) {
    const d = (this.store.data.app.demerits || []).find((x) => x.id === id);
    if (!d) throw coded("not_found", "Esse demérito não existe mais");
    if (awayOn(this.store.data.app.away, ymdOf(new Date()))) throw coded("away", `${this.store.data.app.away.ferias ? "De férias" : "Ninguém em casa"}: os deméritos estão pausados`);
    // Todos desconta de cada pessoa do placar, os pontos inteiros cada (a primeira na chave, as outras em "chave|+N", como o darPontos; o
    // removePoints da chave tira todas, e o Desfazer volta tudo)
    const personValue = this.whoWins(who);
    if (!personValue.length) throw coded("invalid_format", "Escolha quem foi");
    const key = `demerito|${d.id}|${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
    personValue.forEach((p, i) => this.store.addPoints({ key: i ? `${key}|+${i}` : key, who: p, points: -d.points, title: d.title, kind: "demerito" }));
    const person = isAllOfThem(who) ? "Todos" : personValue[0];
    this.log.info(`-${d.points} para ${person}: ${d.title}`);
    this.changed();
    return { key, who: person, points: -d.points };
  }

  /** cronologia_demerito {nome: "Toalha molhada na cama", quem: "Davi"} from an automation, Alexa routine or NFC tag. */
  onDemerit(data) {
    const name = foldText((data && (data.nome || data.demerito)) || "");
    const d = name && (this.store.data.app.demerits || []).find((x) => foldText(x.title) === name);
    if (!d) return this.log.warn(`Demérito não encontrado: ${String((data && data.nome) || "").slice(0, 60)}`);
    try {
      this.demerit(d.id, String((data && data.quem) || ""));
    } catch (err) {
      this.log.warn(`Demérito "${d.title}": ${err.message}`);
    }
  }

  /**
   * Recompensas › Pontos: takes an entry off the placar (a wrong score). What was done stays
   * done; only the points go. The entry is kept for a while so Desfazer can bring it back.
   */
  removePoints(key) {
    const e = this.store.pointsByKey(key);
    if (!e) throw coded("not_found", "Esse registro não existe mais");
    this.removed = this.removed || new Map();
    const now = Date.now();
    for (const [k, v] of this.removed) if (now - v.t > 10 * 60000) this.removed.delete(k);
    // O feito por Todos: os pontos dos outros («chave|+N») saem junto com os dele, e voltam junto
    const entries = [e, ...this.store.data.score.entries.filter((x) => x.key.startsWith(`${key}|+`))].map((x) => ({ ...x }));
    this.removed.set(key, { entries, t: now });
    this.store.removePoints(key, "tirou");
    this.log.info(`Pontos tirados: ${e.title} (${e.who}, ${e.points > 0 ? "+" : ""}${e.points})`);
    this.changed();
  }

  /** Desfazer of removePoints: the same entries, with their date, back on the placar. */
  restorePoints(key) {
    const r = this.removed && this.removed.get(key);
    if (!r || Date.now() - r.t > 10 * 60000) throw coded("not_found", "Não dá mais para desfazer");
    this.removed.delete(key);
    for (const e of r.entries) if (!this.store.pointsByKey(e.key)) this.store.addPoints(e, "voltou");
    this.changed();
  }

  /** Extrato: older lines of a period (Ver mais, or a period of the Histórico); from/to are YYYY-MM-DD, to not included. */
  scoreLog(beforeId, limit, from, to) {
    const ms = (d) => (/^\d{4}-\d{2}-\d{2}$/.test(String(d || "")) ? new Date(`${d}T00:00:00`).getTime() : NaN);
    const f = ms(from);
    const t = ms(to);
    return this.store.logPage(Number(beforeId) || 0, Math.max(1, Math.min(100, Number(limit) || 40)), Number.isFinite(f) ? f : 0, Number.isFinite(t) ? t : Infinity);
  }

  /** What the Recompensas screen shows. */
  scoreIndex(now = Date.now()) {
    const st = scoreSettings(this.store.data.app);
    const sc = this.store.data.score;
    const cur = periodOf(new Date(now), st);
    const next = periodOf(new Date(Date.parse(`${cur.end}T12:00:00`)), st);
    const rows = tally(sc.entries, st.participants, cur.start, cur.end);
    const t0 = new Date(`${cur.start}T00:00:00`).getTime();
    const t1 = new Date(`${cur.end}T00:00:00`).getTime();
    const entries = sc.entries
      .filter((e) => Date.parse(e.at) >= t0 && Date.parse(e.at) < t1)
      .sort((a, b) => Date.parse(b.at) - Date.parse(a.at))
      .slice(0, 1000);
    return {
      ...st,
      current: { ...cur, reward: sc.rewards[cur.key] || "", prizes: sc.prizes[cur.key] || {} },
      next: { ...next, reward: sc.rewards[next.key] || "", prizes: sc.prizes[next.key] || {} },
      rows,
      leader: winnerOf(rows),
      mesada_agora: this.mesada.indice(cur),
      entries,
      // each period opens its Extrato
      history: sc.history,
      // Extrato of this period: the newest changes; Ver mais asks for the older ones
      log: this.store.logPage(0, 20, t0, t1),
      log_count: this.store.logCount(t0, t1),
    };
  }

  resetPeriod() {
    const st = scoreSettings(this.store.data.app);
    const cur = periodOf(new Date(), st);
    const c = this.store.data.score.current;
    if (!c || c.key !== cur.key || c.end !== cur.end) this.store.setCurrentPeriod({ key: cur.key, start: cur.start, end: cur.end });
  }

  /**
   * Algo feito no ResolvIA antes desse dia, com este app fechado, ainda vai contar? O período espera para fechar com os pontos dele: o recado que
   * não foi lido (nos 10 primeiros minutos deste app aberto) e a rotina que ainda não apareceu feita na lista.
   */
  yetToArrive(end) {
    const messagesLeft = this.recados && Date.now() - this.abriu < 10 * 60000 ? this.recados.esperando() : [];
    return messagesLeft.some((r) => toIsoDay(new Date(r.em)) < end) || !!(this.mirror && this.mirror.chegando && this.mirror.chegando(end));
  }

  /** A new period started: the last one goes to the history and the result to the phones. */
  async rollover(noNotice = false) {
    const st = scoreSettings(this.store.data.app);
    if (!st.enabled) return;
    const sc = this.store.data.score;
    const cur = periodOf(new Date(), st);
    if (!sc.current) return this.store.setCurrentPeriod({ key: cur.key, start: cur.start, end: cur.end });
    if (sc.current.key === cur.key) return this.tellResult();
    const prev = sc.current;
    if (!noNotice && this.yetToArrive(prev.end)) return; // (no Restaurar, o período do arquivo fecha já: logo depois começa o de agora)
    const rows = tally(sc.entries, st.participants, prev.start, prev.end);
    const winner = winnerOf(rows);
    // the winner's own prize, else the one for whoever wins
    const reward = winner ? this.store.prizeOf(prev.key, winner) : sc.rewards[prev.key] || "";
    const totals = Object.fromEntries(rows.map((r) => [r.name, r.points]));
    const allowance = this.mesada.fechar(prev); // {Nome: valor}, ou null
    this.store.closePeriod({ key: prev.key, start: prev.start, end: prev.end, totals, winner, reward, delivered: false, ...(allowance ? { mesada: allowance } : {}) }, { key: cur.key, start: cur.start, end: cur.end });
    this.log.info(`Placar fechado (${prev.start}): ${rows.map((r) => `${r.name} ${r.points}`).join(" × ")}${winner ? `, ${winner} venceu` : ", empate"}`);
    this.mesada.submit();
    if (!st.notify || noNotice) return;
    const score = rows.map((r) => r.points).join(" × ");
    const per = sc.prizes[cur.key] || {};
    const nextReward = Object.keys(per).length ? st.participants.map((n) => `${n}: ${per[n] || sc.rewards[cur.key] || "livre"}`).join(" · ") : sc.rewards[cur.key];
    const paid = Object.entries(allowance || {}).filter(([, v]) => v > 0);
    const message = `${winner ? `${winner} venceu: ${score}.` : rows.some((r) => r.points > 0) ? `Empate: ${score}.` : "Ninguém pontuou."}${winner && reward ? ` Prêmio: ${reward}.` : ""}${paid.length ? ` Mesada: ${paid.map(([n, v]) => `${n} ${formatMoney(v)}`).join(" · ")}.` : ""}${nextReward ? ` Prêmio agora: ${nextReward}.` : ""}`;
    const targets = [...new Set(st.participants.flatMap((n) => this.phonesOf(n)))];
    this.result = targets.length ? { key: `placar-fechado|${prev.key}`, targets, message } : null;
    await this.tellResult();
  }

  /** O resultado do período nos celulares. Com o Home Assistant reiniciando na virada, espera por ele e tenta de novo (sent-notices.js). */
  async tellResult() {
    const { result } = this;
    if (!result || !this.ha.ready || this.store.wasSent(result.key)) return;
    this.store.markSent(result.key, "on", result.targets);
    let received = 0;
    for (const target of result.targets) {
      await this.ha
        .send({ type: "call_service", domain: "notify", service: target, service_data: ofApp({ title: "🏆 Placar fechado", message: result.message, data: this.scoreNoteData("cronologia-placar") }) })
        .then(() => received++)
        .catch((err) => this.log.warn(`Resultado para ${target}: ${err.message}`));
    }
    if (!this.store.received(result.key, received) && this.result === result) this.result = null;
  }
};
