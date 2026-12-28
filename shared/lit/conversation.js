// A Conversa dos três apps em Lit: o que foi dito, o microfone, o clipe e o pedido à IA. Cada app põe no screens/chat-panel.js dele o que
// a IA sabe da tela (_chatContext), as perguntas prontas e o que cada ação faz (_chatDo).
import { html, nothing } from "../../vendor/lit-all.min.js";
import { APP } from "../core/app.js";
import { icon } from "../core/keys.js";
import { ServerCalls } from "../core/server-calls.js";
import { CHAT_MAX_FILES, chatCaminhos, chatColados, chatFiles, chatFresh, renderChat } from "./chat.js";
import { Recorder, VOICE_MAX_S, VOICE_RATE, micError } from "./voice.js";

const SAVE_KEY = `${APP.chave}-conversa`;

export const ConversationBase = (Base) =>
  class extends ServerCalls(Base) {
    /** Um turno da conversa, com os arquivos do clipe ou sem -> {reply, actions, caminhos}. */
    _chatPede(messages, context, files) {
      // with files, by POST (a photo is too big for the WebSocket)
      return files.length ? this.api.chat({ messages, context, files }) : this.api.call(`${APP.chave}/ai/chat`, { messages, context });
    }
    /** As mensagens como aparecem (a conversa guardada não muda). */
    _chatMostra(messages) {
      return messages;
    }

    /** O cursor na caixa, quando ela aparecer. */
    _cursorNaConversa(caixa) {
      this.updateComplete.then(() => {
        const ta = this.renderRoot.querySelector(caixa);
        if (ta) ta.focus();
      });
    }

    _openChat() {
      chatFresh();
      // o Ctrl+V com uma foto ou um PDF na área de transferência anexa como o clipe (o chatColados, do chat.js)
      if (!this._colar) {
        this._colar = (ev) => {
          const c = this._chatState();
          if (this._sheet !== "chat" || c.busy || c.rec) return;
          const l = chatColados(ev);
          if (l) this._chatAddFiles(l);
        };
        document.addEventListener?.("paste", this._colar);
      }
      // o F3 de novo fecha a Conversa: o teclas.js (igual em todos os apps) abre pelo Conversar e, com uma janela aberta, deixa a tecla passar;
      // aqui, com a Conversa aberta, o mesmo caminho do X dela
      if (!this._f3) {
        this._f3 = (ev) => {
          if (ev.key !== "F3" || ev.shiftKey || ev.ctrlKey || ev.altKey || ev.metaKey || ev.repeat || ev.defaultPrevented || this._sheet !== "chat") return;
          ev.preventDefault();
          ev.stopPropagation();
          this._closeSheet();
        };
        document.addEventListener?.("keydown", this._f3);
      }
      this._openSheet("chat", {});
      this._chatScroll = true;
      if (window.matchMedia && window.matchMedia("(hover: hover) and (pointer: fine)").matches) this._cursorNaConversa(".chat-input textarea");
    }

    _renderChatSheet() {
      const c = this._chatState();
      const v = this._voice || {};
      return renderChat({
        lit: { html, nothing },
        icon,
        app: APP.chave, // as perguntas prontas, guardadas no aparelho
        onRedraw: () => this.requestUpdate(),
        messages: this._chatMostra(c.messages),
        draft: c.draft,
        busy: c.busy,
        error: c.error,
        voice: { ready: !!v.ready && this._micOk(), on: c.rec === "on", starting: c.rec === "starting" },
        examples: this._chatExamples(),
        models: this._chatModels(),
        onDraft: (t) => this._setChat({ draft: t }),
        onSend: (t) => this._chatSend(t),
        onMic: () => this._chatMic(),
        onMicCancel: () => this._chatMicCancel(),
        onAction: (k, j) => this._chatDo(k, j),
        onAll: (k) => this._chatDoAll(k),
        onClear: () => this._setChat({ messages: [], error: "" }),
        onClose: () => this._closeSheet(),
        // the clip (Tirar foto, Escolher fotos, Escolher arquivo)
        files: c.files || [],
        onAttach: (kind) => this._chatAttach(kind),
        onFileRemove: (i) => this._setChat({ files: (c.files || []).filter((_, j) => j !== i) }),
      });
    }

    async _chatSend(text) {
      const c = this._chatState();
      if (c.busy) return;
      const files = c.files || [];
      const mine = files.length ? { role: "user", text, anexos: files.map((f) => f.nome) } : { role: "user", text };
      const messages = [...c.messages, mine];
      this._setChat({ messages, draft: "", busy: true, error: "", files: [] });
      this._chatScroll = true;
      try {
        // the names of the files stay in the conversation; the files go only with this message
        const out = await this._chatPede(
          messages.map((m) => ({ role: m.role, text: m.text || (m.actions || []).map((a) => a.label).join("; "), ...(m.anexos ? { anexos: m.anexos } : {}) })),
          this._chatContext(),
          files.map((f) => ({ data: f.data, mime: f.mime, nome: f.nome })),
        );
        for (const f of files) if (f.url) URL.revokeObjectURL(f.url);
        const actions = (out.actions || []).map((a) => ({ ...a, label: this._chatLabel(a), icon: this._chatIcone(a.tipo), state: "todo" }));
        if (out.caminhos) actions.push(...chatCaminhos(out.caminhos, this._mapaTelas())); // «Como faço para…?»
        this._setChat({ messages: [...this._chatState().messages, { role: "ia", text: out.reply || "", actions }], busy: false });
      } catch (err) {
        // the files come back, to send again
        this._setChat({ busy: false, error: this._diz(err, "A IA não respondeu. Tente de novo."), ...(files.length ? { files, messages: this._chatState().messages.filter((m) => m !== mine) } : {}) });
      }
      this._chatScroll = true;
    }

    /** The microphone of the chat: talk, then what was understood is sent. */
    async _chatMic() {
      const c = this._chatState();
      if (c.rec === "on") {
        const rec = this._chatRec;
        this._chatRec = null;
        clearTimeout(this._chatRecTimer);
        if (!rec) return this._setChat({ rec: null });
        const pcm = rec.stop();
        this._setChat({ rec: null });
        if (pcm.length < VOICE_RATE * 0.4) return this._setChat({ error: "Não ouvi nada. Toque no microfone e fale." });
        this._setChat({ busy: true, error: "" });
        try {
          const r = await this._pede("voiceText", pcm);
          this._setChat({ busy: false });
          if (r && r.text) this._chatSend(r.text);
        } catch (err) {
          this._setChat({ busy: false, error: this._diz(err, "Não consegui transcrever. Tente de novo.") });
        }
        return;
      }
      if (c.rec) return;
      const rec = new Recorder(() => {});
      this._chatRec = rec;
      this._setChat({ rec: "starting", error: "" });
      try {
        await rec.start();
      } catch (err) {
        rec.cancel();
        this._chatRec = null;
        return this._setChat({ rec: null, error: micError(err) });
      }
      if (this._chatRec !== rec) return rec.cancel();
      this._setChat({ rec: "on" });
      this._chatRecTimer = setTimeout(() => this._chatState().rec === "on" && this._chatMic(), VOICE_MAX_S * 1000);
    }

    /** {messages, draft, busy, error}: kept while the app is open (and in this tab, across reloads). */
    _chatState() {
      if (!this._chat) {
        let messages = [];
        try {
          messages = JSON.parse(sessionStorage.getItem(SAVE_KEY) || "[]");
        } catch {
          /* private mode */
        }
        this._chat = { messages: Array.isArray(messages) ? messages : [], draft: "", busy: false, error: "", rec: null, files: [] };
      }
      return this._chat;
    }

    _setChat(changes) {
      this._chat = { ...this._chatState(), ...changes };
      if ("messages" in changes) {
        try {
          sessionStorage.setItem(SAVE_KEY, JSON.stringify(this._chat.messages.slice(-30)));
        } catch {
          /* private mode */
        }
      }
      this.requestUpdate();
    }

    /** The clip of the Conversa: the camera of the app (Digitalizar com IA), the gallery or a file (photo or PDF). */
    _chatAttach(kind) {
      if (kind === "camera") return this._openCamera({ chat: true });
      const input = document.createElement("input");
      input.type = "file";
      input.accept = kind === "fotos" ? "image/*" : "image/*,application/pdf";
      // the Home Assistant app on Android drops selections made with multiple: one at a time there 1.100.0 do CorrerIA: as fotos e os arquivos
      input.multiple = !this._isHaAndroid();
      input.style.display = "none";
      input.addEventListener("change", () => {
        const list = Array.from(input.files || []);
        input.remove();
        if (list.length) this._chatAddFiles(list);
      });
      document.body.appendChild(input);
      input.click();
    }

    /** The photos of the camera (Pronto): already JPG, ready for the AI. */
    _chatAddShots(shots) {
      const cur = this._chatState().files || [];
      const todas = [...cur, ...shots.map((s, i) => ({ nome: `Foto ${cur.length + i + 1}.jpg`, pdf: false, mime: s.mime || "image/jpeg", data: s.data, url: s.url }))];
      this._setChat({ files: todas.slice(0, CHAT_MAX_FILES), error: todas.length > CHAT_MAX_FILES ? `Até ${CHAT_MAX_FILES} arquivos por mensagem.` : "" });
      if (this._sheet !== "chat") this._openChat();
    }

    async _chatAddFiles(list) {
      const { files, error } = await chatFiles(list, this._chatState().files || []);
      this._setChat({ files, error });
      this._chatScroll = true;
    }

    /** Cancelar while listening: the microphone stops and nothing is transcribed or sent. */
    _chatMicCancel() {
      clearTimeout(this._chatRecTimer);
      if (this._chatRec) this._chatRec.cancel();
      this._chatRec = null;
      this._setChat({ rec: null, error: "" });
    }

    /** Leaving the chat stops the microphone. */
    _chatStop() {
      clearTimeout(this._chatRecTimer);
      if (this._chatRec) this._chatRec.cancel();
      this._chatRec = null;
      if (this._chat && this._chat.rec) this._chat = { ...this._chat, rec: null };
    }

    /** After each render: the chat scrolls to the newest message. */
    _chatAfterRender() {
      if (!this._chatScroll || this._sheet !== "chat") return;
      this._chatScroll = false;
      const log = this.renderRoot.querySelector(".chat-log");
      if (log) log.scrollTop = log.scrollHeight;
    }

    async _chatDoAll(k) {
      const acts = (this._chatState().messages[k] || {}).actions || [];
      for (let j = 0; j < acts.length; j++) if (acts[j].state !== "done" && acts[j].tipo !== "abrir") await this._chatDo(k, j);
    }

    _setAction(k, j, changes) {
      const messages = this._chatState().messages.map((m, n) => (n === k ? { ...m, actions: m.actions.map((a, i) => (i === j ? { ...a, ...changes } : a)) } : m));
      this._setChat({ messages });
    }

    /** Microphone available (https or the app; not plain http). */
    _micOk() {
      return !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
    }

    /** Beside the microphone (with Usar IA on, and what each app asks for). */
    _renderChatBtn() {
      if (!this._aiOn() || !this._temConversa()) return nothing;
      return html`<button class="mic-top chat-top" aria-label="Conversar com a IA" title="Conversar com a IA" @click=${() => this._openChat()}>${icon("message-circle")}<span class="top-lbl">Conversar</span></button>`;
    }

    /** The 20 models of Editar perguntas: the others of the app, beyond the 6 at hand. */
    _chatModels() {
      const at = this._chatExamples();
      return this._chatPool().filter((t) => !at.includes(t)).slice(0, 20);
    }
  };
