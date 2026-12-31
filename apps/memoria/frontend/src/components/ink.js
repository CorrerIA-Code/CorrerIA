// Escrever na folha: a medida das duas páginas, o cursor, os códigos escondidos, a barra de escrever e os links. Mixed into <memoria-app>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { phoneButtons } from "./phone-number.js";
import { phonesOf, hasPhone } from "../../../rootfs/app/helpers/phone-numbers.js";
import { colorById, local, writtenAt, enterKey } from "../helpers/util.js";
import { parseLinks, hasLinks } from "../../../rootfs/app/helpers/links.js";
import { hasFormat, parseFormat, formatText, formatAt, markRuns, cursorCodes, FORMAT_COLORS } from "../../../rootfs/app/helpers/format.js";
import { checkOf, hasChecks, CHECK_TODO } from "../../../rootfs/app/helpers/writing.js";
import { icon } from "../helpers/icon.js";
import { occurrence } from "../../../rootfs/app/services/schedule.js";
import { LEFT_ROWS } from "../core/keys.js";

// The emojis of the bar of the writing: the last ones used (on this device), then these
const EMOJI_KEY = "memoria.emojis";
const EMOJIS = ["✅", "❌", "⭐", "❤️", "👍", "🙏", "😊", "😂", "🎉", "💡", "📌", "⚠️", "❗", "❓", "👉", "📅", "⏰", "🛒", "💊", "🍎", "☕", "🏠", "🚗", "💰"];

/**
 * How much of the bottom of the app is behind the keyboard (or below the screen), in px: by the visible part of the page
 * (visualViewport) and, inside the Home Assistant, of the page around it (same origin; the panel is an iframe there).
 */
function keyboardOver() {
  let hidden = 0;
  try {
    let w = window;
    const vv = w.visualViewport;
    if (vv) hidden = w.innerHeight - (vv.offsetTop + vv.height);
    while (w.frameElement && w.parent && w.parent !== w) {
      const r = w.frameElement.getBoundingClientRect();
      const p = w.parent;
      const pv = p.visualViewport;
      hidden = Math.max(hidden, r.bottom - (pv ? pv.offsetTop + pv.height : p.innerHeight));
      w = p;
    }
  } catch {
    // another origin around the app: only this page
  }
  return hidden > 1 ? Math.round(hidden) : 0;
}

