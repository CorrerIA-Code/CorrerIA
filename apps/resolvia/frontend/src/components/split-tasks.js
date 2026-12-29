// Tarefas › Selecionar › Dividir reparte as tarefas marcadas entre quem está em casa, por quantidade, pelos pontos ou pelo tempo. Mostra a parte de
// cada um antes de valer; o toque numa tarefa passa para outra pessoa ou diz que alguém não faz aquilo (o app lembra). Cada um recebe a sua parte no
// celular. A conta é a do services/split-tasks.js, a mesma do CorrerIA, e o servidor guarda pelo nome da tarefa (services/per-task.js: quem e
// nao_faz). Desligado de início (Opções › Quem faz). Mixed into <resolvia-panel>.
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { fold, isDone, naoDeu, naoSalvou, plural } from "../helpers/util.js";
import { taskKey } from "../screens/rooms.js";
import { tempoTxt } from "../screens/now-extras.js";
import { cargas, divide, repassa } from "../../../rootfs/app/services/split-tasks.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS["list-checks"])}</svg>`;
const E = new Intl.ListFormat("pt-BR", { style: "long", type: "conjunction" });

export const DividirMixin = (Base) =>
  class extends Base {
    _dividirOn() {
      return this._app("dividir_on", false) === true;
    }

    _renderDividirOption(sw) {
      return html`<div class="row switch-row">
        <div class="grow"><div class="label">${icon("users", "lbl-ic")}Dividir as tarefas</div><div class="hint" style="white-space:normal">Selecione as tarefas em Tarefas, e o ResolvIA reparte entre quem está em casa.</div></div>
        ${sw(this._dividirOn(), "Dividir as tarefas", (e) => this._saveAppPrefs({ dividir_on: e.target.checked ? true : null }))}
      </div>`;
    }

    // ------------------------------------------------------------ de quem é cada tarefa

    /** A pessoa que ficou com a tarefa na divisão, ou "". */
    _donoTarefa(listId, summary) {
      return this._guardado("quem", listId, summary) || "";
    }

    /** De quem é, para os filtros: a pessoa da tarefa; sem ela, a da lista ("": de todos). */
    _deQuem(l, i) {
      return (this._dividirOn() && this._donoTarefa(l.id, i.summary)) || l.owner || "";
    }

    /** O De quem é dos Filtros e do Agrupar por: com as listas de cada um ou com alguma tarefa dividida. */
    _porPessoa() {
      return this._ownersOn() || (this._dividirOn() && Object.keys((this._daTarefa || {}).quem || {}).length > 0);
    }

    _renderDonoTag(listId, item) {
      const n = this._dividirOn() && !isDone(item) ? this._donoTarefa(listId, item.summary) : "";
      const cor = n && this._pessoaCor(n);
      return n ? html`<span class="tag dono ${cor ? "list" : ""}" style=${cor}>${icon("user-round")}${n}</span>` : nothing;
    }

    async _saveTaskDono(listId, summary, g, previous = null) {
      const now = g.dono || null;
      const before = g.donoOrig || null;
      if (now === before && !(previous && before)) return;
      await this._guardaNasTarefas("quem", [{ entity_id: listId, summary, valor: now, ...(previous != null ? { previous_summary: previous } : {}) }], "de quem é");
    }

    /** O campo do Editar item e do Novo item. */
    _renderDonoField(f) {
      if (!this._dividirOn() || f.mirrored) return nothing;
      if (this._people === undefined) this._loadPeople();
      const nomes = [...(this._people || [])];
      if (f.dono && !nomes.some((n) => fold(n) === fold(f.dono))) nomes.push(f.dono);
      if (!nomes.length) return nothing;
      return html`<div class="field" data-vazio="Todos">
        <span class="flabel">${icon("user-round", "lbl-ic")}De quem é</span>
        <div class="chip-row grid" role="radiogroup" aria-label="De quem é">
          ${["", ...nomes].map((n) => this._pessoaPick(n, n ? fold(f.dono || "") === fold(n) : !f.dono, () => this._setForm({ dono: n || null })))}
        </div>
      </div>`;
    }

    /** O botão de uma pessoa, na cor dela (a do CronologIA). */
    _pessoaPick(n, on, run, papel = "radio", mais = nothing) {
      const cor = n ? this._pessoaCor(n) : "";
      return html`<button class="pick ${cor ? "list" : ""} ${on ? "on" : ""}" style=${cor} role=${papel} aria-checked=${on ? "true" : "false"} @click=${run}>${cor ? html`<span class="dot"></span>` : icon(n ? "user-round" : "users")}<span>${n || "Todos"}${mais}</span></button>`;
    }

    // ------------------------------------------------------------ a janela

    _renderSelDividir() {
      if (!this._dividirOn()) return nothing;
      return html`<button class="btn outline" ?disabled=${!!this._dividirAbre || this._bulkRows().length < 2} @click=${() => this._openDividir()}>${icon("users")}Dividir</button>`;
    }

    async _openDividir() {
      if (this._dividirAbre) return;
      this._dividirAbre = true;
      this.requestUpdate();
      let pessoas = null;
      try {
        pessoas = await this.hass.callWS({ type: "resolvia/dividir/pessoas" });
      } catch (err) {
        this._showToast(naoDeu("Não consegui ver as pessoas da casa.", err));
      }
      this._dividirAbre = false;
      this.requestUpdate();
      const linhas = new Map(); // dois itens com o mesmo nome na lista dividem o que o app guarda: uma linha só
      for (const { l, i } of this._bulkRows()) {
        const k = `${l.id}|${taskKey(i.summary)}`;
        if (!linhas.has(k)) linhas.set(k, { k, id: l.id, lista: l.name, nome: i.summary });
      }
      if (!pessoas || linhas.size < 2) return;
      const emCasa = pessoas.filter((p) => p.home === true);
      const quem = (emCasa.length > 1 ? emCasa : pessoas.filter((p) => p.home !== false).length > 1 ? pessoas.filter((p) => p.home !== false) : pessoas).map((p) => p.name);
      const base = { linhas: [...linhas.values()], pessoas, quem, por: "quantidade", avisar: this._app("dividir_calado", false) !== true };
      this._openSheet("dividir", { ...base, de: this._reparte(base) });
    }

    /** As tarefas da janela com o que pesa: os pontos, o tempo e quem não faz. */
    _dividirTarefas(f) {
      return f.linhas.map((x) => ({
        k: x.k,
        pontos: this._rawPoints(x.id, x.nome) || 0,
        m: (this._tempoRaw(x.id, x.nome) || {}).m || 0,
        nao: this._guardado("nao_faz", x.id, x.nome) || [],
      }));
    }

    _reparte(f) {
      return divide(this._dividirTarefas(f), f.quem, f.por);
    }

    _dividirMuda(muda) {
      this._haptic("light");
      const f = { ...this._form, ...muda };
      this._setForm({ ...muda, de: this._reparte(f), abertaOpen: "" });
    }

    _dividirQuem(n) {
      const f = this._form;
      const tem = f.quem.includes(n);
      this._dividirMuda({ quem: f.pessoas.map((p) => p.name).filter((x) => (x === n ? !tem : f.quem.includes(x))) });
    }

    /** Pelo tempo: com a IA, o palpite das que não têm; ele chegou, a conta se refaz (se ninguém passou nada de mão). */
    async _dividirPor(por) {
      this._dividirMuda({ por });
      if (por !== "tempo") return;
      const falta = this._form.linhas.filter((x) => !this._tempoRaw(x.id, x.nome));
      if (!falta.length) return;
      const era = this._form.de;
      await this._palpitaTempos(falta.map((x) => ({ l: { id: x.id, name: x.lista }, i: { summary: x.nome } })));
      if (this._sheet === "dividir" && this._form.por === "tempo" && this._form.de === era) this._setForm({ de: this._reparte(this._form) });
    }

    /** «Beto não faz isso»: fica guardado, e a tarefa vai para quem tem menos. O mesmo botão tira. */
    async _naoFaz(x, nome) {
      const era = this._guardado("nao_faz", x.id, x.nome) || [];
      const tem = era.some((n) => fold(n) === fold(nome));
      const valor = tem ? era.filter((n) => fold(n) !== fold(nome)) : [...era, nome];
      this._haptic("light");
      if (!(await this._guardaNasTarefas("nao_faz", [{ entity_id: x.id, summary: x.nome, valor }], "quem não faz")) || this._sheet !== "dividir") return;
      const f = this._form;
      if (tem ? !f.de[x.k] : f.de[x.k] === nome) this._setForm({ de: repassa(this._dividirTarefas(f), f.quem, f.por, f.de, x.k) });
      else this.requestUpdate();
    }

    async _dividirSalva() {
      const f = this._form;
      if (f.busy) return;
      const itens = f.linhas.filter((x) => f.de[x.k]).map((x) => ({ entity_id: x.id, summary: x.nome, quem: f.de[x.k] }));
      const eram = itens.map((x) => ({ entity_id: x.entity_id, summary: x.summary, valor: this._donoTarefa(x.entity_id, x.summary) || null }));
      this._setForm({ busy: true });
      let r;
      try {
        r = await this.hass.callWS({ type: "resolvia/dividir", itens, avisar: f.avisar });
      } catch (err) {
        if (this._sheet === "dividir") this._setForm({ busy: false });
        return void naoSalvou(this, err, "a divisão", naoDeu("Não consegui dividir.", err));
      }
      this._daTarefa = { ...this._daTarefa, quem: r.quem };
      if (f.avisar !== (this._app("dividir_calado", false) !== true)) this._saveAppPrefs({ dividir_calado: f.avisar ? null : true });
      this._haptic("success");
      this._closeSheet();
      this._searchWho = ""; // em Tarefas, as de todos: a tela abre nas de quem usa, e as dos outros sumiriam agora
      if (this._bsel) this._endBulk();
      else this._endSelect();
      const n = new Set(itens.map((x) => x.quem)).size;
      const falhou = (r.falhou || []).length ? ` O aviso não chegou a ${E.format(r.falhou)}.` : "";
      this._showToast(`${plural(itens.length, "tarefa dividida", "tarefas divididas")} entre ${plural(n, "pessoa", "pessoas")}.${falhou}`, {
        label: "Desfazer",
        run: () => this._guardaNasTarefas("quem", eram, "de quem é"),
      });
    }

    _renderDividirLinha(x, nome) {
      const f = this._form;
      const aberta = f.abertaOpen === x.k;
      const nao = this._guardado("nao_faz", x.id, x.nome) || [];
      const naoFaz = (n) => nao.some((y) => fold(y) === fold(n));
      const t = this._tempoRaw(x.id, x.nome);
      const pontos = this._rawPoints(x.id, x.nome) || 0;
      const diz = [x.lista, f.por === "tempo" && (t ? tempoTxt(t.m) : "sem o tempo dito"), f.por === "pontos" && (pontos ? plural(pontos, "ponto", "pontos") : "sem pontos")].filter(Boolean).join(" · ");
      const passa = (n) => this._setForm({ de: { ...f.de, [x.k]: n }, abertaOpen: "" });
      return html`<div class="div-item">
        <button type="button" class="div-linha" aria-expanded=${aberta ? "true" : "false"} @click=${() => this._setForm({ abertaOpen: aberta ? "" : x.k })}>
          <span class="div-nome"><b>${x.nome}</b><small>${diz}</small></span>${icon("arrow-right-left")}
        </button>
        ${aberta
          ? html`<div class="chip-row grid" role="group" aria-label="Passar ${x.nome} para">
              ${f.quem.filter((n) => n !== nome && !naoFaz(n)).map((n) => this._pessoaPick(n, false, () => passa(n)))}
              ${f.quem.filter((n) => n === nome || naoFaz(n)).map((n) => html`<button class="pick ${naoFaz(n) ? "on" : ""}" aria-pressed=${naoFaz(n) ? "true" : "false"} @click=${() => this._naoFaz(x, n)}>${icon("ban")}<span>${n} não faz isso</span></button>`)}
            </div>`
          : nothing}
      </div>`;
    }

    _renderDividirSheet() {
      const f = this._form;
      const n = f.linhas.length;
      const tarefas = this._dividirTarefas(f);
      const carga = cargas(tarefas, f.quem, f.por, f.de);
      const formas = [["quantidade", "list-checks", "Quantidade"], ...(this._ptsActive() ? [["pontos", "trophy", "Pontos"]] : []), ...(this._tempoOn() ? [["tempo", "hourglass", "Tempo"]] : [])];
      const pode = f.quem.length > 1;
      const conta = (c) => [plural(c.n, "tarefa", "tarefas"), f.por === "tempo" && c.m > 0 && tempoTxt(c.m), f.por === "pontos" && c.pontos > 0 && plural(c.pontos, "ponto", "pontos")].filter(Boolean).join(", ");
      const ninguem = f.linhas.filter((x) => !f.de[x.k]);
      const semFone = f.pessoas.filter((p) => !p.phone && carga.get(p.name) && carga.get(p.name).n).map((p) => p.name);
      const parte = (nome, linhas, cor, diz) => html`<section class="div-parte" style=${cor}>
        <h4 class="div-quem">${cor ? html`<span class="dot"></span>` : icon(nome === "Ninguém faz" ? "ban" : "user-round")}<span>${nome}</span><small>${diz}</small></h4>
        ${linhas.map((x) => this._renderDividirLinha(x, nome))}
      </section>`;
      return html`
        <div class="sheet-head">
          <h3 class="display">${icon("users", "sh-ic")}Dividir ${n} tarefas</h3>
          <button class="icon-btn" tabindex="-1" @click=${() => this._fechar()} aria-label="Fechar">${icon("x")}</button>
        </div>
        <div class="field">
          <span class="flabel">${icon("house", "lbl-ic")}Quem está em casa</span>
          <div class="chip-row grid" role="group" aria-label="Quem está em casa">
            ${f.pessoas.map((p) => this._pessoaPick(p.name, f.quem.includes(p.name), () => this._dividirQuem(p.name), "checkbox"))}
          </div>
          ${pode ? nothing : html`<div class="field-hint">${icon("info")}<span>${f.pessoas.length > 1 ? "Escolha pelo menos duas pessoas." : window.appsDoSite.casa().ha ? "O Home Assistant e o placar só têm uma pessoa." : "O site e o placar só têm uma pessoa."}</span></div>`}
        </div>
        ${formas.length > 1
          ? html`<div class="field">
              <span class="flabel">${icon("layers", "lbl-ic")}Dividir por</span>
              <div class="chip-row grid" role="radiogroup" aria-label="Dividir por">
                ${formas.map(([id, ic, nome]) => html`<button class="pick ${f.por === id ? "on" : ""}" role="radio" aria-checked=${f.por === id ? "true" : "false"} @click=${() => this._dividirPor(id)}>${icon(ic)}<span>${nome}</span></button>`)}
              </div>
              ${f.por === "tempo" && this._tempoPensa ? html`<div class="field-hint" role="status">${icon("loader-circle", "ai-spin")}<span>Vendo quanto tempo leva cada uma…</span></div>` : nothing}
            </div>`
          : nothing}
        ${pode
          ? html`${f.quem.map((p) => parte(p, f.linhas.filter((x) => f.de[x.k] === p), this._pessoaCor(p), conta(carga.get(p))))}
              ${ninguem.length ? parte("Ninguém faz", ninguem, "", plural(ninguem.length, "tarefa", "tarefas")) : nothing}
              <div class="row switch-row">
                <div class="grow"><div class="label">${icon("bell", "lbl-ic")}Avisar no celular</div><div class="hint" style="white-space:normal">Cada pessoa recebe a sua parte.${!f.avisar || !semFone.length ? "" : window.appsDoSite.casa().ha ? ` Sem celular no Home Assistant: ${E.format(semFone)}.` : ` Sem celular para ${E.format(semFone)}: ${window.appsDoSite.casa().comoLigar}`}</div></div>
                <label class="switch"><input type="checkbox" switch role="switch" .checked=${f.avisar} @change=${(e) => this._setForm({ avisar: e.target.checked })} aria-label="Avisar no celular" /><span class="track"></span></label>
              </div>`
          : nothing}
        <div class="sheet-actions">
          <button class="btn primary" ?disabled=${!pode || !!f.busy || ninguem.length === n} @click=${() => this._dividirSalva()}>${icon(f.busy ? "loader-circle" : "check", f.busy ? "ai-spin" : "")}Dividir</button>
        </div>`;
    }
  };
