// Conversa in the MemorIA (like the ResolvIA and the CronologIA): the button beside the microphone, the chat sheet,
// what goes to the AI (the screen, the notebooks and their sheets) and what its cards do (create a sheet in a block,
// add to a sheet), only after a tap. The chat itself is frontend/src/shared/chat.js, the same file as the other apps.
// Mixed into <memoria-app>.
import { fold, clip, firstLine, newId } from "../helpers/util.js";
import { linksToText } from "../../../rootfs/app/helpers/links.js";
import { appendText } from "../../../rootfs/app/helpers/writing.js";
import { periodAt, periodTimes, PERIODS } from "../../../rootfs/app/services/schedule.js";
import { comTelefones } from "../components/phone-number.js";
import { temTelefone } from "../../../rootfs/app/helpers/phone-numbers.js";
import { ConversationBase } from "../shared/conversation.js";

const pad = (n) => String(n).padStart(2, "0");
const ymd = (ms) => {
  const d = new Date(ms);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
};

export const ChatMixin = (Base) =>
  class extends ConversationBase(Base) {
    _openChat() {
      this._haptic("light");
      super._openChat();
    }
    _cursorNaConversa(caixa) {
      this._cursorNo(caixa);
    }

    _temConversa() {
      return !!(this.api && this.api.chat);
    }
    _chatPede(messages, context, files) {
      return this.api.chat(messages, context, files);
    }
    _chatIcone(tipo) {
      return tipo === "acrescentar" ? "list-plus" : "notebook-pen";
    }
    /** Na resposta, o Ligar e o WhatsApp ao lado do telefone. */
    _chatMostra(messages) {
      return messages.map((m) => (m.role === "ia" && temTelefone(m.text) ? { ...m, text: comTelefones(m.text) } : m));
    }

    /** The questions of the app: the 6 at hand come first, the others are the models of Editar perguntas. */
    _chatPool() {
      // Só perguntas que valem em qualquer casa, sem assuntos inventados
      return [
        "O que abre agora?",
        "O que eu anotei esta semana?",
        "Como faço para uma folha abrir na hora certa?", // «Como faço para…?», pelo manual
        "Quais blocos são meus?",
        "Qual foi a última coisa que eu anotei?",
        "O que abre amanhã de manhã?",
        "Procura um telefone nas minhas anotações",
        "O que eu anotei ontem?",
        "Quais folhas têm horário hoje?",
        "Quais blocos abrem à noite?",
        "Lista os blocos por categoria",
        "Quantas folhas tem cada bloco?",
        "Quais blocos estão arquivados?",
        "Escreve um resumo da semana",
        "O que ficou sem marcar nas minhas listas?",
        "Transforma a última folha numa lista de tarefas",
        "Junta as listas das minhas anotações numa só",
        "Quais assuntos aparecem mais nas minhas anotações?",
        "O que eu anotei este mês?",
        "Quais anotações viram tarefas?",
        "Cria uma folha com as ideias desta conversa",
        "O que abre no fim de semana?",
        "Quais blocos são da casa toda?",
        "Resume cada bloco em uma frase",
        "Quais são as anotações mais antigas?",
        "Quais blocos estão parados há mais tempo?",
        "Organiza as anotações desta semana",
      ];
    }

    _chatExamples() {
      const b = this._chatOpenBlock();
      const at = b ? [`Resuma o bloco ${b.name}`, "O que eu anotei de mais importante?"] : [];
      return [...new Set([...at, ...this._chatPool()])].slice(0, 6);
    }

    /** The block on screen (its own screen, or the one open in Agora). */
    _chatOpenBlock() {
      const v = this._view();
      if (v.name === "block") return this._block(v.id);
      if (v.name === "now" && this._pad) return this._block(this._pad.block);
      return null;
    }

    /** Where the person is, in words for the AI. */
    _chatScreen() {
      const v = this._view();
      const pagePart = () => {
        if (!this._pad) return "";
        const list = this._pagesOf(this._pad.block);
        const page = this._pad.page !== "new" ? this._page(this._pad.page) : null;
        return page ? `, na folha ${list.indexOf(page) + 1} de ${list.length}` : ", numa folha nova";
      };
      if (v.name === "block") {
        const b = this._block(v.id);
        return b ? `o bloco "${b.name}"${pagePart()}` : "um bloco";
      }
      if (v.name === "now") {
        const b = this._pad && this._block(this._pad.block);
        return b ? `Agora, com o bloco "${b.name}" aberto${pagePart()}` : "Agora (nenhum bloco)";
      }
      if (v.name === "shelf") return "Blocos (a estante com todos os blocos e o Seu dia)";
      if (v.name === "search") return this._query ? `Folhas, procurando "${this._query}"` : "Folhas (a busca nos blocos e nas folhas)";
      if (v.name === "more") return "Mais (o menu: Categorias, Relatório, Configurações e Sobre)";
      if (v.name === "categorias") return "Mais › Categorias (as categorias dos blocos)";
      if (v.name === "config") return "Mais › Configurações (integrações, dados, aparência e opções)";
      if (v.name === "sobre") return "Mais › Sobre (CorrerIA Code, quem faz o MemorIA, os outros módulos e o GitHub)";
      return "o MemorIA";
    }

    /** The notebooks for the AI: the block on screen first, each sheet with its title and text (links as names), and whose. */
    _chatContext() {
      const open = this._chatOpenBlock();
      const periods = periodTimes(this._data);
      const now = new Date(this._now);
      const min = now.getHours() * 60 + now.getMinutes();
      const per = PERIODS.find((p) => p.id === periodAt(min, periods));
      const { cur } = this._slot();
      const curBlock = cur && cur.entries[0] ? this._block(cur.entries[0].block) : null;
      // All the blocks, the archived ones too, after the others (before, an archived one only when open)
      const blocks = this._allBlocks().slice();
      blocks.sort((a, b) => Number(b === open) - Number(a === open) || Number(!!a.archived) - Number(!!b.archived));
      return {
        tela: this._chatScreen(),
        // Who uses the app now ("você")
        eu: this._me ? this._me() : "",
        agora: `${per ? per.label.toLowerCase() : ""}${curBlock ? `; o bloco do momento é "${curBlock.name}"` : ""}`,
        blocos: blocks.map((b) => {
          const pages = this._pagesOf(b.id);
          // Com Usar categorias desligado, a Conversa não manda a categoria
          const cat = this._catsOn() ? this._cat(b.category) : null;
          return {
            id: b.id,
            nome: b.name,
            categoria: cat ? cat.name : "",
            dono: b.owner || "",
            abre: this._whenParts(b, false)
              .map((p) => (p.icon === "clock" ? `às ${p.label}` : `${p.label.toLowerCase()} (${p.time})`))
              .join(", ")
              .replace(/^(.)/, (x) => (x ? `abre ${x}` : x)),
            aberto: b === open,
            arquivado: !!b.archived,
            total: pages.length,
            // More sheets of each block (30; the open one 60; an archived one 10)
            folhas: pages.slice(-(b === open ? 60 : b.archived ? 10 : 30)).map((p) => ({
              n: pages.indexOf(p) + 1,
              titulo: firstLine(linksToText(p.text)),
              texto: linksToText(p.text, { domain: true }),
              escrita: ymd(p.created),
              horarios: (p.times || []).join(", "),
            })),
          };
        }),
      };
    }

    _chatLabel(a) {
      const what = clip(firstLine(linksToText(a.texto)) || "", 50);
      if (a.tipo === "acrescentar") return `Acrescentar "${what}" na folha ${a.folha} de ${clip(a.nome, 24)}`;
      return `Criar folha "${what}" em ${clip(a.nome, 24)}`;
    }

    /** One card's button: creates the sheet or adds to it, as writing on the screen would. */
    async _chatDo(k, j) {
      const a = ((this._chatState().messages[k] || {}).actions || [])[j];
      if (!a || a.state === "done" || a.state === "doing") return;
      if (a.tipo === "abrir") return void window.abreCaminho.ir(a.caminho, this._mapaTelas()); // a Conversa fecha e a tela aparece
      this._setAction(k, j, { state: "doing", note: "" });
      const b = this._block(a.bloco);
      let ok = false;
      let note = "";
      if (!b) note = "Esse bloco não existe mais.";
      else if (a.tipo === "criar") {
        const now = Date.now();
        const page = { id: newId(), block: b.id, text: a.texto, times: [], created: now, updated: now };
        this._putPage(page);
        this._queueSave(page.id, 0);
        ok = true;
      } else {
        const page = this._pagesOf(b.id)[a.folha - 1];
        if (!page || fold(firstLine(linksToText(page.text))) !== fold(a.titulo)) note = "Essa folha mudou. Peça de novo.";
        else {
          this._putPage({ ...page, text: appendText(page.text, a.texto) });
          this._queueSave(page.id, 0);
          ok = true;
        }
      }
      this._setAction(k, j, { state: ok ? "done" : "failed", note: ok ? "" : note || "Não deu certo." });
      if (ok) this._haptic("success");
    }
  };
