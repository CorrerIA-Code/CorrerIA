// Na Nova folha, o Gravar conversa. A gravação é do app, não da janela: fechada, ela continua, com a faixa no alto de todas as telas. O som vai para
// o MemorIA aos poucos (recorder.js); o Pronto fecha, e o cartão do Agora diz quando a folha saiu (data/recordings.js). As linhas do O que fazer da
// folha vão para a agenda, os remédios ou as tarefas pela janela de cadastro do outro app (other-app.js).
import { html, nothing } from "../../vendor/lit-all.min.js";
import { VoiceRecorder } from "../components/recorder.js";
import { micError } from "../shared/voice.js";
import { plural } from "../helpers/util.js";
import { icon } from "../helpers/icon.js";
import { makeFromSheet } from "../../../rootfs/app/ai/conversation-page.js";
import { HOUR_MB, RECORD_HOURS } from "../../../rootfs/app/services/block-days.js";

const p2 = (n) => String(n).padStart(2, "0");
const duration = (s) => (s >= 3600 ? `${Math.floor(s / 3600)}:${p2(Math.floor(s / 60) % 60)}:${p2(Math.floor(s) % 60)}` : `${Math.floor(s / 60)}:${p2(Math.floor(s) % 60)}`);
const lasted = (s) => {
  const min = Math.round(s / 60); // arredonda antes de separar as horas: 1 h 59 min 40 s são 2 h, e não «1 h 60 min»
  return s < 60 ? plural(s, "segundo", "segundos") : min < 60 ? `${min} min` : `${Math.floor(min / 60)} h ${min % 60} min`;
};
const capitalize = (s) => s && s[0].toUpperCase() + s.slice(1);
// o que o servidor diz e insistir não muda
const NO_RETURN = new Set(["gone", "too_big", "invalid_format"]);
const READY_LIST = ["parada", "falhou", "pronta"];
// quem vai ser gravado sabe antes, e para onde o áudio vai
const avisoDe = (write) => `Avise quem vai ser gravado. ${(write && write.aviso) || ""}`.trim();

