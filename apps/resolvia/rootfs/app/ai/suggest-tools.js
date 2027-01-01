// As ferramentas que ajudam a começar: por onde começar, o que cabe no tempo que a pessoa tem e dividir as tarefas entre as pessoas.
import { interval } from "../services/repeat-types.js";
import { pickStart, startScore, strongestFirst } from "../services/start-here.js";
import { loads, divide, BY } from "../services/split-tasks.js";
import { personWritten } from "../shared/people-colors.js";
import { NAME } from "../shared/text-sizes.js";
import { taskKey } from "../helpers/task-key.js";
import { toIsoDay } from "../shared/dates.js";
import { F, has, pad, fold, line, stripMark, err, dueParts } from "./tool-values.js";

const FITS_SHOWN = 5;

export const SuggestTools = (Base) => class extends Base {
  /** A pessoa da casa com esse nome (ou só o primeiro, se é o de uma), escrito como a casa o guarda. */
  housePerson(name, home) {
    const p = personWritten(home, name);
    if (!p) throw err(`Não achei ${line(name, 40)} na casa. As pessoas: ${home.map((x) => x.name).join(", ") || "nenhuma"}.`);
    return p.name;
  }

  /** O de_quem de uma lista ou de uma tarefa, "" para todos: com outro nome, nenhum aviso chegava a ela. Sem as pessoas (o Home Assistant fora), como veio. */
  async whoseIs(name) {
    if (["", "todos"].includes(fold(name))) return "";
    const home = this.c.divisao ? await this.c.divisao.pessoas().catch(() => []) : [];
    return home.length ? this.housePerson(name, home) : line(name, NAME);
  }

  /** A mesma conta da tela (services/split-tasks.js): sem valer, só a proposta. */
  async dividir(a) {
    const st = this.c.store;
    const ids = [...new Set((Array.isArray(a.ids) ? a.ids : []).filter((x) => typeof x === "string" && x.trim()))];
    if (ids.length < 2) throw err("ids: duas tarefas ou mais (os ids de resolvia_tarefas).");
    const home = await this.c.divisao.pessoas();
    const finds = (n) => this.housePerson(n, home);
    const requested = Array.isArray(a.pessoas) && a.pessoas.length ? [...new Set(a.pessoas.map(finds))] : home.filter((p) => p.home !== false).map((p) => p.name);
    if (requested.length < 2) throw err(`Para dividir, diga pelo menos duas pessoas. As da casa: ${home.map((x) => x.name).join(", ") || "nenhuma"}.`);
    const lists = await this.lists();
    const by = BY.includes(a.por) ? a.por : "quantidade";
    const tasks = new Map(); // dois itens com o mesmo nome na lista dividem o que o app guarda
    const doId = new Map();
    for (const id of ids) {
      const { list, item } = await this.findTask(lists, { id });
      const k = `${list.id}|${taskKey(item.summary)}`;
      doId.set(id, k);
      tasks.set(k, { k, id, list: list.id, nome: item.summary, pontos: st.pointsFor(list.id, item.summary) || 0, m: (st.ofTask("tempos", list.id, item.summary) || {}).m || 0, nao: st.ofTask("nao_faz", list.id, item.summary) || [] });
    }
    const itemList = [...tasks.values()];
    const src = divide(itemList, requested, by);
    for (const t of Array.isArray(a.trocas) ? a.trocas : []) {
      if (!doId.has(t && t.id)) throw err("trocas: use os ids de ids.");
      src[doId.get(t.id)] = finds(t.pessoa);
    }
    const who = [...new Set([...requested, ...Object.values(src).filter(Boolean)])];
    const account = loads(itemList, who, by, src);
    const parts = who.map((p) => {
      const c = account.get(p);
      const total = [`${c.n} ${c.n === 1 ? "tarefa" : "tarefas"}`, by === "tempo" && c.m ? `${c.m} min` : "", by === "pontos" && c.pontos ? `${c.pontos} pontos` : ""].filter(Boolean).join(", ");
      return [`${p} (${total}):`, ...itemList.filter((t) => src[t.k] === p).map((t) => `- ${stripMark(t.nome)} (id ${t.id})`)].join("\n");
    });
    const leftover = itemList.filter((t) => !src[t.k]);
    if (leftover.length) parts.push(["Ninguém faz:", ...leftover.map((t) => `- ${stripMark(t.nome)} (id ${t.id})`)].join("\n"));
    if (a.valer !== true) return `Proposta (nada gravado):\n${parts.join("\n")}`;
    if (leftover.length === itemList.length) throw err("Ninguém faz essas tarefas. Diga outras pessoas ou use trocas.");
    const failed = await this.c.divisao.grava(itemList.filter((t) => src[t.k]).map((t) => ({ entity_id: t.list, summary: t.nome, quem: src[t.k] })), a.avisar !== false);
    return `Dividido:\n${parts.join("\n")}${failed.length ? `\nO aviso não chegou a ${failed.join(", ")}.` : ""}`;
  }

  async begin(a = {}, on = {}) {
    if (on.tempo && a.minutos) return this.fitsIn(Number(a.minutos), on);
    if (on.ia === false) return this.automaticStart(on);
    // De_novo pede à IA de novo, com as pendentes como a tela manda (o _askAi do suggest.js)
    if (a.de_novo === true) {
      if (!this.c.runSuggest) throw err("O Comece por aqui não está disponível agora.");
      const items = await this.itemsToSuggest(on);
      if (!items.length) return "Nenhuma tarefa pendente nas listas ativas: nada para escolher.";
      try {
        await this.c.runSuggest(items);
      } catch (e) {
        throw err(`A IA do ResolvIA não escolheu agora: ${line(e.message, 200)}`);
      }
    }
    const s = this.c.suggest ? this.c.suggest() : null;
    if (!s || !s.picks || !s.picks.length) return "A IA ainda não escolheu por onde começar: abra o Agora no ResolvIA (o Comece por aqui pede à IA).";
    const lists = await this.lists();
    const out = [];
    for (const p of s.picks) {
      const [lid, uid] = String(p.key || "").split("|");
      const list = lists.find((l) => l.id === lid);
      if (!list) continue;
      const item = (await this.items(list)).find((i) => i.uid === uid && i.status !== "completed");
      if (item) out.push(`- ${stripMark(item.summary)} (${list.name}; id ${list.id}:${item.uid})${p.motivo ? `: ${line(p.motivo, 200)}` : ""}`);
    }
    const when = new Date(s.at);
    const day = toIsoDay(when) === toIsoDay(this.now()) ? `hoje às ${pad(when.getHours())}:${pad(when.getMinutes())}` : `em ${pad(when.getDate())}/${pad(when.getMonth() + 1)}`;
    if (!out.length) return `As tarefas que a IA escolheu (${day}) já foram feitas. Abra o Agora no ResolvIA para ela escolher de novo.`;
    return [`Comece por aqui (escolhidas pela IA ${day}):`, ...out].join("\n");
  }

  /** O que cabe no tempo que a pessoa tem: o atrasado, o de hoje e, depois, o que espera há mais tempo. */
  async fitsIn(min, on) {
    const items = (await this.itemsToSuggest(on)).filter((i) => !i.externo); // o serviço de fora não é da casa fazer
    const with_ = items.map((i) => ({ ...i, t: this.timeOf(i.key.slice(0, i.key.indexOf("|")), i.texto, on) }));
    const theyFit = with_.filter((i) => i.t && i.t.m <= min).sort((a, b) => (a.prazo ?? 999) - (b.prazo ?? 999) || (b.dias || 0) - (a.dias || 0));
    const without = with_.filter((i) => !i.t).length;
    const missing = without ? `\n${without === 1 ? "1 tarefa não tem" : `${without} tarefas não têm`} o tempo dito: diga com resolvia_editar_tarefa (minutos).` : "";
    if (!theyFit.length) return `Nada cabe em ${min} minutos.${missing}`;
    const rest = theyFit.length - FITS_SHOWN;
    const others = rest > 0 ? `\n${rest === 1 ? "Mais 1 tarefa também cabe" : `Mais ${rest} tarefas também cabem`}: resolvia_tarefas mostra todas, com os minutos.` : "";
    return `Cabe em ${min} minutos:\n${theyFit.slice(0, FITS_SHOWN).map((i) => `- ${i.texto} (${i.lista}; ${i.t.ia ? "cerca de " : ""}${i.t.m} min; id ${i.key.replace(/^([^|]*)\|/, "$1:")})${i.prazo == null ? "" : i.prazo < 0 ? ": atrasada" : i.prazo === 0 ? ": vence hoje" : ""}`).join("\n")}${others}${missing}`;
  }

  /** As pendentes das listas ativas, com o que a IA do Comece por aqui leva (o _askAi do suggest.js). */
  async itemsToSuggest(on) {
    return (await this.pendingItems(on)).map((p) => p.sent);
  }

  /** O Comece por aqui sem a IA: a escolha automática da tela, com o motivo de cada uma. O que tem prazo está nos cartões dele, e não aqui. */
  async automaticStart(on) {
    const items = await this.pendingItems(on);
    const lists = new Map();
    for (const p of items) lists.set(p.list, [...(lists.get(p.list) || []), p]);
    const rows = [...lists].flatMap(([list, pend]) =>
      pend.flatMap(({ sent, since }, place) => (sent.prazo != null ? [] : { ...sent, list, place, ...startScore({ age: sent.dias, since, place, count: pend.length, points: sent.pontos, repeats: !!sent.repete }) })),
    );
    if (!rows.length) return "Nenhuma tarefa sem prazo pendente nas listas ativas.";
    return ["Comece por aqui:", ...pickStart(strongestFirst(rows)).map((r) => `- ${r.texto} (${r.lista}; id ${r.key.replaceAll("|", ":")}): ${r.why}`)].join("\n");
  }

  /** As pendentes das listas ativas: {list: o id, since: a data diz desde quando, sent: o que vai para a IA}. */
  async pendingItems(on) {
    const now = this.now();
    const ages = this.c.ages ? this.c.ages() : {};
    const st = this.c.store;
    const out = [];
    const day = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
    for (const l of (await this.lists()).filter((x) => !x.hidden && !x.unavailable && x.features & F.UPDATE)) {
      const isAccepted = has(l.features, F.DUE_DATE) || has(l.features, F.DUE_DATETIME);
      for (const i of await this.items(l)) {
        if (i.status === "completed" || !i.uid || !String(i.summary || "").trim()) continue;
        const due = dueParts(i.due);
        const dueDay = due ? new Date(`${due.date}T00:00:00`) : null;
        // numa lista que não aceita prazo, a data é "desde quando"; com o Controlar prazos desligado (no app ou na lista), a de uma que aceita não
        // diz nada, como na tela (o _sinceDate do suggest.js)
        const since = !isAccepted && dueDay;
        const seen = Number((ages[l.id] || {})[i.uid]) || 0;
        const days = since ? Math.max(0, Math.round((day(now) - dueDay.getTime()) / 86400000)) : seen ? Math.max(0, Math.floor((now.getTime() - seen) / 86400000)) : null;
        const rule = on.repeat ? this.ruleOf(l.id, i) : null;
        const ext = on.ext ? st.externalFor(l.id, i.summary) : null;
        const sent = {
          key: `${l.id}|${i.uid}`,
          lista: l.name,
          texto: stripMark(i.summary),
          dias: days,
          pontos: on.points ? st.pointsFor(l.id, i.summary) || 0 : 0,
          repete: rule ? interval(rule) : 0,
          comodo: on.rooms ? st.roomsFor(l.id, i.summary).map((id) => this.c.inventaria.nameOf(id)).filter(Boolean).join(", ") : "",
          equipamento: on.equips ? st.equipsFor(l.id, i.summary).map((id) => (this.c.inventaria.state.itens.find((x) => x.id === id) || {}).nome).filter(Boolean).join(", ") : "",
          externo: ext === true ? "sim" : ext || "",
          prazo: l.due && dueDay ? Math.round((dueDay.getTime() - day(now)) / 86400000) : null,
        };
        out.push({ list: l.id, since: !!since, sent });
      }
    }
    return out;
  }
};
