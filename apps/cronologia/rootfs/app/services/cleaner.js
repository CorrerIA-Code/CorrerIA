// O dia da diarista. Na véspera e no dia do compromisso dela, o Agora mostra por onde a limpeza começa (os cômodos com rotina ou manutenção
// atrasada) e os produtos que faltam (o EconomIA 1.160.0 diz), com a mensagem pronta para o WhatsApp: quem manda é a pessoa. No dia, o valor entra
// em Contas a pagar no GerencIA. Para quem vem mais dias por semana do que a lei deixa, a guia do eSocial.
import { hashOf, whenIs } from "./calendar-notices.js";
import { Shopping, IS_VALID } from "../integrations/shopping-list.js";
import { awayOn, foldText, occurrenceKey, parseKind, ymdOf } from "./kinds.js";
import { homeLate, roomsOfKind } from "../reports/report.js";
import { dayOf, msFrom } from "../data/series.js";
import { NAME } from "../shared/text-sizes.js";
import { isNoticeTime } from "./house-hours.js";
import { isHers, guideRule, zapLink, message, hasGuide, dueGuide } from "./cleaner-rules.js";

const DAY = 86400000;
const GUIDE_BEFORE = 7; // dias antes do vencimento em que o cartão aparece
const GUIDE_AFTER = 10;
const AGAIN = 5 * 60000; // a conta que não chegou ao GerencIA
const pad = (n) => String(n).padStart(2, "0");
const dayOnly = (s) => /^\d{4}-\d{2}-\d{2}$/.test(s);
const more = (day, n) => ymdOf(new Date(Date.parse(`${day}T12:00:00`) + n * DAY));

/** O EconomIA, pela mesma pasta e com a mesma chave da lista de compras: aqui, só os produtos de limpeza. */
export class CleaningList extends Shopping {
  isAccepted(j) {
    return String(j.limpeza || "").startsWith("/api/");
  }

  caminho(info) {
    return info.limpeza;
  }

  async produtos() {
    const { produtos: products } = await this.pedir("GET");
    return [...new Set((Array.isArray(products) ? products : []).map((p) => String(p || "").replace(/\s+/g, " ").trim().slice(0, 80)).filter(Boolean))];
  }
}

/** [{nome, itens}] dos cômodos com limpeza atrasada, do que tem mais para o que tem menos. */
export function whereToStart(ix, now) {
  const by = new Map();
  for (const x of homeLate(ix, now))
    for (const name of roomsOfKind(x)) {
      const items = by.get(name) || [];
      if (!items.some((i) => foldText(i) === foldText(x.summary))) items.push(x.summary);
      by.set(name, items);
    }
  return [...by]
    .sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0], "pt-BR"))
    .map(([name, items]) => ({ nome: name, itens: items }));
}

export class Cleaner {
  /** limpeza: o EconomIA (Limpeza); agenda: quem recebe e como o aviso vai (services/calendar-notices.js); gerencia: as contas. */
  constructor({ store, log, home, gerencia, agenda: calendar, limpeza: cleanup = null }) {
    Object.assign(this, { store, log, home, gerencia, agenda: calendar, limpeza: cleanup });
    this.falta = { em: 0, itens: [] };
    this.tentou = 0;
    this.dito = "";
    this.busy = false;
  }

  /** As opções, com a chave ligada; senão, null. */
  opcoes() {
    const o = this.store.data.app.diarista;
    return o && o.on ? o : null;
  }

  /** Os compromissos dela: [{cal, raw}]. */
  *dela(o) {
    for (const cal of this.home.calState().keys())
      for (const raw of this.home.eventosDe(cal)) if (raw.start && isHers(raw.summary, o.palavra) && !parseKind(raw.description)) yield { cal, raw };
  }

  /** O de hoje que ainda não acabou ou, sem ele, o de amanhã; null sem nenhum e com a casa vazia. */
  visita(o, now) {
    const today = ymdOf(new Date(now));
    const tomorrow = more(today, 1);
    const l = [...this.dela(o)]
      .map((x) => ({ ...x, dia: dayOf(x.raw.start) }))
      .filter((x) => (x.dia === today && (dayOnly(x.raw.start) || !(msFrom(x.raw.end || x.raw.start) <= now))) || x.dia === tomorrow)
      .filter((x) => !awayOn(this.store.data.app.away, x.dia))
      .sort((a, b) => msFrom(a.raw.start) - msFrom(b.raw.start));
    return l.length ? { ...l[0], hoje: l[0].dia === today } : null;
  }

  /** {mes, vence, dias} da guia perto de vencer, ou vencida e não marcada; senão, null. É a do mês passado; a deste mês, quando vence no começo do outro. */
  guia(o, now) {
    return this.guiaDe(o, now, 1) || this.guiaDe(o, now, 0);
  }

  guiaDe(o, now, behind) {
    const d = new Date(now);
    const month = ymdOf(new Date(d.getFullYear(), d.getMonth() - behind, 1)).slice(0, 7);
    if (this.store.data.faxina.guia >= month) return null;
    const due = dueGuide(month, o.dia);
    const days = Math.round((Date.parse(`${due}T12:00:00`) - Date.parse(`${ymdOf(d)}T12:00:00`)) / DAY);
    if (days > GUIDE_BEFORE || days < -GUIDE_AFTER) return null;
    return hasGuide([...this.dela(o)].map(({ raw }) => dayOf(raw.start)).filter((x) => x.startsWith(month))) ? { mes: month, vence: due, dias: days } : null;
  }

