// The CronologIA scoreboard (Recompensas), read from share/cronologia/integracao.json. The CronologIA rewrites that file when the scoreboard or the
// people change and every 15 minutes; an old file means it was stopped or removed. Points go back to it as the cronologia_pontos event. A CronologIA
// that takes, when it opens, what was sent to it closed (recados: true; shared/app-messages.js) is still there for 2 days: the tasks it keeps here stay
// its own, and the points wait for it. After 2 hours, both were lost.
import fs from "node:fs";
import path from "node:path";
import { peopleOfCronologia } from "../shared/people-colors.js";
import { NAME } from "../shared/text-sizes.js";
import { toIsoDay } from "../shared/dates.js";
import { foldTrim } from "../shared/text.js";

const HOUR = 3600 * 1000;
export const LEFT_MS = 30 * 60 * 1000; // por quanto tempo a que saiu da lista continua sendo do CronologIA (o mesmo de lá: mirror.js)

export class Scoreboard {
  constructor({ shareDir }) {
    this.file = path.join(shareDir, "cronologia", "integracao.json");
    this.cache = null;
    this.espelho = {}; // o último lido
    this.sairam = new Map(); // "lista|uid" -> {e, em}: as que saíram dele
  }

  /**
   * {versao, ativo, desligado, periodo, cada, participantes, usuarios, espelho} or null (no CronologIA).
   * cada (CronologIA 1.219.0+): the Outro of O placar fecha, in words («10 dias»), with periodo "outro".
   * desligado: the CronologIA turned its ResolvIA integration off (1.16.0+), so no points and nothing kept here.
   */
  read(now = Date.now()) {
    if (this.cache && now - this.cache.at < 15000) return this.cache.value;
    let value = null;
    try {
      const j = JSON.parse(fs.readFileSync(this.file, "utf8"));
      const t = Date.parse(j && j.gravado_em);
      if (j && (j.app === "cronologia" || j.app === "CronologIA") && Number.isFinite(t) && now - t < (j.recados === true ? 48 : 2) * HOUR) { // the id, or the name of before
        const p = (j.placar && typeof j.placar === "object") ? j.placar : {};
        const participantsList = Array.isArray(p.participantes) ? p.participantes.filter((x) => typeof x === "string" && x.trim()).map((x) => x.slice(0, NAME)) : [];
        const users = {};
        for (const [u, who] of Object.entries(p.usuarios && typeof p.usuarios === "object" ? p.usuarios : {})) if (typeof who === "string" && participantsList.includes(who)) users[u] = who;
        // espelho: the maintenance and routines the CronologIA keeps as tasks here ({list: {uid: {pontos, tipo}}});
        // With the calendar and the uid of the event there (cal, ev), to open its Editar
        const mirror = {};
        for (const [list, map] of Object.entries(j.espelho && typeof j.espelho === "object" ? j.espelho : {})) {
          if (!/^todo\.[a-z0-9_]+$/.test(list) || !map || typeof map !== "object") continue;
          for (const [uid, v] of Object.entries(map)) {
            if (!v || typeof v !== "object") continue;
            const ev = typeof v.ev === "string" ? v.ev.trim().slice(0, 300) : "";
            const where = typeof v.cal === "string" && /^calendar\.[a-z0-9_]+$/.test(v.cal) && ev ? { cal: v.cal, ev } : {};
            (mirror[list] || (mirror[list] = {}))[String(uid).slice(0, 300)] = { pontos: Math.max(0, Math.min(1000, Math.round(Number(v.pontos) || 0))), tipo: v.tipo === "rotina" ? "rotina" : "manutencao", ...where };
          }
        }
        // The address of the screen of the CronologIA in the browser, only the one of the ingress
        const screen = typeof j.tela === "string" && /^\/api\/hassio_ingress\/[A-Za-z0-9_-]+$/.test(j.tela) ? j.tela : "";
        const disabled = j.resolvia === false;
        // donos_listas (1.53.0+): whose each list was there (De quem é), taken here once
        const owners = j.donos_listas && typeof j.donos_listas === "object" && !Array.isArray(j.donos_listas) ? j.donos_listas : null;
        // pessoas (CronologIA 1.213.0+): cada pessoa e pet de lá com a sua cor (Mais › Família), para os botões daqui
        const peopleList = peopleOfCronologia(j);
        value = { versao: String(j.versao || "").slice(0, 20), ativo: !disabled && !!p.ativo && participantsList.length > 0, desligado: disabled, periodo: String(p.periodo || "semana"), ...(typeof p.cada === "string" && p.cada.trim() ? { cada: p.cada.trim().slice(0, 30) } : {}), participantes: participantsList, usuarios: users, espelho: disabled ? {} : mirror, donos: owners, tela: screen, pessoas: peopleList };
      }
    } catch {
      /* no CronologIA here */
    }
    this.rememberExits(value, now);
    this.cache = { at: now, value };
    return value;
  }

