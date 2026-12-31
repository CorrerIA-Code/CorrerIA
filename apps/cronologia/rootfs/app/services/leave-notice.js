// O celular avisa a hora de sair de casa para um compromisso com Local, com o trânsito daquele momento. Quem pergunta ao TomTom ou ao Google é o EconomIA, com a
// chave dele: daqui vai só o Local. Meia hora antes de sair, a contagem na tela bloqueada; na hora, um aviso que toca, com o caminho no mapa. No dia
// de um voo acompanhado, também o portão.
import { CalendarNotifies, hashOf } from "./calendar-notices.js";
import { Shopping } from "../integrations/shopping-list.js";
import { parseKind, occurrenceKey, awayOn } from "./kinds.js";
import { cleanArrive, canLeave } from "./leave-time.js";
import { msFrom, dayOf } from "../data/series.js";
import { timeOf } from "../integrations/flights.js";

const MIN = 60000;
const HOUR = 60 * MIN;
const EARLY = 12 * HOUR; // a primeira consulta: uma viagem de carro pode levar horas
const COUNTDOWN = 30 * MIN; // antes de sair, a contagem na tela bloqueada
const TIMES = 10; // consultas de cada compromisso: cada uma na metade do tempo que falta, e de 5 em 5 minutos no fim
const dayOnly = (s) => /^\d{4}-\d{2}-\d{2}$/.test(s);
const pad = (n) => String(n).padStart(2, "0");
const hm = (ms) => `${pad(new Date(ms).getHours())}:${pad(new Date(ms).getMinutes())}`;
const minutesFrom = (h) => Number(h.slice(0, 2)) * 60 + Number(h.slice(3));
export const DO_NOT_LEAVE = "O EconomIA não está compartilhando o trânsito. Lá, ligue Mais › Configurações › Integrações › Mais fontes de preço › TomTom › Hora de sair do CronologIA.";

/** 35 -> «35 minutos»; 95 -> «1 h 35 min». */
export const durationLen = (min) => (min < 60 ? `${min} ${min === 1 ? "minuto" : "minutos"}` : `${Math.floor(min / 60)} h${min % 60 ? ` ${min % 60} min` : ""}`);

/** O EconomIA, pela mesma pasta e com a mesma chave da lista de compras: aqui, só o trânsito. */
export class RouteList extends Shopping {
  constructor(o) {
    super(o);
    this.recusa = DO_NOT_LEAVE;
  }

  isAccepted(j) {
    return String(j.sair || "").startsWith("/api/");
  }

  caminho(info) {
    return info.sair;
  }

  /** {lugar, endereco, lat, lon, credito?} e, sem o soLugar, {minutos, sem_transito, km}. credito: o que o serviço pede para mostrar («© TomTom»). sair: quando a pessoa deve sair (ms). */
  viagem(local, { soLugar: placeOnly = false, sair: leave = null } = {}) {
    return this.pedir("POST", "", { local: String(local || "").replace(/\s+/g, " ").trim().slice(0, 200), ...(placeOnly ? { so_lugar: true } : {}), ...(leave ? { sair_em: Math.round(leave / 1000) } : {}) });
  }
}

export class TimeToLeave extends CalendarNotifies {
  /** rotas: o EconomIA (Rotas); voos: () => os voos acompanhados. O resto, como no Avisar antes. */
  constructor({ rotas: routeList = null, voos: flights = () => [], ...o }) {
    super({ ...o, campo: "sair", limpa: cleanArrive });
    Object.assign(this, { rotas: routeList, voos: flights });
    this.viagens = new Map(); // compromisso -> {assina, vezes, pedir, sai, r, vivo, celulares, erro}
    this.busy = false;
  }

  /** O Google e o Outlook não sabem do trânsito: aqui valem todos os calendários. */
  fora() {
    return false;
  }

  tem() {
    return !!(this.rotas && this.rotas.info());
  }

  isEnabled() {
    return this.store.data.app.sair_on === true && this.tem();
  }

  /** Para a tela: se o EconomIA dá o trânsito, os escolhidos e a hora de sair que já se sabe. */
  indice() {
    const now = [...this.viagens].filter(([, v]) => v.sai).map(([k, v]) => [k, { sai: v.sai, min: v.r.minutos, ...(v.r.credito ? { credito: v.r.credito } : {}) }]);
    return { tem: this.tem(), de: super.indice(), ...(now.length ? { agora: Object.fromEntries(now) } : {}) };
  }

  async tick(now = Date.now()) {
    if (this.busy) return; // o Google demorou mais que a volta do relógio
    this.busy = true;
    try {
      const near = this.isEnabled() ? this.perto(now) : new Map();
      for (const [key, v] of this.viagens) {
        if (near.has(key)) continue; // saiu, mudou de dia ou perdeu o aviso
        this.viagens.delete(key);
        await this.deletesCount(v);
      }
      for (const [key, o] of near) await this.isTracking(key, o, now);
    } finally {
      this.busy = false;
    }
  }

  /** Os compromissos com a hora de sair das próximas horas: Map chave -> {raw, inicio, chega, celulares, min}. */
  perto(now) {
    const { app, checks, sair: leave } = this.store.data;
    const out = new Map();
    for (const cal of new Set(Object.keys(leave).map((k) => k.slice(0, k.indexOf("|"))))) {
      if (!this.home.calState().has(cal)) continue;
      this.segue(cal);
      for (const raw of this.home.eventosDe(cal)) {
        const a = raw.uid && this.ofEvent(cal, raw);
        if (!a || parseKind(raw.description) || !canLeave({ location: raw.location, allDay: dayOnly(raw.start) })) continue;
        const start = msFrom(raw.start);
        const arrives = start - a.min * MIN;
        const key = occurrenceKey(cal, raw);
        // ninguém em casa: a conta sai de casa
        if (now < arrives - EARLY || now >= start || awayOn(app.away, dayOf(raw.start)) || checks[key] || this.store.wasSent(`sair|${key}|${start}`, "on", now)) continue;
        const { celulares: phones } = this.whose(cal);
        if (phones.length) out.set(key, { raw, inicio: start, chega: arrives, celulares: phones, min: a.min });
      }
    }
    return out;
  }

