// Adicionar por mensagem, foto, voz ou arquivo .ics: o que se manda e o que a IA leu, para conferir. Mixed into <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { parseICS, withNameOfToday } from "./ics.js";
import { seriesOf, compare } from "../../../../rootfs/app/data/series.js";
import { onRightDay, monthEnd, atMonthEnd } from "../../../../rootfs/app/helpers/recurrence.js";
import { timeField, dateField } from "../../components/when-picker.js";
import { inCal, calColor } from "../family/calendar-owners.js";
import { READ_KINDS, readFields } from "./read-items.js";
import { plural, clip, cap, fromYmd, startOfDay, addDays, isoLocal, dayLabel, dateShort, REPEATS, rruleLabel, freqOf, failedMsg, noResponse } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { SpeakBase } from "../../shared/speak.js";

export const ImportScreen = (Base) => class extends SpeakBase(Base) {
  _renderVoiceStep() {
    return this._renderVoiceBody(this._sheetHead("Falar"), {
      exemplo: html`<i>“Dentista quinta às 15h na Clínica Sorriso”</i> ou <i>“Aniversário da Ana sábado, o dia todo”</i>`,
    });
  }

  // ------------------------------------------------------------ import: message, photos, camera, .ics

  /** sub: aberta de dentro do Novo › Compromisso (o Voltar, o X e a seta voltam para ele; 1.137.2). */
  _openImport(start = "pick", extra = {}, sub = false, swap = false) {
    const target = this._defaultCal();
    if (!target && !extra.tipo) {
      this._openSheet("nocal", {});
      return Promise.resolve();
    }
    this._releaseImages();
    this._importToken = 0;
    const opening = this[sub ? "_openSubSheet" : "_openSheet"]("import", { target, step: start === "text" ? "text" : start === "voice" ? "voice" : "pick", rec: start === "voice" ? "starting" : "off", text: "", images: [], items: [], provider: null, error: null, note: null, ...extra }, swap);
    if (start === "photos") this._pickFiles("photos");
    if (start === "scan") this._openCamera();
    if (start === "text") this._focusSheetText();
    if (start === "ics") this._pickFiles("ics");
    if (start === "voice") opening.then(() => this._startVoice());
    return opening;
  }

  _focusSheetText() {
    this.updateComplete.then(() => {
      const ta = this.renderRoot.querySelector(".sheet textarea");
      if (ta) ta.focus();
    });
  }

  async _onIcsFile(ev) {
    const file = ev.target.files && ev.target.files[0];
    ev.target.value = "";
    if (!file) return;
    let items;
    try {
      items = parseICS(await file.text());
    } catch {
      items = [];
    }
    if (!items.length) {
      this._showToast("Não encontrei compromissos nesse arquivo .ics");
      return;
    }
    if (this._sheet !== "import") await this._openImport("pick");
    this._setForm({ step: "review", items: items.map((it) => ({ ...it, on: true })), mexeu: false, provider: "ics", fileName: file.name, note: null, error: null });
    await this._icsCheck();
  }

  /**
   * O que do .ics já está no calendário escolhido fica desmarcado (trazer o mesmo arquivo de novo dobrava tudo), menos o que a pessoa marcou. Lê de
   * um ano atrás a 400 dias à frente, e mais longe quando o arquivo vai mais longe.
   */
  async _icsCheck() {
    const target = this._form.target;
    if (!target) return;
    const occasion = (this._icsVez = {}); // outro calendário ou outro arquivo no meio: vale só a última leitura
    const evs = this._form.items.map((it) => {
      try {
        return withNameOfToday({ uid: it.uid, ...this._itemEvent(it) });
      } catch {
        return null; // sem título ou sem data: não dá para comparar
      }
    });
    this._setForm({ conferindo: true, note: null });
    let current = null;
    try {
      const today = startOfDay(new Date());
      const days = evs.filter(Boolean).map((e) => +startOfDay(/T/.test(e.start) ? new Date(e.start) : fromYmd(e.start)));
      const until = Math.max(+addDays(today, 400), ...days.map((d) => +addDays(new Date(d), 1)));
      const src = Math.min(+addDays(today, -365), ...days);
      const readSet = [];
      // do fim para trás, em pedaços do tamanho que o servidor aceita: o que se repete há muitos anos aparece logo no primeiro
      for (let end = until, n = 0; end > src && n < 12 && this._icsVez === occasion; n++) {
        const start = Math.max(src, +addDays(new Date(end), -800));
        readSet.push(...(await this.api.listEvents(target, isoLocal(new Date(start)), isoLocal(new Date(end)))).events);
        end = start;
      }
      current = seriesOf(readSet.map(withNameOfToday));
    } catch {
      /* o calendário não respondeu: a tela diz */
    }
    const f = this._form;
    if (this._icsVez !== occasion || this._sheet !== "import" || f.step !== "review") return;
    if (f.items.length !== evs.length) return this._icsCheck(); // tirou um no meio
    const la = new Set(current ? compare(evs.filter(Boolean), current).filter((x) => x.la).map((x) => x.serie) : []);
    this._setForm({
      conferindo: false,
      note: current ? null : `Não consegui ver o que já está ${inCal(this, this._cal(target))}. Confira antes de adicionar.`,
      items: f.items.map((it, i) => ({ ...it, la: la.has(evs[i]), on: it.mexido ? it.on : !la.has(evs[i]) })),
    });
  }

  async _runExtract({ text, images, appending = false }) {
    const token = (this._importToken = Date.now());
    const live = () => token === this._importToken && this._sheet === "import";
    const keep = appending ? this._form.items || [] : [];
    try {
      const kind = this._form.tipo || null;
      const res = await this.api.extract({ text, images: images ? images.map(({ data, mime }) => ({ data, mime })) : undefined, ...(kind ? { tipo: kind } : {}) });
      if (!live()) return;
      this._setForm({ parou: null });
      if (kind) {
        this._fillRead(kind, res.item, !!text);
        if (res.item && (res.resto || res.fotos_resto)) this._showToast("A IA parou no meio: confira e complete o que faltou");
        return;
      }
      const rest = res.resto || res.fotos_resto ? { text: res.resto || "", images: res.fotos_resto && images ? images.slice(-res.fotos_resto) : null } : null;
      const found = res.events || [];
      if (!found.length && !rest) {
        const msg = text ? "Não encontrei compromissos com data nessa mensagem." : "Não encontrei compromissos com data nessa foto. Tente mais de perto e com boa luz.";
        if (appending) this._setForm({ step: "review", note: msg, rest: null });
        else this._setForm({ step: text ? "text" : "pick", error: msg });
        return;
      }
      this._haptic("success");
      this._setForm({ step: "review", items: [...keep, ...found.map((e) => ({ ...e, on: true }))], mexeu: appending && !!this._form.mexeu, provider: res.provider || null, note: rest ? "A IA parou no meio, e falta um pedaço." : null, rest, error: null });
    } catch (err) {
      if (!live()) return;
      this._setForm({ parou: null });
      if (this._form.tipo && !text) return this._backToParent(), this._showToast(err.message || "Algo deu errado");
      if (appending) this._setForm({ step: "review", note: err.message || "Algo deu errado", rest: { text: text || "", images: images || null } });
      else this._setForm({ step: text ? "text" : "pick", error: err.message || "Algo deu errado" });
    }
  }

  /** O que a IA não leu, quando ela parou no meio: a leitura continua dali, e o que vier se junta. */
  _readRest() {
    const { rest, note } = this._form;
    const { text, images } = rest;
    this._setForm({ step: "loading", error: null, note: null, rest: null, parou: { rest, note }, prevStep: "review", loadingText: "Lendo o resto com IA…" }); // parou: o Cancelar devolve
    this._runExtract({ text: text || undefined, images: images || undefined, appending: true });
  }

  _readText() {
    const text = (this._form.text || "").trim();
    if (!text) return this._focusSheetText();
    if (!this._ai.ready) {
      this._setForm({ error: "Para ler mensagens e fotos, escolha uma IA em Mais › Configurações › Integrações." });
      return;
    }
    this._setForm({ step: "loading", error: null, note: null, prevStep: "text", loadingText: this._form.tipo ? "Lendo a mensagem com IA…" : "Procurando compromissos com IA…" });
    this._runExtract({ text });
  }

  _setItem(i, changes) {
    const items = this._form.items.slice();
    // Mudar um que já estava no calendário faz dele outro evento, para adicionar
    items[i] = { ...items[i], ...(items[i].la && !("on" in changes) ? { la: false, on: true, mexido: true } : {}), ...changes, ...(changes.date && items[i].rrule ? { rrule: onRightDay(items[i].rrule, changes.date), date: atMonthEnd(changes.date, monthEnd(items[i].rrule)) } : {}) };
    this._setForm({ items, mexeu: true });
  }

  /** Na revisão, as mudanças são as correções da pessoa (mexeu), e não o que a IA leu nem o que já estava no calendário. Sem nada marcado, não há o que salvar. */
  _hasChanged() {
    if (this._sheet !== "import") return super._hasChanged();
    const f = this._form || {};
    return !!f.mexeu && !f.adding && (f.items || []).some((i) => i.on && (i.title || "").trim());
  }

  /** O Salvar da pergunta «Salvar as mudanças?»: o mesmo que o Adicionar. */
  _importSave() {
    if (this._form.conferindo) return this._showToast("Ainda conferindo o calendário. Espere um pouco e toque em Adicionar.");
    return this._importAdd();
  }

  /** O Descartar volta para onde a pessoa ia: as opções (a seta, que fica no _leaving), o Novo de baixo ou a tela. */
  _leaveDiscard() {
    if (this._sheet !== "import") return super._leaveDiscard();
    const go = this._leaving;
    this._forgetsLink();
    this._leaving = false;
    this._setForm({ mexeu: false });
    return typeof go === "function" ? go() : this._requestClose();
  }

  /** O Voltar do celular tirou a entrada da revisão (o passo, a janela de dentro ou a janela) com correções: a pergunta. De novo, sai sem salvar. */
  _importPop() {
    if (this._sheet !== "import" || this._cam) return false;
    const at = history.state || {};
    if (!this._guardaPula && at.rvSheet && !(this._step && !at.rvStep) && !(this._parentSheet && !at.rvSub)) return false;
    if (this._storesPop()) {
      this._popDone();
      return true;
    }
    this._setForm({ mexeu: false });
    return false;
  }

  _itemEvent(it) {
    const plus1 = (t) => {
      const [h, m] = t.split(":").map(Number);
      const x = Math.min(23 * 60 + 59, h * 60 + m + 60);
      return `${String(Math.floor(x / 60)).padStart(2, "0")}:${String(x % 60).padStart(2, "0")}`;
    };
    const repeat = { daily: "DAILY", weekly: "WEEKLY", monthly: "MONTHLY", yearly: "YEARLY" }[it.repeat] || "";
    // De um .ics, os dias tirados da série e os mudados vão junto
    const exceptions = { ...(it.fora ? { fora: it.fora } : {}), ...(it.mudadas ? { mudadas: it.mudadas.map((m) => ({ de: m.de, ...this._itemEvent(m) })) } : {}) };
    const ev = this._eventFromForm({
      title: it.title,
      date: it.date,
      endDate: it.end_date || "",
      allDay: !it.start,
      start: it.start,
      end: it.end || (it.start ? plus1(it.start) : ""),
      repeat: it.rrule ? freqOf(it.rrule) : repeat,
      rrule: it.rrule || "",
      location: it.location,
      notes: it.notes,
    });
    return { ...ev, ...(it.rrule ? { rrule: it.rrule } : {}), ...exceptions }; // a regra do arquivo, como está nele
  }

  async _importAdd(other = false) {
    const f = this._form;
    const items = f.items.filter((i) => i.on && (i.title || "").trim());
    const cal = this._cal(f.target);
    if (!items.length || !cal || f.conferindo) return;
    const here = this._ofThisWindow({ adding: true });
    let ok = 0;
    let first = null;
    let fell = "";
    const theyStay = []; // Os que não entraram ficam na janela, com o porquê
    const gap = items.map((x) => ({ ...x, deNovo: !!x.pedido, pedido: x.pedido || `${Date.now()}-${Math.random()}` })); // (_saveNumber)
    for (const [i, it] of gap.entries()) {
      try {
        const ev = this._itemEvent(it);
        await this.api.createEvent(f.target, ev, { pedido: it.pedido, deNovo: it.deNovo });
        ok++;
        if (!first || ev.start < first) first = ev.start;
      } catch (err) {
        if (!noResponse(err)) {
          theyStay.push({ ...it, erro: err.message });
          continue;
        }
        fell = failedMsg("Não consegui adicionar", err);
        theyStay.push(...gap.slice(i).map((x) => ({ ...x, erro: "" }))); // os outros também não teriam resposta
        break;
      }
    }
    if (theyStay.length) {
      const opened = here();
      if (opened) this._setForm({ adding: false, items: theyStay, note: null, error: fell || null });
      if (ok && this._dialog) this._janelaSalvo = true;
      if (ok) this._store.refresh(f.target);
      const names = opened ? "" : `. Não ${theyStay.length === 1 ? "entrou" : "entraram"}: ${clip(theyStay.map((x) => x.title).join(", "), 60)}`;
      return this._showToast(ok ? `${ok} de ${items.length} compromissos adicionados ${this._onCal(cal, 20)}${names}` : fell || `Não consegui adicionar: ${theyStay[0].erro}`);
    }
    if (here()) this._setForm({ adding: false });
    // O Adicionar e abrir outro também nos eventos lidos: grava e volta para as opções, limpo, no mesmo calendário (pelo Voltar da entrada do passo,
    // como a seta); a janela não fecha
    if (ok && other && here() && !this._parentSheet) {
      return this._openOther(() => {
        this._releaseImages();
        this._importToken = 0;
        const cleaned = { step: "pick", rec: "off", text: "", images: [], items: [], mexeu: false, provider: null, error: null, note: null, adding: false, conferindo: false };
        this._setForm(cleaned);
        if (this._step && history.state && history.state.rvStep) history.go(history.state.rvOver ? -2 : -1);
      }, f.target);
    }
    if (ok) this._done(`${plural(ok, "compromisso adicionado", "compromissos adicionados")} ${this._onCal(cal, 20)}`, f.target, first, null, here);
  }

  /** The pickers of the photos, of the camera of the phone and of the .ics (opened by the Trazer eventos). */
  _renderFileInputs() {
    return html`<input id="cr-photos" class="sr" type="file" accept="image/*,application/pdf" ?multiple=${!this._isHaAndroid()} tabindex="-1" aria-hidden="true" @change=${(e) => this._onFiles(e)} @cancel=${() => this._leftoverGoes()} />
      <input id="cr-scan" class="sr" type="file" accept="image/*" capture="environment" tabindex="-1" aria-hidden="true" @change=${(e) => this._onFiles(e)} @cancel=${() => this._leftoverGoes()} />
      <input id="cr-ics" class="sr" type="file" accept=".ics,text/calendar" tabindex="-1" aria-hidden="true" @change=${(e) => this._onIcsFile(e)} />`;
  }

  /** O que a IA leu (cleanItem no ai/ai.js) vira os campos do Novo daquele tipo; sem nada, o aviso diz o que faltou. */
  _fillRead(kind, item, fromText) {
    if (!item) {
      const msg = `Não encontrei ${READ_KINDS[kind]} ${fromText ? "nessa mensagem" : "nessa foto. Tente mais de perto e com boa luz"}.`;
      if (fromText) return this._setForm({ step: "text", error: msg });
      this._backToParent();
      return this._showToast(msg);
    }
    if (kind === "caderneta") {
      const items = this._vacRead(item, this._parentSheet.form);
      this._backToParent({ lida: items.length ? { itens: items } : null, aberta: "" });
      return this._showToast(items.length ? "Confira as doses e toque em Marcar" : "Essas doses já estão marcadas");
    }
    this._haptic("success");
    this._backToParent(readFields(kind, item, this._parentSheet.form));
    this._showToast("Preenchido pela IA: confira e toque em Adicionar");
  }

  /** Novo › Compromisso: Colar mensagem / Escolher fotos / Digitalizar com IA, dashed tiles like the InventarIA and the ResolvIA. */
  _renderImportTiles() {
    const ai = this._ai || {};
    const camOk = this._camOk();
    const tile = (start, ic, text, off = false, note = "") => html`<button type="button" class="imp-tile ${note ? "no-cam" : ""}" ?disabled=${off} @click=${() => (start === "photos" ? this._pickFiles("photos") : start === "scan" ? this._openCamera() : this._openImport(start, { tipo: this._importKind() }, true))}>${icon(ic)}<span>${text}</span>${note ? html`<small>${note}</small>` : nothing}</button>`;
    return html`<div class="field imp-field">
        <span class="flabel">Trazer de mensagem ou foto</span>
        <div class="imp-tiles">
          ${tile("text", "clipboard-paste", "Colar mensagem")}
          ${tile("photos", "image", "Escolher fotos ou PDF", !ai.images)}
          ${tile("scan", "scan-text", "Digitalizar com\u00a0IA", !ai.images, camOk ? "" : "Precisa de endereço seguro")}
        </div>
      </div>
      ${ai.ready ? nothing : html`<div class="ai-box">${icon("scan-text")}<span>Para ler mensagens e fotos, escolha uma IA em Mais › Configurações › Integrações.</span></div>`}`;
  }

  _renderImportSheet() {
    const f = this._form;
    const aiOn = this._aiOn();
    const ai = aiOn ? this._ai || {} : {};
    const writable = this._writable();
    const target = this._cal(f.target);
    const toPick = () => {
      if (this._hasChanged()) return (this._leaving = toPick); // A seta também perde as correções: a pergunta, e o Descartar segue
      this._importToken = 0;
      if (this._parentSheet) return this._requestClose(); // Aberta do Novo › Compromisso, volta para ele
      if (this._step && history.state && history.state.rvStep) return history.go(history.state.rvOver ? -2 : -1);
      this._setForm({ step: "pick", error: null, note: null });
    };
    const error = f.error ? html`<div class="imp-error">${icon("circle-alert")}<span>${f.error}</span></div>` : nothing;
    const thumbs = f.images && f.images.length ? html`<div class="thumbs">${f.images.map((img) => (img.pdf ? html`<span class="thumb-pdf" title=${img.nome || "PDF"}>${icon("file-text")}</span>` : html`<img src=${img.url} alt="" width="72" height="72" decoding="async" />`))}</div>` : nothing;
    const aiHint = html`<div class="imp-error soft">${icon("sparkles")}<span>${ai.reason || "Para ler mensagens e fotos, escolha uma IA em Mais › Configurações › Integrações."}
      <button class="text-btn inline" @click=${() => this._goAiSettings()}>${icon("sparkles")}Ver IA</button></span></div>`;

    if (f.step === "voice") return this._renderVoiceStep();
    if (f.step === "text") {
      return html`
        ${this._sheetHead(f.heard ? "O que você disse" : "Colar mensagem", toPick)}
        <label class="field" data-sem-dobrar>
          <span class="flabel">Mensagem</span>
          <textarea rows="7" .value=${f.text} placeholder="Cole aqui o convite, a mensagem do WhatsApp ou o e-mail…" @input=${(e) => this._setForm({ text: e.target.value, error: null })}></textarea>
        </label>
        ${error} ${!ai.ready ? aiHint : nothing}
        <div class="sheet-actions">
          ${this._clipOk() ? html`<button class="btn outline" @click=${() => this._pasteClipboard()}>${icon("clipboard-paste")}Colar</button>` : nothing}
          <button class="btn primary" ?disabled=${!(f.text || "").trim() || !ai.ready} @click=${() => this._readText()}>${icon("sparkles")}${f.tipo ? "Ler a mensagem" : "Encontrar compromissos"}</button>
        </div>
        
      `;
    }
    if (f.step === "loading") {
      return html`
        ${this._sheetHead("Lendo…")}
        ${thumbs}
        <div class="imp-loading"><span class="spin">${icon("loader-circle")}</span><span>${f.loadingText || "Lendo…"}</span></div>
        <div class="sheet-actions"><button class="btn outline" @click=${() => ((this._importToken = 0), this._setForm({ step: f.prevStep || "pick", ...f.parou, parou: null }))}>${icon("x")}Cancelar</button></div>
      `;
    }
    if (f.step === "review") {
      const chosen = f.items.filter((i) => i.on && (i.title || "").trim()).length;
      const from = f.provider === "ics" ? `do arquivo ${clip(f.fileName || ".ics", 28)}` : f.provider ? `lidos por ${f.provider}` : "";
      const la = f.items.filter((i) => i.la).length;
      const remained = f.items.length > 0 && f.items.every((i) => i.pedido); // (o _importAdd: os que não entraram)
      const now = new Date();
      return html`
        ${this._sheetHead("Revisar compromissos", toPick)}
        ${thumbs}
        ${f.heard ? html`<p class="heard">${icon("mic")}<span>“${f.heard}”</span></p>` : nothing}
        <p class="sheet-note top">${remained ? plural(f.items.length, "compromisso não entrou", "compromissos não entraram") : `${plural(f.items.length, "compromisso encontrado", "compromissos encontrados")}${f.provider === "ics" && from ? ` · ${from}` : ""}`}.${la ? ` ${la === f.items.length ? (la === 1 ? "Já está" : "Todos já estão") : la === 1 ? "1 já está" : `${la} já estão`} ${inCal(this, target)}.` : ""}</p>
        ${error}
        ${f.note ? html`<div class="imp-error soft">${icon(f.provider === "ics" ? "circle-alert" : "sparkles")}<span>${f.note}</span>${f.rest ? html`<button type="button" class="btn outline" @click=${() => this._readRest()}>${icon("sparkles")}Ler o resto</button>` : nothing}</div>` : nothing}
        <div class="rv-list">
          ${f.items.map(
            (it, i) => html`<div class="rv-card ${it.on ? "" : "off"}">
              <div class="rv-top">
                <button class="check ${it.on ? "on" : ""}" role="checkbox" aria-checked=${it.on ? "true" : "false"} aria-label="Incluir" @click=${() => this._setItem(i, { on: !it.on, mexido: true })}>${icon("check")}</button>
                <textarea class="rv-title" rows="1" data-size="off" .value=${it.title} aria-label="Título" @keydown=${(e) => e.key === "Enter" && !e.shiftKey && e.preventDefault()} @input=${(e) => this._setItem(i, { title: e.target.value })}></textarea>
                <button class="icon-btn mini" aria-label="Tirar item" @click=${() => this._setForm({ items: f.items.filter((_, j) => j !== i), mexeu: true })}>${icon("x")}</button>
              </div>
              <div class="rv-when">
                ${dateField(it.date, (v) => this._setItem(i, { date: v }), { label: "Data", cls: "sm", weekStart: this._app("week_start", 1) })}
                ${it.start
                  ? html`<span class="rv-times">${timeField(it.start, (v) => this._setItem(i, { start: v }), { label: "Começa", cls: "sm" })}<span>–</span>${timeField(it.end, (v) => this._setItem(i, { end: v }), { label: "Termina", cls: "sm" })}</span>`
                  : html`<button class="pick ghost" @click=${() => this._setItem(i, { start: "09:00", end: "10:00" })}>${icon("sun")}<span>Dia todo</span></button>`}
              </div>
              <p class="rv-meta">${cap(dayLabel(fromYmd(it.date), now))}${it.end_date ? ` até ${dateShort(fromYmd(it.end_date), now)}` : ""}${it.location ? ` · ${it.location}` : ""}${it.repeat || it.rrule ? ` · ${it.rrule ? rruleLabel(it.rrule, !it.start) : REPEATS.find((r) => r.id === it.repeat.toUpperCase()).label}` : ""}${it.la ? " · já está no calendário" : ""}</p>
              ${it.erro ? html`<div class="imp-error">${icon("circle-alert")}<span>${it.erro}</span></div>` : nothing}
            </div>`,
          )}
        </div>
        ${ai.images && f.provider !== "ics"
          ? html`<div class="more-row">
              <button class="pick" @click=${() => this._pickFiles("photos")}>${icon("images")}<span>Mais fotos</span></button>
              <button class="pick" @click=${() => this._openCamera()}>${icon("scan-text")}<span>Digitalizar mais</span></button>
            </div>`
          : nothing}
        ${writable.length > 1
          ? html`<div class="field">
              <span class="flabel">Adicionar em</span>
              <div class="chip-row">${writable.map((c) => html`<button class="pick list ${f.target === c.id ? "on" : ""}" style=${calColor(this, c)} @click=${() => (this._setForm({ target: c.id, items: f.items.map((x) => ({ ...x, erro: "" })), mexeu: true }), f.provider === "ics" && this._icsCheck())}><span class="dot"></span><span>${this._calLabel(c)}</span></button>`)}</div>
            </div>`
          : nothing}
        <div class="sheet-actions">
          ${this._parentSheet
            ? nothing
            : html`<button class="btn outline other" ?disabled=${!chosen || f.adding || f.conferindo} @click=${() => this._importAdd(true)}>${icon("plus")}Adicionar e abrir outro</button>`}
          <button class="btn primary" ?disabled=${!chosen || f.adding || f.conferindo} @click=${() => this._importAdd()}>
            ${icon("plus")}${f.adding ? "Adicionando…" : f.conferindo ? "Conferindo o calendário…" : chosen ? `Adicionar ${plural(chosen, "compromisso", "compromissos")}` : "Nada marcado"}
          </button>
        </div>
      `;
    }
    return html`
      ${this._sheetHead("Trazer compromissos")}
      <div class="imp-options">
        ${aiOn ? html`<button class="imp-opt" ?disabled=${!ai.ready} @click=${() => (this._stepEnter(), this._setForm({ step: "text", error: null }), this._focusSheetText())}>
          <span class="imp-ic">${icon("message-square-text")}</span><span class="imp-tx"><b>Colar mensagem</b><small>WhatsApp, e-mail, convite</small></span>${icon("chevron-right")}
        </button>
        <button class="imp-opt" ?disabled=${!ai.images} @click=${() => this._pickFiles("photos")}>
          <span class="imp-ic">${icon("image")}</span><span class="imp-tx"><b>Escolher fotos ou PDF</b><small>Prints, fotos da galeria ou um PDF</small></span>${icon("chevron-right")}
        </button>
        <button class="imp-opt" ?disabled=${!ai.images} @click=${() => this._openCamera()}>
          <span class="imp-ic">${icon("scan-text")}</span><span class="imp-tx"><b>Digitalizar com IA</b><small>${this._camOk() ? "Fotografe um convite ou cartão de consulta" : "Precisa de endereço seguro"}</small></span>${icon("chevron-right")}
        </button>` : nothing}
        <button class="imp-opt" @click=${() => this._pickFiles("ics")}>
          <span class="imp-ic">${icon("file-text")}</span><span class="imp-tx"><b>Arquivo .ics</b><small>Convite de e-mail ou exportação de outra agenda</small></span>${icon("chevron-right")}
        </button>
      </div>
      ${aiOn && !ai.images ? aiHint : nothing}
      ${error}
    `;
  }
};
