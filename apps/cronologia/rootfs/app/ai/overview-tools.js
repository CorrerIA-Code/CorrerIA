// As ferramentas que olham tudo de uma vez: o resumo, os cadastros e os indicadores.
import { parseKind, KINDS, foldText, everyLabel, eachLabel, periodInfo, cleanAway, personCalendar } from "../services/kinds.js";
import { missingText } from "../services/countdown.js";
import { dangerSummary } from "./weather-options.js";
import { fromIsoDay } from "../shared/dates.js";
import { WEEKDAY, error, ymd, startOfDay, addDays, isDay, hm, json, timesText, row, plural, repeatText, maintStatus } from "./tool-values.js";
import { leftOf } from "./routine-tools.js";

const PAGE = 300; // cadastros por resposta; o resto, pelo a_partir_de

const NOT_SURE = "a data mudou com as férias, e o CronologIA não tem certeza de qual é o dele: não mexe em nenhum, e a pessoa resolve no próprio calendário";

export const OverviewTools = (Base) => class extends Base {
  /** O que as férias deixaram em dois dias, ou fora do dia certo, nos calendários: o mesmo que a faixa do Agora diz. */
  _awayLeft(left) {
    const item = (x, where) => ({ nome: x.nome, calendario: (this.calendarios().find((c) => c.id === x.cal) || {}).nome || x.cal, [where]: x.sai, vale_em: x.fica, porque: x.duvida ? NOT_SURE : "o calendário não deixou tirar o de antes ao mudar a data das férias" });
    const [two, one] = [left.filter((x) => x.duvida !== "um"), left.filter((x) => x.duvida === "um")];
    return { ...(two.length ? { em_dois_dias: two.map((x) => item(x, "sobra_em")) } : {}), ...(one.length ? { fora_do_dia: one.map((x) => item(x, "esta_em")) } : {}) };
  }

  async _resumo(a, ctx, now) {
    const ix = this.index(now);
    const today = startOfDay(now);
    const st = this.placarOn();
    const out = { agora: `${ymd(now)} ${hm(now)} (${WEEKDAY[now.getDay()]})`, ...dangerSummary(ix.tempo, now.getTime()) };
    const away = cleanAway(this.store.data.app.away);
    if (away && away.to >= ymd(today)) out.ferias = { de: away.from, ate: away.to, agora: ymd(today) >= away.from, regra: "rotinas, tarefas e manutenção pausadas; remédios continuam" };
    Object.assign(out, this._awayLeft(ix.ferias_sobras || []));
    const { lista: evs, falhas: failures } = await this.eventos(today, addDays(today, 1));
    const comp = evs.filter((x) => !parseKind(x.e.description));
    const owners = this.donos(now);
    const onDay = (d) => comp.filter((x) => x.s < addDays(d, 1).getTime() && Math.max(x.f, x.s + 1) > d.getTime()).map((x) => this.evento(x, true, owners));
    out.compromissos = { hoje: onDay(today), amanha: onDay(addDays(today, 1)) };
    if (ix.contagens && ix.contagens.length) out.contagens = ix.contagens.map((c) => ({ id: c.chave, nome: c.nome, data: c.data, falta: missingText(c.data, ymd(now)) }));
    if (failures.length) out.calendarios_sem_resposta = failures;
    out.remedios_hoje = ix.meds.map((m) => {
      const r = { id: m.key, nome: m.summary, hora: m.time || "dia todo" };
      if (m.dose) r.dose = m.dose;
      if (m.who) r.quem = m.who;
      r.situacao = m.state === "tomado" ? "tomado" : m.state === "pulado" ? "pulado" : m.state === "atrasado" ? `atrasado (${m.late_min} min)` : m.state === "agora" ? "na hora" : "mais tarde";
      if (m.taken && m.taken.by) r.marcado_por = m.taken.by;
      const { info: mi, semDono: unowned } = this._medInfoFrom(ix, m.summary, m.who) || {};
      if (mi) {
        r.tem_info_medica = true;
        if (unowned) r.info_medica_sem_dono = true;
        if (mi.confere === false && mi.aviso_dose) r.aviso_dose = mi.aviso_dose;
      }
      const home = this.atHome(ix, m.summary, m.who);
      if (home) r.em_casa = home;
      return Object.assign(r, this._como(m));
    });
    out.rotinas_hoje = ix.routines.map((x) => {
      const r = { id: x.key, nome: x.summary, quando: x.time || (periodInfo(x.period) ? periodInfo(x.period).when : "dia todo") };
      Object.assign(r, this._whoDoes(x.who, x.reveza));
      if (st && x.points) r.pontos = x.points;
      if (x.after) r.volta = `${everyLabel(x.after)} depois de feita`;
      r.situacao = x.done ? (x.done.skipped ? "pulada" : x.done.part ? `feita em parte hoje (${Math.round(((x.part && x.part.done) || x.done.part.frac) * 100)}%), o resto amanhã` : "feita") : x.yesterday ? "de ontem, não feita" : x.late > 0 ? `atrasada ${plural(x.late, "dia", "dias")}` : "a fazer";
      // Feito em parte: what is left to do (and its points)
      if (!x.done && x.part) r.falta = `${Math.round((1 - x.part.done) * 100)}%${st && x.points ? ` (+${Math.max(0, x.points - x.part.points)})` : ""}`;
      if (x.done && x.done.by && !x.done.skipped) r.feita_por = x.done.by;
      return Object.assign(r, this._como(x));
    });
    const accounts = ix.bills.map((b) => ({ id: b.key, nome: b.summary, valor: b.value, vence: b.due, situacao: b.paid ? "paga" : b.overdue ? "atrasada" : "a pagar", origem: "calendário" }));
    const g = this.gerenciaOn() && this.gerencia && this.gerencia.state && this.gerencia.state.ligado ? this.gerencia.state : null;
    if (g) {
      const lim = ymd(addDays(today, 9));
      for (const c of g.contas || []) {
        if (c.pago || !(String(c.vencimento) <= lim)) continue;
        const pay = (this.store.data.app.pagar_em || {})[c.id]; // o dia em que a pessoa disse que vai pagar
        accounts.push({ id: `gerencia|${c.id}`, nome: c.descricao, valor: c.valor, vence: c.vencimento, situacao: String(c.vencimento) < ymd(today) ? "atrasada" : "a pagar", origem: "GerencIA", ...(pay >= ymd(today) ? { vai_pagar_em: pay } : {}) });
      }
      accounts.sort((x, y) => String(x.vence).localeCompare(String(y.vence)));
    }
    out.contas = accounts;
    // A rotina mais esquecida (as outras em rotinas_esquecidas)
    const { esquecidas: forgotten } = leftOf(ix);
    if (forgotten.length) out.rotina_mais_esquecida = { ...this.forgottenItem(ix, forgotten[0]), atraso: timesText(forgotten[0]), outras_esquecidas: forgotten.length - 1 };
    out.manutencao = ix.maint.map((m) => {
      const r = { id: m.key, nome: m.summary, proxima: m.due, situacao: ix.away ? "pausada nas férias" : maintStatus(m), a_cada: eachLabel(m).replace("\u00a0", " ") };
      if (m.falta != null) Object.assign(r, { carro: m.carro, faltam_km: m.falta, vence_pelos: m.por === "km" ? "quilômetros" : "dias" });
      if (m.who) r.quem = m.who;
      if (m.history && m.history[0]) r.ultima_vez = m.history[0];
      if (st && m.points) r.pontos = m.points;
      return Object.assign(r, this._como(m));
    });
    if (st) {
      const s = this.home.scoreIndex(now.getTime());
      out.placar = { periodo: s.current.label, ate: ymd(addDays(fromIsoDay(s.current.end), -1)), pontos: Object.fromEntries(s.rows.map((r) => [r.name, r.points])), lider: s.leader || (s.rows.some((r) => r.points) ? "empate" : "ninguém pontuou") };
      const prize = s.current.reward || Object.entries(s.current.prizes || {}).map(([n, t]) => `${n}: ${t}`).join(" · ");
      if (prize) out.placar.premio = prize;
    }
    const p = this.padrao();
    out.calendario_padrao = p ? `${p.nome} (${p.id})` : null;
    return json(out);
  }

  /** Os feriados nacionais, os próximos ou os de um período (até 400 dias). */
  /** Os indicadores e, com graficos, as séries dos gráficos (montados pelo servidor, do histórico e do índice). */
  async _indicadores(a, ctx, now) {
    if (!this.indicadores) throw error("Os indicadores não estão disponíveis agora.");
    // O ano da casa do CorrerIA
    if (a.ano !== undefined && a.ano !== null) {
      const year = Number(a.ano);
      if (!(Number.isInteger(year) && year >= 2000 && year <= 2100)) throw error("ano: use 4 números, como 2026.");
      return json(await this.indicadores({ ano: year }));
    }
    // Os compromissos de hoje até daqui a 7 dias (os eventos sem modelo dos calendários à vista, o que ainda não acabou), lidos na hora como na
    // agenda
    const today = startOfDay(now);
    const { lista: itemList, falhas: failures } = await this.eventos(today, addDays(today, 7));
    const appointments = itemList
      .filter((x) => !parseKind(x.e.description) && Math.max(x.f, x.s + 1) > now.getTime())
      .map((x) => ({ titulo: row(x.e.summary, 40), dia: ymd(new Date(x.s)), hora: isDay(x.e.start) ? "" : hm(new Date(x.s)) }));
    return json(await this.indicadores({ graficos: a.graficos === true || a.graficos === "true", compromissos: appointments, semResposta: failures }));
  }

  async _cadastros(a, ctx, now) {
    const ix = this.index(now);
    const p = this.padrao();
    const st = this.placarOn();
    const calName = new Map(this.calendarios().map((c) => [c.id, c.nome]));
    const calendarList = this.calendarios().map((c) => {
      const r = { id: c.id, nome: c.nome, pode: c.cria ? ["criar", ...(c.edita || c.apaga ? ["editar"] : []), ...(c.apaga ? ["apagar"] : [])].join(", ") : "só ler" };
      if (p && p.id === c.id) r.padrao = true;
      if (c.oculto) r.oculto = true;
      if (c.fora) r.fora_do_ar = true;
      return r;
    });
    // Only what is of one room (the routines and the maintenances have rooms; the rest has none)
    const room = foldText(String(a.comodo || "")).trim();
    const ofRoom = (c) => !room || (c.rooms || []).some((r) => foldText(r).trim() === room);
    const all = (ix.catalog || []).filter(ofRoom);
    const skip = Math.max(1, Math.round(Number(a.a_partir_de) || 1)) - 1; // quantos já vieram na resposta de antes, como na agenda
    const registeredItems = all.slice(skip, skip + PAGE).map((c) => {
      const r = { id: c.key, tipo: KINDS[c.kind].label, nome: c.summary, quando: c.time || (periodInfo(c.period) ? periodInfo(c.period).when : "dia todo") };
      r.repete = c.kind === "manutencao" ? `a cada ${eachLabel(c).replace("\u00a0", " ")}` : c.after ? `volta ${everyLabel(c.after)} depois de feita` : c.rrule ? repeatText(c.rrule) : "uma vez";
      r.proxima = c.next;
      if (c.late) r.atrasada = true;
      Object.assign(r, this._whoDoes(c.who, c.reveza));
      if (c.dose) r.dose = c.dose;
      if (c.alto) r.tocar_no_silencioso = true;
      if (c.kind === "remedio") {
        const { info: mi, semDono: unowned } = this._medInfoFrom(ix, c.summary, c.who) || {};
        if (mi) {
          r.info_medica = mi.resumo;
          if (unowned) r.info_medica_sem_dono = true;
          if (mi.confere === false && mi.aviso_dose) r.aviso_dose = mi.aviso_dose;
        }
        const home = this.atHome(ix, c.summary, c.who);
        if (home) r.em_casa = home;
      }
      if (c.value != null) r.valor = c.value;
      if (st && c.points) r.pontos = c.points;
      if (c.rooms && c.rooms.length) r.comodos = c.rooms;
      if (c.equips && c.equips.length) r.equipamentos = c.equips;
      if (c.carro) r.carro = c.carro; // A manutenção pelos quilômetros
      Object.assign(r, this._como(c));
      r.calendario = calName.get(c.cal) || c.cal;
      return r;
    });
    // Each person with their calendar (where an appointment of theirs goes)
    const w = this.calendarios().filter((c) => c.cria && !c.fora);
    const calOf = (n) => {
      const pc = personCalendar(n, this.store.data.app.people || {}, w.map((c) => ({ id: c.id, name: c.nome })));
      const c = pc && w.find((x) => x.id === pc.id);
      return c ? ` (calendário ${c.nome})` : "";
    };
    const personText = (x) => {
      const about = [x.pet ? "pet" : "", this._ageOf(x.name, now)].filter(Boolean).join(", ");
      return `${x.name}${about ? ` (${about})` : ""}${x.pet ? "" : calOf(x.name)}`;
    };
    const out = { calendarios: calendarList, cadastrados: registeredItems, pessoas: (ix.people || []).map(personText) };
    if (skip + PAGE < all.length) Object.assign(out, { cadastrados_ao_todo: all.length, proximo: skip + PAGE + 1 });
    out.placar = st ? { participantes: st.participants, demeritos: (this.store.data.app.demerits || []).map((d) => ({ nome: d.title, pontos: d.points })) } : "desligado";
    return json(out);
  }
};
