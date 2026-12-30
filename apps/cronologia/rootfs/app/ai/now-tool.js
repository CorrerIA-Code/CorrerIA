// A ferramenta agora: a definição e as linhas da família, que só vão a quem pede (o CorrerIA que sabe esconder com a Visita).
import { listNamesOf, pendingItems as pendingVaccines } from "../services/vaccine-rules.js";
import { docName, pendingItems as pendingDocuments, situation } from "../services/document-rules.js";
import { parseKind, periodInfo } from "../services/kinds.js";
import { saysWho } from "../services/take-turns.js";
import { dangerRows } from "./weather-options.js";
import { doneText } from "../services/forgotten.js";
import { runsOutText } from "../services/medicine-stock.js";
import { lowercase, ymd, startOfDay, addDays, isDay, hm, json, row, money, plural, maintStatus } from "./tool-values.js";
import { leftOf } from "./routine-tools.js";

export const NOW_TOOL = {
  nome: "agora",
  titulo: "O que vale agora",
  grava: false,
  descricao:
    "Em poucas linhas, o que precisa de atenção agora: os avisos de perigo do tempo, os remédios atrasados e os da hora, as rotinas de hoje que faltam, as contas atrasadas ou que vencem hoje, a manutenção vencida e os compromissos que ainda vêm hoje, as atrasadas primeiro; no fim, a rotina mais esquecida; e o placar. Para os detalhes e os ids, use cronologia_resumo.",
  entrada: {
    type: "object",
    properties: { familia: { type: "boolean", description: "true: também as vacinas atrasadas e os documentos vencidos de cada pessoa e pet." } },
    required: [],
    additionalProperties: false,
  },
};

const YESTERDAY = -1;

/** As vacinas atrasadas e os documentos vencidos de cada um, como no Agora: [{texto, detalhe, tom, tipo}]. today: AAAA-MM-DD. */
export function lateFamilyRows({ vacinas: vaccines, documentos: documents, people } = {}, today) {
  const late = (tipo, texto, detalhe) => ({ texto, detalhe, tom: "atrasado", tipo });
  const doses = vaccines && vaccines.on ? pendingVaccines(people, today, YESTERDAY) : [];
  const docs = documents && documents.on ? pendingDocuments(people, today, YESTERDAY) : [];
  return [
    ...doses.map((x) => late("vacina", listNamesOf(x.doses), `${x.doses.length === 1 ? "vacina atrasada" : "vacinas atrasadas"} · ${x.quem}`)),
    ...docs.flatMap((x) => x.docs.map((d) => late("documento", docName(d), `${situation(d, today).texto} · ${x.quem}`))),
  ];
}

// The lines of the tool agora (the Agora of the CorrerIA shows them). Com 8, os remédios e as rotinas deixavam a manutenção vencida de fora, e o
// quadro de lá dizia que não havia nenhuma. São 40 de cada tipo
const NOW_MAX = 40;