export const WriteMixin = (Base) =>
  class extends Base {
    /** O Gravar conversa aparece na Nova folha: a chave ligada, o CorrerIA que separa as vozes e a IA que resume. */
    _hasSave() {
      return !this.janela && this._app("gravar_on", false) === true && !!(this._recording && this._recording.da) && this._aiEff().ready === true;
    }

    /** Mais › Configurações › Integrações › Falar › Gravar conversa (desligado de início). */
    _renderRecordToggle() {
      const on = this._app("gravar_on", false) === true;
      const ofIt = !!(this._recording && this._recording.da);
      return html`<div class="row switch-row">
          <div class="grow"><div class="label">${icon("audio-lines", "lbl-ic")}Gravar conversa</div><div class="hint" style="white-space:normal">Grave uma consulta ou uma reunião na Nova folha. A folha sai com o resumo, o que fazer e quem falou o quê.</div></div>
          ${this._switch(on, "Gravar conversa", (e) => this._saveSettings({ app: { gravar_on: e.target.checked ? true : null } }))}
        </div>
        ${!on ? nothing : html`<span class="field-hint recording-tip">${icon("info")}<span>${ofIt ? avisoDe(this._recording) : "Falta a chave do Gemini no CorrerIA. Lá, ligue Chaves para os módulos e, aqui, Usar com o CorrerIA."}</span></span>
          ${this._renderRecordHours()}`}`;
    }

    /** Depois de quantas horas a gravação para sozinha. */
    _recordHours() {
      return this._app("gravar_horas", RECORD_HOURS);
    }

    _renderRecordHours() {
      const hours = this._recordHours(), free = (this._recording || {}).livre;
      const room = Number.isFinite(free) ? ` Livres neste momento: ${free >= 1024 ? `${Math.floor(free / 1024)} GB` : `${free} MB`}.` : "";
      return html`<div class="field" id="record-hours">
        <span class="flabel">${icon("clock", "lbl-ic")}Parar sozinha depois de</span>
        <select class="select" aria-label="Parar sozinha depois de" @change=${(e) => this._saveSettings({ app: { gravar_horas: Number(e.target.value) } })}>
          ${[...new Set([1, 2, 3, 4, 6, 8, 12, hours])].sort((a, b) => a - b).map((n) => html`<option value=${n} ?selected=${n === hours}>${n === 1 ? "1 hora" : `${n} horas`}</option>`)}
        </select>
        <p class="field-hint">${icon("info")}<span>Uma hora de gravação ocupa ${HOUR_MB} MB até virar texto.${room}</span></p>
      </div>`;
    }

    /** As gravações daqui, menos a que está gravando neste aparelho (a faixa do alto já a mostra). */
    _recordings() {
      return ((this._recording && this._recording.gravacoes) || []).filter((g) => !this._grav || g.id !== this._grav.id);
    }

    /** As que esperam a pessoa, no número do Agora. */
    _pendingRecordings() {
      return this._recordings().filter((g) => READY_LIST.includes(g.estado)).length;
    }

    async _openRecord(target) {
      await this._closeSheet();
      return this._openSheet("gravar", { target: target || this._defaultTarget() });
    }

    /** O Começar a gravar; com `de` (uma gravação que parou), continua a mesma. */
    async _startsRecording(src = null) {
      if (this._grav || this._abrindo) return;
      this._abrindo = true;
      const opened = () => this._sheet === "gravar";
      try {
        if (!opened()) await this._openSheet("gravar", { target: src.bloco });
        this._setForm({ error: null, abrindo: true });
        const target = this._form.target;
        const g = { id: src ? src.id : "", secs: 0, level: 0, vezes: 0 };
        g.rec = new VoiceRecorder((n) => (g.level = n), (pos, sound) => this.api.gravarSom(g.id, pos, sound));
        try {
          await g.rec.start();
          if (!opened()) return g.rec.cancel(); // desistiu enquanto o navegador perguntava do microfone
          if (src) {
            g.rec.pos = (await this.api.gravarSom(g.id, 0, new Uint8Array(0))).tem;
            g.rec.antes = g.rec.pos / 32000;
          } else {
            const r = await this.api.gravarComecar(target);
            g.id = r.id;
          }
          g.max = this._recordHours() * 3600;
        } catch (err) {
          g.rec.cancel();
          if (opened()) this._setForm({ error: err.code ? err.message : micError(err) });
          return;
        }
        this._grav = g;
        this._haptic("success");
        g.t = setInterval(() => this._recTick(g), 1000);
        this._segura = (e) => e.preventDefault(); // fechar a página com a gravação aberta: o navegador pergunta
        window.addEventListener("beforeunload", this._segura);
        this._return = () => document.visibilityState === "visible" && this._lit();
        document.addEventListener("visibilitychange", this._return);
        this._lit();
      } finally {
        this._abrindo = false;
        if (opened()) this._setForm({ abrindo: false });
        this.requestUpdate();
      }
    }

    /** A tela acesa enquanto grava: apagada, o celular para o microfone. */
    async _lit() {
      try {
        const lock = await navigator.wakeLock.request("screen");
        if (this._grav) this._lock = lock;
        else lock.release();
      } catch {
        /* sem suporte ou em segundo plano: a janela avisa para deixar a tela ligada */
      }
    }

    _recTick(g) {
      g.secs = g.rec.seconds();
      g.parou = g.rec.parou();
      if (g.secs >= g.max) return void this._finishSave();
      if (++g.vezes % 5 === 0) {
        g.rec.drain();
        g.rec.envia().then(
          () => (g.fora = false),
          (err) => {
            g.fora = !NO_RETURN.has(err.code) && err.code !== "falta";
            if (err.code === "gone") this._releaseRecording(g, "Esta gravação foi fechada em outro aparelho.");
          },
        );
      }
      this.requestUpdate();
    }

    /** Continuar: o microfone aberto de novo, na mesma gravação. */
    async _keepRecording() {
      const g = this._grav;
      try {
        await g.rec.continues();
        g.parou = false;
      } catch (err) {
        this._showToast(micError(err));
      }
      this._lit();
      this.requestUpdate();
    }

    /** Solta o microfone, a tela e os ouvidos da página. */
    _releaseMic(g) {
      clearInterval(g.t);
      window.removeEventListener("beforeunload", this._segura);
      document.removeEventListener("visibilitychange", this._return);
      if (this._lock) this._lock.release();
      this._lock = null;
    }

    _releaseRecording(g, says = "") {
      this._releaseMic(g);
      g.rec.cancel();
      if (this._grav === g) this._grav = null;
      if (this._sheet === "gravar") this._closeSheet();
      if (says) this._showToast(says);
      this.requestUpdate();
    }

    /** O Pronto: o resto do som vai (sem a rede, espera ela voltar) e o MemorIA começa a escrever. */
    async _finishSave() {
      const g = this._grav;
      if (!g || g.fim) return;
      g.fim = true;
      this._releaseMic(g);
      g.rec.fecha();
      this.requestUpdate();
      let says = "Escrevendo a folha. O Agora avisa quando ela ficar pronta.";
      for (;;) {
        try {
          await g.rec.envia().catch((err) => {
            if (!NO_RETURN.has(err.code)) throw err;
          });
          await this.api.gravarEscrever(g.id);
          break;
        } catch (err) {
          if (this._grav !== g) return;
          if (NO_RETURN.has(err.code)) {
            says = err.message;
            if (err.code === "invalid_format") this.api.gravarApagar(g.id).catch(() => {}); // nada foi ouvido
            break;
          }
          g.fora = true;
          this.requestUpdate();
          await new Promise((ok) => setTimeout(ok, this._esperaGravar || 3000));
        }
      }
      if (this._grav === g) this._releaseRecording(g, says);
    }

    _discardWrite() {
      const g = this._grav;
      this._openConfirm({
        title: "Descartar a gravação?",
        text: `${lasted(Math.max(1, Math.floor(g.secs)))} de conversa ${g.secs < 120 ? "sai" : "saem"} sem virar folha.`,
        label: "Descartar",
        icon: "trash",
        danger: true,
        run: async () => {
          await this._closeSheet();
          this._releaseRecording(g);
          this._deletesRecording(g.id);
        },
      });
    }

    async _deletesRecording(id) {
      try {
        await this.api.gravarApagar(id);
      } catch (err) {
        if (err.code !== "gone") this._showToast(err.message);
      }
    }

    _confirmsDeleteRecording(g) {
      this._openConfirm({
        title: "Apagar a gravação?",
        text: `A conversa de ${this._dateTime(g.em)} sai sem virar folha.`,
        label: "Apagar",
        run: async () => {
          await this._closeSheet();
          this._deletesRecording(g.id);
        },
      });
    }

    async _writeRecording(id) {
      try {
        await this.api.gravarEscrever(id);
      } catch (err) {
        this._showToast(err.message);
      }
    }

    _openRecording(g) {
      const page = this._page(g.page);
      if (page) this._openPage(page.block, page.id); // no bloco em que ela está: pode ter mudado depois de pronta
      else this._showToast("A folha foi apagada ou mudou de bloco.");
      this._deletesRecording(g.id);
    }

    // ------------------------------------------------------------ a janela, a faixa e os cartões

    _renderRecord() {
      const g = this._grav;
      const f = this._form;
      const blocks = this._blocks();
      const hdr = this._sheetHead("Gravar conversa", null, "audio-lines");
      if (!g) {
        return html`${hdr}
          <p class="sheet-note top">${avisoDe(this._recording)}</p>
          ${blocks.length > 1
            ? html`<div class="field">
                <span class="flabel">${icon("notebook", "lbl-ic")}No bloco</span>
                <div class="chip-row grid block-pick">
                  ${blocks.map((b) => html`<button class="pick list ${f.target === b.id ? "on" : ""}" style=${this._cv(b)} @click=${() => this._setForm({ target: b.id })}><span class="dot"></span><span>${b.name}</span></button>`)}
                </div>
              </div>`
            : nothing}
          ${f.error ? html`<div class="imp-error">${icon("circle-alert")}<span>${f.error}</span></div>` : nothing}
          <div class="sheet-actions">
            <button class="btn primary" ?disabled=${f.abrindo} @click=${() => this._startsRecording()}>${icon("mic")}${f.abrindo ? "Abrindo o microfone…" : "Começar a gravar"}</button>
          </div>`;
      }
      return html`${hdr}
        <div class="voice ${g.fim || g.parou ? "" : "on"}">
          <div class="voice-mic" style="--lvl:${(g.fim || g.parou ? 0 : g.level).toFixed(2)}" aria-hidden="true"><span class="voice-ring"></span>${icon("mic")}</div>
          <div class="voice-state">${g.fim ? "Guardando a gravação…" : html`<b>${g.parou ? "A gravação parou" : "Gravando"}</b> <span class="voice-time">${duration(g.secs)}</span>`}</div>
          <p class="voice-hint">${g.fim ? "Deixe o MemorIA aberto até terminar." : g.parou ? "O celular parou o microfone. Toque em Continuar." : "Deixe a tela ligada, perto de quem fala. Com esta janela fechada, a gravação continua."}</p>
        </div>
        ${g.fora ? html`<div class="imp-error soft">${icon("wifi-off")}<span>Sem conexão. O áudio espera neste aparelho.</span></div>` : nothing}
        ${g.fim
          ? nothing
          : html`<div class="sheet-actions">
              <button class="btn danger" aria-label="Descartar a gravação" title="Descartar a gravação" @click=${() => this._discardWrite()}>${icon("trash")}</button>
              ${g.parou ? html`<button class="btn outline" @click=${() => this._keepRecording()}>${icon("mic")}Continuar</button>` : nothing}
              <button class="btn primary" @click=${() => this._finishSave()}>${icon("check")}Pronto</button>
            </div>`}`;
    }

    /** Em todas as telas, enquanto grava. */
    _renderRecordStrip() {
      const g = this._grav;
      if (!g) return nothing;
      const says = g.fim ? "Guardando a gravação…" : g.parou ? "A gravação parou" : `Gravando ${duration(g.secs)}`;
      return html`<button class="strip-recording ${g.parou && !g.fim ? "stopped" : ""}" @click=${() => this._sheet || this._openSheet("gravar", {})}>${icon("mic")}<span>${says}</span>${icon("chevron-right")}</button>`;
    }

    _renderTodayInNow() {
      return html`${this._fullOn() ? nothing : this._recordings().map((g) => this._renderRecording(g))}${super._renderTodayInNow()}`;
    }

    _renderRecording(g) {
      const when = `Conversa de ${this._dateTime(g.em)}${g.segundos ? `, ${lasted(g.segundos)}` : ""}.`;
      const delete_ = html`<button class="btn danger" aria-label="Apagar a gravação" title="Apagar a gravação" @click=${() => this._confirmsDeleteRecording(g)}>${icon("trash")}</button>`;
      const card = (ic, title, says, buttons = nothing) => html`<div class="panel recording">${this._secHead(ic, title, says)}${buttons === nothing ? nothing : html`<div class="recording-bts">${buttons}</div>`}</div>`;
      if (g.estado === "gravando") return card("audio-lines", "Gravando em outra tela", when);
      if (g.estado === "escrevendo") return card("hourglass", "Escrevendo a folha…", `${when}${g.partes > 1 ? ` Parte ${Math.min(g.parte + 1, g.partes)} de ${g.partes}.` : ""}`);
      if (g.estado === "parada")
        return card("circle-alert", "A gravação parou", when, html`${delete_}
          ${this._grav ? nothing : html`<button class="btn outline" @click=${() => this._startsRecording(g)}>${icon("mic")}Continuar</button>`}
          <button class="btn primary" @click=${() => this._writeRecording(g.id)}>${icon("sparkles")}Escrever a folha</button>`);
      if (g.estado === "falhou")
        return card("circle-alert", "A folha não saiu", `${when} ${g.erro}`, html`${delete_}
          ${g.vazia ? nothing : html`<button class="btn primary" @click=${() => this._writeRecording(g.id)}>${icon("rotate-cw")}Tentar de novo</button>`}`);
      return card("audio-lines", g.nome, when, html`
        ${this._hasTodo(this._page(g.page)) ? html`<button class="btn outline" @click=${() => this._openMake(g.page)}>${icon("list-checks")}O que fazer</button>` : nothing}
        <button class="btn primary" @click=${() => this._openRecording(g)}>${icon("notebook-text")}Abrir a folha</button>`);
    }

    // ------------------------------------------------------------ O que fazer

    /** Para onde uma linha pode ir: só os apps que aceitam a janela com o nome, o dia e a hora. */
    _destinations() {
      const j = (this._recording && this._recording.janelas) || {};
      return [
        { tipo: "evento", nome: "Pôr na agenda", ic: "calendar-plus", tela: j.cronologia, app: "CronologIA" },
        { tipo: "remedio", nome: "Virar remédio", ic: "pill", tela: j.cronologia, app: "CronologIA" },
        { tipo: "item", nome: "Virar tarefa", ic: "square-check", tela: j.resolvia, app: "ResolvIA" },
      ].filter((d) => d.tela);
    }

    _hasTodo(page) {
      return !!page && !this.janela && this._destinations().length > 0 && makeFromSheet(page.text).length > 0;
    }

    _openMake(id) {
      return this._openSubSheet("fazer", { page: id });
    }

    _renderMake() {
      const page = this._page(this._form.page);
      const rows = page ? makeFromSheet(page.text) : [];
      const destinations = this._destinations();
      return html`${this._sheetHead("O que fazer", null, "list-checks")}
        ${rows.length ? nothing : html`<p class="sheet-note top">A folha não tem mais nada em O que fazer.</p>`}
        <div class="pending">
          ${rows.map((l) => html`<div class="pending-item">
            <div class="pending-name ${l.feito ? "completed" : ""}"><b>${l.nome}</b>${l.data ? html`<span>${l.data.split("-").reverse().join("/")}${l.hora ? ` às ${l.hora}` : ""}</span>` : nothing}</div>
            ${l.feito
              ? html`<div class="pending-gone">${icon("check")}${capitalize(l.foi) || "Feito"}</div>`
              : html`<div class="chip-row grid pending-bts" style="--n:${destinations.length}">${destinations.map((d) => html`<button class="pick" aria-label="${d.nome}: ${l.nome}" @click=${() => this._moveRow(page.id, l, d)}>${icon(d.ic)}<span>${d.nome}</span></button>`)}</div>`}
          </div>`)}
        </div>`;
    }

    _moveRow(id, l, d) {
      this._haptic("light");
      this._opensOther({ tela: d.tela, app: d.app, tipo: d.tipo, nome: l.nome, data: l.data, hora: l.hora }, async () => {
        try {
          const p = await this.api.checkLine(id, l.n, l.linha, true, d.tipo);
          if (p && p.id) this._putSheet(p);
        } catch (err) {
          this._showToast(`Salvo em ${d.app}. A linha da folha não foi marcada: ${err.message}`);
        }
      });
    }

    disconnectedCallback() {
      super.disconnectedCallback();
      if (this._grav) {
        this._releaseMic(this._grav);
        this._grav.rec.cancel();
        this._grav = null;
      }
    }
  };