  async isTracking(key, o, now) {
    const { raw, inicio: start, chega: arrives, celulares: phones, min } = o;
    const signs = `${raw.start}|${raw.location}|${min}`;
    let v = this.viagens.get(key);
    if (!v || v.assina !== signs) {
      if (v) await this.deletesCount(v);
      v = { assina: signs, vezes: 0, pedir: 0, sai: null, r: null, vivo: null, erro: "", celulares: phones };
      this.viagens.set(key, v);
    }
    if (now >= v.pedir && v.vezes < TIMES) await this.pergunta(v, o, now);
    const done = (tag) => (this.store.markSent(`sair|${key}|${start}`, "on", phones), `cronologia-${tag}-${hashOf(key)}`);
    const arrived = (n) => this.store.received(`sair|${key}|${start}`, n, "on", now);
    if (!v.sai) {
      // ninguém disse nada até uma hora antes: a pessoa fica sabendo que não virá a hora de sair
      if (now < arrives - HOUR) return;
      arrived(await this.envia(phones, `📅 ${raw.summary}`, `Não consegui ver o trânsito até lá. ${this.texto(raw, now)}`, done("sair")));
      return;
    }
    const path = `${durationLen(v.r.minutos)} até ${v.r.lugar || String(raw.location).trim().slice(0, 80)}${v.r.credito ? ` (${v.r.credito})` : ""}`;
    const flight = this.flightOf(raw);
    if (now >= v.sai) {
      arrived(await this.envia(phones, `🚗 Hora de sair: ${raw.summary}`, `${path}, para chegar às ${hm(arrives)}.${flight ? ` ${flight}.` : ""}`, done("sair"), { actions: [{ action: "URI", title: "Abrir o mapa", uri: this.mapa(v.r, raw) }] }));
      await this.deletesCount(v);
      return;
    }
    if (now < v.sai - COUNTDOWN && v.vivo == null) return;
    const changed = v.vivo == null ? Infinity : v.vivo - v.sai;
    if (Math.abs(changed) < 3 * MIN && v.voo === flight) return;
    // o trânsito piorou 5 minutos ou mais: toca de novo; o resto muda calado
    const silenced = v.vivo != null && changed < 5 * MIN;
    Object.assign(v, { vivo: v.sai, voo: flight, celulares: phones, tag: `cronologia-saindo-${hashOf(key)}` });
    await this.envia(phones, `🚗 Saia às ${hm(v.sai)}: ${raw.summary}`, `${path}${flight ? ` · ${flight}` : ""}`, v.tag, {
      live_update: true, chronometer: true, when: Math.round(v.sai / 1000), ...(silenced ? { silent: true, alert_once: true, push: { "interruption-level": "passive" } } : {}),
    });
  }

  async pergunta(v, { raw, chega: arrives }, now) {
    v.vezes += 1;
    const assumes = v.sai || arrives - 45 * MIN; // o trânsito da hora em que a pessoa vai sair, não o de agora
    try {
      const r = await this.rotas.viagem(raw.location, { sair: assumes > now + 2 * MIN ? assumes : null });
      if (!(Number(r.minutos) > 0)) throw new Error("sem o tempo de carro");
      Object.assign(v, { r, sai: arrives - r.minutos * MIN, erro: "" });
      v.pedir = now + Math.max(5 * MIN, (v.sai - now) / 2);
      this.home.changed();
    } catch (err) {
      if (v.erro !== err.message) this.log.warn(`Hora de sair para «${raw.summary}»: ${err.message}`);
      v.erro = err.message;
      v.pedir = now + Math.max(5 * MIN, ((v.sai || arrives - HOUR) - now) / 3);
    }
  }

  /** O voo acompanhado que sai até 8 horas depois do começo do compromisso: «Voo LA3021 às 16:40, terminal 2, portão 214». */
  flightOf(raw) {
    const starts = minutesFrom(hm(msFrom(raw.start)));
    for (const { codigo: code, data, status } of this.voos()) {
      const time = status && data === dayOf(raw.start) ? timeOf(status.partida_est || status.partida_prev) : "";
      if (!time || minutesFrom(time) < starts || minutesFrom(time) > starts + 480) continue;
      return `Voo ${code} às ${time}${status.terminal_partida ? `, terminal ${status.terminal_partida}` : ""}${status.portao_partida ? `, portão ${status.portao_partida}` : ""}`;
    }
    return "";
  }

  mapa(r, raw) {
    return `https://www.google.com/maps/dir/?api=1&travelmode=driving&destination=${encodeURIComponent([r.lugar, r.endereco].filter(Boolean).join(", ") || raw.location)}`;
  }

  /** A contagem sai da tela bloqueada. */
  async deletesCount(v) {
    if (v.vivo == null) return;
    v.vivo = null;
    for (const phone of v.celulares) await this.mandar(phone, { message: "clear_notification", data: { tag: v.tag } }).catch((err) => this.log.warn(`Agenda: a contagem de ${phone} não saiu: ${err.message}`));
  }
}
