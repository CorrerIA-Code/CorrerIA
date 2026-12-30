// As ferramentas que olham tudo de uma vez: o resumo, o Agora, o relatório, os indicadores e os pontos de cada pessoa.
import { dueText, pendingIssues, charts } from "../reports/report.js";
import { taskKey } from "../helpers/task-key.js";
import { toIsoDay } from "../shared/dates.js";
import { F, has, WEEKDAY, fold, line, json, keyOf, err } from "./tool-values.js";

const MAX_SHOW = 50; // in each part of the resumo
const NOW_MAX = 40; // The lines of the tool agora. Com 8, as de hoje e o resto das atrasadas ficavam de fora

export const OverviewTools = (Base) => class extends Base {
  /**
   * O que vale agora, em linhas curtas, para o Agora do CorrerIA: {linhas: [{texto, detalhe?, tom?: atrasado|hoje}], total}. Com os prazos, as
   * atrasadas e as de hoje (o horário primeiro); sem eles, quantas cada lista tem pendentes. As que vêm do CronologIA ficam de fora (ele diz as
   * dele).
   */
  async agora(on) {
    const now = this.now();
    // Os sinais ruins do histórico (Atrasadas crescendo, Paradas) no alto, em vermelho
    const items = (this.c.sinais ? this.c.sinais() : []).map((s) => ({ o: -1, at: 0, l: { texto: s.texto, detalhe: s.detalhe, tom: "atrasado", tipo: "aviso" } }));
    for (const l of (await this.lists()).filter((x) => !x.hidden && !x.unavailable)) {
      const pending = (await this.items(l)).filter((i) => i.status !== "completed" && String(i.summary).trim() && !this.c.placar.mirrored(l.id, i.uid));
      if (!on.due || !l.due) {
        if (!on.due && pending.length) items.push({ o: 2, at: 0, l: { texto: line(l.name, 90), detalhe: pending.length === 1 ? "1 pendente" : `${pending.length} pendentes`, tipo: "lista" } });
        continue;
      }
      for (const i of pending) {
        const d = i.due ? dueText(i.due, now.getTime(), true) : null;
        if (!d || !(d.late || d.days === 0)) continue;
        const when = d.text.charAt(0).toLowerCase() + d.text.slice(1);
        items.push({ o: d.late ? 0 : 1, at: Date.parse(i.due.length > 10 ? i.due : `${i.due}T00:00:00`), l: { texto: line(i.summary, 90), detalhe: `${when} · ${line(l.name, 40)}`, tom: d.late ? "atrasado" : "hoje", tipo: "tarefa" } });
      }
    }
    items.sort((a, b) => a.o - b.o || a.at - b.at);
    return json({ linhas: items.slice(0, NOW_MAX).map((x) => x.l), total: items.length });
  }

  /**
   * As tarefas abertas pelo dono da lista (o De quem é; as listas de todos, e todas com o De quem é desligado, vão em da_casa), contadas como no
   * Agora da tela (o _renderHero e o Agrupar por De quem é): só as listas visíveis, sem as concluídas e sem as de nome vazio; atrasadas e hoje como
   * no resumo, só com o Controlar prazos ligado e nas listas em que a data é prazo (senão 0). As que vêm do CronologIA contam (estão na lista).
   * {pessoas: [{nome, pendentes, atrasadas, hoje}], da_casa: {pendentes, atrasadas, hoje}}, as pessoas de A a Z.
   */
  async byPerson(on) {
    const now = this.now();
    const peopleList = new Map();
    const ofHome = { pendentes: 0, atrasadas: 0, hoje: 0 };
    for (const l of (await this.lists()).filter((x) => !x.hidden)) {
      const src = (name) => {
        const k = fold(name);
        if (k && !peopleList.has(k)) peopleList.set(k, { nome: line(name, 60), pendentes: 0, atrasadas: 0, hoje: 0 });
        return k ? peopleList.get(k) : ofHome;
      };
      src(l.owner);
      for (const i of await this.items(l)) {
        if (i.status === "completed" || !String(i.summary).trim()) continue;
        const g = src((on.dividir && this.c.store.ofTask("quem", l.id, i.summary)) || l.owner); // A tarefa dividida é da pessoa dela
        g.pendentes++;
        const d = on.due && l.due && i.due ? dueText(i.due, now.getTime()) : null;
        if (d && d.late) g.atrasadas++;
        else if (d && d.days === 0) g.hoje++;
      }
    }
    return json({ pessoas: [...peopleList.values()].sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR")), da_casa: ofHome });
  }

  async resumo(on, person) {
    const now = this.now();
    const lists = await this.lists();
    const parts = { atrasadas: [], vencem_hoje: [], proximos_7_dias: [] };
    let undated = 0;
    const rows = [];
    for (const l of lists) {
      const items = await this.items(l);
      const pending = items.filter((i) => i.status !== "completed" && String(i.summary).trim());
      const accepts = [has(l.features, F.CREATE) && "adicionar", has(l.features, F.UPDATE) && "concluir e editar", has(l.features, F.DELETE) && "apagar", on.due && (has(l.features, F.DUE_DATE) || has(l.features, F.DUE_DATETIME)) && "prazo", on.due && has(l.features, F.DUE_DATETIME) && "horário", on.notes && has(l.features, F.DESCRIPTION) && "notas"].filter(Boolean);
      const row = { id: l.id, nome: l.name, pendentes: pending.length };
      if (l.unavailable || this.mudas.has(l.id)) row.indisponivel = true;
      if (l.hidden) row.oculta = true;
      if (l.owner) row.de = l.owner;
      if (on.due && !l.due && l.features & (F.DUE_DATE | F.DUE_DATETIME)) row.datas = "informação, não prazo";
      row.aceita = accepts.join(", ") || "só leitura";
      if (!l.hidden && !l.unavailable) {
        let late = 0;
        let today = 0;
        for (const i of pending) {
          const d = on.due && l.due && i.due ? dueText(i.due, now.getTime()) : null;
          if (!d) {
            undated++;
            continue;
          }
          const part = d.late ? "atrasadas" : d.days === 0 ? "vencem_hoje" : d.days < 7 ? "proximos_7_dias" : null;
          if (d.late) late++;
          else if (d.days === 0) today++;
          if (part) parts[part].push({ at: Date.parse(i.due.length > 10 ? i.due : `${i.due}T00:00:00`), v: this.view(l, i, on, now) });
        }
        if (late) row.atrasadas = late;
        if (today) row.vencem_hoje = today;
      }
      rows.push(row);
    }
    const out = { hoje: toIsoDay(now), dia_da_semana: WEEKDAY[now.getDay()], listas: rows };
    if (on.due) {
      for (const [k, list] of Object.entries(parts)) {
        list.sort((a, b) => a.at - b.at);
        out[k] = list.slice(0, MAX_SHOW).map((x) => x.v);
        if (list.length > MAX_SHOW) out[`${k}_total`] = list.length;
      }
      out.sem_prazo = undated;
    } else out.pendentes_sem_prazo = undated;
    out.ligado = [on.due && "prazos", on.repeat && "repetição", on.points && "pontos", on.rooms && "cômodos", on.equips && "equipamentos", on.ext && "serviços externos"].filter(Boolean).join(", ") || "nada além das listas";
    if (on.points) {
      const p = this.c.placar.read();
      out.placar = p && p.ativo ? { participantes: p.participantes, voce: await this.whoIs(person) } : "desligado ou sem CronologIA: as tarefas não dão pontos agora";
    }
    if (on.rooms) out.comodos = this.c.inventaria.state.comodos.map((c) => c.nome);
    const s = this.signalsText();
    if (s.length) out.sinais = s;
    return json(out);
  }

  /** Os números do Relatório (o pendencias e o graficos do reports/report.js, os mesmos da página). */
  async relatorio(a, on) {
    const lists = await this.lists();
    const pick = a.lista ? this.findList(lists, a.lista) : null;
    const shown = pick ? [{ ...pick, hidden: false }] : lists.filter((l) => !l.hidden && !l.unavailable);
    const items = new Map();
    for (const l of shown) items.set(l.id, await this.items(l));
    const st = this.c.store;
    const inv = this.c.inventaria;
    const itemName = (id) => (inv.state.itens.find((i) => i.id === id) || {}).nome || "";
    const extra = (listId, i) => ({
      rooms: on.rooms ? st.roomsFor(listId, i.summary).map((id) => inv.nameOf(id)).filter(Boolean) : [],
      equips: on.equips ? st.equipsFor(listId, i.summary).map(itemName).filter(Boolean) : [],
      external: on.ext ? st.externalFor(listId, i.summary) : null,
    });
    const rep = pendingIssues({ lists: shown, items, pick: pick ? pick.id : "", now: this.now().getTime(), extra });
    const g = charts(rep);
    const rows = (c, who = false) => (c ? c.rows.map((r) => ({ nome: r.name, pendentes: r.n, ...(who && r.sub ? { quem: r.sub } : {}), ...(r.late ? { atrasadas: r.late } : {}) })) : undefined);
    const out = { pendentes: rep.total };
    if (on.due) Object.assign(out, { atrasadas: rep.late, para_hoje: rep.today, sem_prazo: rep.undated });
    out.por_lista = rep.sections.map((s) => ({ lista: s.name, pendentes: s.rows.length, ...(on.due ? { atrasadas: s.late } : {}) }));
    if (on.due && g.due) out.por_prazo = rows(g.due);
    if (g.rooms) out.por_comodo = rows(g.rooms);
    if (g.equips) out.por_equipamento = rows(g.equips);
    if (g.who) out.quem_faz = rows(g.who, true);
    return json(out);
  }

  /** Os sinais ruins de agora, em frases (o resumo e as tarefas: as rondas do CorrerIA leem). */
  signalsText() {
    return (this.c.sinais ? this.c.sinais() : []).map((s) => `${s.texto}: ${s.detalhe}.`);
  }

  /** A ferramenta indicadores (services/trends.js › indicadores, montada pelo servidor). */
  async indicadores(a) {
    if (!this.c.indicadores) throw err("Os indicadores não estão disponíveis agora.");
    const year = a.ano === undefined || a.ano === null ? null : Number(a.ano);
    if (year !== null && !(Number.isInteger(year) && year >= 2000 && year <= 2100)) throw err("ano: use 4 números, como 2026.");
    return json(await this.c.indicadores({ graficos: a.graficos === true || a.graficos === "true", ...(year ? { ano: year } : {}) }));
  }

  async pontos(on, person) {
    if (!on.points) throw err("Usar recompensas está desligado no ResolvIA.");
    const p = this.c.placar.read();
    const period = { semana: "toda semana", quinzena: "a cada 15 dias", mes: "todo mês" };
    const scoreboard = !p
      ? "CronologIA não encontrado: as tarefas não dão pontos agora."
      : !p.ativo
        ? `Placar desligado no CronologIA${p.desligado ? " (a integração com o ResolvIA está desligada lá)" : ""}: as tarefas não dão pontos agora.`
        : { participantes: p.participantes, fecha: period[p.periodo] || (p.cada ? `a cada ${p.cada}` : "toda semana"), voce: await this.whoIs(person) };
    const lists = await this.lists();
    const tasks = [];
    for (const l of lists) {
      const map = this.c.store.points[l.id] || {};
      const items = Object.keys(map).length || (p && p.espelho[l.id]) ? await this.items(l) : [];
      const seen = new Set();
      for (const i of items) {
        const mirrored = this.c.placar.mirrored(l.id, i.uid);
        const n = mirrored ? mirrored.pontos : map[taskKey(i.summary)];
        if (!n) continue;
        seen.add(taskKey(i.summary));
        tasks.push({ id: `${l.id}:${keyOf(i)}`, lista: l.name, texto: i.summary, pontos: n, situacao: i.status === "completed" ? "concluída" : "pendente", ...(mirrored ? { cronologia: true } : {}) });
      }
      // worth points but not in the list now (the name is kept: it gives them when it comes back)
      for (const [k, n] of Object.entries(map)) if (!seen.has(k)) tasks.push({ lista: l.name, texto: k, pontos: n, situacao: "fora da lista agora" });
    }
    return json({ placar: scoreboard, tarefas: tasks });
  }

  /** The name of a person in the scoreboard (by their user of Home Assistant, or by the name), or null. */
  async whoIs(person) {
    const p = this.c.placar.read();
    if (!p || !person || typeof person !== "object") return null;
    const user = await this.c.userOf(person);
    return (user && p.usuarios[user]) || this.c.placar.participant(line(person.nome, 40)) || null;
  }
};