export const InkMixin = (Base) => class extends Base {
  /**
   * The first lines of the sheet, hidden, on the left page, line by line: how far down each line goes says how many fit there
   * (the editor's text with its marks while writing, or the sheet as it reads).
   */
  _renderMeasure(page, hand, viewing) {
    const lines = (page ? page.text : "").split("\n", LEFT_ROWS);
    return html`<div class="ink measure ${viewing ? "ink-view" : ""} ${hand ? "" : "normal"}" aria-hidden="true">${viewing ? this._wifiCard(page.id, false) : nothing}${lines.map(
      (line, i) => html`<span class="ln">${viewing ? this._inkParts(line) : line}\u200b</span>${i < lines.length - 1 ? "\n" : ""}`,
    )}</div>`;
  }

  /** Rolar: a tap on a sheet makes it the open one, right where it is (the page doesn't jump). */
  _rollOpen(blockId, pageId) {
    const main = this.renderRoot.querySelector("main");
    const top = main ? main.scrollTop : 0;
    this._setPad({ block: blockId, page: pageId });
    this.updateComplete.then(() => main && (main.scrollTop = top));
  }

  /**
   * The screen of a block never scrolls: the sheet takes exactly the room left under the heading (which can have one line or three), and a long text
   * scrolls inside the sheet. Before, the height was a guess (the screen minus 330 px) and a taller heading pushed the sheet past the end, with a
   * scroll of the page besides the one of the sheet. Só lê as medidas, e grava a altura quando ela muda. Antes, punha 300 px para medir, a cada
   * desenho: o navegador refazia o estilo da folha inteira duas vezes, e no caderno aberto (a folha vai de 32 em 32 px) a tela ainda rolava até 28
   * px.
   */
  _fitPad() {
    const root = this.renderRoot;
    const main = root && root.querySelector && root.querySelector("main");
    const pad = main && main.querySelector(".pad");
    if (!pad) return;
    const sec = pad.closest(".page");
    const was = pad.style.getPropertyValue("--page-h");
    if (this._view().name !== "block" || this._fullOn() || this._roll() || !sec) {
      if (was) pad.style.removeProperty("--page-h");
      if (this._roll()) this._growSheets(pad, main);
      return;
    }
    const cs = getComputedStyle(main);
    const rest = sec.offsetHeight - pad.querySelector(".leaf").offsetHeight + (parseFloat(cs.paddingTop) || 0) + (parseFloat(cs.paddingBottom) || 0);
    const h = `${Math.max(170, Math.floor(main.clientHeight - rest - 1))}px`;
    if (h !== was) pad.style.setProperty("--page-h", h);
  }

  /**
   * Rolar: a folha cresce com o texto (o field-sizing do CSS). O navegador que não sabe fazer isso (o Firefox e o iPhone de uma versão antiga)
   * mostrava só as primeiras linhas, sem rolar: a altura vai daqui.
   */
  _growSheets(pad, main) {
    if (window.CSS && CSS.supports && CSS.supports("field-sizing", "content")) return;
    const top = main.scrollTop;
    for (const ta of pad.querySelectorAll("textarea.ink")) {
      ta.style.height = "";
      if (!ta.classList.contains("behind")) ta.style.height = `${ta.scrollHeight}px`;
    }
    main.scrollTop = top; // encolher para medir levava a tela para cima
  }

  /** After drawing the open notebook: how many lines fit on the left page; then the cursor where it was in the sheet. */
  _measureSplit() {
    const leaf = this.renderRoot.querySelector(".pad.spread .leaf.left");
    const m = leaf && leaf.querySelector(".measure");
    const pad = this._pad;
    if (!m || !pad) return;
    const left = leaf.querySelector(".ink-view:not(.measure)") || leaf.querySelector("textarea.ink");
    const page = pad.page !== "new" ? this._page(pad.page) : null;
    const viewing = !!left && left.classList.contains("ink-view");
    const key = `${page ? page.id : "new"}|${viewing ? "v" : "e"}`;
    const room = left.getBoundingClientRect().top + left.clientHeight + 0.5;
    const spans = [...m.querySelectorAll(".ln")];
    let L = 0;
    for (const sp of spans) {
      const rs = sp.getClientRects();
      const bottom = rs.length ? rs[rs.length - 1].bottom : 0;
      if (bottom > room) break;
      L++;
    }
    L = Math.max(1, L);
    if (!this._split || this._split.key !== key || this._split.L !== L) {
      this._split = { key, L };
      this.requestUpdate();
      return;
    }
    // the cursor where it was in the sheet (a line that went to the other page takes the cursor with it)
    const at = this._caretAbs;
    this._caretAbs = null;
    if (at == null) return;
    const tas = [...this.renderRoot.querySelectorAll(".pad.spread textarea.ink")];
    // the editor with the cursor may have gone (its lines went to the other page): the cursor goes to the new one
    const act = this.renderRoot.activeElement;
    if (!tas.length || (act && !tas.includes(act))) return;
    const l = tas[0];
    const ta = at <= l.value.length || tas.length < 2 ? l : tas[1];
    const pos = ta === l ? Math.min(at, l.value.length) : Math.min(at - l.value.length - 1, ta.value.length);
    if (this.renderRoot.activeElement !== ta) ta.focus({ preventScroll: true });
    if (ta.selectionStart !== pos || ta.selectionEnd !== pos) ta.setSelectionRange(pos, pos);
    if (ta !== l) this._scrollToCaret(ta, pos);
  }

  /** The editors of the open notebook: the text of the sheet is theirs together, a line break between them. */
  _spreadText() {
    const tas = [...this.renderRoot.querySelectorAll(".pad.spread textarea.ink")];
    return tas.length ? tas.map((t) => t.value).join("\n") : null;
  }

  /** Where a place of an editor is in the whole sheet. */
  _absOf(ta, pos) {
    if (ta.dataset.part !== "r") return pos;
    const l = this.renderRoot.querySelector('.pad.spread textarea.ink[data-part="l"]');
    return (l ? l.value.length + 1 : 0) + pos;
  }

  /**
   * The keys between the two pages: the arrows go on to the other page, Backspace at the start of the right page joins
   * its first line to the last one of the left page, Delete at the end of the left page the other way round.
   */
  _inkKeys(e) {
    const ta = e.target;
    const tas = [...this.renderRoot.querySelectorAll(".pad.spread textarea.ink")];
    if (tas.length < 2 || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    const [l, r] = tas;
    const s = ta.selectionStart;
    if (s !== ta.selectionEnd) return;
    const go = (to, pos) => {
      e.preventDefault();
      to.focus({ preventScroll: true });
      to.setSelectionRange(pos, pos);
      if (to === r) this._scrollToCaret(r, pos);
    };
    if (ta === l) {
      const lastStart = l.value.lastIndexOf("\n") + 1;
      if (e.key === "ArrowRight" && s === l.value.length) return go(r, 0);
      if (e.key === "ArrowDown" && s >= lastStart) return go(r, Math.min(s - lastStart, r.value.split("\n")[0].length));
      if (e.key === "Delete" && s === l.value.length) {
        e.preventDefault();
        return this._inkPutAbs(`${l.value}${r.value}`, s);
      }
    } else {
      const firstEnd = r.value.indexOf("\n") < 0 ? r.value.length : r.value.indexOf("\n");
      const lastStart = l.value.lastIndexOf("\n") + 1;
      if (e.key === "ArrowLeft" && s === 0) return go(l, l.value.length);
      if (e.key === "ArrowUp" && s <= firstEnd) return go(l, Math.min(lastStart + s, l.value.length));
      if (e.key === "Backspace" && s === 0) {
        e.preventDefault();
        return this._inkPutAbs(`${l.value}${r.value}`, l.value.length);
      }
    }
  }

  /** A new text of the sheet from the open notebook, with the cursor at `abs` in it (saved like the rest). */
  _inkPutAbs(text, abs) {
    this._caretAbs = abs;
    this._onInkText(text);
    this.requestUpdate();
  }

  /** The text of a sheet with each link as a chip (the name, or the site and a bit of the address) and each box to tick
   * (onCheck(n): the line n was ticked). */
  _inkParts(text, live = false, onCheck = null, flips = null, base = 0, n0 = 0) {
    // base and n0: a part of the sheet (the right page of the open notebook) starts there and on that line
    if (!hasLinks(text) && !hasChecks(text) && !hasFormat(text) && !hasPhone(text)) return base ? html`<span data-o=${base}>${text}</span>` : text;
    // no spaces between the parts: the text keeps its line breaks (pre-wrap); a part in bold or in a color without its
    // marks (data-o: where its text starts in the sheet, so a tap puts the cursor in the right place)
    const run = (f, from, to) => {
      const t = f.text.slice(from - f.start, to - f.start);
      return f.bold || f.big || f.color
        ? html`<span data-o=${from} class="fmt ${f.bold ? "b" : ""} ${f.big ? "big" : ""} ${f.color ? `c-${f.color}` : ""}">${t}</span>`
        : html`<span data-o=${from}>${t}</span>`;
    };
    // Um telefone inteiro na mesma parte ganha o Ligar e o WhatsApp logo depois dele (o número continua texto)
    const fmt = (t, at) => {
      const phoneNums = phonesOf(t);
      return parseFormat(t, at).map((f) => {
        const out = [];
        const end = f.start + f.text.length;
        let from = f.start;
        for (const tel of phoneNums) {
          if (at + tel.start < from || at + tel.end > end) continue;
          const until = Math.min(at + tel.botao, end);
          out.push(run(f, from, until), phoneButtons(tel, live));
          from = until;
        }
        if (from < end) out.push(run(f, from, end));
        return out;
      });
    };
    const parts = (s, base) =>
      parseLinks(s).map((p) =>
        p.type === "foto"
          ? this._photoInSheet(p.id, base + p.start, live)
          : p.type === "link"
          ? html`<a class="lnk" href=${p.url} target="_blank" rel="noopener noreferrer" title=${p.url} tabindex=${live ? "0" : "-1"} @click=${(e) => this._openLink(e, p.url)}>${icon("link")}<span>${p.label}</span></a>`
          : fmt(p.text, base + p.start),
      );
    const out = [];
    let at = base;
    const lines = String(text).split("\n");
    lines.forEach((line, n) => {
      const c = checkOf(line);
      if (!c) out.push(parts(line, at));
      else {
        const rest = line.slice(c.len);
        // ticked in the Agora for this time: the other way round from the text
        const done = flips && flips.has(rest.replace(/\s+/g, " ").trim()) ? !c.done : c.done;
        const tick = (e) => {
          e.stopPropagation();
          if (onCheck) onCheck(n + n0);
        };
        out.push(html`<span class="chk-line ${done ? "done" : ""}"><span data-o=${at}>${c.indent}</span><button class="chk" role="checkbox" aria-checked=${done ? "true" : "false"} aria-label=${`${done ? "Desmarcar" : "Marcar como feito"}: ${rest.trim() || "item"}`} tabindex=${live ? "0" : "-1"} @click=${tick}>${icon("check")}</button>${parts(rest, at + c.len)}</span>`);
      }
      if (n < lines.length - 1) out.push(html`<span data-o=${at + line.length}>\n</span>`);
      at += line.length + 1;
    });
    return out;
  }

  /** The sheet with its links as chips; a tap on the text opens the editor there (with the real text). */
  /**
   * Over the editor, the same text with the bold and the colors (the marks faint), letter by letter in the same place: the editor's own letters are
   * transparent, its cursor and selection stay. The bold doesn't change the width of the letters here (an outline), so everything stays aligned.
   */
  _renderMirror(text, hand) {
    return html`<div class="ink ink-mirror ${hand ? "" : "normal"}" aria-hidden="true">${this._renderRuns(text)}</div>`;
  }

  /** The text as the editor has it, with the bold and the colors (the marks faint); data-o: where each part starts. */
  _renderRuns(text) {
    let at = 0;
    return html`${markRuns(text).map((r) => {
      const o = at;
      at += r.text.length;
      return html`<span data-o=${o} class="${r.mark ? "mk" : ""} ${r.bold ? "lb" : ""} ${r.big && !r.mark ? "lg" : ""} ${r.color ? `lc c-${r.color}` : ""}">${r.text}</span>`;
    })}${/\n$/.test(text) ? " " : ""}`;
  }

  _syncMirror(ta) {
    const m = ta && ta.parentElement && ta.parentElement.querySelector(".ink-mirror");
    if (m && m.scrollTop !== ta.scrollTop) m.scrollTop = ta.scrollTop;
  }

  /** Os códigos da parte em que o cursor está ficam à vista (data-no); os outros quase somem (o .mk do CSS). */
  _codes(ta) {
    const m = ta && ta.parentElement && ta.parentElement.querySelector(".ink-mirror");
    if (!m) return;
    const near = cursorCodes(ta.value, ta.selectionStart, ta.selectionEnd);
    [...m.children].forEach((el, i) => el.toggleAttribute("data-no", near.has(i)));
  }

  _renderInkView(page, hand, label, text = page.text, base = 0, n0 = 0) {
    // in the Agora, ticking is only for this time of the sheet (the text stays as it is); in Blocos, it writes the box
    const now = this._view().name === "now";
    const onCheck = now ? (n) => this._markLine(page, n) : (n) => this._tickLine(page.id, n);
    return html`<div class="ink ink-view ${hand ? "" : "normal"}" data-escrever role="textbox" aria-readonly="true" aria-label=${label} tabindex="0" @click=${(e) => this._editFromView(e, page)} @keydown=${(e) => enterKey(e) && !e.target.closest("a, .chk") && this._editFromView(e, page)}>${base ? nothing : this._wifiCard(page.id)}${this._inkParts(text, true, onCheck, now ? this._marksOf(page.id) : null, base, n0)}</div>`;
  }

  /** The time of the Agora on screen ("AAAA-MM-DDTHH:MM"): the one holding now, or the next time of one peeked at. */
  _occ() {
    const { cur } = this._slot();
    const g = this._peek || cur;
    if (!g) return "";
    return occurrence(g.min, new Date(this._now), !!cur && g.min === cur.min);
  }

  /** The lines ticked in the Agora for this time of the sheet (another time: none). */
  _marksOf(id) {
    const m = (this._data.marks || {})[id];
    const at = this._occ();
    return new Set(at && m && m.at === at ? m.lines : []);
  }

  /** Marcar no Agora: ticks (or unticks) a line only for this time of the sheet; next time it comes, it starts clean. */
  async _markLine(page, n) {
    const line = String(page.text || "").split("\n")[n] || "";
    const c = checkOf(line);
    const key = c ? line.slice(c.len).replace(/\s+/g, " ").trim() : "";
    const at = this._occ();
    if (!key || !at) return;
    const marked = !this._marksOf(page.id).has(key);
    this._haptic("light");
    this._putMark(page.id, at, key, marked);
    try {
      // só a linha que mudou: o servidor marca sobre as marcas dele (a ferramenta marcar_no_agora ou outra tela podem ter
      // marcado outra no meio; mandar o conjunto daqui apagava aquela)
      await this.api.markLine(page.id, at, key, marked);
    } catch (err) {
      this._putMark(page.id, at, key, !marked); // só esta volta: sem conexão, voltar ao de antes deixava marcadas as outras que também não foram
      this._showToast(`Não consegui marcar: ${err.message}`);
    }
  }

  /** Põe (ou tira) na tela a marca de uma linha da folha neste horário; as outras ficam. */
  _putMark(id, at, key, on) {
    const { [id]: mine, ...others } = this._data.marks || {};
    const lines = new Set(mine && mine.at === at ? mine.lines : []);
    if (on) lines.add(key);
    else lines.delete(key);
    this._data = { ...this._data, marks: lines.size ? { ...others, [id]: { at, lines: [...lines] } } : others };
  }

  _openLink(e, url) {
    e.stopPropagation();
    this._haptic("light");
    // the link opens outside the app (in the app of Home Assistant, the browser of the phone)
    if (!e.currentTarget.href) {
      e.preventDefault();
      window.open(url, "_blank", "noopener");
    }
  }

  /** Where the finger fell on the view, as a place in the text of the sheet. */
  _offsetAt(e, page) {
    const root = this.renderRoot;
    let node = null;
    let offset = 0;
    try {
      if (e.clientX || e.clientY) {
        if (document.caretPositionFromPoint) {
          const pos = document.caretPositionFromPoint(e.clientX, e.clientY, { shadowRoots: [root] });
          if (pos) ({ offsetNode: node, offset } = pos);
        } else if (document.caretRangeFromPoint) {
          const r = document.caretRangeFromPoint(e.clientX, e.clientY);
          if (r) ({ startContainer: node, startOffset: offset } = r);
        }
      }
    } catch {
      node = null;
    }
    const span = node && (node.nodeType === 3 ? node.parentElement : node);
    if (span && span.dataset && span.dataset.o != null && node.nodeType === 3) return Math.min(page.text.length, Number(span.dataset.o) + offset);
    const tapped = e.target && e.target.closest && e.target.closest("[data-o]");
    if (tapped) return Math.min(page.text.length, Number(tapped.dataset.o) + tapped.textContent.length);
    return page.text.length;
  }

  // ---------- writing: a box (Caixa de marcar) and Pronto, from the top of the sheet (the emojis came out in 1.21.0: the
  // keyboard of the phone has them)

  /** The editor ready to take something: with the focus (inside the tap, so the phone opens the keyboard) and the cursor
   * at the end when it had no focus. */
  _inkReady() {
    const tas = [...this.renderRoot.querySelectorAll(".pad textarea.ink")];
    if (!tas.length) return null;
    const on = tas.find((t) => t === this.renderRoot.activeElement);
    if (on) return on;
    // out of the editor: the end of the sheet (on the open notebook, the last page that has text)
    const ta = tas[tas.length - 1];
    ta.focus({ preventScroll: true });
    ta.setSelectionRange(ta.value.length, ta.value.length);
    return ta;
  }

  /** The new text in the editor, as if typed (it is saved like the rest), with the cursor at `caret`. */
  _inkSet(ta, text, caret) {
    ta.value = text;
    ta.setSelectionRange(caret, caret);
    ta.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    this.updateComplete.then(() => this._scrollToCaret(ta, caret));
  }

  /** Caixa de marcar: the line of the cursor becomes a box (or stops being one); out of the editor, a new box at the end. */
  _inkCheck() {
    const focused = [...this.renderRoot.querySelectorAll(".pad textarea.ink")].includes(this.renderRoot.activeElement);
    const ta = this._inkReady();
    if (!ta) return;
    this._haptic("light");
    const v = ta.value;
    if (!focused && v.trim() && !/\n[ \t]*$/.test(v)) {
      const add = `${/\n$/.test(v) || !v ? "" : "\n"}${CHECK_TODO} `;
      return this._inkSet(ta, v + add, v.length + add.length);
    }
    const pos = ta.selectionStart;
    const start = v.lastIndexOf("\n", pos - 1) + 1;
    const c = checkOf(v.slice(start));
    if (c) return this._inkSet(ta, v.slice(0, start) + c.indent + v.slice(start + c.len), Math.max(start + c.indent.length, pos - (c.len - c.indent.length)));
    const indent = /^[ \t]*/.exec(v.slice(start))[0];
    const at = start + indent.length;
    this._inkSet(ta, `${v.slice(0, at)}${CHECK_TODO} ${v.slice(at)}`, pos + 2);
  }

  /** Enter on a box makes another box below; Enter on an empty box ends the list (the box goes away). */
  _onBeforeInk(e) {
    if (e.inputType !== "insertLineBreak" && e.inputType !== "insertParagraph" && !(e.inputType === "insertText" && e.data === "\n")) return;
    const ta = e.target;
    const v = ta.value;
    const pos = ta.selectionStart;
    if (pos !== ta.selectionEnd) return;
    const start = v.lastIndexOf("\n", pos - 1) + 1;
    const c = checkOf(v.slice(start));
    if (!c || pos < start + c.len) return;
    let end = v.indexOf("\n", pos);
    if (end < 0) end = v.length;
    e.preventDefault();
    if (!v.slice(start + c.len, end).trim()) return this._inkSet(ta, v.slice(0, start) + c.indent + v.slice(end), start + c.indent.length);
    const add = `\n${c.indent}${CHECK_TODO} `;
    this._inkSet(ta, v.slice(0, pos) + add + v.slice(pos), pos + add.length);
  }

  /** Pronto: out of the editor (the keyboard closes; a sheet with boxes or links shows them again). */
  _inkDone() {
    const ta = [...this.renderRoot.querySelectorAll(".pad textarea.ink")].find((t) => t === this.renderRoot.activeElement) || this.renderRoot.querySelector("textarea.ink");
    if (!ta) return;
    this._haptic("light");
    ta.blur();
  }

  _editFromView(e, page) {
    if (e.target.closest && e.target.closest("a, .chk, .photo-dialog")) return;
    if (this._fullOn()) return; // Tela cheia: only reading
    const abs = this._offsetAt(e, page);
    const tas = [...this.renderRoot.querySelectorAll(".pad textarea.ink")];
    if (!tas.length) return;
    // the open notebook: the page of that place; the lines may change pages while writing, the cursor goes along
    const second = tas.length > 1 && abs > tas[0].value.length;
    const ta = second ? tas[1] : tas[0];
    const at = second ? abs - tas[0].value.length - 1 : abs;
    if (tas.length > 1 || this._spread()) this._caretAbs = abs;
    // inside the tap, so the phone opens the keyboard
    ta.focus({ preventScroll: true });
    ta.setSelectionRange(at, at);
    this.updateComplete.then(() => {
      if (this.renderRoot.activeElement !== ta) return;
      ta.setSelectionRange(at, at);
      this._scrollToCaret(ta, at);
    });
  }

  /** The editor scrolled so the cursor is in sight. */
  _scrollToCaret(ta, at) {
    const y = this._caretY(ta, at);
    if (y < ta.scrollTop || y > ta.scrollTop + ta.clientHeight - 40) ta.scrollTop = Math.max(0, y - ta.clientHeight / 3);
  }

  /**
   * How far down the line of the cursor is: a copy of the text up to it says; at the end of the sheet, its own height does (in a long sheet, the
   * copy cost as much as drawing the sheet, at each Enter).
   */
  _caretY(ta, at) {
    const cs = getComputedStyle(ta);
    if (at >= ta.value.length) return ta.scrollHeight - parseFloat(cs.paddingBottom) - parseFloat(cs.lineHeight);
    const m = document.createElement("div");
    for (const k of ["fontFamily", "fontSize", "fontWeight", "lineHeight", "letterSpacing", "paddingTop", "paddingRight", "paddingBottom", "paddingLeft"]) m.style[k] = cs[k];
    Object.assign(m.style, { position: "absolute", visibility: "hidden", left: "-9999px", top: "0", width: `${ta.clientWidth}px`, whiteSpace: "pre-wrap", overflowWrap: "anywhere", boxSizing: "border-box" });
    m.textContent = ta.value.slice(0, at);
    const mark = document.createElement("span");
    mark.textContent = "\u200b";
    m.appendChild(mark);
    this.renderRoot.appendChild(m);
    const y = mark.offsetTop;
    m.remove();
    return y;
  }

  _renderLeafTop(s, menu, tools = false, editing = false, pageId = null) {
    // the box is a shortcut to start a list; while writing, it and the rest are in the bar at the bottom
    return html`<div class="leaf-top">
      <span class="when">${s.created ? writtenAt(s.created, new Date(this._now)) : "folha nova"}</span>
      ${(s.times || []).length ? html`<span class="pin">${icon("clock")}${s.times.join(" · ")}</span>` : nothing}
      <span class="num">${s.num}/${s.total}</span>
      ${menu ? html`<button class="icon-btn" @click=${() => this._openPageMenu(pageId)} aria-label="Opções da folha">${icon("ellipsis")}</button>` : html`<span class="icon-btn ghost"></span>`}
    </div>`;
  }

  /**
   * Writing, the bar at the bottom (in the place of the tabs, above the keyboard) has the tools: Caixa de marcar, Negrito, Maior, Cor, Emoji and
   * Pronto. At the bottom, the menu of the phone over a selection (Copiar, Colar…) doesn't cover them. None of them takes the focus from the sheet
   * (the keyboard stays open).
   */
  _renderWriteBar() {
    const keep = (e) => {
      e.preventDefault();
      // what is selected now (on the phone, the tap could undo the selection before the click)
      const ta = this.renderRoot.querySelector("textarea.ink");
      if (ta) this._selDown = { s: ta.selectionStart, e: ta.selectionEnd, v: ta.value };
    };
    const pop = this._wpop || "";
    const toggle = (p) => {
      this._haptic("light");
      this._wpop = pop === p ? "" : p;
      this.requestUpdate();
    };
    const btn = (label, ic, fn, open) =>
      html`<button type="button" class="wbtn ${open ? "on" : ""}" @pointerdown=${keep} @mousedown=${keep} @click=${fn} aria-label=${label} title=${label} aria-expanded=${open == null ? nothing : open ? "true" : "false"}>${icon(ic)}</button>`;
    return html`<nav class="write" aria-label="Escrever">
      ${pop === "cor"
        ? html`<div class="wpop" role="toolbar" aria-label="Cor">
            ${FORMAT_COLORS.map((c) => {
              const col = colorById(c);
              const name = col ? col.label : c;
              return html`<button type="button" class="fmt-c c-${c}" @pointerdown=${keep} @mousedown=${keep} @click=${() => this._inkFormat(c)} aria-label=${name} title=${name}><span></span></button>`;
            })}
            <button type="button" class="fmt-x" @pointerdown=${keep} @mousedown=${keep} @click=${() => this._inkFormat("sem-cor")} aria-label="Sem cor" title="Sem cor">${icon("eraser")}</button>
          </div>`
        : nothing}
      ${pop === "emoji"
        ? html`<div class="wpop emojis" role="toolbar" aria-label="Emoji">
            ${this._emojis().map((at) => html`<button type="button" class="emo" @pointerdown=${keep} @mousedown=${keep} @click=${() => this._inkEmoji(at)} aria-label=${at}>${at}</button>`)}
          </div>`
        : nothing}
      ${pop === "foto"
        ? html`<div class="wpop" role="toolbar" aria-label="Foto">
            <button type="button" class="btn outline" @pointerdown=${keep} @mousedown=${keep} @click=${() => this._deleteSheetPhoto()}>${icon("camera")}Tirar foto</button>
            <button type="button" class="btn outline" @pointerdown=${keep} @mousedown=${keep} @click=${() => this._chooseSheetPhoto()}>${icon("image")}Escolher foto</button>
          </div>`
        : nothing}
      <div class="wtools">
        ${btn("Caixa de marcar", "square-check", () => this._inkCheck())}
        ${btn("Negrito", "bold", () => this._inkFormat("negrito"))}
        ${btn("Maior", "a-arrow-up", () => this._inkFormat("maior"))}
        ${btn("Cor", "palette", () => toggle("cor"), pop === "cor")}
        ${btn("Emoji", "smile", () => toggle("emoji"), pop === "emoji")}
        ${btn("Foto", "camera", () => toggle("foto"), pop === "foto")}
        <button type="button" class="ink-done" @pointerdown=${keep} @mousedown=${keep} @click=${() => this._inkDone()}>${icon("check")}Pronto</button>
      </div>
    </nav>`;
  }

  /** The emojis of the bar: the last ones used on this device first, then the usual ones of a note. */
  _emojis() {
    const used = (local.get(EMOJI_KEY, []) || []).filter((x) => typeof x === "string" && x.length <= 16);
    return [...new Set([...used, ...EMOJIS])].slice(0, 24);
  }

  _inkEmoji(at) {
    const ta = this._inkReady();
    if (!ta) return;
    this._haptic("light");
    const s = ta.selectionStart;
    const e = ta.selectionEnd;
    this._inkSet(ta, ta.value.slice(0, s) + at + ta.value.slice(e), s + at.length);
    local.set(EMOJI_KEY, [at, ...(local.get(EMOJI_KEY, []) || []).filter((x) => x !== at)].slice(0, 8));
  }

  /**
   * Writing on the phone: the bar at the bottom stays above the keyboard, and a swipe can go past the top of the app (the page of the Home Assistant
   * moves to show the sheet; a swipe down brings its top back).
   */
  _writing(on) {
    clearInterval(this._kbTimer);
    this.toggleAttribute("writing", on);
    // The bar goes up and down with the keyboard, and the sheet takes the room that is left each time (before, it was measured only when the screen
    // was drawn: a new sheet, opened with the keyboard, stayed short after it closed)
    const refit = () => this._fitPad();
    if (!on) {
      const had = this._kb;
      this._kb = 0;
      this.style.removeProperty("--kb");
      if (had) refit();
      return;
    }
    const lift = () => {
      const kb = keyboardOver();
      if (kb !== (this._kb || 0)) {
        this._kb = kb;
        if (kb) this.style.setProperty("--kb", `${kb}px`);
        else this.style.removeProperty("--kb");
        refit();
      }
    };
    lift();
    this._kbTimer = setInterval(lift, 250);
  }

  /** Ninguém mais escreve: as abas voltam para o lugar da barra de escrever. */
  _stopsWriting() {
    this._editing = null;
    this._wpop = "";
    this._writing(false);
  }

  /** O Voltar com o teclado aberto tira a folha da tela, e o Firefox e o Safari não avisam que o campo dela perdeu o foco. */
  _writingLeft() {
    if (this._editing != null && !this._inkFocused()) this._stopsWriting();
  }

  /** Negrito e cor: the selection of the editor in bold, in a color, or back to the color of the ink. */
  _inkFormat(kind) {
    const ta = this._inkReady();
    if (!ta) return;
    this._haptic("light");
    let s = ta.selectionStart;
    let e = ta.selectionEnd;
    const d = this._selDown;
    this._selDown = null;
    if (s === e && d && d.s !== d.e && d.v === ta.value) [s, e] = [d.s, d.e];
    // Without a selection, the word under the cursor (or the part it is in)
    const r = s === e ? formatAt(ta.value, s, kind) : formatText(ta.value, s, e, kind);
    if (FORMAT_COLORS.includes(kind) || kind === "sem-cor") {
      this._wpop = "";
      this.requestUpdate();
    }
    if (r.text === ta.value) return;
    ta.value = r.text;
    ta.setSelectionRange(r.s, r.e);
    ta.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
  }
};