export const NowTool = (Base) => class extends Base {
  /**
   * What needs attention now, in short lines for the Agora of the CorrerIA:
   * {linhas: [{texto, detalhe?, tom?: atrasado|hoje, tipo}], total, placar?}. The danger notices of the weather first, then the late, what is due
   * now and the rest of today in time order. The bills of the GerencIA stay out (the GerencIA tells its own). tipo is what the line is (aviso,
   * remedio, rotina, conta, manutencao, evento), for the icon there. With familia, also vacina and documento, that the visitor of the house does
   * not see: an old CorrerIA would show them with the Visita on, and it does not ask for them.
   */
  async _agora(a, ctx, now) {
    const ix = this.index(now);
    const today = startOfDay(now);
    const todayYmd = ymd(today);
    const items = dangerRows(ix.tempo, now.getTime());
    const src = (w) => (w ? ` · ${w}` : "");
    const delay = (min) => (min >= 60 ? `${Math.floor(min / 60)} h` : `${Math.max(1, min)} min`);
    let kind = "";
    const by = (o, text, detail, hue, k = "") => items.push({ o, k, l: { texto: row(text, 90) || "(sem título)", ...(detail ? { detalhe: detail } : {}), ...(hue ? { tom: hue } : {}), tipo: kind } });
    kind = "remedio";
    for (const m of ix.meds || []) {
      if (m.state === "tomado" || m.state === "pulado") continue;
      if (m.state === "atrasado") by(0, m.summary, `atrasado ${delay(m.late_min)}${src(m.who)}`, "atrasado");
      else if (m.state === "agora") by(1, m.summary, `agora${src(m.who)}`, "hoje");
      else by(3, m.summary, `${m.time ? `às ${m.time}` : "hoje"}${src(m.who)}`, "", m.time || "99");
    }
    // O remédio que acaba em 5 dias ou menos; na lista de compras, não falta fazer nada
    for (const e of ix.estoque || []) if (e.acaba && !e.na_lista) by(e.dias === 0 ? 0 : 1, e.nome, `${lowercase(runsOutText(e))}${src(e.quem)}`, e.dias === 0 ? "atrasado" : "hoje");
    kind = "rotina";
    for (const x of ix.routines || []) {
      if (x.done) continue;
      const when = x.time || (periodInfo(x.period) ? periodInfo(x.period).when : "");
      if (x.yesterday) by(0, x.summary, `de ontem${src(saysWho(x))}`, "atrasado");
      else if (x.late > 0) by(0, x.summary, `atrasada ${plural(x.late, "dia", "dias")}${src(saysWho(x))}`, "atrasado");
      else by(3, x.summary, `${when ? `rotina · ${when}` : "rotina"}${src(saysWho(x))}`, "", x.time || "99");
    }
    // A rotina mais esquecida, no fim (a que já está aí como atrasada, não de novo); nas férias, nada
    const worst = ix.away ? null : leftOf(ix).esquecidas[0];
    if (worst && !items.some((i) => i.l.tipo === "rotina" && i.l.texto === row(worst.nome, 90))) by(4, worst.nome, `esquecida · ${worst.freq.charAt(0).toLowerCase()}${worst.freq.slice(1)} · ${doneText(worst)}`, "atrasado");
    kind = "conta";
    for (const b of ix.bills || []) {
      if (b.paid) continue;
      const value = b.value != null ? ` · ${money(b.value)}` : "";
      if (b.overdue) by(0, b.summary, `atrasada${value}`, "atrasado");
      else if (b.due === todayYmd) by(1, b.summary, `vence hoje${value}`, "hoje");
    }
    kind = "manutencao";
    if (!ix.away)
      for (const m of ix.maint || []) {
        if (m.state === "vencida") by(0, m.summary, maintStatus(m), "atrasado");
        else if (m.days === 0) by(1, m.summary, "vence hoje", "hoje");
      }
    const { lista: evs } = await this.eventos(today, addDays(today, 1));
    kind = "evento";
    for (const x of evs) {
      if (parseKind(x.e.description) || x.s >= addDays(today, 1).getTime() || Math.max(x.f, x.s + 1) <= now.getTime()) continue;
      const day = isDay(x.e.start);
      by(2, x.e.summary, day ? "o dia todo" : x.s <= now.getTime() ? `agora, até ${hm(new Date(x.f))}` : `às ${hm(new Date(x.s))}`, "", day ? "" : hm(new Date(x.s)));
    }
    if (a.familia === true) items.push(...lateFamilyRows(this.store.data.app, todayYmd).map((l) => ({ o: 0, k: "", l })));
    items.sort((p, q) => p.o - q.o || String(p.k).localeCompare(String(q.k)));
    const occasion = {};
    const out = { linhas: items.map((i) => i.l).filter((l) => (occasion[l.tipo] = (occasion[l.tipo] || 0) + 1) <= NOW_MAX), total: items.length };
    if (this.placarOn()) {
      const s = this.home.scoreIndex(now.getTime());
      out.placar = { periodo: { nome: s.current.label }, pontos: Object.fromEntries(s.rows.map((r) => [r.name, r.points])), lider: s.leader || (s.rows.some((r) => r.points) ? "empate" : "ninguém pontuou") };
      const prize = s.current.reward || Object.entries(s.current.prizes || {}).map(([n, t]) => `${n}: ${t}`).join(" · ");
      if (prize) out.placar.premio = prize;
    }
    return json(out);
  }
};
