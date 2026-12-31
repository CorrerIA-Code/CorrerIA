// O menu da folha: quando ela aparece, mudar de bloco, copiar, o link e apagar. Mixed into <memoria-app>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { PASSWORD_GOES, VISIT_WIFI } from "./wifi.js";
import { plural, clip, firstLine, enterKey } from "../helpers/util.js";
import { linksToText, normalizeUrl, noPhotos } from "../../../rootfs/app/helpers/links.js";
import { appendLink, withoutMarked } from "../../../rootfs/app/helpers/writing.js";
import { icon } from "../helpers/icon.js";
import { doMerge } from "../../../rootfs/app/data/merge.js";
import { DURATIONS, fmtDur, periodTimes, normTime } from "../../../rootfs/app/services/schedule.js";
import { periodOf } from "../core/keys.js";
import { NAME } from "../../../rootfs/app/shared/text-sizes.js";

export const EditPage = (Base) => class extends Base {
  _whenParts(b, withPages = true) {
    const periods = periodTimes(this._data);
    const out = [];
    for (const id of b.periods || []) {
      const p = periodOf(id);
      if (p) out.push({ icon: p.icon, label: p.label, time: periods[id] });
    }
    for (const t of b.times || []) out.push({ icon: "clock", label: t, time: t });
    if (withPages) {
      const pinned = this._pagesOf(b.id).filter((p) => (p.times || []).length).length;
      if (pinned) out.push({ icon: "pin", label: plural(pinned, "folha com horário", "folhas com horário") });
    }
    return out;
  }

  // ------------------------------------------------------------ page menu

  /**
   * No modo Rolar, toda folha tem os três pontinhos; os de uma folha que não é a aberta abrem primeiro a folha (as opções valem para a folha
   * aberta).
   */
  async _openPageMenu(id = null) {
    const pad = this._pad;
    if (id && pad && pad.page !== id) {
      this._rollOpen(pad.block, id);
      await this.updateComplete;
    }
    const now = this._pad;
    const page = now && now.page !== "new" ? this._page(now.page) : null;
    if (!page) return;
    this._tpTyping = "";
    // O que se escolhe fica na janela (os horários, o tempo no Agora, o bloco) e o Salvar grava tudo (_savePageMenu)
    this._openSheet("pagemenu", { page: page.id, times: [...(page.times || [])], dur: page.dur || 0, block: page.block });
  }

  /** Uma opção da janela da folha: com um horário, um tempo ou um bloco escolhido e não salvo, antes a pergunta (a opção fecha a janela, e ele sumia calado). */
  _pageOption(opens) {
    if (this._hasChanged()) return this._requestClose();
    return opens();
  }

  /** The Salvar of the window of a sheet: what changed (the times, the time in Agora, the block), then it closes. */
  async _savePageMenu() {
    if (this._form && (this._form.busy || (this._tpTyping && !this._typedGoes()))) return;
    const f = this._form;
    const page = f && this._page(f.page);
    if (!page) return this._closeSheet();
    const dialog = this._stores; // a resposta que demora não fecha nem muda a janela que abriu depois
    const times = [...new Set((f.times || []).map(normTime).filter(Boolean))].sort();
    const meta = {};
    if (times.join() !== (page.times || []).toSorted().join()) meta.times = times;
    const dur = times.length ? f.dur || 0 : 0; // sem horário, o tempo sai junto, como no bloco
    if (dur !== (page.dur || 0)) meta.dur = dur;
    if (Object.keys(meta).length) {
      this._setForm({ busy: true });
      const saved = await this._savePageMeta(page.id, meta);
      this._tick();
      if (this._sheet !== "pagemenu" || this._stores !== dialog) return;
      if (!saved) return this._setForm({ busy: false }); // o aviso diz o porquê, e o que a pessoa escolheu fica na janela
    }
    if (f.block && f.block !== page.block) return this._movePage(page.id, f.block); // closes the window
    this._closeSheet();
    this._showToast("Folha salva");
  }

  /**
   * Fica no Agora: how long the block or the sheet holds after its time (Até o próximo: until the next one starts).
   * Past it, Agora has nothing until the next time.
   */
  _durPick(value, onPick) {
    // Outro tempo: as horas e depois os minutos, nas janelas do select-sheet.js, como o + Horário; escolhido, fica marcado com o tempo (1 h 30)
    const other = value && !DURATIONS.includes(value);
    const boxes = (el) => el.closest(".field").querySelectorAll("select.tp-box");
    const open = (ev) => {
      const [h, m] = boxes(ev.currentTarget);
      h.value = "";
      m.value = "";
      this._dpHour = "";
      if (window.__selectSheet && window.__selectSheet.open) window.__selectSheet.open(h);
    };
    const hour = Number(this._dpHour || 0);
    return html`<div class="field">
      <span class="flabel" id="dur-l">${icon("hourglass", "lbl-ic")}Fica no Agora</span>
      <div class="chip-row grid dur-pick" data-choice-grid role="radiogroup" aria-labelledby="dur-l">
        ${DURATIONS.map((d) => html`<button class="pick ${value === d ? "on" : ""}" role="radio" aria-checked=${value === d ? "true" : "false"} @click=${() => onPick(d)}>${icon(d ? "hourglass" : "arrow-right-left")}<span>${d ? fmtDur(d) : "Até o próximo"}</span></button>`)}
        <button class="pick ${other ? "on" : ""}" role="radio" aria-checked=${other ? "true" : "false"} @click=${open}>${icon(other ? "hourglass" : "plus")}<span>${other ? fmtDur(value) : "Outro tempo"}</span></button>
      </div>
      <select class="tp-box" tabindex="-1" aria-label="Horas" @change=${(e) => {
        this._dpHour = e.target.value;
        this.requestUpdate();
        const m = boxes(e.target)[1];
        this.updateComplete.then(() => window.__selectSheet && window.__selectSheet.open(m));
      }}><option value="" hidden selected></option>${Array.from({ length: 25 }, (_, k) => html`<option value=${k}>${k} h</option>`)}</select>
      <select class="tp-box" tabindex="-1" aria-label="Minutos" @change=${(e) => {
        const d = Number(this._dpHour || 0) * 60 + Number(e.target.value || 0);
        const [h, m] = boxes(e.target);
        h.value = "";
        m.value = "";
        if (d >= 5 && d <= 1440) onPick(d);
      }}><option value="" hidden selected></option>${(hour === 24 ? [0] : Array.from({ length: 12 }, (_, k) => k * 5)).filter((k) => hour || k).map((k) => html`<option value=${k}>${fmtDur(hour * 60 + k)}</option>`)}</select>
    </div>`;
  }

  async _movePage(id, blockId) {
    const page = this._page(id);
    const target = this._block(blockId);
    if (!page || !target || page.block === blockId) return;
    const from = page.block;
    const list = this._pagesOf(from);
    const i = list.indexOf(page);
    const stay = list[i - 1] || list[i + 1];
    this._closeSheet();
    const here = this._pad && this._pad.page === id;
    const beside = { block: from, page: stay ? stay.id : "new" };
    if (here) this._pad = beside;
    const saved = await this._savePageMeta(id, { block: blockId });
    if (!saved) {
      if (here && this._pad === beside) this._pad = { block: from, page: id }; // se a pessoa não foi para outra folha enquanto isso
      return;
    }
    this._showToast(`Folha movida para ${clip(target.name, 22)}`, { label: "Ver", run: () => this._openPage(blockId, id) });
  }

  _confirmDeletePage(id) {
    const page = this._page(id);
    if (!page) return;
    this._openConfirm({
      title: "Apagar esta folha?",
      text: `${page.text.trim() ? `“${clip(firstLine(linksToText(page.text)), 60)}”` : this._wifiOf(id) ? "A folha do Wi-Fi" : "A folha em branco"} será apagada.${this._wifiOf(id) ? ` ${PASSWORD_GOES}` : ""}`,
      label: "Apagar folha",
      danger: true,
      run: () => {
        this._closeSheet();
        const backup = { ...(this._page(id) || page) };
        const wifi = this._wifiOf(id);
        if (!this._deletePage(id)) return;
        this._haptic("medium");
        this._showToast("Folha apagada", { label: "Desfazer", run: () => this._undoDelete(backup, wifi) });
      },
    });
  }

  // ---------- Adicionar link (the ⋯ of the sheet): Link and, optionally, Nome; it goes at the end of the sheet

  _openLinkSheet(pageId) {
    this._openSubSheet("link", { page: pageId, url: "", name: "", error: "" });
  }

  _renderLinkSheet() {
    const f = this._form;
    return html`
      ${this._sheetHead("Adicionar link")}
      <label class="field">
        <span class="flabel">${icon("link", "lbl-ic")}Link</span>
        <textarea class="grow" rows="1" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" data-obrigatorio="url" aria-required="true" aria-invalid=${f.error || this._missing === "url" ? "true" : "false"} .value=${f.url} placeholder="https://…" aria-label="Link" @input=${(e) => this._setForm({ url: e.target.value, error: "" })} @keydown=${(e) => enterKey(e) && (e.preventDefault(), this._addLink())}></textarea>
        ${f.error || this._missing === "url" ? html`<span class="field-error" role="alert">${f.error || "Escreva o link."}</span>` : nothing}
      </label>
      <label class="field">
        <span class="flabel">${icon("pencil", "lbl-ic")}Nome</span>
        <textarea class="grow" rows="1" maxlength="${NAME}" .value=${f.name} placeholder="Ex.: Receita do bolo" aria-label="Nome do link" @input=${(e) => this._setForm({ name: e.target.value })} @keydown=${(e) => enterKey(e) && (e.preventDefault(), this._addLink())}></textarea>
      </label>
      <div class="sheet-actions">
        <button class="btn outline other" @click=${() => this._addLink(true)}>${icon("plus")}Adicionar e abrir outro</button>
        <button class="btn primary" @click=${() => this._addLink()}>${icon("plus")}Adicionar</button>
      </div>
    `;
  }

  async _addLink(other = false) {
    const f = this._form;
    const page = this._page(f.page);
    if (!page) return this._closeSheet();
    if (!(f.url || "").trim()) return this._refuse("url");
    const url = normalizeUrl(f.url);
    if (!url) {
      this._setForm({ error: "Esse link não abre. Use um endereço como https://site.com.br" });
      return;
    }
    this._putPage({ ...page, text: appendLink(page.text, url, f.name) });
    this._queueSave(page.id, 0);
    if (other) {
      // O link entra no fim da folha e os campos ficam limpos para o próximo
      this._setForm({ url: "", name: "", error: "" });
      return this._openedOther("");
    }
    this._closeSheet();
    this._haptic("success");
    this._showToast("Link adicionado");
  }

  /** O Limpar marcados do ⋯ da folha: saem as linhas já marcadas, com o Desfazer. */
  _clearMarked(id) {
    const page = this._page(id);
    const before = page ? page.text : "";
    const { text, n } = withoutMarked(before);
    this._closeSheet();
    if (!n) return;
    this._putPage({ ...page, text });
    this._queueSave(id, 0);
    this._haptic("success");
    this._showToast(n === 1 ? "1 item tirado da folha" : `${n} itens tirados da folha`, { label: "Desfazer", run: () => this._restoreText(id, before, text, "Itens de volta à folha") });
  }

  /** O Desfazer do Limpar marcados e do Voltar a uma versão: o texto de `antes` volta, com o que foi escrito depois. */
  _restoreText(id, before, newItem, notice) {
    const page = this._page(id);
    const text = page && (page.text === newItem ? before : doMerge(newItem, before, page.text));
    if (typeof text !== "string") return this._showToast("Não consegui desfazer. A folha mudou depois.");
    this._putPage({ ...page, text });
    this._queueSave(id, 0);
    this._showToast(notice);
  }

  async _copyPage(id) {
    const page = this._page(id);
    if (!page) return;
    try {
      await navigator.clipboard.writeText(noPhotos(page.text));
      this._showToast("Texto copiado");
    } catch {
      this._showToast("Não consegui copiar");
    }
    this._closeSheet();
  }

  /** O CorrerIA conectado ao Gemini Notebook (o estado.json de lá). */
  _nbOn() {
    return this._app("correria", false) === true && !!(this._notebook && this._notebook.conectado);
  }

  /**
   * Nas Opções do Ajustes do bloco, o Gemini Notebook. Uma chave como a do Arquivar, sem botão; ligada (vale ao Salvar), o bloco vai ao notebook e
   * aparecem o status e o «Mandar de novo quando mudar» (desligado de início); desligada, somem e nada mais vai (o que já foi fica lá). O Mandar de
   * novo quando mudar recuado embaixo dele, sem a linha entre os dois.
   */
  _renderNotebookRows(f) {
    const st = (this._notebook.blocos || {})[f.id];
    const hue = st ? (st.estado === "erro" ? "bad" : st.estado === "fila" ? "off" : "ok") : "";
    return html`<div class="row nb-row">
        <div class="grow">
          <div class="label">${icon("send", "lbl-ic")}Gemini Notebook</div>
          <div class="hint" style="white-space:normal">Guarda o texto das folhas deste bloco no seu notebook do Google.</div>
          ${f.nb && st ? html`<div class="nb-status ${hue}" role="status"><span class="dot"></span>${st.texto}</div>` : nothing}
        </div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${!!f.nb} @change=${(e) => this._setForm({ nb: e.target.checked })} aria-label="Gemini Notebook" /><span class="track"></span></label>
      </div>
      ${f.nb
        ? html`<div class="row sub-row">
            <div class="grow">
              <div class="label">${icon("rotate-ccw", "lbl-ic")}Mandar de novo quando mudar</div>
              <div class="hint" style="white-space:normal">Toda semana, se o bloco mudou, manda o texto de novo. Cada envio entra no notebook como uma cópia nova; as antigas ficam lá até você apagar.</div>
            </div>
            <label class="switch"><input type="checkbox" switch role="switch" .checked=${!!f.nbAuto} @change=${(e) => this._setForm({ nbAuto: e.target.checked })} aria-label="Mandar de novo quando mudar" /><span class="track"></span></label>
          </div>`
        : nothing}`;
  }

  /** A opção Gemini Notebook ligada (e salva): o bloco vai ao notebook, como ia o botão; o erro, num aviso. */
  async _nbSend(id) {
    try {
      this._notebook = await this.api.notebookMandar(id);
      this._showToast("Na fila do CorrerIA para o Gemini Notebook");
    } catch (err) {
      this._showToast(`Não consegui mandar: ${err.message}`);
    }
  }

  _renderPageMenu() {
    const page = this._page(this._form.page);
    if (!page) return this._sheetHead("Folha");
    const list = this._pagesOf(page.block);
    const idx = list.indexOf(page);
    const here = this._block(page.block);
    const blocks = here && here.archived ? [...this._blocks(), here] : this._blocks();
    const f = this._form;
    const times = f.times || [];
    const markedItems = withoutMarked(page.text).n;
    const sorted = (xs) => [...new Set(xs.map(normTime).filter(Boolean))].sort();
    // As escolhas ficam na janela até o Salvar; o Opções (o campo .field que fecha pelo título, como os outros) com o Adicionar link e o Copiar
    // texto; embaixo, o Apagar pequeno e o Salvar
    return html`
      ${this._sheetHead(`Folha ${idx + 1} de ${list.length}`)}
      <div class="field">
        <span class="flabel">${icon("clock", "lbl-ic")}Mostrar esta folha às…</span>
        <div class="time-list">
          ${times.map((t) => html`<span class="time-chip">${t}<button aria-label="Tirar ${t}" @click=${() => this._setForm({ times: times.filter((x) => x !== t) })}>${icon("x")}</button></span>`)}
          ${this._timePicker((t) => this._setForm({ times: sorted([...times, t]) }), times.length ? "Outro horário" : "Escolher horário")}
        </div>
      </div>
      ${times.length ? this._durPick(f.dur || 0, (d) => this._setForm({ dur: d })) : nothing}
      ${blocks.length > 1
        ? html`<div class="field">
            <span class="flabel">${icon("notebook", "lbl-ic")}Bloco</span>
            <div class="chip-row grid block-pick">
              ${blocks.map((b) => html`<button class="pick list ${f.block === b.id ? "on" : ""}" style=${this._cv(b)} @click=${() => this._setForm({ block: b.id })}><span class="dot"></span><span>${b.name}</span></button>`)}
            </div>
          </div>`
        : nothing}
      <div class="field page-opts" data-vazio="Adicionar link, Copiar texto, Versões, ${VISIT_WIFI}${this._hasTodo(page) ? ", O que fazer" : ""}${this._hasShopping(page) ? ", Lista de compras" : ""}${markedItems ? ", Limpar marcados" : ""}">
        <span class="flabel">${icon("toggle-right", "lbl-ic")}Opções</span>
        <div class="opt-rows">
          ${/* O nome e, embaixo, o que faz */ ""}
          <button class="menu-row op-tip" @click=${() => this._pageOption(() => this._openLinkSheet(page.id))}>${icon("link")}<span class="op-txt"><b>Adicionar link</b><small>Põe no fim da folha um site que abre num toque.</small></span></button>
          <button class="menu-row op-tip" @click=${() => this._pageOption(() => this._copyPage(page.id))}>${icon("copy")}<span class="op-txt"><b>Copiar texto</b><small>Copia a folha inteira para colar em outro lugar.</small></span></button>
          <button class="menu-row op-tip" @click=${() => this._pageOption(() => this._openSheetVersions(page.id))}>${icon("archive-restore")}<span class="op-txt"><b>Versões desta folha</b><small>Mostra como ela era antes e volta o texto.</small></span></button>
          <button class="menu-row op-tip" @click=${() => this._pageOption(() => this._openWifi(page.id))}>${icon("wifi")}<span class="op-txt"><b>${VISIT_WIFI}</b><small>Põe na folha um QR Code: o celular aponta e entra na internet.</small></span></button>
          ${this._hasTodo(page) ? html`<button class="menu-row op-tip" @click=${() => this._pageOption(() => this._openMake(page.id))}>${icon("list-checks")}<span class="op-txt"><b>O que fazer</b><small>Leva cada linha para a agenda, os remédios ou as tarefas.</small></span></button>` : nothing}
          ${this._hasShopping(page) ? html`<button class="menu-row op-tip" @click=${() => this._pageOption(() => this._openShoppingList(page.id))}>${icon("shopping-cart")}<span class="op-txt"><b>Pôr na lista de compras</b><small>Leva os itens da folha para a lista do EconomIA.</small></span></button>` : nothing}
          ${markedItems ? html`<button class="menu-row op-tip" @click=${() => this._pageOption(() => this._clearMarked(page.id))}>${icon("list-checks")}<span class="op-txt"><b>Limpar marcados</b><small>Tira da folha os itens já marcados.</small></span></button>` : nothing}
        </div>
      </div>
      ${/* Sem a linha de quando foi escrita e editada (a data de escrita já está no alto da folha) */ ""}
      <div class="sheet-actions">
        <button class="btn danger" @click=${() => this._confirmDeletePage(page.id)} aria-label="Apagar folha" title="Apagar folha">${icon("trash")}</button>
        <button class="btn primary" ?disabled=${f.busy} @click=${() => this._savePageMenu()}>${icon("check")}Salvar</button>
      </div>
    `;
  }
};
