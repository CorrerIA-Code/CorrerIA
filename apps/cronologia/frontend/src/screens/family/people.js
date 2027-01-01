// Mais › Família: cada pessoa e pet, com o nascimento, a cor, o calendário e os avisos dela. Mixed into <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { ALLERGIES, cleanAllergies, listNamesOf } from "../../../../rootfs/app/services/allergies.js";
import { foldText, personCalendar } from "../../../../rootfs/app/services/kinds.js";
import { leastUsedColor } from "../../../../rootfs/app/helpers/colors.js";
import { NAME } from "../../../../rootfs/app/shared/text-sizes.js";
import { datePickField } from "../../components/date-picker.js";
import { colorPicker } from "../../shared/look.js";
import { PALETTE, colorById, clip, ymd } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { calColor, personColor } from "./calendar-owners.js";
import { profileOpts, PROFILE_LABEL } from "../routines/medicine-info-ui.js";
import { initial } from "../routines/labels.js";

export const PeopleMixin = (Base) =>
  class extends Base {
    /**
     * A janela Nova pessoa ou pet. Abre pelo + e pelo Adicionar do alto em Mais › Pessoas e férias (o _addHere) e pelo Adicionar pessoa ou pet do
     * fim, que só aparece com a lista vazia.
     */
    _openPerson(opts = {}) {
      if (opts && opts.fromAvisos) {
        const a = this._away && this._away();
        const flightDate = opts.date || (a && a.from) || ymd(new Date(this._now || Date.now()));
        return this._openSheet("pessoa", {
          name: "",
          pet: false,
          perfil: "",
          nasc: "",
          mode: "add",
          fromAvisos: true,
          aba: opts.aba || "pessoa",
          cor: this._newColor(),
          codigo: "",
          date: flightDate,
          nota: "",
          saving: false,
        });
      }
      this._openSheet("pessoa", { name: "", pet: false, perfil: "", nasc: "", cor: this._newColor(), mode: "add" });
    }

    /** A cor de quem entra agora, a menos usada entre as pessoas e os pets. */
    _newColor() {
      return leastUsedColor(((this._ix && this._ix().people) || []).map((p) => p.cor));
    }

    /** O calendário de uma pessoa (o escolhido ou o que tem o nome dela); um pet não tem. */
    _calendarOf(p) {
      if (p.pet) return null;
      const w = this._writable ? this._writable() : [];
      const pc = personCalendar(p.name, this._app("people", null) || {}, w.map((c) => ({ id: c.id, name: c.name })));
      return pc ? w.find((c) => c.id === pc.id) : null;
    }

    /** Embaixo do nome, em Mais › Família: «Mulher · Calendário Pessoal · Avisa no celular dela». */
    _personSummary(p) {
      const cal = this._calendarOf(p);
      const parts = [PROFILE_LABEL[p.perfil] || (p.pet ? "Pet" : ""), !cal ? "" : /^calend[aá]rio\b/i.test(cal.name) ? cal.name : `Calendário ${cal.name}`];
      // os avisos de remédio, com alguém para receber (desligados ou sem celular na casa, nada)
      const with_ = (this._ix().people || []).filter((x) => x.phone);
      if ((this._app("alerts", null) || {}).meds !== false && with_.length) {
        const owner = p.phone ? null : with_.find((x) => foldText(x.name) === foldText(p.care || ""));
        parts.push(p.phone ? `Avisa no ${{ mulher: "celular dela", homem: "celular dele" }[p.perfil] || "próprio celular"}` : owner ? `Avisa no celular de ${owner.name}` : !p.care && this._careOn() ? "Avisa no celular de quem cuida" : "Sem celular para avisar");
      }
      return parts.filter(Boolean).join(" · ") || (p.person ? (globalThis.appsDoSite?.casa().ha === false ? "Cadastro do site" : "Pessoa do Home Assistant") : "Só no CronologIA");
    }

    /** A chave de uma pessoa em `app.people` (sem acento nem maiúscula) ou o nome dela. */
    _personKey(name) {
      return Object.keys(this._app("people", null) || {}).find((k) => foldText(k) === foldText(name)) || name;
    }

    /**
     * A janela da pessoa ou do pet, pelo toque na linha de Mais › Família (antes, quatro ícones sem nome e três caixas sem título em cada linha, e a
     * janela Cor de Ana). `era`: como estava ao abrir; o Salvar grava só o que mudou. Das Vacinas sem a data (vaccines-ui.js), abre por cima delas, e o
     * Salvar volta para lá.
     */
    _openPersonEdit(p) {
      const rec = (this._app("people", null) || {})[this._personKey(p.name)];
      const color = (this._pColor ? this._pColor(p.name) : colorById(p.cor)) || {};
      const cal = this._calendarOf(p);
      const al = cleanAllergies(rec);
      const was = { pet: !!p.pet, perfil: p.perfil || (rec && rec.perfil) || "", nasc: (rec && rec.nasc) || "", cal: cal ? cal.id : "", care: p.care || "", cor: color.id || "", alergias: (al.alergias || []).join(), alergia_outra: al.alergia_outra || "" };
      this._openSubSheet("pessoa", { mode: "edit", name: p.name, person: !!p.person, daqui: !p.person && !!rec, ...was, outra: !!was.alergia_outra, era: was });
    }

    /** O campo Cor (as 12 da paleta, como no Personalizar de um calendário). */
    _colorField(value, pick) {
      return html`<div class="field p-color-f">
        <span class="flabel">Cor</span>
        ${colorPicker({ palette: PALETTE, value, rotulo: "Cor", onPick: pick })}
      </div>`;
    }

    /** O Tipo: pessoa ou pet (de quem é do Home Assistant, sempre pessoa: sem o campo). muda(pet). */
    _personKindField(f, change) {
      return html`<div class="field">
          <span class="flabel">Tipo</span>
          <div class="seg person-kind" role="group" aria-label="Pessoa ou pet">
            <button class=${f.pet ? "" : "on"} aria-pressed=${f.pet ? "false" : "true"} @click=${() => change(false)}>${icon("user-round")}Pessoa</button>
            <button class=${f.pet ? "on" : ""} aria-pressed=${f.pet ? "true" : "false"} @click=${() => change(true)}>${icon("paw-print")}Pet</button>
          </div>
        </div>`;
    }

    /** O Perfil, para as Informações médicas; o toque no marcado tira. */
    _personProfileField(f) {
      return html`<div class="field">
          <span class="flabel">Perfil${f.perfil && PROFILE_LABEL[f.perfil] ? html`<span class="fl-val">· ${PROFILE_LABEL[f.perfil]}</span>` : nothing}</span>
          <div class="chip-row">${profileOpts(!!f.pet).map(
            ([k, l, ic]) => html`<button type="button" class="pick ${f.perfil === k ? "on" : ""}" aria-pressed=${f.perfil === k ? "true" : "false"} @click=${() => this._setForm({ perfil: f.perfil === k ? "" : k })}>${icon(ic)}<span>${l}</span></button>`,
          )}</div>
        </div>`;
    }

    /** O Nascimento, que pode ficar sem: dele saem a idade, para a IA explicar um remédio, e as vacinas. Só aqui ele se escreve. */
    _personBirthField(f) {
      const hint = [this._aiOn() ? "A IA explica os remédios pela idade." : "", !f.pet && this._vacOptions().on ? "As vacinas do SUS aparecem pela data." : ""].filter(Boolean).join(" ");
      return datePickField("Nascimento", f.nasc, (v) => this._setForm({ nasc: v }), { kind: "nenhum", max: this._vacToday(), weekStart: this._app("week_start", 1), bid: "person-nasc", none: "Sem data", hint });
    }

    /** O calendário da pessoa (um compromisso novo dela vai para lá); Nenhum, nem o que tem o nome dela. */
    _personCalField(f) {
      const w = this._writable ? this._writable() : [];
      if (f.pet || !w.length) return nothing;
      const bt = (id, label, ic, color = "") => html`<button type="button" class="pick ${id ? "list" : ""} ${f.cal === id ? "on" : ""}" style=${color} aria-pressed=${f.cal === id ? "true" : "false"} @click=${() => this._setForm({ cal: id })}>${ic}<span>${label}</span></button>`;
      return html`<div class="field">
          <span class="flabel">Calendário</span>
          <div class="chip-row">${bt("", "Nenhum", icon("x"))}${w.map((c) => bt(c.id, c.name, html`<span class="dot"></span>`, calColor(this, c)))}</div>
        </div>`;
    }

    /** Os avisos de remédio: com celular, o dela; sem, o de Quem cuida ou o da pessoa escolhida. O teste, no que está salvo. */
    _personNoticesField(f) {
      const isEqual = (a, b) => foldText(a || "") === foldText(b || "");
      const with_ = (this._ix().people || []).filter((p) => p.phone);
      if ((this._app("alerts", null) || {}).meds === false || !with_.length) return nothing;
      const own = with_.some((p) => isEqual(p.name, f.name));
      const owner = own ? f.name : (with_.find((p) => isEqual(p.name, f.care)) || {}).name;
      const hasTouched = !isEqual(f.care, f.era.care);
      // quem foi escolhido e ficou sem celular continua na lista, para a pessoa ver e trocar
      const without = f.era.care && !with_.some((p) => isEqual(p.name, f.era.care)) ? f.era.care : "";
      const bt = (name, label, av) => html`<button type="button" class="pick person ${name ? "list" : ""} ${isEqual(f.care, name) ? "on" : ""}" style=${personColor(this, name)} aria-pressed=${isEqual(f.care, name) ? "true" : "false"} @click=${() => this._setForm({ care: name })}><span class="avatar sm">${av}</span><span>${label}</span></button>`;
      const hint = own
        ? ""
        : f.care
          ? owner ? (hasTouched ? "Salve antes de testar." : "") : `${f.care} está sem celular. Escolha outra pessoa.`
          : this._careOn() ? "" : "Quem cuida está vazio. Escolha uma pessoa aqui ou em Configurações › Opções.";
      return html`<div class="field">
          <span class="flabel">Avisos no celular</span>
          ${own
            ? nothing
            : html`<div class="chip-row">${bt("", "Quem cuida", icon("users"))}${[...with_.map((p) => p.name), ...(without ? [without] : [])].map((n) => bt(n, n, initial(n)))}</div>`}
          ${owner ? html`<button type="button" class="btn outline notice-test" ?disabled=${!own && hasTouched} @click=${() => this._testAlert(f.name)}>${icon("send")}Testar no celular de ${clip(owner, 24)}</button>` : nothing}
          ${hint ? html`<span class="field-hint">${icon("info")}<span>${hint}</span></span>` : nothing}
        </div>`;
    }

    /** O que ela não pode comer, para o aviso na lista de compras do EconomIA; Outra abre o campo de escrever. */
    _personAllergiesField(f) {
      if (f.pet) return nothing;
      const has = f.alergias ? f.alergias.split(",") : [];
      const spoken = listNamesOf({ alergias: has, alergia_outra: f.outra ? f.alergia_outra : "" });
      const plays = (id) => this._setForm({ alergias: ALLERGIES.map((a) => a[0]).filter((a) => (a === id ? !has.includes(a) : has.includes(a))).join() });
      return html`<div class="field person-allergies">
          <span class="flabel">Alergias${spoken.length ? html`<span class="fl-val">· ${spoken.join(", ")}</span>` : nothing}</span>
          <div class="chip-row">${ALLERGIES.map(([id, name, ic]) => html`<button type="button" class="pick ${has.includes(id) ? "on" : ""}" aria-pressed=${has.includes(id) ? "true" : "false"} @click=${() => plays(id)}>${icon(ic)}${name}</button>`)}
            <button type="button" class="pick ${f.outra ? "on" : ""}" aria-pressed=${f.outra ? "true" : "false"} @click=${() => this._setForm({ outra: !f.outra })}>${icon("pencil")}Outra</button></div>
          ${f.outra ? html`<input type="text" maxlength="200" aria-label="Outra alergia" placeholder="Ex.: Kiwi, corante" .value=${f.alergia_outra} @input=${(e) => this._setForm({ alergia_outra: e.target.value })} />` : nothing}
          <span class="field-hint">${icon("info")}<span>O EconomIA avisa quando um item da lista de compras tem o que ${clip(f.name, 24)} não pode.</span></span>
        </div>`;
    }

    /** A janela Editar Ana: cada escolha com o título e os botões; no fim, o Apagar (só quem foi posto aqui). */
    _renderPersonEdit(f) {
      const was = f.era;
      return html`${this._sheetHead(`Editar ${f.name}`, this._parentSheet ? () => this._sheetBack() : null)}
        ${f.person ? html`<p class="sheet-note top">O nome e o celular vêm do Home Assistant.</p>` : this._personKindField(f, (pet) => this._setForm({ pet, perfil: pet === was.pet ? was.perfil : "" }))}
        ${this._personProfileField(f)}
        ${this._personBirthField(f)}
        ${this._personCalField(f)}
        ${this._personNoticesField(f)}
        ${this._colorField(f.cor, (id) => this._setForm({ cor: id }))}
        ${this._personAllergiesField(f)}
        <div class="sheet-actions">
          ${f.daqui ? html`<button class="btn danger trash" @click=${() => this._deletePerson()} aria-label="Apagar">${icon("trash")}</button>` : nothing}
          <button class="btn primary" @click=${() => this._savePerson()}>${icon("check")}Salvar</button>
        </div>`;
    }

    _renderPersonSheet() {
      const f = this._form || {};
      if (f.mode === "edit") return this._renderPersonEdit(f);
      const isFlight = f.aba === "voo";
      const stFlight = this._voos || { tem_chave: false };
      return html`${this._sheetHead(isFlight ? "Novo voo" : "Nova pessoa ou pet", null, isFlight ? "plane" : "")}
        ${f.fromAvisos
          ? html`<div class="field"><span class="flabel">O que adicionar</span><div class="seg person-kind" role="tablist" aria-label="O que adicionar">
              <button type="button" class=${isFlight ? "" : "on"} role="tab" aria-selected=${isFlight ? "false" : "true"} @click=${() => this._setForm({ aba: "pessoa" })}>${icon("user-round")}<span>Pessoa ou pet</span></button>
              <button type="button" class=${isFlight ? "on" : ""} role="tab" aria-selected=${isFlight ? "true" : "false"} @click=${() => this._setForm({ aba: "voo" })}>${icon("plane")}<span>Voo</span></button>
            </div></div>`
          : nothing}
        ${isFlight
          ? html`<div class="field" data-sem-dobrar>
                <label class="flabel" for="flight-code">Código do voo</label>
                <input id="flight-code" type="text" maxlength="10" data-obrigatorio="codigo" aria-required="true" aria-invalid=${this._missing === "codigo" ? "true" : "false"} placeholder="Ex.: LA3021" .value=${f.codigo || ""} @input=${(e) => this._setForm({ codigo: e.target.value })} @keydown=${(e) => e.key === "Enter" && (e.preventDefault(), this._saveFlightForm())} />
              </div>
              ${datePickField("Data do voo", f.date || ymd(new Date(this._now || Date.now())), (v) => v && this._setForm({ date: v }), { weekStart: this._app("week_start", 1), bid: "voo-data" })}
              <div class="field">
                <label class="flabel" for="voo-nota">Observações</label>
                ${ ""}
                <textarea id="voo-nota" class="grow" rows="1" maxlength="200" placeholder="Ex.: Ida, Volta" .value=${f.nota || ""} @input=${(e) => this._setForm({ nota: e.target.value })}></textarea>
              </div>
              ${stFlight.tem_chave ? nothing : html`<span class="field-hint">${icon("info")}<span>Para receber avisos de atraso e portão, ligue Voos (AirLabs) em Mais › Configurações › Integrações.</span></span>`}
              <div class="sheet-actions">
                <button type="button" class="btn outline other" ?disabled=${f.saving} @click=${() => this._saveFlightForm(true)}>${icon("plus")}Adicionar e abrir outro</button>
                <button type="button" class="btn primary" ?disabled=${f.saving} @click=${() => this._saveFlightForm()}>${icon("plus")}${f.saving ? "Salvando…" : "Adicionar"}</button>
              </div>`
          : html`<label class="field">
          <span class="flabel">Nome</span>
          <textarea class="ev-title-input grow" rows="1" maxlength="200" data-obrigatorio="name" aria-required="true" aria-invalid=${this._missing === "name" ? "true" : "false"} .value=${f.name || ""} placeholder=${f.pet ? "Ex.: Rex" : "Ex.: Ana"}
            @input=${(e) => this._setForm({ name: e.target.value })}
            @keydown=${(e) => e.key === "Enter" && !e.shiftKey && !e.isComposing && e.keyCode !== 229 && (e.preventDefault(), this._savePerson())}></textarea>
        </label>
        ${this._personKindField(f, (pet) => this._setForm({ pet, perfil: "" }))}
        ${this._personProfileField(f)}
        ${this._personBirthField(f)}
        ${this._colorField(f.cor, (id) => this._setForm({ cor: id }))}
        <div class="sheet-actions">
          <button class="btn outline other" @click=${() => this._savePerson(true)}>${icon("plus")}Adicionar e abrir outro</button>
          <button class="btn primary" @click=${() => this._savePerson()}>${icon("plus")}Adicionar</button>
        </div>`}`;
    }

    /** O Adicionar da janela: o nome (uma vez na lista: as pessoas do Home Assistant e as daqui), pessoa ou pet. */
    async _savePerson(other = false) {
      const f = this._form || {};
      if (f.busy) return; // o segundo toque, antes de gravar
      if (f.mode === "edit") return this._savePersonEdit(f);
      const name = (f.name || "").trim().replace(/\s+/g, " ").slice(0, NAME); // o tamanho do campo
      if (!name) {
        this._showToast("Escreva o nome");
        return this._refuse("name");
      }
      if ((this._ix().people || []).some((p) => foldText(p.name) === foldText(name))) {
        this._showToast(`${name} já está na lista`);
        return this._refuse("name");
      }
      const manual = this._app("people", null) || {};
      const rec = { ...(f.pet ? { pet: true } : {}), ...(f.perfil ? { perfil: f.perfil } : {}), ...(f.nasc ? { nasc: f.nasc } : {}), ...(f.cor ? { cor: f.cor } : {}) };
      // Grava antes de fechar ou de limpar: se não deu, o aviso e a janela com o que foi escrito
      const here = this._ofThisWindow({ busy: true });
      if ((await this._saveAppPrefs({ people: { ...manual, [name]: rec } })) === false) return void (here() && this._setForm({ busy: false }));
      if (other && here()) {
        // A janela fica, limpa, com o mesmo tipo (pessoa ou pet)
        return this._openOther(() => this._openSheet("pessoa", { name: "", pet: !!f.pet, perfil: "", nasc: "", cor: this._newColor(), mode: "add" }));
      }
      if (this._dialog) {
        // Na janela do CorrerIA, avisa salvo (ele fecha a moldura)
        this._janelaSalvo = true;
        return this._closeSheet(here);
      }
      await this._closeSheet(here);
      this._showToast(f.pet ? `Pet adicionado: ${name}` : `Pessoa adicionada: ${name}`);
    }

    /** O Salvar da janela Editar Ana: grava só o que mudou nela (o resto de `app.people[nome]` fica como está). */
    async _savePersonEdit(f) {
      if (f.pet) f = { ...f, alergias: "", alergia_outra: "" };
      else f = { ...f, alergia_outra: f.outra ? cleanAllergies(f).alergia_outra || "" : "" };
      const here = this._ofThisWindow({ busy: true });
      const changed = ["pet", "perfil", "nasc", "cal", "care", "cor", "alergias", "alergia_outra"].filter((k) => f[k] !== f.era[k]);
      if (changed.length) {
        const tosses = (n) => foldText(n) === foldText(f.name);
        const s = f.pet && !f.era.pet && this._score ? this._score() : null;
        // a pet leaves Quem faz and the placar
        if (s && (s.participants || []).some(tosses)) await this._scorePrefs({ participants: s.participants.filter((n) => !tosses(n)) });
        const key = this._personKey(f.name);
        const manual = this._app("people", null) || {};
        const rec = { ...(manual[key] || {}) };
        for (const k of changed) {
          if (k === "cal") rec.cal = f.cal || false; // Nenhum: nem o que tem o nome dela
          else if (k === "alergias" && f.alergias) rec.alergias = f.alergias.split(",");
          else if (f[k]) rec[k] = f[k];
          else delete rec[k];
        }
        if ((await this._saveAppPrefs({ people: { ...manual, [key]: rec } })) === false) return void (here() && this._setForm({ busy: false }));
      }
      if (this._parentSheet && here()) this._backToParent(); // aberta das Vacinas: volta para elas
      else await this._closeSheet(here);
      this._showToast(`${f.pet ? "Pet salvo" : "Pessoa salva"}: ${f.name}`);
    }

    /** O Apagar da janela: tira da lista quem foi posto aqui, e o nome dele de quem recebia os avisos por ele. */
    _deletePerson() {
      const f = this._form;
      // o que mais vai junto, dito antes: a vacina e o documento não voltam depois
      const rec = (this._app("people", null) || {})[this._personKey(f.name)] || {};
      const has = (...keys) => keys.some((k) => rec[k] && Object.keys(rec[k]).length > 0);
      const goes = [["O perfil", true], ["o calendário", !f.pet], ["a cor", true], ["o nascimento", rec.nasc], ["as vacinas", has("vac", "vacx")], ["os documentos", has("docs")], ["as alergias", has("alergias", "alergia_outra")]].filter((x) => x[1]).map((x) => x[0]);
      this._openSheet("confirm", {
        title: `Apagar “${clip(f.name, 28)}”?`,
        text: `${goes.slice(0, -1).join(", ")} e ${goes.at(-1)} se apagam. Se tiver ${f.pet ? "remédio" : "remédio ou rotina"}, o nome continua na lista.`,
        label: "Apagar",
        danger: true,
        run: async () => {
          const here = this._ofThisWindow({ andando: "Apagando…" });
          const outside = (n) => foldText(n || "") === foldText(f.name);
          const people = {};
          for (const [n, v] of Object.entries(this._app("people", null) || {})) {
            if (outside(n)) continue;
            people[n] = { ...v };
            if (outside(people[n].care)) delete people[n].care;
          }
          if ((await this._saveAppPrefs({ people: Object.keys(people).length ? people : null })) === false) return void (here() && this._setForm({ andando: "" }));
          await this._closeSheet(here);
          this._showToast(f.pet ? "Pet apagado" : "Pessoa apagada");
        },
      });
    }
  };