  /**
   * A rotina de só uma vez, concluída, sai da lista e do espelho em segundos, e o «Quem fez?» pode ser respondido depois: sem isto, ela já não era
   * do CronologIA, e a resposta não dava os pontos.
   */
  rememberExits(value, now) {
    for (const [k, x] of this.sairam) if (now - x.em >= LEFT_MS) this.sairam.delete(k);
    if (!value) return; // o arquivo não abriu: o que se sabia fica
    if (value.desligado) this.sairam.clear();
    else for (const [list, map] of Object.entries(this.espelho)) for (const [uid, e] of Object.entries(map)) if (!(value.espelho[list] || {})[uid]) this.sairam.set(`${list}|${uid}`, { e, em: now });
    this.espelho = value.espelho;
  }

  /** A task the CronologIA keeps here (a maintenance or a routine), or null. */
  mirrored(list, uid) {
    const p = this.read();
    return (p && p.espelho[list] && p.espelho[list][uid]) || null;
  }

  /** O mesmo, para os pontos: também a que saiu da lista há pouco e a que acabou de chegar, que o arquivo lido há segundos ainda não tinha. */
  ofCronologia(list, uid) {
    if (!this.mirrored(list, uid) && !this.sairam.has(`${list}|${uid}`)) this.cache = null;
    const hasLeft = !this.mirrored(list, uid) && this.sairam.get(`${list}|${uid}`);
    return hasLeft && Date.now() - hasLeft.em < LEFT_MS ? hasLeft.e : this.mirrored(list, uid);
  }

  /** What the screen needs: the scoreboard and who this user is in it. */
  view(userId) {
    const p = this.read();
    if (!p) return null;
    const { usuarios: users, espelho: mirror, donos: owners, ...rest } = p;
    return { ...rest, eu: (userId && users[userId]) || null };
  }

  /** A participant by name (any case/accents), or null. */
  participant(name) {
    const p = this.read();
    if (!p || !p.ativo || !name) return null;
    return p.participantes.find((x) => foldTrim(x) === foldTrim(name)) || null;
  }
}

// A revisão: concluir às 23h50 e desfazer às 00h10. A chave dos pontos leva o dia (resolvia|lista|uid|dia), e a de hoje
// já não é a que a conclusão deu ontem: por uma hora, desfazer usa a chave dada (depois, a de hoje, como sempre).
export const UNDO_MS = 60 * 60 * 1000;

/** As chaves que as conclusões deram (por tarefa, "todo.x|uid"), na memória, por UNDO_MS. */
export class GivenKeys {
  constructor(now = () => Date.now()) {
    this.now = now;
    this.dadas = new Map();
  }

  /** Ainda vale: por uma hora ou, na que mudou de lista (a chave de hoje dela é outra), até o fim do dia. */
  _isValid(d) {
    const now = this.now();
    return now - d.em < UNDO_MS || (!!d.mudou && toIsoDay(d.em) === toIsoDay(now));
  }

  /** A conclusão da tarefa deu os pontos com `chave` (as velhas saem aqui). */
  dar(task, key) {
    for (const [k, v] of this.dadas) if (!this._isValid(v)) this.dadas.delete(k);
    this.dadas.set(task, { chave: key, em: this.now() });
  }

  /** A tarefa concluída mudou de lista: desfazer lá tira os pontos que ela deu aqui. today: a chave de hoje, para a que não está na conta. */
  moved(task, to, today) {
    const d = this.dadas.get(task);
    this.dadas.set(to, { chave: d && this._isValid(d) ? d.chave : today, em: this.now(), mudou: true });
  }

  /** Ela ficou pendente na lista nova: não há o que desfazer lá. */
  notMoved(to) {
    this.dadas.delete(to);
  }

  /** A chave a desfazer: a da conclusão de há menos de uma hora; senão `hoje`, a de sempre. */
  desfazer(task, today) {
    const d = this.dadas.get(task);
    this.dadas.delete(task);
    return d && this._isValid(d) ? d.chave : today;
  }
}