  /** Para a tela: {tem: o EconomIA diz os produtos, visita, guia}; null com a chave desligada. */
  indice(ix, now = Date.now()) {
    const o = this.opcoes();
    if (!o) return null;
    const v = this.visita(o, now);
    const guide = this.guia(o, now);
    const rule = guideRule(guide ? guide.mes : ymdOf(new Date(now)).slice(0, 7));
    return { tem: !!(this.limpeza && this.limpeza.info()), diaDaTabela: rule.dia, diasSemGuia: rule.mais_de_dias, ...(v ? { visita: this.pronta(o, v, ix, now) } : {}), ...(guide ? { guia: guide } : {}) };
  }

  /** O cartão: o que falta, por onde começar e a mensagem. */
  pronta(o, { cal, raw, hoje: today }, ix, now) {
    const d = new Date(msFrom(raw.start));
    const rooms = whereToStart(ix, now);
    const missing = this.falta.itens;
    const text = message({ hoje: today, hora: dayOnly(raw.start) ? "" : `${pad(d.getHours())}:${pad(d.getMinutes())}`, comodos: rooms, falta: missing });
    return { key: occurrenceKey(cal, raw), cal, titulo: String(raw.summary).slice(0, 120), quando: whenIs(raw, now), hoje: today, comodos: rooms, falta: missing, texto: text, link: zapLink(o.fone, text) };
  }

  /** Marcou (ou desmarcou) a guia como paga. */
  guidePaid(month, yes = true) {
    if (!/^\d{4}-\d{2}$/.test(month)) throw new Error("Mês inválido.");
    this.store.data.faxina.guia = yes ? month : "";
    this.store.save();
    this.home.changed();
  }

  async tick(now = Date.now()) {
    const o = this.opcoes();
    if (!o || this.busy) return;
    this.busy = true;
    try {
      for (const cal of this.home.calState().keys()) this.agenda.segue(cal);
      const v = this.visita(o, now);
      if (v) await this.readAbsence(now);
      if (v && v.hoje && o.conta && o.valor) await this.conta(o, v, now);
      if (o.avisar && isNoticeTime("diarista", o.hora, now)) await this.avisa(o, v, now);
    } finally {
      this.busy = false;
    }
  }

  async readAbsence(now) {
    if (!this.limpeza) return;
    const has = !!this.limpeza.info(); // ligou (ou desligou) no EconomIA: vale na volta seguinte, não em 10 minutos
    if (has && now - this.falta.em < IS_VALID) return;
    const was = this.falta.itens.join("|");
    let items = [];
    if (has)
      try {
        items = await this.limpeza.produtos();
        this.dito = "";
      } catch (err) {
        items = this.falta.itens; // o que ele disse por último
        this.diz(`Dia da diarista: ${err.message}`);
      }
    this.falta = { em: has ? now : 0, itens: items };
    if (items.join("|") !== was) this.home.changed();
  }

  diz(sentence) {
    if (this.dito !== sentence) this.log.warn(sentence);
    this.dito = sentence;
  }

  /** O pagamento do dia em Contas a pagar, uma vez. O pedido que ficou sem resposta pode ter chegado: a lista de lá diz. */
  async conta(o, { cal, raw, dia: day }, now) {
    const { contas: accounts } = this.store.data.faxina;
    const key = occurrenceKey(cal, raw);
    const g = this.gerencia.state;
    if (accounts[key] || !g.ligado || now - this.tentou < AGAIN) return;
    const description = String(raw.summary).replace(/\s+/g, " ").trim().slice(0, NAME);
    if (!(g.contas || []).some((c) => c.vencimento === day && foldText(c.descricao) === foldText(description))) {
      this.tentou = now;
      try {
        await this.gerencia.act("nova", { descricao: description, valor: o.valor, vencimento: day, repete: "nao" });
      } catch (err) {
        return this.diz(`Dia da diarista: o pagamento não foi ao GerencIA (${err.message})`);
      }
      this.log.info(`Dia da diarista: ${description} em Contas a pagar`);
    }
    accounts[key] = day;
    for (const stale of Object.keys(accounts).slice(0, -60)) delete accounts[stale];
    this.store.save();
  }

  /** Às 18h da véspera: a visita de amanhã, com o WhatsApp no aviso, e a guia que vence amanhã. */
  async avisa(o, v, now) {
    if (v && !v.hoje) {
      const p = this.pronta(o, v, this.home.index, now);
      const key = `diarista|${p.key}`;
      if (!this.store.wasSent(key, "on", now)) {
        const { celulares: phones } = this.agenda.whose(v.cal);
        this.store.markSent(key, "on", phones);
        const parts = [p.comodos.length ? `Começar por: ${p.comodos.map((c) => c.nome).join(", ")}.` : "", p.falta.length ? `Falta: ${p.falta.join(", ")}.` : ""].filter(Boolean);
        const n = await this.agenda.envia(phones, `🧹 ${p.titulo}, ${p.quando}`, parts.join("\n") || "Nenhum cômodo atrasado.", `cronologia-diarista-${hashOf(p.key)}`, { actions: [{ action: "URI", title: "Mandar no WhatsApp", uri: p.link }] });
        if (phones.length) this.store.received(key, n, "on", now);
      }
    }
    const guide = this.guia(o, now);
    const key = guide && `guia|${guide.mes}`;
    if (guide && guide.dias === 1 && !this.store.wasSent(key, "on", now)) {
      const phones = this.agenda.todos();
      this.store.markSent(key, "on", phones);
      const n = await this.agenda.envia(phones, "🧾 A guia do eSocial vence amanhã", `É a de ${guide.mes.slice(5)}/${guide.mes.slice(0, 4)}. Depois de pagar, marque no Agora.`, "cronologia-guia");
      if (phones.length) this.store.received(key, n, "on", now);
    }
  }
}
