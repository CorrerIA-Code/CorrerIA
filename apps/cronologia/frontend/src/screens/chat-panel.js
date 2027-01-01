// Conversa in the CronologIA: the button beside the microphone, the chat sheet, what goes to the AI
// (the screen, the agenda, routines, medicines, bills, maintenance, the scoreboard and the tasks of
// the ResolvIA) and what its cards do (create an event, mark a routine done, a dose taken), after a tap.
// Mixed into <cronologia-app>.
import { ymd, hm, startOfDay, addDays, clip, rruleLabel } from "../helpers/util.js";
import { kmMissing } from "./family/car-ui.js";
import { formatMoney, periodInfo, everyLabel, eachLabel } from "../../../rootfs/app/services/kinds.js";
import { saysWho } from "../../../rootfs/app/services/take-turns.js";
import { moreName } from "../core/routes.js";
import { remainingText } from "./routines/stock-ui.js";
import { ConversationBase } from "../shared/conversation.js";

const ddmm = (s) => `${s.slice(8, 10)}/${s.slice(5, 7)}`;
const plus1h = (t) => {
  const [h, m] = t.split(":").map(Number);
  const x = Math.min(23 * 60 + 59, h * 60 + m + 60);
  return `${String(Math.floor(x / 60)).padStart(2, "0")}:${String(x % 60).padStart(2, "0")}`;
};

