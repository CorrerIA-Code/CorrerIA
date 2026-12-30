// Agora: qual folha vale agora, virar a folha, a linha do tempo e o caderno aberto. Mixed into <memoria-app>.
import { html, nothing, live } from "../../vendor/lit-all.min.js";
import { hasPhone } from "../../../rootfs/app/helpers/phone-numbers.js";
import { beginning } from "../shared/first-steps.js";
import { colorVars, plural, clip, enterKey } from "../helpers/util.js";
import { hasLinks } from "../../../rootfs/app/helpers/links.js";
import { hasFormat } from "../../../rootfs/app/helpers/format.js";
import { hasChecks } from "../../../rootfs/app/helpers/writing.js";
import { icon } from "../helpers/icon.js";
import { currentAt, openNow, nextAfter, ahead, minutesOf, fmtMin, periodAt, periodTimes } from "../../../rootfs/app/services/schedule.js";
import { LEFT_ROWS, BEGIN_TXT, BEGIN, periodOf } from "../core/keys.js";

const TURN_MS = 600;
const NOW_CARDS = 4; // Os cartões da linha do alto do Agora (o de agora e os três seguintes; eram três)
const RINGS = Array.from({ length: 14 }, () => html`<i></i>`);
const reduceMotion = () => !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);

export const NotebookPaper = (Base) => class extends Base {
  // ------------------------------------------------------------ the pad

  _onInk(ev) {
    const spread = this._spreadText();
    if (spread != null) this._caretAbs = this._absOf(ev.target, ev.target.selectionStart);
    this._onInkText(spread != null ? spread : ev.target.value);
  }

  _lastPad(blockId) {
    const list = this._pagesOf(blockId);
    return { block: blockId, page: list.length ? list[list.length - 1].id : "new" };
  }

  _setPad(pad, { keepTurn = false } = {}) {
    const old = this._pad;
    if (old && pad && old.block === pad.block && old.page === pad.page) return;
    if (!keepTurn) {
      clearTimeout(this._turnTimer);
      this._turn = null;
      this._pendingPad = null;
    }
    this._pad = pad;
    if (old) this._leave(old);
  }

  _padEntryPad(e) {
    if (!e) return null;
    if (e.page && this._page(e.page)) return { block: e.block, page: e.page };
    return this._lastPad(e.block);
  }

  _slot() {
    const entries = this._schedule();
    const min = minutesOf(new Date(this._now));
    return { entries, min, cur: currentAt(entries, min), next: nextAfter(entries, min) };
  }

  /**
   * The red number beside Agora: the notes open now by their own time, the same rule as the Agora; and, 1.136.0, the recorded conversations that
   * wait for the person.
   */
  _openNow() {
    return openNow(this._schedule(), minutesOf(new Date(this._now))) + this._pendingRecordings();
  }

  /** «Agora: 2 anotações abertas» for the reader of the screen; only «Agora» with nothing open. */
  _nowLabel(n) {
    const g = this._pendingRecordings();
    const says = [n > g ? plural(n - g, "anotação aberta", "anotações abertas") : "", g ? plural(g, "conversa gravada", "conversas gravadas") : ""].filter(Boolean);
    return n ? `Agora: ${says.join(" e ")}` : "Agora";
  }

  _keyOf(e) {
    return e ? `${e.min}|${e.block}|${e.page || ""}` : "";
  }

  _pickIn(group) {
    if (!group) return null;
    return group.entries.find((e) => this._keyOf(e) === this._choice) || group.main;
  }

  _nowPad() {
    const { cur } = this._slot();
    if (this._peek) {
      const p = this._padEntryPad(this._pickIn(this._peek));
      if (p) return p;
    }
    if (cur) return this._padEntryPad(this._pickIn(cur));
    // Nothing with a time for this person (block or sheet): no block is "the one of the moment", and Agora says so
    return null;
  }

  _enterView() {
    if (!this._data) return;
    const v = this._view();
    if (v.name !== "shelf") this._sel = null;
    if (v.name === "block") {
      if (!this._block(v.id)) return;
      const want = this._openAt && this._openAt.block === v.id ? this._openAt.page : null;
      this._openAt = null;
      this._setPad(want && (want === "new" || this._page(want)) ? { block: v.id, page: want } : this._lastPad(v.id));
    } else if (v.name === "now") {
      this._peek = null;
      this._choice = null;
      this._setPad(this._nowPad());
      this._scrollChip = true;
    } else if (this._pad) {
      this._leave(this._pad);
    }
    if (v.name === "config") {
      const tab = this._configTab();
      if (tab === "integracoes") {
        this._refreshAi(false);
        if (this._aiOn() && !this._voice) this._loadVoice();
        if (this._aiOn()) this._loadUsage();
      }
      if (tab === "dados") this._loadBackups();
    }
  }

  _tick() {
    this._now = Date.now();
    if (!this._data) return;
    const { cur } = this._slot();
    const key = cur ? `${cur.min}|${cur.entries.map((e) => this._keyOf(e)).join(",")}` : "";
    if (key === this._slotKey) return;
    const first = this._slotKey == null;
    const auto = !first && this._view().name === "now" && !this._peek;
    // Time for another notebook, but never while the page is open for writing:
    // it switches once the keyboard closes.
    const ta = this.renderRoot && this.renderRoot.querySelector("textarea.ink");
    if (auto && ta && this.renderRoot.activeElement === ta) return;
    this._slotKey = key;
    this._choice = null;
    this._scrollChip = true;
    if (auto) this._setPad(this._nowPad());
  }

  _peekAt(group) {
    const { cur } = this._slot();
    this._choice = null;
    const peek = cur && group.min === cur.min ? null : group;
    if (!peek) return this._backToNow();
    this._peek = peek;
    // Espiar outro horário ocupa uma entrada do histórico, e o Voltar do celular volta para a folha de agora
    try {
      if (!(history.state && history.state.rvPeek)) history.pushState({ ...(history.state || {}), rvPeek: true }, "");
    } catch {
      /* ignore */
    }
    this._setPad(this._nowPad());
    this._haptic("light");
  }

  _backToNow() {
    if (this._peek && history.state && history.state.rvPeek && !history.state.rvSheet) return history.back(); // the popstate leaves it
    this._peekOff();
  }

  _peekOff() {
    this._peek = null;
    this._choice = null;
    this._scrollChip = true;
    this._setPad(this._nowPad());
  }

  _choose(entry) {
    this._choice = this._keyOf(entry);
    this._setPad(this._padEntryPad(entry));
  }

  _snap(pad) {
    const b = this._block(pad.block);
    const list = this._pagesOf(pad.block);
    const page = pad.page !== "new" ? this._page(pad.page) : null;
    const idx = page ? list.indexOf(page) : list.length;
    const ta = this.renderRoot.querySelector("textarea.ink");
    return {
      id: page ? page.id : "",
      text: page ? page.text : "",
      paper: b ? b.paper : "pautado",
      created: page ? page.created : null,
      times: page ? page.times : [],
      num: idx + 1,
      total: list.length + (page ? 0 : 1),
      scroll: ta && this._pad && this._pad.page === pad.page ? ta.scrollTop : 0,
    };
  }

  _flip(dir) {
    if (this._turn || !this._pad) return;
    const pad = this._pad;
    const list = this._pagesOf(pad.block);
    const isNew = pad.page === "new" || !this._page(pad.page);
    const cur = isNew ? list.length : list.findIndex((p) => p.id === pad.page);
    // Tela cheia: round, no new sheet
    const ring = this._fullOn() && list.length > 1;
    let target;
    if (ring && !isNew && dir > 0 && cur >= list.length - 1) target = list[0].id;
    else if (ring && dir < 0 && cur <= 0) target = list[list.length - 1].id;
    else if (this._fullOn() && dir > 0 && (isNew || cur >= list.length - 1)) return this._haptic("light");
    else if (dir > 0) {
      if (isNew) return this._haptic("light");
      if (cur >= list.length - 1) {
        if (!list[cur].text.trim() && !this._wifiOf(list[cur].id)) return this._showToast("Escreva nesta folha antes de abrir outra.");
        target = "new";
      } else target = list[cur + 1].id;
    } else {
      if (cur <= 0) return this._haptic("light");
      target = list[cur - 1].id;
    }
    this._haptic("light");
    const to = { block: pad.block, page: target };
    if (this._spread()) {
      // the open notebook of a wide screen: the sheet changes without the turning
      const ta = this.renderRoot.querySelector("textarea.ink");
      if (ta && this.renderRoot.activeElement === ta && target !== "new") ta.blur();
      this._setPad(to);
      if (target === "new") this.updateComplete.then(() => (this.renderRoot.querySelector("textarea.ink") || { focus() {} }).focus({ preventScroll: true }));
      return;
    }
    if (target === "new") {
      // Inside the tap, so the phone opens the keyboard.
      const ta = this.renderRoot.querySelector("textarea.ink");
      if (ta) ta.focus({ preventScroll: true });
    } else {
      const ta = this.renderRoot.querySelector("textarea.ink");
      if (ta && this.renderRoot.activeElement === ta) ta.blur();
    }
    if (reduceMotion()) {
      this._setPad(to);
      return;
    }
    if (dir > 0) {
      const snap = this._snap(pad);
      this._setPad(to);
      this._turn = { dir: "next", snap, key: Date.now() };
    } else {
      this._turn = { dir: "prev", snap: this._snap(to), key: Date.now() };
      this._pendingPad = to;
    }
    clearTimeout(this._turnTimer);
    this._turnTimer = setTimeout(() => {
      const next = this._pendingPad;
      this._pendingPad = null;
      if (next) this._setPad(next, { keepTurn: true });
      this._turn = null;
      const ta = this.renderRoot.querySelector("textarea.ink");
      if (ta && !this._turn) ta.scrollTop = 0;
    }, TURN_MS);
  }

  _touchStart(ev) {
    const t = ev.touches && ev.touches[0];
    this._tx = t ? { x: t.clientX, y: t.clientY, at: Date.now() } : null;
  }

  _touchEnd(ev) {
    const s = this._tx;
    this._tx = null;
    const t = ev.changedTouches && ev.changedTouches[0];
    if (!s || !t || Date.now() - s.at > 600) return;
    const dx = t.clientX - s.x;
    const dy = t.clientY - s.y;
    if (Math.abs(dx) > 60 && Math.abs(dy) < 45) this._flip(dx < 0 ? 1 : -1);
  }

  /** Open a block (optionally at a page) in its own screen. */
  async _openPage(blockId, pageId = null) {
    this._closeSheet();
    const v = this._view();
    if ((v.name === "block" && v.id === blockId) || (v.name === "now" && this._pad && this._pad.block === blockId)) {
      this._setPad(pageId ? { block: blockId, page: pageId } : this._lastPad(blockId));
    } else {
      this._openAt = { block: blockId, page: pageId };
      await this._go(`/bloco/${blockId}`);
    }
    if (pageId === "new") {
      this.updateComplete.then(() => {
        const ta = this.renderRoot.querySelector("textarea.ink");
        if (ta) ta.focus({ preventScroll: true });
      });
    }
  }

  // ---------- Agora

  /** Agora with no notebook to show: the reason, Ver blocos and Novo bloco (or Importar backup, the first time). */
  _renderNowEmpty(status, h3, text, first = false) {
    return html`<section class="page">
      ${this._renderHead("Agora", status, false, false, "", true)}
      ${first ? nothing : this._renderTodayInNow()}
      ${this._blank(first ? "notebook-pen" : "calendar-clock", h3, text, first)}
    </section>`;
  }

  /**
   * Uma tela sem nada: o desenho, o que houve, o que fazer e os botões (first: a casa sem nenhum bloco, no Agora, em Blocos e em Folhas, com o
   * Importar backup; senão, o Ver blocos). folha: nos Gráficos e no Relatório falta a primeira folha, e o botão é o Adicionar do alto. Com os dados
   * que não abriram, a casa não está vazia, e o cartão diz o que houve.
   */
  _blank(ic, h3, text, first = false, sheet = false) {
    if (this._dataFailedToOpen()) return this._cardData();
    return html`<div class="panel now-empty"><div class="empty"><div class="emoji-icon">${icon(ic)}</div><h3>${h3}</h3>${text}</div></div>
      <div class="sheet-actions">
        ${first
          ? this._manages()
            ? html`<button class="btn outline" @click=${() => this._pickImport()}>${icon("upload")}Importar backup</button>`
            : nothing
          : html`<button class="btn outline" @click=${() => this._goTab("/blocos")}>${icon("library")}Ver blocos</button>`}
        ${sheet && !first
          ? html`<button class="btn new-button" @click=${() => this._openNew()}>${icon("plus")}Adicionar</button>`
          : html`<button class="btn new-button" @click=${() => this._openBlockSheet(null)}>${icon("plus")}Novo bloco</button>`}
      </div>`;
  }

  /** Blocks with a time (of the block or of a sheet) that are someone else's: they open only in that person's Agora. */
  _othersTimed() {
    const timed = (b) => (b.periods || []).length || (b.times || []).length || this._pagesOf(b.id).some((p) => (p.times || []).length);
    return this._blocks().filter((b) => b.owner && !this._mine(b) && timed(b));
  }

  _renderNow() {
    const { entries, min, cur } = this._slot();
    const pad = this._pad;
    const b = pad ? this._block(pad.block) : null;
    if (!b) {
      if (!this._data.blocks.length) {
        // A casa nova
        if (this._dataFailedToOpen()) return this._renderNowEmpty(null, "Comece um bloco", BEGIN, true);
        return html`<section class="page">${this._renderHead("Agora", null, false, false, "", true)}${beginning(BEGIN_TXT, [
          ["plus", "Novo bloco", () => this._openBlockSheet(null), "new-button"],
          ...(this._manages() ? [["upload", "Importar backup", () => this._pickImport()]] : []),
        ])}</section>`;
      }
      // there are blocks, but none for this Agora: archived, or someone else's (De quem é)
      if (!this._blocks().some((x) => this._mine(x))) {
        return this._renderNowEmpty(null, "Nada para agora", html`<p>Os blocos arquivados e os de outras pessoas ficam em Blocos.</p>`);
      }
      // something has a time, but its Fica no Agora is over: nothing until the next one (tap a time to peek)
      if (entries.length && !cur) {
        // The times are in the line of the day; no text above it saying them again
        return html`<section class="page">
          ${this._renderHead("Agora", null, false, false, "", true)}
          ${this._renderTline(ahead(entries, min, NOW_CARDS), null)}
          ${this._renderTodayInNow()}
          <div class="panel now-empty now-idle"><div class="empty"><div class="emoji-icon">${icon("calendar-clock")}</div><h3>Nada agora</h3><p>Toque num horário para espiar.</p></div></div>
        </section>`;
      }
      // blocks of this person (or everyone's), none with a time: no block pretends to be the one of the moment
      const period = periodOf(periodAt(min, periodTimes(this._data)));
      const others = this._othersTimed();
      const whose =
        others.length === 1
          ? `${clip(others[0].name, 30)} é de ${others[0].owner}: só abre no Agora de ${others[0].owner}.`
          : others.length
            ? `Os blocos de outras pessoas (${others.slice(0, 3).map((x) => clip(x.name, 24)).join(", ")}${others.length > 3 ? "…" : ""}) só abrem no Agora delas.`
            : "";
      return this._renderNowEmpty(
        { text: period.label, tone: "off" },
        "Nada com horário",
        html`<p>Um bloco ou uma folha com horário abre aqui sozinho. Escolha o horário no lápis do bloco, em Blocos, ou no ⋯ da folha.</p>${whose ? html`<p class="now-whose">${whose}</p>` : nothing}`,
      );
    }
    const period = periodOf(periodAt(min, periodTimes(this._data)));
    // what holds now first, then the next three times (past midnight too); the whole day is in Blocos › Seu dia
    const groups = ahead(entries, min, NOW_CARDS);
    const active = this._peek || cur;
    let status;
    if (this._peek) {
      status = {
        text: `Espiando ${fmtMin(this._peek.min)}`,
        tone: "off",
        extra: html`<button class="text-btn now-btn" @click=${() => this._backToNow()}>${icon("clock-3")}Voltar para agora</button>`,
      };
    } else if (cur) {
      // The line of the day already says the time of now and the next ones: no text above it saying them again
      status = null;
    } else {
      status = { text: period.label, tone: "off" };
    }
    return html`
      <section class="page">
        ${this._renderHead(b.name, status, false, true, "Agora", true)}
        ${this._renderTline(groups, cur)}
        ${this._renderTodayInNow()}
        ${active && active.entries.length > 1
          ? html`<div class="switcher">
              ${active.entries.map((e) => {
                const eb = this._block(e.block);
                if (!eb) return nothing;
                const on = this._keyOf(this._pickIn(active)) === this._keyOf(e);
                return html`<button class="pick list ${on ? "on" : ""}" style=${this._cv(eb)} @click=${() => this._choose(e)}><span class="dot"></span><span>${eb.name}${e.page ? " · folha" : ""}</span></button>`;
              })}
            </div>`
          : nothing}
        ${this._renderPad()}
      </section>
    `;
  }

  /**
   * The line at the top of Agora: what holds now (on), then the next times; the one peeked at, marked. Quatro cartões (NOW_CARDS; era três) e,
   * entre um e o seguinte, a seta fina (.tab-arrow, sem caixa, cinza, no meio da altura), nunca depois do último; a linha rola para o lado com as setas.
   */
  _renderTline(groups, cur) {
    const gs = groups.filter((g) => this._block(g.main.block));
    if (!gs.length) return nothing;
    return html`<div class="tline" role="group" aria-label="Agora e a seguir" style="--n:${gs.length}">
      ${gs.map((g, i) => {
        const gb = this._block(g.main.block);
        const on = cur && g.min === cur.min && !this._peek;
        const peek = this._peek && this._peek.min === g.min;
        const kind = g.main.kind === "page" ? "pin" : g.main.kind === "period" ? periodOf(g.main.period).icon : "clock";
        return html`${i ? html`<span class="tab-arrow" aria-hidden="true">${icon("chevron-right")}</span>` : nothing}<button class="tchip ${on ? "on" : ""} ${peek ? "peek" : ""}" aria-current=${on ? "time" : "false"} style=${this._cv(gb)} @click=${() => this._peekAt(g)} aria-label="${fmtMin(g.min)} ${gb.name}">
          ${icon(kind)}<b>${fmtMin(g.min)}</b><span class="dot"></span><span class="t-name">${gb.name}</span>${g.entries.length > 1 ? html`<span class="t-more">+${g.entries.length - 1}</span>` : nothing}
        </button>`;
      })}
    </div>`;
  }

  // ---------- the notepad itself

  _renderPad(opts = {}) {
    const pad = this._pad;
    const b = pad && this._block(pad.block);
    if (!b) return nothing;
    const list = this._pagesOf(b.id);
    const page = pad.page !== "new" ? this._page(pad.page) : null;
    const idx = page ? list.indexOf(page) : list.length;
    const total = list.length + (page ? 0 : 1);
    const hand = this._app("hand", true);
    const last = page && idx === list.length - 1;
    const canNext = page && !(last && !page.text.trim() && !this._wifiOf(page.id));
    // a sheet with links or boxes, not being written: the links as short chips and the boxes to tick (tap the text to write)
    // Also with a part in bold or in a color (the marks show only while writing)
    // Tela cheia is for reading (the TV of the house): a tap never starts writing; the boxes and the links still work
    const readOnly = this._fullOn();
    const viewing = !!page && (readOnly || (this._editing !== page.id && (hasLinks(page.text) || hasChecks(page.text) || hasFormat(page.text) || hasPhone(page.text) || !!this._wifiOf(page.id))));
    const writing = !readOnly && !!page && this._editing === page.id;
    const label = `Folha ${idx + 1} de ${total} do bloco ${b.name}`;
    // On a wide screen, the notebook open: the left page doesn't scroll, what doesn't fit on it goes on on the right page (which scrolls); each page
    // has its own part of the sheet to write in (whole lines: a line is never split)
    const wide = this._spread();
    const roll = this._roll();
    const sp = wide ? this._splitOf(page, viewing) : null;
    // In Tela cheia the sheets go round (after the last, the first; before the first, the last), no new sheet
    const ring = readOnly && !!page && list.length > 1;
    const prevEdge = idx > 0 || ring ? html`<button class="edge prev" @click=${() => this._flip(-1)} aria-label=${idx > 0 ? "Folha anterior" : "Última folha"}><span class="hint">${icon("chevron-left")}</span></button>` : nothing;
    const nextEdge = ring
      ? html`<button class="edge next" @click=${() => this._flip(1)} aria-label=${last ? "Primeira folha" : "Próxima folha"}><span class="hint">${icon("chevron-right")}</span></button>`
      : canNext && !readOnly
      ? html`<button class="edge next ${last ? "new" : ""}" @click=${() => this._flip(1)} aria-label=${last ? "Virar para uma folha nova" : "Próxima folha"}><span class="hint">${icon(last ? "plus" : "chevron-right")}</span></button>`
      : nothing;
    // the text of a page (all of it, or a part of the open notebook): the sheet as it reads, the editor and, writing with
    // bold or colors, the letters drawn over it
    const ink = (text, base, n0, part) => html`
      ${viewing ? this._renderInkView(page, hand, label, text, base, n0) : nothing}
      <textarea
        class="ink ${hand ? "" : "normal"} ${viewing ? "behind" : ""} ${writing && hasFormat(text) ? "live" : ""}"
        data-size="off"
        data-part=${part}
        @scroll=${(e) => this._syncMirror(e.target)}
        @selectionchange=${this._onCursor}
        .value=${live(text)}
        placeholder=${page || part === "r" ? "" : idx === 0 ? "Escreva a primeira folha deste bloco…" : "Folha nova. Escreva aqui…"}
        spellcheck="true"
        aria-label=${part === "r" ? `${label}, continuação` : label}
        @input=${(e) => this._onInk(e)}
        @beforeinput=${(e) => this._onBeforeInk(e)}
        @keydown=${(e) => sp && this._inkKeys(e)}
        ?readonly=${readOnly}
        tabindex=${readOnly ? "-1" : "0"}
        @focus=${(e) => (readOnly ? e.target.blur() : ((this._editing = pad.page), this._writing(true)))}
        @blur=${() => {
          this._editing = null;
          this._wpop = "";
          this._writing(false);
          if (page && this._saving.has(page.id)) this._flushSave(page.id);
          setTimeout(() => this._tick(), 400);
        }}
      ></textarea>
      ${writing && hasFormat(text) ? this._renderMirror(text, hand) : nothing}
    `;
    // Na Tela cheia, só leitura, sem o ⋯ da folha
    const top = this._renderLeafTop({ created: page ? page.created : null, times: page ? page.times : [], num: idx + 1, total }, !!page && !readOnly, !readOnly, this._editing != null && this._editing === pad.page);
    const leaves = sp
      ? [
          html`<div class="leaf ${b.paper} left">
            ${top}${ink(sp.left, 0, 0, "l")}${this._renderMeasure(page, hand, viewing)}${prevEdge}
          </div>`,
          html`<div class="leaf ${b.paper} right">
            <div class="leaf-top"></div>
            ${sp.right != null ? ink(sp.right, sp.left.length + 1, sp.L, "r") : html`<div class="ink blank" @click=${() => !readOnly && this._inkReady()}></div>`}${nextEdge}
          </div>`,
        ]
      : [
          html`<div class="leaf ${b.paper} ${roll ? "on" : ""}" data-pid=${page ? page.id : "new"}>
            ${top}${ink(page ? page.text : "", 0, 0, "")}${roll ? nothing : html`${prevEdge}${nextEdge}`}
          </div>`,
        ];
    if (roll) {
      // the block: every sheet, one under the other (the open one is the one being read or written; a tap on another opens
      // it there); the Agora: only the sheet of now, whole
      const all = opts.tall ? list : page ? [page] : [];
      const still = (p, i) => html`<div class="leaf ${b.paper}" data-pid=${p.id}>
        ${this._renderLeafTop({ created: p.created, times: p.times, num: i + 1, total: list.length + (page ? 0 : 1) }, true, false, false, p.id)}
        <div class="ink ink-view still ${hand ? "" : "normal"}" role="button" tabindex="0" aria-label=${`Folha ${i + 1} de ${list.length} do bloco ${b.name}`}
          @click=${(e) => !e.target.closest("a") && this._rollOpen(b.id, p.id)}
          @keydown=${(e) => (enterKey(e) || e.key === " ") && (e.preventDefault(), this._rollOpen(b.id, p.id))}>${this._wifiCard(p.id, false)}${this._inkParts(p.text)}</div>
      </div>`;
      return html`<div class="pad roll ${opts.tall ? "tall" : ""}" style=${this._cv(b)}>
        ${all.map((p, i) => (page && p.id === page.id ? leaves[0] : still(p, opts.tall ? i : idx)))}
        ${!page ? leaves[0] : nothing}
        ${opts.tall && page && !readOnly
          ? html`<button class="btn new-button roll-new" @click=${() => this._openPage(b.id, "new")}>${icon("plus")}Nova folha</button>`
          : nothing}
      </div>`;
    }
    return html`
      <div class="pad ${opts.tall ? "tall" : ""} ${wide ? "spread" : ""}" style=${this._cv(b)} @touchstart=${(e) => this._touchStart(e)} @touchend=${(e) => this._touchEnd(e)}>
        <div class="pad-cover"></div>
        <div class="pad-stack"></div>
        ${leaves}
        <div class="spiral" aria-hidden="true">${RINGS}</div>
        ${this._turn && !wide
          ? html`<div class="turn ${this._turn.dir}" aria-hidden="true">
              <div class="face front leaf ${this._turn.snap.paper}">
                ${this._renderLeafTop(this._turn.snap, false)}
                <div class="ink ${hand ? "" : "normal"}">${this._wifiCard(this._turn.snap.id, false)}${this._inkParts(this._turn.snap.text)}</div>
              </div>
              <div class="face back"></div>
              <div class="shade"></div>
            </div>`
          : nothing}
      </div>
    `;
  }

  /**
   * The open notebook: the lines of the sheet on the left page (as many as fit, whole) and the rest on the right one. How many fit is measured after
   * each drawing (_measureSplit) and kept for that sheet and that way of showing it.
   */
  _splitOf(page, viewing) {
    const lines = (page ? page.text : "").split("\n");
    const key = `${page ? page.id : "new"}|${viewing ? "v" : "e"}`;
    // the same sheet shown the other way (starting to write, or done): the split of before until it is measured again
    const same = this._split && this._split.key.split("|")[0] === key.split("|")[0];
    const L = Math.min(lines.length, same ? Math.max(1, this._split.L) : LEFT_ROWS);
    return { key, L, left: lines.slice(0, L).join("\n"), right: L < lines.length ? lines.slice(L).join("\n") : null };
  }

  /** "em 08/11" ("em 08/11/2025" in another year). */
  _day(ms) {
    const d = new Date(ms);
    const p = (n) => String(n).padStart(2, "0");
    return `em ${p(d.getDate())}/${p(d.getMonth() + 1)}${d.getFullYear() !== new Date(this._now).getFullYear() ? `/${d.getFullYear()}` : ""}`;
  }

  /**
   * O alto da tela de um bloco: a linha do MemorIA, como nas outras telas, e o Voltar, o ícone na cor dele e o nome; no computador, o nome na linha
   * dos botões, como o título das outras. Em cima do nome, só o que a tela não diz em outro lugar: a categoria e de quem é. Sem os ajustes, sem a
   * linha do Abre sozinho e sem a Tela cheia, que só aparece no Agora.
   */
  _renderBlockHead(name, over = "", color = nothing) {
    return html`<div class="detail-head">
      <div class="head-row dh-brand"><p class="eyebrow">${this._brand("brand")}${this._userName() ? html`<span class="greeting"><span class="sep"> · </span>Olá, ${this._userName()}</span>` : ""}</p><div class="top-acts">${this._renderChatBtn()}${this._renderMicBtn()}${this._renderAddTop()}</div></div>
      <div class="dh-row dh-title-row">
        <button class="icon-btn" @click=${() => this._back()} aria-label="Voltar">${icon("chevron-left")}</button>
        <span class="tile dh-ic" style=${color} aria-hidden="true">${icon("notebook")}</span>
        <div class="dh-text">
          ${over ? html`<div class="overline">${over}</div>` : nothing}
          <h1 class="display fit-title">${name}</h1>
        </div>
      </div>
    </div>`;
  }

  _renderBlock(id) {
    const b = this._block(id);
    if (!b) {
      return html`<section class="page">
        ${this._renderBlockHead("Blocos", "", colorVars(this._accent(), this._dark))}
        <div class="panel"><div class="empty"><div class="emoji-icon">${icon("circle-alert")}</div><h3>Bloco não encontrado</h3><p>O bloco pode ter sido apagado em outro aparelho.</p></div></div>
        <div class="sheet-actions"><button class="btn outline" @click=${() => this._go("/blocos", true)}>${icon("library")}Ver blocos</button></div>
      </section>`;
    }
    return html`
      <section class="page">
        ${this._renderBlockHead(b.name, [this._catTitle(b), this._whose(b)].filter(Boolean).join(" · "), this._cv(b))}
        ${b.archived
          ? html`<div class="hint-card arch-card"><button type="button" class="arch-txt" title="Ajustes do bloco" @click=${() => this._openBlockSheet(b)}>${icon("archive")}<span>Arquivado ${this._day(b.archived)}. Não abre sozinho.</span></button><button class="text-btn" @click=${() => this._setArchived(b, false)}>${icon("archive-restore")}Desarquivar</button></div>`
          : nothing}
        ${this._renderBlockMealPlan(b)}
        ${this._renderPad({ tall: true })}
      </section>
    `;
  }

  // ---------- Tela cheia

  /**
   * The open notebook, two pages: a wide screen; next to the sidebar of the computer, from 1200 px, so each page keeps its width (in Tela cheia the
   * sidebar goes away: from 1100, as before).
   */
  _spread() {
    return !this._roll() && this._wide && (this._spreadWide || this._fullOn());
  }

  /**
   * 1.43.0 (Opções › Modo de ver): Rolar instead of Caderno. The sheets are plain pages one under the other and the screen
   * scrolls, like a PDF: no rings, no turning, no scroll inside the sheet. Tela cheia stays a notebook (the TV of the house).
   */
  _roll() {
    return this._app("view", "caderno") === "rolar" && !this._fullOn();
  }
};
