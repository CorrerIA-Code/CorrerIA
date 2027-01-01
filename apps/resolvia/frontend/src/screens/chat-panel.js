// Conversa in the ResolvIA: the button beside the microphone, the chat sheet, what goes to the AI
// (the screen and the lists) and what its cards do (add or complete items, after a tap).
// Mixed into <resolvia-panel>.
import { F, has, fold, parseDue, dueInfo, clip, taskOrItem } from "../helpers/util.js";
import { label } from "../../../rootfs/app/services/repeat-types.js";
import { splitLong } from "../../../rootfs/app/helpers/long-name.js";
import { ConversationBase } from "../shared/conversation.js";

const isDone = (item) => item.status === "completed";

export const ChatMixin = (Base) =>
  class extends ConversationBase(Base) {
    _hasConversation() {
      return !!this.hass.resolvia;
    }
    _chatAsks(messages, context, files) {
      return files.length ? this.hass.resolvia.chat({ messages, context, files }) : this.hass.callWS({ type: "resolvia/ai/chat", messages, context });
    }
    _chatIcon(kind) {
      return kind === "concluir" ? "check" : "plus";
    }
    /** The 20 models of Editar perguntas: the others of the app, beyond the 6 at hand. */
    _chatModels() {
      const { examples, models } = this._chatPool();
      return [...new Set([...examples, ...models])].filter((t) => !this._chatExamples().includes(t)).slice(0, 20);
    }

    /**
     * The 6 ready questions (the first ones of the screen, then the app's) and, in Editar perguntas, 20 more models; each one only with what it asks
     * about on (Controlar prazos, pontos, cômodos, equipamentos, serviço externo, repetição).
     */
    _chatPool() {
      const on = {
        due: !!(this._dueOn && this._dueOn()),
        points: !!(this._ptsActive && this._ptsActive()),
        rooms: !!(this._roomsOn && this._roomsOn()),
        equips: !!(this._equipsOn && this._equipsOn()),
        ext: !!(this._extOn && this._extOn()),
        repeat: !!(this._repeatOn && this._repeatOn()),
      };
      const q = (t, ok = true) => (ok ? [t] : []);
      // Só perguntas que valem em qualquer casa, sem tarefas ou itens inventados
      return {
        examples: [
          ...q("Por onde eu começo hoje?"),
          ...q("O que está atrasado?", on.due),
          ...q("O que vence esta semana?", on.due),
          ...q("Quais tarefas dão mais pontos?", on.points),
          ...q("Quais cômodos têm mais tarefas?", on.rooms),
          ...q("Quantas tarefas eu tenho?"),
          ...q("Qual lista tem mais coisa pendente?"),
          ...q("Resume as minhas listas"),
          ...q("O que eu concluí esta semana?"),
        ],
        models: [
          ...q("Como faço para receber aviso no celular?"), // «Como faço para…?», pelo manual
          ...q("O que posso fazer em 15 minutos?"),
          ...q("Quais são as tarefas mais importantes?"),
          ...q("Monta um plano para o fim de semana"),
          ...q("Me ajuda a planejar a semana"),
          ...q("Quais tarefas estão sem prazo?", on.due),
          ...q("O que está mais perto de vencer?", on.due),
          ...q("Quem tem mais pontos?", on.points),
          ...q("Quantos pontos eu tenho?", on.points),
          ...q("Separa as tarefas por cômodo", on.rooms),
          ...q("Quais tarefas são de equipamentos?", on.equips),
          ...q("Quais tarefas precisam de alguém de fora?", on.ext),
          ...q("Quais tarefas se repetem?", on.repeat),
          ...q("O que eu concluí hoje?"),
          ...q("Quais listas são minhas?"),
          ...q("O que dá para resolver fora de casa?"),
          ...q("O que fazer antes de sair de casa?"),
          ...q("Quais tarefas são rápidas?"),
          ...q("Que tarefas posso fazer à noite?"),
          ...q("Tem alguma tarefa repetida nas listas?"),
          ...q("Divide as tarefas de hoje entre as pessoas da casa"),
          ...q("O que ficou parado há mais tempo?"),
          ...q("Quais tarefas eu posso apagar?"),
          ...q("O que eu esqueci?"),
          ...q("Reorganiza as tarefas de hoje por prioridade"),
          ...q("Escolhe três tarefas para eu fazer agora"),
          ...q("O que é mais fácil de resolver hoje?"),
          ...q("Resume cada lista em uma frase"),
          ...q("Quanto falta para terminar tudo?"),
          ...q("Quais tarefas são da casa toda?"),
        ],
      };
    }

    _chatExamples() {
      const v = this._view();
      const { examples, models } = this._chatPool();
      const l = v.name === "list" ? this._list(v.id) : null;
      const first = l ? [`O que é mais urgente em ${l.name}?`] : [];
      return [...new Set([...first, ...examples, ...models])].slice(0, 6);
    }

    /** Where the person is, in words for the AI. */
    _chatScreen() {
      const v = this._view();
      if (v.name === "list") {
        const l = this._list(v.id);
        return l ? `a lista "${l.name}"` : "uma lista";
      }
      if (v.name === "search") return this._query ? `Tarefas, procurando "${this._query}"` : "Tarefas";
      if (v.name === "lists") return "Listas (todas as listas, com o que falta em cada uma)";
      if (v.name === "more") return "Mais (o menu: Listas, Gráficos, Relatório, Configurações e Sobre)";
      if (v.name === "sobre") return "Mais › Sobre (CorrerIA Code, quem faz o ResolvIA, os outros módulos e o GitHub)";
      if (v.name === "listas") return "Mais › Listas (nome, cor, ícone e quais listas aparecem)";
      if (v.name === "graficos") return `Mais › Gráficos (gráficos dos ${this._chartsLine().replace(/\.$/, "").toLowerCase()})`;
      if (v.name === "relatorio") return "Mais › Relatório (o que falta fazer nas listas: os números, os gráficos e o que falta em cada lista, para imprimir ou salvar em PDF)"; // Caía no Agora
      if (v.name === "config") return "Mais › Configurações (integrações, dados, aparência e opções do ResolvIA: prazos, exibição, quem faz e repetição)";
      return this._dueOn() ? "Agora, o início (o que está atrasado, o que vence hoje e nos próximos dias e por onde começar)" : "Agora, o início (por onde começar)";
    }

    /** The lists for the AI: the visible ones (the open one first), their pending items with date, points, room and equipment. */
    _chatContext() {
      const v = this._view();
      const lists = this._visible().slice();
      const open = v.name === "list" ? this._list(v.id) : null;
      if (open && !lists.includes(open)) lists.unshift(open);
      lists.sort((a, b) => Number(b === open) - Number(a === open));
      const now = new Date();
      // Quem usa o app (a pessoa do placar ligada ao login, ou o nome do login)
      const pts = this._pts && this._pts.placar;
      const me = (pts && pts.eu) || ((this.hass && this.hass.user && this.hass.user.name) || "").trim();
      return {
        tela: this._chatScreen(),
        eu: me,
        listas: lists.map((l) => {
          const pending = (l.items || []).filter((i) => !isDone(i));
          const done = (l.items || []).filter((i) => isDone(i));
          return {
            id: l.id,
            nome: l.name,
            // De quem é a lista (De quem é; vazio: de todos) e as concluídas (as últimas)
            de: l.owner || "",
            concluidas: done.length,
            concluidas_itens: done.slice(-15).map((i) => i.summary || "").filter(Boolean),
            adicionar: has(l.features, F.CREATE) && !l.unavailable,
            prazos: !l.noDue && has(l.features, F.DUE_DATE),
            pendentes: pending.length,
            itens: pending.slice(0, l === open ? 120 : 40).map((i) => {
              const p = parseDue(i.due);
              const d = p ? dueInfo(i.due, now) : null;
              const owner = this._splitOn && this._splitOn() ? this._taskOwner(l.id, i.summary) : "";
              return {
                texto: i.summary || "",
                ...(owner ? { de: owner } : {}),
                prazo: p && !l.noDue ? p.date : null,
                atrasado: !!(d && d.tone === "late" && !l.noDue),
                pontos: this._pointsOf ? this._pointsOf(l.id, i.summary, i.uid) || 0 : 0,
                comodo: this._roomIdsOf(l.id, i.summary).map((id) => this._roomName(id)).filter(Boolean).join(", "),
                equipamento: this._equipIdsOf(l.id, i.summary).map((id) => (this._equipOf(id) || {}).nome).filter(Boolean).join(", "),
                externo: ((e) => (e === true ? "sim" : e || ""))(this._externalOf(l.id, i.summary)),
                // As notas do item e a repetição (volta N dias depois de concluída)
                notas: clip(String(i.description || "").replace(/\s+/g, " ").trim(), 200),
                repete: ((r) => (r && r.tipo ? `repete ${label(r)}` : r && r.days ? `volta ${r.days} ${r.days === 1 ? "dia" : "dias"} depois de concluída` : ""))(this._ruleFor ? this._ruleFor(l.id, i) : null),
              };
            }),
          };
        }),
      };
    }

    _chatLabel(a) {
      if (a.tipo === "concluir") return `Concluir "${clip(a.item, 60)}" em ${clip(a.nome, 30)}`;
      return `Adicionar "${clip(a.item, 60)}" em ${clip(a.nome, 30)}${a.prazo ? ` · prazo ${a.prazo.slice(8, 10)}/${a.prazo.slice(5, 7)}` : ""}`;
    }

    /** One card's button: adds the item (with its date) or completes it, as the screen would. */
    async _chatDo(k, j) {
      const a = ((this._chatState().messages[k] || {}).actions || [])[j];
      if (!a || a.state === "done" || a.state === "doing") return;
      if (a.tipo === "abrir") return void window.abreCaminho.ir(a.caminho, this._screenMap()); // a Conversa fecha e a tela aparece
      const t = a.envio || {}; // o que já foi mandado: sem resposta, outro toque não põe em dobro (o _put do save.js)
      t.guarda = () => this._setChat({ messages: this._chatState().messages }); // nem depois de recarregar a página no meio
      this._setAction(k, j, { state: "doing", note: "", envio: t });
      const l = this._list(a.lista);
      let ok = false;
      let note = "";
      if (!l) note = "Lista não encontrada.";
      else if (a.tipo === "adicionar") {
        const { name, rest } = splitLong(a.item);
        ok = await this._put(t, l, { summary: name, description: rest, date: a.prazo || null, time: null });
      } else {
        const item = (l.items || []).find((i) => !isDone(i) && fold(i.summary) === fold(a.item));
        if (!item) note = taskOrItem(l, "Essa tarefa não está mais pendente.", "Esse item não está mais pendente.");
        else ok = (await this._toggle(l, item)) !== false;
      }
      this._setAction(k, j, { state: ok ? "done" : "failed", note: ok ? "" : note || "Não deu certo." });
    }
  };
