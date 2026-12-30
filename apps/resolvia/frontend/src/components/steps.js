// Os passos dentro da tarefa. Em Editar item e no Novo item, o campo Passos: uma linha para cada um, ou a lista colada de uma vez. Na lista, a
// tarefa diz «3 de 7», e o toque nela abre a janela Passos, para riscar um por um. O servidor guarda pelo nome da tarefa (data/store.js); o Home
// Assistant e a Alexa mostram só a tarefa. A que se repete volta com eles por fazer. Mixed into <resolvia-panel>.
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { isDone, keyOf, failedMsg, didNotSave } from "../helpers/util.js";
import { rejectedField } from "../shared/phone-keyboard.js";
import { taskKey } from "../screens/rooms.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS["list-checks"])}</svg>`;

export const MAX_STEPS = 60; // os mesmos do servidor (data/store.js)
const MAX_STEP = 200;
const BRAND = /^\s*(?:(?:[-*•–·]|\d{1,3}[.)])\s+)?(?:\[( |x|X|✓|✔)\]|([☐☑✅✔]))?\s*/u;

/** Um texto colado, uma linha por passo, sem o tracinho, o número e a caixinha da frente (a marcada fica feita). */
export function readList(text) {
  return stepsOk(
    String(text || "").split(/\r?\n/).map((l) => {
      const [everything, inside, release] = BRAND.exec(l);
      return { t: l.slice(everything.length), f: /[xX✓✔]/.test(inside || "") || /[☑✅✔]/u.test(release || "") };
    }),
  );
}

/** Como o servidor guarda: sem os vazios nem os repetidos, no máximo 60. */
export function stepsOk(itemList) {
  const seenItems = new Set();
  const out = [];
  for (const p of itemList || []) {
    const t = String(p.t || "").replace(/\s+/g, " ").trim().slice(0, MAX_STEP);
    const k = taskKey(t);
    if (!k || seenItems.has(k) || out.length >= MAX_STEPS) continue;
    seenItems.add(k);
    out.push({ t, f: p.f === true });
  }
  return out;
}

/**
 * Os passos ao salvar, com o que outro aparelho mudou enquanto a janela estava aberta: o que ele riscou, pôs ou tirou vale,
 * menos no passo em que a pessoa daqui também mexeu. antes: como estavam ao abrir; meus: os da janela; agora: os do servidor.
 */
export function mergeSteps(before, mineList, now) {
  const by = (l) => new Map(l.map((p) => [taskKey(p.t), p]));
  const [a, m, g] = [by(before), by(mineList), by(now)];
  const out = [];
  for (const [k, p] of m) {
    const was = a.get(k);
    const la = g.get(k);
    if (was && !la && was.f === p.f) continue; // saiu lá, e daqui ninguém mexeu nele
    out.push({ t: p.t, f: was && la && was.f === p.f ? la.f : p.f });
  }
  for (const [k, p] of g) if (!a.has(k) && !m.has(k)) out.push(p);
  return stepsOk(out);
}

/** «3 de 7» */
export const howManySteps = (itemList) => `${itemList.filter((p) => p.f).length} de ${itemList.length}`;

