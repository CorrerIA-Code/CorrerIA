// Tarefas › Selecionar › Dividir reparte as tarefas marcadas entre quem está em casa, por quantidade, pelos pontos ou pelo tempo. Mostra a parte de
// cada um antes de valer; o toque numa tarefa passa para outra pessoa ou diz que alguém não faz aquilo (o app lembra). Cada um recebe a sua parte no
// celular. A conta é a do services/split-tasks.js, a mesma do CorrerIA, e o servidor guarda pelo nome da tarefa (services/per-task.js: quem e
// nao_faz). Desligado de início (Opções › Quem faz). Mixed into <resolvia-panel>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { fold, isDone, failedMsg, didNotSave, plural } from "../helpers/util.js";
import { timeTxt } from "../screens/now-extras.js";
import { loads, divide, passesOn } from "../../../rootfs/app/services/split-tasks.js";
import { taskKey } from "../../../rootfs/app/helpers/task-key.js";
import { icon } from "../helpers/icon.js";

const E = new Intl.ListFormat("pt-BR", { style: "long", type: "conjunction" });

export const SplitMixin = (Base) =>
  class extends Base {
    _splitOn() {
      return this._app("dividir_on", false) === true;
    }

    _renderSplitOption(sw) {
      return html`<div class="row switch-row">
        <div class="grow"><div class="label">${icon("users", "lbl-ic")}Dividir as tarefas</div><div class="hint" style="white-space:normal">Selecione as tarefas em Tarefas, e o ResolvIA reparte entre quem está em casa.</div></div>
        ${sw(this._splitOn(), "Dividir as tarefas", (e) => this._saveAppPrefs({ dividir_on: e.target.checked ? true : null }))}
      </div>`;
    }

    // ------------------------------------------------------------ de quem é cada tarefa

    /** A pessoa que ficou com a tarefa na divisão, ou "". */
    _taskOwner(listId, summary) {
      return this._stored("quem", listId, summary) || "";
    }

    /** De quem é, para os filtros: a pessoa da tarefa; sem ela, a da lista ("": de todos). */
    _whose(l, i) {
      return (this._splitOn() && this._taskOwner(l.id, i.summary)) || l.owner || "";
    }

    /** O De quem é dos Filtros e do Agrupar por: com as listas de cada um ou com alguma tarefa dividida. */
    _byPerson() {
      return this._ownersOn() || (this._splitOn() && Object.keys((this._daTarefa || {}).quem || {}).length > 0);
    }

    _renderOwnerTag(listId, item) {
      const n = this._splitOn() && !isDone(item) ? this._taskOwner(listId, item.summary) : "";
      const color = n && this._personColor(n);
      return n ? html`<span class="tag owner ${color ? "list" : ""}" style=${color}>${icon("user-round")}${n}</span>` : nothing;
    }

    async _saveTaskOwner(listId, summary, g, previous = null) {
      const now = g.dono || null;
      const before = g.donoOrig || null;
      if (now === before && !(previous && before)) return;
      await this._storesInTasks("quem", [{ entity_id: listId, summary, valor: now, ...(previous != null ? { previous_summary: previous } : {}) }], "de quem é");
    }

    /** Quem não faz a tarefa (o _doesNotDo) acompanha o nome novo e a outra lista, e volta com o Desfazer. */
    async _saveTaskNot(listId, summary, g, previous = null) {
      const now = g.nao || [];
      const before = g.naoOrig || [];
      if (JSON.stringify(now) === JSON.stringify(before) && !(previous && before.length)) return;
      await this._storesInTasks("nao_faz", [{ entity_id: listId, summary, valor: now, ...(previous != null ? { previous_summary: previous } : {}) }], "quem não faz");
    }

    /** O campo do Editar tarefa e da Nova tarefa. */
    _renderOwnerField(f) {
      if (!this._splitOn() || f.mirrored) return nothing;
      if (this._people === undefined) this._loadPeople();
      const names = [...(this._people || [])];
      if (f.dono && !names.some((n) => fold(n) === fold(f.dono))) names.push(f.dono);
      if (!names.length) return nothing;
      return html`<div class="field" data-vazio="Todos">
        <span class="flabel">${icon("user-round", "lbl-ic")}De quem é</span>
        <div class="chip-row grid" role="radiogroup" aria-label="De quem é">
          ${["", ...names].map((n) => this._personPick(n, n ? fold(f.dono || "") === fold(n) : !f.dono, () => this._setForm({ dono: n || null })))}
        </div>
      </div>`;
    }

    /** O botão de uma pessoa, na cor dela (a do CronologIA). */
    _personPick(n, on, run, role = "radio", more = nothing) {
      const color = n ? this._personColor(n) : "";
      return html`<button class="pick ${color ? "list" : ""} ${on ? "on" : ""}" style=${color} role=${role} aria-checked=${on ? "true" : "false"} @click=${run}>${color ? html`<span class="dot"></span>` : icon(n ? "user-round" : "users")}<span>${n || "Todos"}${more}</span></button>`;
    }

    // ------------------------------------------------------------ a janela

    _renderSelSplit() {
      if (!this._splitOn()) return nothing;
      return html`<button class="btn outline" ?disabled=${!!this._dividirAbre || this._bulkRows().length < 2} @click=${() => this._openSplit()}>${icon("users")}Dividir</button>`;
    }

    async _openSplit() {
      if (this._dividirAbre) return;
      this._dividirAbre = true;
      this.requestUpdate();
      let peopleList = null;
      try {
        peopleList = await this.hass.callWS({ type: "resolvia/dividir/pessoas" });
      } catch (err) {
        this._showToast(failedMsg("Não consegui ver as pessoas da casa.", err));
      }
      this._dividirAbre = false;
      this.requestUpdate();
      const rows = new Map(); // dois itens com o mesmo nome na lista dividem o que o app guarda: uma linha só
      for (const { l, i } of this._bulkRows()) {
        const k = `${l.id}|${taskKey(i.summary)}`;
        if (!rows.has(k)) rows.set(k, { k, id: l.id, lista: l.name, nome: i.summary });
      }
      if (!peopleList || rows.size < 2) return;
      const atHome = peopleList.filter((p) => p.home === true);
      const who = (atHome.length > 1 ? atHome : peopleList.filter((p) => p.home !== false).length > 1 ? peopleList.filter((p) => p.home !== false) : peopleList).map((p) => p.name);
      const base = { linhas: [...rows.values()], pessoas: peopleList, quem: who, por: "quantidade", avisar: this._app("dividir_calado", false) !== true };
      this._openSheet("dividir", { ...base, de: this._distributes(base) });
    }

    /** As tarefas da janela com o que pesa: os pontos, o tempo e quem não faz. */
    _splitTasks(f) {
      return f.linhas.map((x) => ({
        k: x.k,
        pontos: this._rawPoints(x.id, x.nome) || 0,
        m: (this._timeRaw(x.id, x.nome) || {}).m || 0,
        nao: this._stored("nao_faz", x.id, x.nome) || [],
      }));
    }

    _distributes(f) {
      return divide(this._splitTasks(f), f.quem, f.por);
    }

    _splitChange(change) {
      this._haptic("light");
      const f = { ...this._form, ...change };
      this._setForm({ ...change, de: this._distributes(f), abertaOpen: "" });
    }

    _splitWho(n) {
      const f = this._form;
      const has = f.quem.includes(n);
      this._splitChange({ quem: f.pessoas.map((p) => p.name).filter((x) => (x === n ? !has : f.quem.includes(x))) });
    }

    /** Pelo tempo: com a IA, o palpite das que não têm; ele chegou, a conta se refaz (se ninguém passou nada de mão). */
    async _splitBy(by) {
      this._splitChange({ por: by });
      if (by !== "tempo") return;
      const missing = this._form.linhas.filter((x) => !this._timeRaw(x.id, x.nome));
      if (!missing.length) return;
      const was = this._form.de;
      await this._guessTimes(missing.map((x) => ({ l: { id: x.id, name: x.lista }, i: { summary: x.nome } })));
      if (this._sheet === "dividir" && this._form.por === "tempo" && this._form.de === was) this._setForm({ de: this._distributes(this._form) });
    }

    /** «Beto não faz isso»: fica guardado, e a tarefa vai para quem tem menos. O mesmo botão tira. */
    async _doesNotDo(x, name) {
      const was = this._stored("nao_faz", x.id, x.nome) || [];
      const has = was.some((n) => fold(n) === fold(name));
      const value = has ? was.filter((n) => fold(n) !== fold(name)) : [...was, name];
      this._haptic("light");
      if (!(await this._storesInTasks("nao_faz", [{ entity_id: x.id, summary: x.nome, valor: value }], "quem não faz")) || this._sheet !== "dividir") return;
      const f = this._form;
      if (has ? !f.de[x.k] : f.de[x.k] === name) this._setForm({ de: passesOn(this._splitTasks(f), f.quem, f.por, f.de, x.k) });
      else this.requestUpdate();
    }

    async _splitSave() {
      const f = this._form;
      if (f.busy) return;
      const items = f.linhas.filter((x) => f.de[x.k]).map((x) => ({ entity_id: x.id, summary: x.nome, quem: f.de[x.k] }));
      const were = items.map((x) => ({ entity_id: x.entity_id, summary: x.summary, valor: this._taskOwner(x.entity_id, x.summary) || null }));
      this._setForm({ busy: true });
      let r;
      try {
        r = await this.hass.callWS({ type: "resolvia/dividir", itens: items, avisar: f.avisar });
      } catch (err) {
        if (this._sheet === "dividir") this._setForm({ busy: false });
        return void didNotSave(this, err, "a divisão", failedMsg("Não consegui dividir.", err));
      }
      this._daTarefa = { ...this._daTarefa, quem: r.quem };
      if (f.avisar !== (this._app("dividir_calado", false) !== true)) this._saveAppPrefs({ dividir_calado: f.avisar ? null : true });
      this._haptic("success");
      this._closeSheet();
      this._searchWho = ""; // em Tarefas, as de todos: a tela abre nas de quem usa, e as dos outros sumiriam agora
      if (this._bsel) this._endBulk();
      else this._endSelect();
      const n = new Set(items.map((x) => x.quem)).size;
      const failed = (r.falhou || []).length ? ` O aviso não chegou a ${E.format(r.falhou)}.` : "";
      this._showToast(`${plural(items.length, "tarefa dividida", "tarefas divididas")} entre ${plural(n, "pessoa", "pessoas")}.${failed}`, {
        label: "Desfazer",
        run: () => this._storesInTasks("quem", were, "de quem é"),
      });
    }

    _renderSplitRow(x, name) {
      const f = this._form;
      const opened = f.abertaOpen === x.k;
      const no = this._stored("nao_faz", x.id, x.nome) || [];
      const doesNotDo = (n) => no.some((y) => fold(y) === fold(n));
      const t = this._timeRaw(x.id, x.nome);
      const pointList = this._rawPoints(x.id, x.nome) || 0;
      const says = [x.lista, f.por === "tempo" && (t ? timeTxt(t.m) : "sem tempo"), f.por === "pontos" && (pointList ? plural(pointList, "ponto", "pontos") : "sem pontos")].filter(Boolean).join(" · ");
      const passes = (n) => this._setForm({ de: { ...f.de, [x.k]: n }, abertaOpen: "" });
      return html`<div class="div-item">
        <button type="button" class="div-line" aria-expanded=${opened ? "true" : "false"} @click=${() => this._setForm({ abertaOpen: opened ? "" : x.k })}>
          <span class="div-name"><b>${x.nome}</b><small>${says}</small></span>${icon("arrow-right-left")}
        </button>
        ${opened
          ? html`<div class="chip-row grid" role="group" aria-label="Passar ${x.nome} para">
              ${f.quem.filter((n) => n !== name && !doesNotDo(n)).map((n) => this._personPick(n, false, () => passes(n)))}
              ${f.quem.filter((n) => n === name || doesNotDo(n)).map((n) => html`<button class="pick ${doesNotDo(n) ? "on" : ""}" aria-pressed=${doesNotDo(n) ? "true" : "false"} @click=${() => this._doesNotDo(x, n)}>${icon("ban")}<span>${n} não faz isso</span></button>`)}
            </div>`
          : nothing}
      </div>`;
    }

    _renderSplitSheet() {
      const f = this._form;
      const n = f.linhas.length;
      const tasks = this._splitTasks(f);
      const workload = loads(tasks, f.quem, f.por, f.de);
      const shapes = [["quantidade", "list-checks", "Quantidade"], ...(this._ptsActive() ? [["pontos", "trophy", "Pontos"]] : []), ...(this._timeOn() ? [["tempo", "hourglass", "Tempo"]] : [])];
      const can = f.quem.length > 1;
      const account = (c) => [plural(c.n, "tarefa", "tarefas"), f.por === "tempo" && c.m > 0 && timeTxt(c.m), f.por === "pontos" && c.pontos > 0 && plural(c.pontos, "ponto", "pontos")].filter(Boolean).join(", ");
      const nobody = f.linhas.filter((x) => !f.de[x.k]);
      const noTel = f.pessoas.filter((p) => !p.phone && workload.get(p.name) && workload.get(p.name).n).map((p) => p.name);
      const part = (name, rows, color, says) => html`<section class="div-part" style=${color}>
        <h4 class="div-who">${color ? html`<span class="dot"></span>` : icon(name === "Ninguém faz" ? "ban" : "user-round")}<span>${name}</span><small>${says}</small></h4>
        ${rows.map((x) => this._renderSplitRow(x, name))}
      </section>`;
      return html`
        <div class="sheet-head">
          <h3 class="display">${icon("users", "sh-ic")}Dividir ${n} tarefas</h3>
          <button class="icon-btn" tabindex="-1" @click=${() => this._requestClose()} aria-label="Fechar">${icon("x")}</button>
        </div>
        <div class="field">
          <span class="flabel">${icon("house", "lbl-ic")}Quem está em casa</span>
          <div class="chip-row grid" role="group" aria-label="Quem está em casa">
            ${f.pessoas.map((p) => this._personPick(p.name, f.quem.includes(p.name), () => this._splitWho(p.name), "checkbox"))}
          </div>
          ${can ? nothing : html`<div class="field-hint">${icon("info")}<span>${f.pessoas.length > 1 ? "Escolha pelo menos duas pessoas." : `${window.appsDoSite.casa().ha ? "O Home Assistant" : "O site"} ${this._ptsActive() ? "e o placar só têm" : "só tem"} uma pessoa.`}</span></div>`}
        </div>
        ${shapes.length > 1
          ? html`<div class="field">
              <span class="flabel">${icon("layers", "lbl-ic")}Dividir por</span>
              <div class="chip-row grid" role="radiogroup" aria-label="Dividir por">
                ${shapes.map(([id, ic, name]) => html`<button class="pick ${f.por === id ? "on" : ""}" role="radio" aria-checked=${f.por === id ? "true" : "false"} @click=${() => this._splitBy(id)}>${icon(ic)}<span>${name}</span></button>`)}
              </div>
              ${f.por === "tempo" && this._tempoPensa ? html`<div class="field-hint" role="status">${icon("loader-circle", "ai-spin")}<span>Vendo quanto tempo leva cada uma…</span></div>` : nothing}
            </div>`
          : nothing}
        ${can
          ? html`${f.quem.map((p) => part(p, f.linhas.filter((x) => f.de[x.k] === p), this._personColor(p), account(workload.get(p))))}
              ${nobody.length ? part("Ninguém faz", nobody, "", plural(nobody.length, "tarefa", "tarefas")) : nothing}
              <div class="row switch-row">
                <div class="grow"><div class="label">${icon("bell", "lbl-ic")}Avisar no celular</div><div class="hint" style="white-space:normal">Cada pessoa recebe a sua parte.${!f.avisar || !noTel.length ? "" : window.appsDoSite.casa().ha ? ` Sem celular no Home Assistant: ${E.format(noTel)}.` : ` Sem celular para ${E.format(noTel)}: ${window.appsDoSite.casa().comoLigar}`}</div></div>
                <label class="switch"><input type="checkbox" switch role="switch" .checked=${f.avisar} @change=${(e) => this._setForm({ avisar: e.target.checked })} aria-label="Avisar no celular" /><span class="track"></span></label>
              </div>`
          : nothing}
        <div class="sheet-actions">
          <button class="btn primary" ?disabled=${!can || !!f.busy || nobody.length === n} @click=${() => this._splitSave()}>${icon(f.busy ? "loader-circle" : "check", f.busy ? "ai-spin" : "")}Dividir</button>
        </div>`;
    }
  };