export const ChatMixin = (Base) =>
  class extends ConversationBase(Base) {
    /** Só com uma IA pronta. */
    _hasConversation() {
      return !!(this._ai && this._ai.ready);
    }
    _chatIcon(kind) {
      return kind === "evento" ? "calendar-plus" : kind === "tomei" ? "pill" : "check";
    }

    /**
     * The 6 ready questions (the first ones of the screen, then the app's) and, in Editar perguntas, 20 more models; the ones of the scoreboard only
     * with it on, the ones of the tasks with the ResolvIA.
     */
    _chatPool() {
      const score = !!(this._scoreOn && this._scoreOn());
      const tasks = !!(this._resolviaOn && this._resolviaOn());
      const q = (t, ok = true) => (ok ? [t] : []);
      // Só perguntas que valem em qualquer casa, sem compromissos inventados
      return [
        ...q("O que tenho hoje?"),
        ...q("O que tenho amanhã?"),
        ...q("Quais remédios faltam hoje?"),
        ...q("Como faço para receber aviso no celular?"), // «Como faço para…?», pelo manual
        ...q("Quais rotinas estão atrasadas?"),
        ...q("Tem conta para pagar esta semana?"),
        ...q("Estou livre amanhã à tarde?"),
        ...q("O que tenho esta semana?"),
        ...q("Resume o meu dia"),
        ...q("Quando é o meu próximo compromisso?"),
        ...q("Quais compromissos tenho no fim de semana?"),
        ...q("O que tenho na próxima semana?"),
        ...q("Quem está ganhando o placar?", score),
        ...q("Quantos pontos eu tenho?", score),
        ...q("O que ainda dá pontos hoje?", score),
        ...q("Qual é o prêmio deste período?", score),
        ...q("Qual é a próxima manutenção da casa?"),
        ...q("Tem manutenção vencida?"),
        ...q("Quais remédios eu tomo de manhã?"),
        ...q("Já tomei todos os remédios de hoje?"),
        ...q("Quais contas vencem este mês?"),
        ...q("Tem alguma conta atrasada?"),
        ...q("Quais rotinas são minhas hoje?"),
        ...q("Quem faz o quê hoje em casa?"),
        ...q("Quais tarefas do ResolvIA vencem hoje?", tasks),
        ...q("O que ficou para amanhã?"),
        ...q("Quais compromissos se repetem toda semana?"),
        ...q("Qual é o próximo remédio?"),
        ...q("Qual dia da semana está mais cheio?"),
        ...q("Quais compromissos tenho este mês?"),
        ...q("Quais rotinas da manhã ainda faltam?"),
        ...q("Quais compromissos são da casa toda?"),
      ];
    }

    _chatExamples() {
      const v = this._shownView ? this._shownView() : this._view();
      const first = v.name === "calendar" ? ["O que tenho esta semana?", "Estou livre amanhã à tarde?"]
        : v.name === "rewards" && this._scoreOn && this._scoreOn() ? ["Quem está ganhando o placar?", "O que ainda dá pontos hoje?"] : [];
      return [...new Set([...first, ...this._chatPool()])].slice(0, 6);
    }

    /** Where the person is, in words for the AI. */
    _chatScreen() {
      const v = this._shownView ? this._shownView() : this._view();
      if (v.name === "calendar") {
        const d = this._cursor ? ymd(this._cursor) : "";
        return `Calendário${d ? `, no dia ${ddmm(d)}` : ""}`;
      }
      if (v.name === "rewards") return "Recompensas (placar, prêmios e extrato)";
      if (v.name === "routines") return "Rotinas (rotinas, remédios, manutenções e contas cadastrados)";
      if (v.name === "more") return moreName(v);
      return "Agora (o dia de hoje: agenda, remédios, rotinas e contas)";
    }

    /** What the app shows, for the AI: the next days of the agenda and today's routines, doses, bills... */
    _chatContext() {
      const now = new Date(this._now || Date.now());
      const today = startOfDay(now);
      const from = this._view().name === "calendar" && this._cursor && this._cursor > today ? startOfDay(this._cursor) : today;
      const ix = this._ix();
      const cal = (id) => (this._cal(id) || {}).name || "";
      // De quem é cada calendário (a pessoa de Mais › Avisos › Pessoas e pets): o compromisso é dela
      const owner = new Map(((this._peopleCals && this._peopleCals()) || []).map((p) => [p.cal, p.name]));
      // Um mês da agenda (antes, 8 dias), com o local e as notas
      const calendarAll = (this._events(from, addDays(from, 31)) || []).filter((e) => !e.kind && !e.todo && !e.gerencia && !e.odisseia);
      const calendar = calendarAll
        .sort((a, b) => a.start - b.start)
        .map((e) => ({ titulo: e.summary || "", data: ymd(e.start), inicio: e.allDay ? null : hm(e.start), fim: e.allDay ? null : hm(e.end), ...(!e.allDay && ymd(e.end) > ymd(e.start) ? { termina: ymd(e.end) } : {}), calendario: e.football ? "Futebol" : cal(e.cal),
          de: owner.get(e.cal) || "", local: clip(e.location || "", 120), notas: clip(String(e.description || "").replace(/\s+/g, " ").trim(), 200) }));
      // Quanto há em casa de cada remédio que a pessoa conta
      const remains = (name, who) => {
        const x = this._stockFor ? this._stockFor(name, who) : null;
        return x ? { resta: `${remainingText(x)}${x.na_lista ? ", na lista de compras" : ""}` } : {};
      };
      const score = this._score ? this._score() : null;
      const allItems = this._all ? this._all() : { items: [] };
      const away = this._away && this._away();
      return {
        // Modo férias: the AI knows the routines rest
        tela: `${this._chatScreen()}${away && this._awayNow() ? `; a família está de férias até ${away.to} (rotinas, tarefas e manutenção pausadas)` : ""}`,
        criar: !!this._defaultCal(),
        agenda: calendar,
        livres: this._freeForAi ? this._freeForAi() : [], // «quando dá para jantar todo mundo?»
        rotinas: (ix.routines || []).map((r) => ({ id: r.key, nome: r.summary, feito: !!r.done, pulada: !!(r.done && r.done.skipped), periodo: (periodInfo(r.period) || {}).label || "", hora: r.time || null, quem: saysWho(r), pontos: r.points || 0, atrasada: !r.done && (r.late > 0 || !!r.yesterday) })),
        remedios: (ix.meds || []).map((m) => ({ id: m.key, nome: m.summary, hora: m.time || null, quem: m.who || "", dose: m.dose || "", estado: m.state || "", ...remains(m.summary, m.who) })),
        contas: (this._billsList ? this._billsList() : []).filter((b) => !b.paid).map((b) => ({ nome: b.more ? `${b.title} (a mais velha; com as outras ${b.more} atrasadas, ${formatMoney(b.total)})` : b.title, valor: b.value == null ? null : Number(b.value), vence: b.due, atrasada: !!b.overdue })),
        manutencao: (ix.maint || []).map((m) => ({ nome: m.falta != null ? `${m.summary} (${m.carro}, ${kmMissing(m)})` : m.summary, vence: m.due, estado: m.state })),
        placar: score && this._scoreOn && this._scoreOn() ? (score.rows || []).map((r) => ({ pessoa: r.name, pontos: r.points })) : [],
        // O período, o prêmio, as últimas linhas do extrato e os deméritos (antes, só os pontos)
        recompensas: score && this._scoreOn && this._scoreOn() ? {
          periodo: (score.current && score.current.label) || "",
          premio: (score.current && (score.current.reward || Object.entries(score.current.prizes || {}).map(([n, t]) => `${n}: ${t}`).join(" · "))) || "",
          extrato: (score.log || []).map((l) => ({ quando: String(l.at || "").slice(0, 16).replace("T", " "), pessoa: l.who || "", pontos: Number(l.points) || 0, o_que: l.title || "" })),
          demeritos: ((this._demerits && this._demerits()) || []).map((d) => ({ nome: d.title, pontos: d.points })),
        } : null,
        // O que está cadastrado (as rotinas, os remédios, as contas e a manutenção de todos os dias, não só os de hoje)
        cadastros: (ix.catalog || []).map((c) => ({
          tipo: c.kind || "", nome: c.summary || "", quem: c.reveza ? `${saysWho(c)} (revezam: ${c.reveza.join(", ")})` : c.who || "", quando: c.time || (periodInfo(c.period) || {}).label || "",
          repete: c.kind === "manutencao" ? `a cada ${eachLabel(c)}` : c.after ? `volta ${everyLabel(c.after)} depois de feita` : c.rrule ? rruleLabel(c.rrule, !c.time) : "uma vez",
          proxima: c.next || null, dose: c.dose || "", ...(c.kind === "remedio" ? remains(c.summary, c.who) : {}), valor: c.value == null ? null : Number(c.value), atrasada: !!c.late,
        })),
        cadastros_total: (ix.catalog || []).length,
        // As pessoas e os pets da casa, cada pessoa com o calendário dela
        pessoas: (ix.people || []).map((p) => ({ nome: p.name, pet: !!p.pet, calendario: cal([...owner].find(([, n]) => n === p.name)?.[0]) })),
        // Quem está usando o app agora ("você")
        eu: (this._user && (this._user.person || this._user.name)) || "",
        tarefas: ((allItems && allItems.items) || []).filter((t) => !t.done).map((t) => ({ nome: t.summary, lista: t.listName || "", prazo: t.undated || !t.due ? null : String(t.due).slice(0, 10), atrasada: !!t.overdue })),
        // How many there are, when the lists above are cut (the AI says it saw only part)
        agenda_total: calendarAll.length,
        tarefas_total: ((allItems && allItems.items) || []).filter((t) => !t.done).length,
      };
    }

    _chatLabel(a) {
      if (a.tipo === "evento") return `Marcar "${clip(a.titulo, 60)}" · ${ddmm(a.data)}${a.inicio ? ` às ${a.inicio}${a.fim && a.fim < a.inicio ? `, até ${a.fim} do dia seguinte` : ""}` : ""}`;
      if (a.tipo === "tomei") return `Tomei "${clip(a.nome, 60)}"${a.hora ? ` (${a.hora})` : ""}`;
      return `"${clip(a.nome, 60)}" feita`;
    }

    /** One card's button: creates the event (in the calendar of Novo), marks the routine or the dose. */
    async _chatDo(k, j) {
      const a = ((this._chatState().messages[k] || {}).actions || [])[j];
      if (!a || a.state === "done" || a.state === "doing") return;
      if (a.tipo === "abrir") return void window.abreCaminho.ir(a.caminho, this._screenMap()); // a Conversa fecha e a tela aparece
      // o número do cartão: se a resposta se perde, tocar de novo é o mesmo pedido, e o compromisso não entra em dobro
      const request = a.pedido || `${Date.now()}-${Math.random()}`;
      this._setAction(k, j, { state: "doing", note: "", pedido: request });
      let note = "";
      try {
        if (a.tipo === "evento") {
          const target = this._defaultCal();
          if (!target) throw new Error("Nenhum calendário para criar compromissos.");
          const ev = this._eventFromForm({ title: a.titulo, date: a.data, endDate: "", allDay: !a.inicio, start: a.inicio || "", end: a.inicio ? a.fim || plus1h(a.inicio) : "", repeat: "", rrule: "", location: "", notes: "" });
          await this.api.createEvent(target, ev, { pedido: request, deNovo: !!a.pedido });
          note = clip((this._cal(target) || {}).name || "", 30);
        } else {
          const r = await this.api.setCheck(a.id, true, a.tipo === "tomei" ? "remedio" : "rotina");
          if (r && r.ja) note = "já estava feita hoje";
        }
        this._haptic && this._haptic("success");
        this._setAction(k, j, { state: "done", note });
      } catch (err) {
        this._setAction(k, j, { state: "failed", note: err.message || "Não deu certo." });
      }
    }
  };