export const recordStyles = `
  .strip-recording { flex: none; display: flex; align-items: center; justify-content: center; gap: 8px; width: 100%; min-height: 44px; padding: 6px 16px; border: 0; background: var(--rv-accent-soft); color: var(--rv-accent-ink); font: inherit; font-size: 15px; font-weight: 600; font-variant-numeric: tabular-nums; cursor: pointer; }
  .strip-recording.stopped { background: var(--rv-late-soft); color: var(--rv-late-ink); }
  .strip-recording .i { width: 18px; height: 18px; }
  .voice + .imp-error { margin: 14px 0 0; }
  .panel.recording { padding: 20px 18px; }
  .panel.recording > .more-head { padding: 0; margin: 0; }
  .panel.recording > .panel-lead { margin: 10px 0 0; }
  .recording-bts { display: flex; gap: 10px; margin-top: 14px; }
  .recording-bts > .btn { flex: 1 1 0; min-width: 0; min-height: 50px; }
  .recording-bts > .btn.danger { flex: none; width: 56px; padding: 0; }
  .recording-tip { margin: 0 0 14px; }
  .pending { display: grid; gap: 20px; }
  .pending-item { display: grid; gap: 8px; align-content: start; }
  .pending-name > b { display: block; font-size: 16px; font-weight: 600; line-height: 1.4; overflow-wrap: anywhere; }
  .pending-name > span { display: block; margin-top: 2px; font-size: 13.5px; color: var(--rv-muted); }
  .pending-name.completed > b { color: var(--rv-muted); }
  .pending-gone { display: flex; align-items: center; gap: 8px; font-size: 14px; font-weight: 500; color: var(--rv-accent-ink); }
  .pending-gone .i { width: 18px; height: 18px; }
  .sheet .chip-row.grid.pending-bts { grid-template-columns: repeat(var(--n), minmax(0, 1fr)); margin: 0; }
  @media (min-width: 1000px) {
    .recording-bts { justify-content: flex-end; }
    .recording-bts > .btn:not(.danger) { flex: none; width: 280px; max-width: 100%; }
    .pending { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 24px; }
  }
`;