export const StepsMixin = (Base) =>
  class extends Base {
    async _loadSteps() {
      if (!this.hass || !this.hass.resolvia) return;
      try {
        this._passos = (await this.hass.callWS({ type: "resolvia/passos/get" })).passos || {};
      } catch {
        this._passos = this._passos || {};
      }
      this.requestUpdate();
    }

    _stepsOf(listId, summary) {
      const map = this._passos && this._passos[listId];
      return stepsOk(map && map[taskKey(summary)]);
    }

    /** Põe os passos de uma tarefa ([] tira); `previous`: o nome de antes. */
    async _setTaskSteps(listId, summary, steps, previous = null) {
      if (!this.hass || !this.hass.resolvia) return;
      try {
        this._passos = (await this.hass.callWS({ type: "resolvia/passos/set", entity_id: listId, summary, passos: stepsOk(steps), ...(previous != null ? { previous_summary: previous } : {}) })).passos || {};
        this.requestUpdate();
      } catch (err) {
        didNotSave(this, err, "os passos", failedMsg("Não consegui guardar os passos.", err));
      }
    }

    async _saveTaskSteps(listId, summary, g, previous = null) {
      const now = stepsOk(g.passos);
      const before = stepsOk(g.passosOrig);
      if (JSON.stringify(now) !== JSON.stringify(before) || (previous && before.length)) await this._setTaskSteps(listId, summary, now, previous);
    }

    /** A etiqueta «3 de 7» da linha. */
    _renderStepsTag(listId, item) {
      const p = this._stepsOf(listId, item.summary);
      return p.length ? html`<span class="tag passos">${icon("list-checks")}${howManySteps(p)}</span>` : nothing;
    }

    // ------------------------------------------------------------ a janela Passos, no toque da tarefa

    /** O toque numa tarefa com passos abre a janela deles; nas outras (e na concluída), o Editar item. */
    _openTask(l, item) {
      if (isDone(item) || this._mirrored(l.id, item.uid) || !this._stepsOf(l.id, item.summary).length) return this._openEdit(l, item);
      this._openSheet("passos", { listId: l.id, key: keyOf(item), nome: item.summary });
      this._loadSteps(); // outro aparelho pode ter riscado algum
    }

    _renderSteps() {
      const f = this._form;
      const l = this._list(f.listId);
      const item = l && (l.items || []).find((x) => keyOf(x) === f.key);
      const name = item ? item.summary : f.nome;
      const steps = this._stepsOf(f.listId, name);
      return html`
        <div class="sheet-head">
          <h3 class="display">${icon("list-checks", "sh-ic")}Passos</h3>
          <button class="icon-btn" tabindex="-1" @click=${() => this._requestClose()} aria-label="Fechar">${icon("x")}</button>
        </div>
        <p class="confirm-text">${name}</p>
        <p class="passos-n">${steps.length ? howManySteps(steps) : "Nenhum passo."}</p>
        ${this._renderHow(this._stored("folhas", f.listId, name), "btn outline como-btn")}
        <div class="passos-lista">
          ${steps.map(
            (p) => html`<button type="button" class="passo-l ${p.f ? "feito" : ""}" role="checkbox" aria-checked=${p.f ? "true" : "false"} @click=${() => this._markStep(l, name, p)}>
              <span class="sel-mark ${p.f ? "on" : ""}" aria-hidden="true">${icon("check")}</span><span>${p.t}</span>
            </button>`,
          )}
        </div>
        ${item
          ? html`<div class="sheet-actions">
              <button type="button" class="btn outline" @click=${() => this._openEdit(l, item)}>${icon("pencil")}Editar item</button>
              <button type="button" class="btn primary" @click=${() => this._completeFromSteps(l, item)}>${icon("check")}Concluir</button>
            </div>`
          : nothing}
      `;
    }

    /** Risca (ou volta) já na tela; sem dar certo, fica como estava, com o motivo. */
    async _markStep(l, name, p) {
      const k = taskKey(name);
      const put = (f) => {
        const itemList = this._stepsOf(l.id, name).map((x) => (taskKey(x.t) === taskKey(p.t) ? { ...x, f } : x));
        this._passos = { ...this._passos, [l.id]: { ...((this._passos || {})[l.id] || {}), [k]: itemList } };
        this.requestUpdate();
      };
      this._haptic(p.f ? "light" : "success");
      put(!p.f);
      try {
        this._passos = (await this.hass.callWS({ type: "resolvia/passos/marcar", entity_id: l.id, summary: name, passo: p.t, feito: !p.f })).passos || {};
        this.requestUpdate();
      } catch (err) {
        put(p.f);
        this._showToast(failedMsg("Não consegui marcar o passo.", err));
        if (err && err.code === "gone") this._loadSteps();
      }
    }

    async _completeFromSteps(l, item) {
      this._closeSheet();
      await new Promise((r) => setTimeout(r, 60)); // o Voltar da janela sai do histórico antes de outra abrir (Quem fez?)
      this._toggle(l, item);
    }

    // ------------------------------------------------------------ o campo, no Editar item e no Novo item

    _renderStepsField(f) {
      const ps = f.passos || [];
      const change = (i, x) => this._setForm({ passos: ps.map((p, j) => (j === i ? { ...p, ...x } : p)) });
      const fullItems = stepsOk(ps);
      const summary = !fullItems.length ? "Nenhum" : f.mode === "add" ? String(fullItems.length) : howManySteps(fullItems);
      return html`<div class="field passos-campo">
        <span class="flabel">${icon("list-checks", "lbl-ic")}Passos<span class="fl-val">· ${summary}</span></span>
        <div class="passos-linhas ${ps.length ? "imp-list" : ""}">
          ${ps.map(
            (p, i) => html`<div class="imp-row ${p.f ? "off" : ""}">
              ${f.mode === "add"
                ? nothing
                : html`<button type="button" class="check ${p.f ? "on" : ""}" role="checkbox" aria-checked=${p.f ? "true" : "false"} aria-label="Feito: ${p.t || "novo passo"}" @click=${() => change(i, { f: !p.f })}>${icon("check")}</button>`}
              <textarea class="imp-text" rows="1" data-size="off" maxlength="200" .value=${p.t} placeholder="Escreva o passo ou cole a lista" aria-label="Passo ${i + 1}"
                @keydown=${(e) => this._stepKey(e, i)} @paste=${(e) => this._pastesSteps(e, i)} @input=${(e) => change(i, { t: e.target.value })}></textarea>
              <button type="button" class="icon-btn mini" aria-label="Tirar o passo" @click=${() => this._setForm({ passos: ps.filter((_, j) => j !== i) })}>${icon("x")}</button>
            </div>`,
          )}
          ${ps.length < MAX_STEPS ? html`<button type="button" class="pick ghost add-row" @click=${() => this._newStep(ps.length)}>${icon("plus")}<span>Adicionar passo</span></button>` : nothing}
        </div>
      </div>`;
    }

    /** Uma linha vazia na posição i. teclado: a pessoa está escrevendo (o Enter), e o campo novo fica com o foco também no celular. */
    _newStep(i, keyboard = false) {
      const ps = this._form.passos || [];
      const blank = ps.findIndex((p) => !p.t.trim());
      if (blank < 0) this._setForm({ passos: [...ps.slice(0, i), { t: "", f: false }, ...ps.slice(i)] });
      this._focusStep(blank < 0 ? i : blank, keyboard);
    }

    async _focusStep(i, keyboard) {
      await this.updateComplete;
      const field = this.renderRoot && this.renderRoot.querySelectorAll(".passos-campo .imp-text")[i];
      if (field && keyboard) field.focus();
      else rejectedField(field); // no computador, o foco; no celular, só a rolagem até ela
    }

    /** O Enter põe a linha seguinte; o Backspace numa linha vazia tira ela. */
    _stepKey(e, i) {
      if (e.isComposing || e.keyCode === 229) return;
      const ps = this._form.passos || [];
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        if (ps[i] && ps[i].t.trim() && ps.length < MAX_STEPS) this._newStep(i + 1, true);
      } else if (e.key === "Backspace" && ps[i] && !ps[i].t && i > 0) {
        e.preventDefault();
        this._setForm({ passos: ps.filter((_, j) => j !== i) });
        this._focusStep(i - 1, true);
      }
    }

    /** Uma lista colada vira uma linha para cada passo; uma linha só entra no texto, como sempre. */
    _pastesSteps(e, i) {
      const text = (e.clipboardData && e.clipboardData.getData("text")) || "";
      if (!/\n/.test(text.trim())) return;
      e.preventDefault();
      const ps = this._form.passos || [];
      const [before, after] = [ps.slice(0, i), ps.slice(i + 1)];
      if (ps[i] && ps[i].t.trim()) before.push(ps[i]);
      this._setForm({ passos: stepsOk([...before, ...readList(text), ...after]) });
    }
  };
