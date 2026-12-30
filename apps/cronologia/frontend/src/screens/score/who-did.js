// Quem fez: marcar a parte de cada um, a pergunta de quem foi e os pontos que saem. Mixed into <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { foldText } from "../../../../rootfs/app/services/kinds.js";
import { colorById, colorVars, clip, fromYmd, dateShort, failedMsg } from "../../helpers/util.js";
import { partLeft, ringOf } from "../routines/labels.js";
import { personByName } from "../../../../rootfs/app/helpers/colors.js";
import { icon } from "../../helpers/icon.js";
import { initial, ALL } from "./terms.js";

const P_COLORS = ["turquesa", "rosa", "laranja", "lilas", "verde", "azul", "ouro", "coral", "menta", "indigo"];
const whoTxt = (who) => (who === ALL ? "todos" : who);

export const WhoDid = (Base) =>
  class extends Base {
    // ------------------------------------------------------------ data

    _score() {
      return this._ix().score || null;
    }

    _scoreOn() {
      const s = this._score();
      return !!(s && s.enabled && s.participants.length);
    }

    /** What a line gives on the placar (a routine, maintenance or ResolvIA task with points); 0 with the placar off. */
    _scorePoints(e) {
      if (!this._scoreOn()) return 0;
      const k = e.kind;
      return k && k.points > 0 ? k.points : e.todo && e.todo.points > 0 ? e.todo.points : 0;
    }

    _participant(name) {
      const s = this._score();
      if (!s || !name) return "";
      const f = foldText(name);
      return s.participants.find((p) => foldText(p) === f || foldText(p).split(" ")[0] === f.split(" ")[0]) || "";
    }

    /**
     * The color of a person: The one of Mais › Família (the server gives it to each person of the list: the one chosen there or, without it, the
     * color of their calendar or the next free one; helpers/colors.js), found by the name like the other apps find it. Not in the list: the color of
     * their calendar when one calendar has their name ("Pessoal (Aurora)", "Agenda do Davi"); the others get the next free color.
     */
    _pColor(name) {
      const p = personByName((this._ix && this._ix().people) || [], name);
      const color = p && colorById(p.cor);
      if (color) return color;
      const key = foldText(name || "");
      const map = this._pColors();
      if (map.has(key)) return map.get(key);
      const own = this._personCal(name);
      return own ? own.color : colorById(P_COLORS[0]);
    }

    _pColors() {
      const s = typeof this._score === "function" ? this._score() : null;
      const parts = (s && s.participants) || [];
      const cals = this._cals ? this._cals() : [];
      const c = this._pColorCache;
      if (c && c.cals === cals && c.parts === parts.join("|")) return c.map;
      const map = new Map();
      const used = new Set();
      for (const p of parts) {
        const own = this._personCal(p);
        if (own) {
          map.set(foldText(p), own.color);
          used.add(own.color.id);
        }
      }
      let k = 0;
      for (const p of parts) {
        if (map.has(foldText(p))) continue;
        while (k < P_COLORS.length - 1 && used.has(P_COLORS[k])) k++;
        const id = P_COLORS[k % P_COLORS.length];
        map.set(foldText(p), colorById(id));
        used.add(id);
      }
      this._pColorCache = { cals, parts: parts.join("|"), map };
      return map;
    }

    /** The calendar named after a person (only when exactly one visible calendar has their first name as a word). */
    _personCal(name) {
      const first = foldText(name || "").split(" ")[0];
      if (!first || !this._cals) return null;
      const hits = this._cals().filter((c) => !c.hidden && foldText(c.name).split(/[^a-z0-9]+/).includes(first));
      return hits.length === 1 ? hits[0] : null;
    }

    // ------------------------------------------------------------ who did it

    /** Mais › Placar › Marcar por outras pessoas: the initials of each person next to Feito, one tap each. */
    _pickWho() {
      return this._scoreOn() && this._app("who_pick", false) === true;
    }

    /** The initials buttons (A, D) of a routine or maintenance row: `go(person)` marks it done by them. */
    /** Who got the points of this item (the placar's entry, so a "Foi Aurora" shows); else who marked it. */
    _pointsWho(key, fallback = "") {
      const s = this._score();
      if (s && (s.entries || []).some((x) => x.key.startsWith(`${key}|+`))) return ALL;
      const e = s && (s.entries || []).find((x) => x.key === key);
      return (e && e.who) || this._participant(fallback || "") || "";
    }

    /** Done with points: the initial of who got them, in their color, and the points. */
    _renderWon(who, points) {
      if (!who) return html`<span class="pts got">+${points}</span>`;
      if (who === ALL) return html`<span class="won everyone" title="Todos ganharam ${points}" aria-label="Todos ganharam ${points} ${points === 1 ? "ponto" : "pontos"}"><span class="won-who">${icon("users")}</span>+${points}</span>`;
      return html`<span class="won" style=${colorVars(this._pColor(who), this._dark)} title="${who} ganhou ${points}" aria-label="${who} ganhou ${points} ${points === 1 ? "ponto" : "pontos"}"><span class="won-who">${initial(who)}</span>+${points}</span>`;
    }

    /** Header of a Recompensas section: an icon tile like the Prêmios one, the name and a count. */
    _panelHead(ic, tone, title, small = "", { cls = "", smallCls = "", extra = nothing, anel: ringShape = null, cor: color = "" } = {}) {
      // `anel` [feitos, total, atrasado] no lugar do «X de Y»
      const ring = ringShape && ringShape[1] ? html`<span class="head-ring" aria-label="${ringShape[0]} de ${ringShape[1]}">${ringOf(...ringShape)}</span>` : nothing;
      // Cor, o ícone na cor de quem o grupo é (o cômodo, a pessoa), como o de uma lista; o resto na cor do app
      const sic = color ? html`<span class="sec-ic color" style=${color}>${icon(ic)}</span>` : html`<span class="sec-ic ${tone}">${icon(ic)}</span>`;
      // O título e a contagem no .sec-tx: sem lugar para os dois na linha, a contagem desce para baixo do título
      return html`<div class="chores-head sec-head ${cls}">${sic}<span class="sec-tx"><span class="overline">${title}</span>${small ? html`<small class=${smallCls}>${small}</small>` : nothing}</span>${ring}${extra}</div>`;
    }

    /**
     * The circle of a routine: Marcar (Desmarcar when done). Feito em parte: filled as much as was done (done today in part: the circle shows it,
     * without the ✓).
     */
    _renderChk(r) {
      const part = r.part ? r.part.done : null;
      const full = !!r.done && !r.done.part;
      return html`<button class="chk ${full ? "on" : ""} ${part != null ? "part" : ""}" style=${part != null ? `--f:${Math.round(part * 100)}%` : ""} @click=${() => (r.done ? this._undoCheck(r, "rotina") : this._markDone(r, "rotina"))} aria-label="${r.done ? "Desmarcar" : "Marcar"} ${r.summary}">${full ? icon(r.done.skipped ? "skip-forward" : "check") : nothing}</button>`;
    }

    /** Demerito, os mesmos botões para um demérito (quem foi, e Todos: cada um perde os pontos). */
    _renderQuickWho(title, points, go, demerit = false) {
      const s = this._score() || { participants: [] };
      const people = s.participants.slice(0, 4);
      const one = (p) => (demerit ? `${title}: descontar de ${p} (−${points})` : `${p} fez ${title}${points > 0 ? ` (+${points})` : ""}`);
      const hint = (p) => (demerit ? `Foi ${p} (−${points})` : `${p} fez${points > 0 ? ` (+${points})` : ""}`);
      const allItems = demerit ? `${title}: descontar de todos (−${points} cada)` : `Todos fizeram ${title}${points > 0 ? ` (+${points} cada)` : ""}`;
      const allTip = demerit ? `Foram todos (−${points} cada)` : `Todos fizeram${points > 0 ? ` (+${points} cada)` : ""}`;
      return html`<div class="qwho" role="group" aria-label="${demerit ? "Quem foi" : "Quem fez"} ${title}">
        ${people.map((p) => html`<button class="qw-btn" style=${colorVars(this._pColor(p), this._dark)} aria-label=${one(p)} title=${hint(p)} @click=${() => go(p)}>${initial(p)}</button>`)}
        ${s.participants.length > 1 ? html`<button class="qw-btn everyone" aria-label=${allItems} title=${allTip} @click=${() => go(ALL)}>${icon("users")}</button>` : nothing}
      </div>`;
    }

    /**
     * Runs `run(who)`: `preset` when given (a person's button), else the person using the app
     * when they are on the scoreboard, otherwise asks.
     */
    _withWho(points, title, run, preset = null) {
      if (preset) return run(preset);
      if (!this._scoreOn() || !(points > 0)) return run("");
      const me = this._participant(this._me());
      if (me) return run(me);
      return this._openSheet("who", { points, title, run });
    }

    _doneToast(it, who, points, { reassignKey, undo }) {
      const others = this._scoreOn() && who && who !== ALL && points > 0 ? this._score().participants.filter((p) => foldText(p) !== foldText(who)) : [];
      const text = who === ALL && points > 0 ? `Feito por todos · +${points} cada` : who && points > 0 ? `Feito por ${who} · +${points}` : `${clip(it.summary, 26)}: feito`;
      if (others.length === 1 && reassignKey) {
        const other = others[0];
        this._showToast(text, { label: `Foi ${other}`, run: () => this.api.scoreReassign(reassignKey, other).then(() => this._showToast(`Pontos para ${other}`)).catch((err) => this._showToast(err.message)) });
      } else if (others.length > 1 && reassignKey) {
        this._showToast(text, { label: "Trocar", run: () => this._openSheet("who", { points, title: it.summary, run: (w) => this.api.scoreReassign(reassignKey, w).then(() => this._closeSheet()) }) });
      } else this._showToast(text, undo ? { label: "Desfazer", run: undo } : null);
    }

    /** The server had it done today already (another person, another screen): no Feito and no points in the message. */
    _alreadyDone(it, by) {
      this._haptic("light");
      this._showToast(`${clip(it.summary, 26)}: já foi feita hoje${by ? ` por ${whoTxt(by)}` : ""}`);
    }

    /** Feito em parte: how much of the next routine marked was done; Tudo (1) by default and after each mark. */
    _partFrac() {
      return this._part || 1;
    }

    /** 25% · 50% · 75% · Tudo, above the routines to do; then the person (or the circle) marks that much. */
    _renderPartPick() {
      const cur = this._partFrac();
      const opt = (f, label) =>
        html`<button class="part-opt ${cur === f ? "on" : ""}" aria-pressed=${cur === f ? "true" : "false"} @click=${() => ((this._part = f), this.requestUpdate())}><span class="pie" style="--f:${f * 100}%" aria-hidden="true"></span><span>${label}</span></button>`;
      return html`<div class="part-pick" role="group" aria-label="Quanto foi feito">${opt(0.25, "25%")}${opt(0.5, "50%")}${opt(0.75, "75%")}${opt(1, "Tudo")}</div>`;
    }

    /**
     * Feito em parte: that part of the points to who did it, the rest to the next day (Desfazer in the message). More
     * than what is left: the rest, all done.
     */
    _markPart(it, frac, by = null) {
      this._part = 1;
      if (this._view().name === "now") this._choresHold = true;
      if (((it.part && it.part.done) || 0) + frac > 0.99) return this._markDone(it, "rotina", by);
      const points = it.points > 0 ? Math.round(it.points * frac) : 0;
      return this._withWho(points, it.summary, async (who) => {
        if (this._sheet === "who") await this._closeSheet();
        try {
          const r = await this.api.checkPart(it.key, frac, who);
          if (r && r.ja) return this._alreadyDone(it, r.by);
          this._haptic("success");
          const got = r && r.points > 0 && who ? ` por ${whoTxt(who)} · +${r.points}${who === ALL ? " cada" : ""}` : "";
          this._showToast(`${clip(it.summary, 30)}: ${Math.round(frac * 100)}%${got} · o resto amanhã`, { label: "Desfazer", run: () => this.api.setCheck(it.key, false, "rotina").catch((err) => this._showToast(err.message)) });
        } catch (err) {
          this._showToast(failedMsg("Não consegui marcar", err));
        }
      }, by);
    }

    /**
     * Feito em parte, after who did it: O resto amanhã (the part now, the rest goes to the next day) or Concluir com 50% (done now with only that
     * part of the points; nothing for tomorrow).
     */
    _renderPartSheet() {
      const { it, frac, by } = this._form;
      const pct = Math.round(frac * 100);
      const pts = it.points > 0 && this._scoreOn() ? Math.round(it.points * frac) : 0;
      const go = (fn) => Promise.resolve(this._closeSheet()).then(fn);
      return html`${this._sheetHead("Feito em parte")}
        <p class="sheet-note top">${clip(it.summary, 40)} · <b>${pct}%</b>${by ? ` por ${whoTxt(by)}` : ""}${pts ? html` · <b>+${pts}${by === ALL ? " cada" : ""}</b>` : nothing}</p>
        <div class="sheet-actions part-ask">
          <button class="btn outline" @click=${() => go(() => this._markPart(it, frac, by))}>${icon("calendar-clock")}O resto amanhã</button>
          <button class="btn primary" @click=${() => go(() => this._finishPart(it, frac, by))}>${icon("circle-check")}Concluir com ${pct}%</button>
        </div>`;
    }

    /** O aviso do Feito: o «Foi…» e o Desfazer vão com a chave da resposta (a tela podia estar com o dia de antes). */
    _doneToastMsg(it, kind, who, points, r) {
      const key = (r && r.key) || it.key;
      this._doneToast(it, who, points, { reassignKey: key, undo: () => this.api.setCheck(key, false, kind).catch((err) => this._showToast(err.message)) });
    }

    /** Concluir com uma parte: done now, with only that part of the points; no rest for the next day. */
    _finishPart(it, frac, by = null) {
      this._part = 1;
      if (this._view().name === "now") this._choresHold = true;
      const points = it.points > 0 ? Math.round(it.points * frac) : 0;
      return this._withWho(points, it.summary, async (who) => {
        if (this._sheet === "who") await this._closeSheet();
        try {
          const r = await this.api.setCheck(it.key, true, "rotina", who, frac);
          if (r && r.ja) return this._alreadyDone(it, r.by);
          this._haptic("success");
          this._doneToastMsg(it, "rotina", who, points, r);
        } catch (err) {
          this._showToast(failedMsg("Não consegui marcar", err));
        }
      }, by);
    }

    /** Chore (or repeating maintenance) done; `by`: the person chosen on the sheet. */
    _markDone(it, kind, by = null) {
      // Feito em parte: 25, 50 or 75% chosen above the routines; First, whether the rest stays for tomorrow or it ends with that part (what is left
      // or less: the rest, all done, nothing to ask)
      if (kind === "rotina" && this._partFrac() < 1) {
        const frac = this._partFrac();
        if (((it.part && it.part.done) || 0) + frac > 0.99) return this._markPart(it, frac, by);
        return this._openSheet("parte", { it, frac, by });
      }
      // the last routine done here: Rotina da casa stays until you leave Agora (then all done = it leaves)
      if (kind === "rotina" && this._view().name === "now") this._choresHold = true;
      // The rest of one done in part gives only what is left, as its line says
      const points = partLeft(it);
      return this._withWho(points, it.summary, async (who) => {
        if (this._sheet === "who") await this._closeSheet();
        try {
          const r = await this.api.setCheck(it.key, true, kind, who);
          if (r && r.ja) return this._alreadyDone(it, r.by);
          this._haptic("success");
          this._doneToastMsg(it, kind, who, points, r);
        } catch (err) {
          this._showToast(failedMsg("Não consegui marcar", err));
        }
      }, by);
    }

    /** Maintenance done: moves to the next date (and the points go to who did it). */
    _maintDone(m, by = null, keepSheet = false) {
      if (this._askKm(m, by)) return; // Antes, quantos quilômetros o carro tem
      return this._withWho(m.points || 0, m.summary, async (who) => {
        if (this._sheet && (!keepSheet || this._sheet === "who")) await this._closeSheet();
        try {
          const r = await this.api.maintDone(m.cal, m.uid, who, ...(m.kmDito != null ? [m.kmDito] : []));
          this._haptic("success");
          const next = r && r.next ? `Próxima em ${dateShort(fromYmd(r.next), new Date(this._now))}` : "";
          if (r && r.key) this._doneToast(m, who, m.points, { reassignKey: r.key });
          else this._showToast(next ? `Feito. ${next}` : "Feito", r && r.undo ? { label: "Desfazer", run: () => this.api.maintUndo(m.cal, m.uid).catch((err) => this._showToast(err.message)) } : null);
        } catch (err) {
          this._showToast(failedMsg("Não consegui", err));
        }
      }, by);
    }

    /** Pular a maintenance: not done this time; it goes to the next one, with no points. */
    async _maintSkip(m) {
      if (this._sheet) await this._closeSheet();
      try {
        const r = await this.api.maintSkip(m.cal, m.uid);
        this._haptic("light");
        const next = r && r.next ? `, próxima em ${dateShort(fromYmd(r.next), new Date(this._now))}` : "";
        const undo = r && r.undo ? () => this.api.maintUndo(m.cal, m.uid) : r && r.key ? () => this.api.setCheck(r.key, false, "manutencao") : null;
        this._showToast(`${clip(m.summary, 24)}: pulada${next}`, undo ? { label: "Desfazer", run: () => undo().catch((err) => this._showToast(err.message)) } : null);
      } catch (err) {
        this._showToast(failedMsg("Não consegui", err));
      }
    }

    /** Event sheet with Marcar por outras pessoas: one button per person instead of Feito. */
    _renderWhoButtons(points, go) {
      const s = this._score() || { participants: [] };
      return html`<div class="field who-act">
        <span class="flabel">Quem fez?${points > 0 ? html` <b>+${points}</b>` : nothing}</span>
        <div class="who-grid inline">
          ${s.participants.map(
            (p) => html`<button class="who-btn" style=${colorVars(this._pColor(p), this._dark)} @click=${() => go(p)}><span class="avatar">${initial(p)}</span><b>${p}</b></button>`,
          )}
          ${s.participants.length > 1 ? html`<button class="who-btn everyone" @click=${() => go(ALL)} aria-label="Todos fizeram${points > 0 ? `: +${points} para cada um` : ""}"><span class="avatar">${icon("users")}</span><b>Todos</b></button>` : nothing}
        </div>
      </div>`;
    }

    _renderWhoSheet() {
      const f = this._form;
      const s = this._score() || { participants: [] };
      // A demérito (the search of the Tela cheia) asks who it was, with the points it takes, and no «Ninguém»
      const dm = !!f.demerito;
      return html`${this._sheetHead(dm ? "Quem foi?" : "Quem fez?")}
        <p class="sheet-note top">${clip(f.title || "", 40)}${f.points ? html` · <b>${dm ? "−" : "+"}${f.points} pontos</b>` : nothing}</p>
        <div class="who-grid">
          ${s.participants.map(
            (p) => html`<button class="who-btn" style=${colorVars(this._pColor(p), this._dark)} @click=${() => f.run(p)}>
              <span class="avatar xl">${initial(p)}</span><b>${p}</b>
            </button>`,
          )}
          ${s.participants.length > 1 ? html`<button class="who-btn everyone" @click=${() => f.run(ALL)} aria-label="${dm ? `Foram todos: −${f.points} para cada um` : `Todos fizeram${f.points ? `: +${f.points} para cada um` : ""}`}"><span class="avatar xl">${icon("users")}</span><b>Todos</b></button>` : nothing}
        </div>
        ${dm ? nothing : html`<button class="btn outline" style="width:100%" @click=${() => f.run("")}>${icon("x")}Ninguém do placar (sem pontos)</button>`}`;
    }
  };
