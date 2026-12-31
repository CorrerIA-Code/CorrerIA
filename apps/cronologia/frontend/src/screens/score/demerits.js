// Deméritos e pontos extras: a lista, a janela e o que tira ou dá pontos. Mixed into <cronologia-app>.
import { html, nothing, repeat } from "../../../vendor/lit-all.min.js";
import { plural, clip, numberOnly } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { personColor } from "../family/calendar-owners.js";
import { oneLine, initial, ALL, IN } from "./terms.js";

// Starting points for the list of deméritos (tap to add).
const DEMERIT_IDEAS = [
  ["Toalha molhada na cama", 5],
  ["Louça suja na pia", 5],
  ["Roupa no chão", 3],
  ["Luz acesa sem ninguém", 2],
];
const DEMERIT_PICKS = [2, 3, 5, 10, 20];
const DOUBLE_TAP_MS = 700;
// the Extrato closed shows only the newest lines
const newId = () => Math.random().toString(36).slice(2, 10).padEnd(8, "0");

export const DemeritsMixin = (Base) =>
  class extends Base {
    // ------------------------------------------------------------ deméritos

    _demerits() {
      return this._app("demerits", null) || [];
    }

    _saveDemerits(list) {
      return this._saveAppPrefs({ demerits: list.length ? list : null });
    }

    async _addDemerit(title, points) {
      if ((await this._saveDemerits([...this._demerits(), { id: newId(), title, points }])) === false) return;
      this._haptic("light");
      this._showToast(`Demérito criado: ${clip(title, 28)} · −${points}`);
    }

    /** Tapping someone on a demérito: takes the points, with Desfazer. */
    async _markDemerit(d, who) {
      // Os dois toques seguidos tiravam os pontos duas vezes, e o Desfazer só devolvia uma: vale um, até a resposta e o tempo de um toque duplo
      const taps = this._demeritTaps || (this._demeritTaps = new Map());
      const [mark, at] = [`${d.id}|${who}`, Date.now()];
      if (at < taps.get(mark)) return;
      taps.set(mark, Infinity);
      try {
        const r = await this.api.scoreDemerit(d.id, who);
        this._haptic("warning");
        this._showToast(`−${d.points}${who === ALL ? " cada, para todos" : ` para ${who}`}: ${clip(d.title, 24)}`, {
          label: "Desfazer",
          run: () => this.api.scoreRemove(r.key).catch((err) => this._showToast(err.message)),
        });
      } catch (err) {
        this._showToast(err.message);
      } finally {
        taps.set(mark, at + DOUBLE_TAP_MS);
      }
    }

    _openDemeritForm(d = null) {
      this._openSheet("demerit", d ? { id: d.id, title: d.title, points: d.points, mode: "edit" } : { id: null, title: "", points: 5, mode: "add" });
    }

    async _saveDemeritForm(other = false) {
      const f = this._form;
      const title = (f.title || "").trim();
      const points = Math.round(Math.abs(Number(f.points) || 0));
      if (!title || points < 1 || f.busy) return; // busy: o segundo toque, antes de gravar
      const list = this._demerits();
      const next = f.id ? list.map((x) => (x.id === f.id ? { ...x, title, points } : x)) : [...list, { id: newId(), title, points }];
      // Grava antes de fechar ou de limpar: se não deu, o aviso e a janela com o que foi escrito
      const here = this._ofThisWindow({ busy: true });
      if ((await this._saveDemerits(next)) === false) return void (here() && this._setForm({ busy: false }));
      if (other && !f.id && here()) {
        // A janela fica, limpa, com os mesmos pontos
        return this._openOther(() => this._openSheet("demerit", { id: null, title: "", points, mode: "add" }));
      }
      if (this._dialog) {
        // Na janela do CorrerIA, avisa salvo (ele fecha a moldura)
        this._janelaSalvo = true;
        return this._closeSheet(here);
      }
      await this._closeSheet(here);
      this._showToast(f.id ? "Demérito salvo" : `Demérito criado: ${clip(title, 28)} · −${points}`);
    }

    _deleteDemerit() {
      const f = this._form;
      this._openSheet("confirm", {
        title: "Apagar este demérito?",
        text: `“${clip(f.title || "", 40)}” sai da lista. Os pontos já descontados continuam no placar. Para devolver, tire cada um do placar no Extrato.`,
        label: "Apagar",
        danger: true,
        run: async () => {
          const here = this._ofThisWindow({ andando: "Apagando…" });
          if ((await this._saveDemerits(this._demerits().filter((x) => x.id !== f.id))) === false) return void (here() && this._setForm({ andando: "" }));
          await this._closeSheet(here);
          this._showToast("Demérito apagado");
        },
      });
    }

    /** Recompensas › Deméritos: only the existing ones, to mark who did it (the list is set up in Mais › Placar). */
    _renderDemerits(s) {
      const list = this._demerits();
      if (!list.length) return nothing;
      // how many times each one was marked this period, by person
      const marks = (d) => {
        const by = {};
        for (const e of s.entries) if (e.kind === "demerito" && String(e.key).startsWith(`demerito|${d.id}|`)) by[e.who] = (by[e.who] || 0) + 1;
        return Object.entries(by).map(([w, n]) => `${w} ${n}×`).join(" · ");
      };
      const total = s.entries.filter((e) => e.kind === "demerito").length;
      // Modo férias: paused, like the routines (the server refuses them too)
      if (this._awayNow && this._awayNow())
        return html`<div class="panel chores demerits paused" id="demeritos">
          ${this._panelHead("thumbs-down", "late", "Deméritos", total ? `${plural(total, "vez", "vezes")} ${IN[s.period]}` : "tiram pontos")}
          <p class="dm-lead dm-away">${icon("plane")}<span>Pausados nas férias.</span></p>
        </div>`;
      return html`<div class="panel chores demerits" id="demeritos" data-results>
        ${this._panelHead("thumbs-down", "late", "Deméritos", total ? `${plural(total, "vez", "vezes")} ${IN[s.period]}` : "tiram pontos")}
        <p class="dm-lead">Toque em quem foi para descontar.</p>
        ${repeat(
          list,
          (d) => d.id,
          (d) => {
            const m = marks(d);
            // Os botões redondos do _renderQuickWho, à direita do nome, e os pontos na linha de baixo, como no Para pontuar hoje
            return html`<div class="demerit" data-resultado>
              <div class="dm-top">
                <div class="dm-tx"><b>${d.title}</b><small><span class="pts-inline neg">−${d.points}</span>${m ? ` · ${m} ${IN[s.period]}` : ""}</small></div>
                ${this._renderQuickWho(d.title, d.points, (p) => this._markDemerit(d, p), true)}
              </div>
            </div>`;
          },
        )}
      </div>`;
    }

    /** Mais › Placar › Deméritos: create, change and delete. */
    _renderDemeritsSettings() {
      const list = this._demerits();
      // O Novo demérito como o Novo remédio de Mais › Rotinas (.cat-new: na largura do cartão no celular; no computador, 280 px à direita). O
      // Procurar saiu daqui e foi para o alto da tela (_renderMoreRewards, a chave "rec"); procurando, o cartão sem nada que case some. O + da barra
      // (e o Adicionar do alto no computador, o F2) cria o demérito nesta tela (o _addHere); o Novo demérito do fim, só com a lista vazia.
      const sights = list.filter((d) => this._matches("rec", d.title));
      if (this._searching("rec") && !sights.length) return nothing;
      return html`<div class="panel chores demerits-set" id="demeritos-ajustes" data-results>
        ${this._secHead("thumbs-down", "Deméritos", "O que tira pontos de quem fizer.")}
        ${list.length
          ? repeat(
              sights,
              (d) => d.id,
              (d) => html`<button class="demerit dm-edit" data-resultado @click=${() => this._openDemeritForm(d)}>
                <span class="dm-tx dm-name">${d.title}</span>
                <span class="pts neg">−${d.points}</span>
                ${icon("chevron-right")}
              </button>`,
            )
          : html`<div class="chip-row dm-ideas">${DEMERIT_IDEAS.map(([t, n]) => html`<button class="pick" @click=${() => this._addDemerit(t, n)}>${icon("plus")}<span>${t} −${n}</span></button>`)}</div>`}
        ${list.length
          ? nothing
          : html`<div class="cat-new">
              <button class="btn new-button" @click=${() => this._openDemeritForm()}>${icon("plus")}Novo demérito</button>
            </div>`}
      </div>`;
    }

    _renderDemeritSheet() {
      const f = this._form;
      const n = Number(f.points) || 0;
      const custom = f.custom || (n > 0 && !DEMERIT_PICKS.includes(n));
      return html`${this._sheetHead(f.mode === "edit" ? "Editar demérito" : "Novo demérito")}
        <label class="field" data-sem-dobrar>
          <span class="flabel">O que foi</span>
          <textarea class="grow" rows="1" aria-required="true" .value=${f.title || ""} placeholder="Ex.: Toalha molhada na cama" maxlength="200" @keydown=${oneLine} @input=${(e) => this._setForm({ title: e.target.value })}></textarea>
        </label>
        <div class="field">
          <span class="flabel">Quantos pontos tira</span>
          <div class="chip-row c4">
            ${DEMERIT_PICKS.map((v) => html`<button class="pick ${n === v && !custom ? "on" : ""}" @click=${() => this._setForm({ points: v, custom: false })}>${icon("thumbs-down")}<span>−${v}</span></button>`)}
            <button class="pick ${custom ? "on" : ""}" @click=${() => this._setForm({ custom: true })}>${icon("pencil")}<span>Outro</span></button>
          </div>
          ${custom
            ? html`<div class="time-row"><input type="text" inputmode="numeric" maxlength="6" class="num" .value=${String(n || "")} @input=${(e) => this._setForm({ points: Math.max(0, Math.min(1000, parseInt(numberOnly(e), 10) || 0)) })} /><span class="tl">pontos</span></div>`
            : nothing}
        </div>
        <div class="sheet-actions">
          ${f.mode === "edit" ? html`<button class="btn danger" @click=${() => this._deleteDemerit()} aria-label="Apagar" title="Apagar">${icon("trash")}</button>` : nothing}
          ${f.mode === "edit" ? nothing : html`<button class="btn outline other" ?disabled=${!(f.title || "").trim() || !(n > 0)} @click=${() => this._saveDemeritForm(true)}>${icon("plus")}Adicionar e abrir outro</button>`}
          <button class="btn primary" ?disabled=${!(f.title || "").trim() || !(n > 0)} @click=${() => this._saveDemeritForm()}>${icon(f.mode === "edit" ? "check" : "plus")}${f.mode === "edit" ? "Salvar" : "Adicionar"}</button>
        </div>`;
    }

    /** Recompensas › Pontos: a wrong score comes off the placar (what was done stays done). */
    async _removePoints(e) {
      try {
        await this.api.scoreRemove(e.key);
        const undo = () => this.api.scoreRestore(e.key).catch((err) => this._showToast(err.message));
        this._showToast(`${clip(e.title, 26)}: tirado do placar`, { label: "Desfazer", run: undo });
      } catch (err) {
        this._showToast(err.message);
      }
    }

    _renderExtraSheet() {
      const f = this._form;
      const s = this._score() || { participants: [] };
      const other = !!f.custom || ![5, 10, 20, 30, 50].includes(Number(f.points));
      return html`${this._sheetHead("Pontos avulsos")}
        <p class="sheet-note top">Para o que não está na agenda.</p>
        <label class="field" data-sem-dobrar><span class="flabel">O que foi feito</span><textarea class="grow" rows="1" id="ex-title" aria-required="true" .value=${f.title} placeholder="Ex.: Lavou o carro" maxlength="200" @keydown=${oneLine} @input=${(e) => this._setForm({ title: e.target.value })}></textarea></label>
        <div class="field"><span class="flabel">Quem fez</span>
          <div class="chip-row">${s.participants.map((p) => html`<button class="pick person list ${f.who === p ? "on" : ""}" style=${personColor(this, p)} @click=${() => this._setForm({ who: p })}><span class="avatar sm">${initial(p)}</span><span>${p}</span></button>`)}${
            // Cada pessoa do placar ganha os pontos
            s.participants.length > 1 ? html`<button class="pick person everyone ${f.who === ALL ? "on" : ""}" @click=${() => this._setForm({ who: ALL })}><span class="avatar sm">${icon("users")}</span><span>Todos</span></button>` : nothing
          }</div>
        </div>
        <div class="field"><span class="flabel">Pontos</span>
          <div class="chip-row c3">
            ${[5, 10, 20, 30, 50].map((n) => html`<button class="pick ${Number(f.points) === n && !other ? "on" : ""}" @click=${() => this._setForm({ points: n, custom: false })}>${icon("trophy")}<span>+${n}</span></button>`)}
            <button class="pick ${other ? "on" : ""}" @click=${() => this._setForm({ custom: true })}>${icon("pencil")}<span>Outro</span></button>
          </div>
          ${other ? html`<div class="time-row"><input type="text" inputmode="numeric" maxlength="6" class="num-input" .value=${String(f.points)} aria-label="Outro valor" @input=${(e) => this._setForm({ points: numberOnly(e, true), custom: true })} /><span class="tl">pontos</span></div>` : nothing}
        </div>
        <div class="sheet-actions">
          <button class="btn primary" ?disabled=${!!f.busy || !f.who || !(f.title || "").trim() || !Number(f.points)} @click=${() => this._saveExtra()}>${icon("trophy")}Dar ${Number(f.points) || 0} pontos${f.who === ALL ? " a cada um" : ""}</button>
        </div>`;
    }

    async _saveExtra() {
      const f = this._form;
      if (f.busy) return; // o segundo toque daria os pontos duas vezes
      const here = this._ofThisWindow({ busy: true });
      try {
        await this.api.scoreExtra(f.who, Number(f.points), f.title.trim());
        this._haptic("success");
        await this._closeSheet(here);
        this._showToast(f.who === ALL ? `+${f.points} para cada um` : `+${f.points} para ${f.who}`);
      } catch (err) {
        if (here()) this._setForm({ busy: false });
        this._showToast(err.message);
      }
    }
  };
