// Mais › Família: cada pessoa e pet, com a cor, o calendário e os avisos dela. Mixed into <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { ALERGIAS, limpaAlergias, nomesDe } from "../../../../rootfs/app/services/allergies.js";
import { foldText, personCalendar } from "../../../../rootfs/app/services/kinds.js";
import { corMenosUsada } from "../../../../rootfs/app/helpers/colors.js";
import { datePickField } from "../../components/date-picker.js";
import { colorPicker } from "../../shared/look.js";
import { PALETTE, colorById, clip, ymd } from "../../helpers/util.js";
import { corCal, corPessoa } from "./calendar-owners.js";
import { perfilOpts, PERFIL_LABEL } from "../routines/medicine-info-ui.js";
import { icon, initial } from "../routines/labels.js";

export const PeopleMixin = (Base) =>
  class extends Base {
    /**
     * A janela Nova pessoa ou pet. Abre pelo + e pelo Adicionar do alto em Mais › Pessoas e férias (o _addHere) e pelo Adicionar pessoa ou pet do
     * fim, que só aparece com a lista vazia.
     */
    _openPessoa(opts = {}) {
      if (opts && opts.fromAvisos) {
        const a = this._away && this._away();
        const vooDate = opts.date || (a && a.from) || ymd(new Date(this._now || Date.now()));
        return this._openSheet("pessoa", {
          name: "",
          pet: false,
          perfil: "",
          mode: "add",
          fromAvisos: true,
          aba: opts.aba || "pessoa",
          cor: this._corNova(),
          codigo: "",
          date: vooDate,
          nota: "",
          saving: false,
        });
      }
      this._openSheet("pessoa", { name: "", pet: false, perfil: "", cor: this._corNova(), mode: "add" });
    }

    /** A cor de quem entra agora, a menos usada entre as pessoas e os pets. */
    _corNova() {
      return corMenosUsada(((this._ix && this._ix().people) || []).map((p) => p.cor));
    }

    /** O calendário de uma pessoa (o escolhido ou o que tem o nome dela); um pet não tem. */
    _calDaPessoa(p) {
      if (p.pet) return null;
      const w = this._writable ? this._writable() : [];
      const pc = personCalendar(p.name, this._app("people", null) || {}, w.map((c) => ({ id: c.id, name: c.name })));
      return pc ? w.find((c) => c.id === pc.id) : null;
    }

    /** Embaixo do nome, em Mais › Família: «Mulher · Calendário Pessoal · Avisa no celular dela». */
    _pessoaResumo(p) {
      const cal = this._calDaPessoa(p);
      const partes = [PERFIL_LABEL[p.perfil] || (p.pet ? "Pet" : ""), !cal ? "" : /^calend[aá]rio\b/i.test(cal.name) ? cal.name : `Calendário ${cal.name}`];
      // os avisos de remédio, com alguém para receber (desligados ou sem celular na casa, nada)
      const com = (this._ix().people || []).filter((x) => x.phone);
      if ((this._app("alerts", null) || {}).meds !== false && com.length) {
        const dono = p.phone ? null : com.find((x) => foldText(x.name) === foldText(p.care || ""));
        partes.push(p.phone ? `Avisa no ${{ mulher: "celular dela", homem: "celular dele" }[p.perfil] || "próprio celular"}` : dono ? `Avisa no celular de ${dono.name}` : !p.care && this._careOn() ? "Avisa no celular de quem cuida" : "Sem celular para avisar");
      }
      return partes.filter(Boolean).join(" · ") || (p.person ? (globalThis.appsDoSite?.casa().ha === false ? "Cadastro do site" : "Pessoa do Home Assistant") : "Só no CronologIA");
    }

    /** A chave de uma pessoa em `app.people` (sem acento nem maiúscula) ou o nome dela. */
    _pessoaChave(nome) {
      return Object.keys(this._app("people", null) || {}).find((k) => foldText(k) === foldText(nome)) || nome;
    }

    /**
     * A janela da pessoa ou do pet, pelo toque na linha de Mais › Família (antes, quatro ícones sem nome e três caixas sem título em cada linha, e a
     * janela Cor de Ana). `era`: como estava ao abrir; o Salvar grava só o que mudou.
     */
    _openPessoaEdit(p) {
      const rec = (this._app("people", null) || {})[this._pessoaChave(p.name)];
      const cor = (this._pColor ? this._pColor(p.name) : colorById(p.cor)) || {};
      const cal = this._calDaPessoa(p);
      const al = limpaAlergias(rec);
      const era = { pet: !!p.pet, perfil: p.perfil || (rec && rec.perfil) || "", cal: cal ? cal.id : "", care: p.care || "", cor: cor.id || "", alergias: (al.alergias || []).join(), alergia_outra: al.alergia_outra || "" };
      this._openSheet("pessoa", { mode: "edit", name: p.name, person: !!p.person, daqui: !p.person && !!rec, ...era, outra: !!era.alergia_outra, era });
    }

    /** O campo Cor (as 12 da paleta, como no Personalizar de um calendário). */
    _corField(value, pick) {
      return html`<div class="field p-cor-f">
        <span class="flabel">Cor</span>
        ${colorPicker({ palette: PALETTE, value, rotulo: "Cor", onPick: pick })}
      </div>`;
    }

    /** O Tipo: pessoa ou pet (de quem é do Home Assistant, sempre pessoa: sem o campo). muda(pet). */
    _pessoaTipoField(f, muda) {
      return html`<div class="field">
          <span class="flabel">Tipo</span>
          <div class="seg pessoa-tipo" role="group" aria-label="Pessoa ou pet">
            <button class=${f.pet ? "" : "on"} aria-pressed=${f.pet ? "false" : "true"} @click=${() => muda(false)}>${icon("user-round")}Pessoa</button>
            <button class=${f.pet ? "on" : ""} aria-pressed=${f.pet ? "true" : "false"} @click=${() => muda(true)}>${icon("paw-print")}Pet</button>
          </div>
        </div>`;
    }

    /** O Perfil, para as Informações médicas; o toque no marcado tira. */
    _pessoaPerfilField(f) {
      return html`<div class="field">
          <span class="flabel">Perfil${f.perfil && PERFIL_LABEL[f.perfil] ? html`<span class="fl-val">· ${PERFIL_LABEL[f.perfil]}</span>` : nothing}</span>
          <div class="chip-row">${perfilOpts(!!f.pet).map(
            ([k, l, ic]) => html`<button type="button" class="pick ${f.perfil === k ? "on" : ""}" aria-pressed=${f.perfil === k ? "true" : "false"} @click=${() => this._setForm({ perfil: f.perfil === k ? "" : k })}>${icon(ic)}<span>${l}</span></button>`,
          )}</div>
        </div>`;
    }

    /** O calendário da pessoa (um compromisso novo dela vai para lá); Nenhum, nem o que tem o nome dela. */
    _pessoaCalField(f) {
      const w = this._writable ? this._writable() : [];
      if (f.pet || !w.length) return nothing;
      const bt = (id, label, ic, cor = "") => html`<button type="button" class="pick ${id ? "list" : ""} ${f.cal === id ? "on" : ""}" style=${cor} aria-pressed=${f.cal === id ? "true" : "false"} @click=${() => this._setForm({ cal: id })}>${ic}<span>${label}</span></button>`;
      return html`<div class="field">
          <span class="flabel">Calendário</span>
          <div class="chip-row">${bt("", "Nenhum", icon("x"))}${w.map((c) => bt(c.id, c.name, html`<span class="dot"></span>`, corCal(this, c)))}</div>
        </div>`;
    }

    /** Os avisos de remédio: com celular, o dela; sem, o de Quem cuida ou o da pessoa escolhida. O teste, no que está salvo. */
    _pessoaAvisosField(f) {
      const igual = (a, b) => foldText(a || "") === foldText(b || "");
      const com = (this._ix().people || []).filter((p) => p.phone);
      if ((this._app("alerts", null) || {}).meds === false || !com.length) return nothing;
      const proprio = com.some((p) => igual(p.name, f.name));
      const dono = proprio ? f.name : (com.find((p) => igual(p.name, f.care)) || {}).name;
      const mexeu = !igual(f.care, f.era.care);
      // quem foi escolhido e ficou sem celular continua na lista, para a pessoa ver e trocar
      const sem = f.era.care && !com.some((p) => igual(p.name, f.era.care)) ? f.era.care : "";
      const bt = (nome, label, av) => html`<button type="button" class="pick person ${nome ? "list" : ""} ${igual(f.care, nome) ? "on" : ""}" style=${corPessoa(this, nome)} aria-pressed=${igual(f.care, nome) ? "true" : "false"} @click=${() => this._setForm({ care: nome })}><span class="avatar sm">${av}</span><span>${label}</span></button>`;
      const dica = proprio
        ? ""
        : f.care
          ? dono ? (mexeu ? "Salve antes de testar." : "") : `${f.care} está sem celular. Escolha outra pessoa.`
          : this._careOn() ? "" : "Quem cuida está vazio. Escolha uma pessoa aqui ou em Configurações › Opções.";
      return html`<div class="field">
          <span class="flabel">Avisos no celular</span>
          ${proprio
            ? nothing
            : html`<div class="chip-row">${bt("", "Quem cuida", icon("users"))}${[...com.map((p) => p.name), ...(sem ? [sem] : [])].map((n) => bt(n, n, initial(n)))}</div>`}
          ${dono ? html`<button type="button" class="btn outline aviso-test" ?disabled=${!proprio && mexeu} @click=${() => this._testAlert(f.name)}>${icon("send")}Testar no celular de ${clip(dono, 24)}</button>` : nothing}
          ${dica ? html`<span class="field-hint">${icon("info")}<span>${dica}</span></span>` : nothing}
        </div>`;
    }

    /** O que ela não pode comer, para o aviso na lista de compras do EconomIA; Outra abre o campo de escrever. */
    _pessoaAlergiasField(f) {
      if (f.pet) return nothing;
      const tem = f.alergias ? f.alergias.split(",") : [];
      const ditas = nomesDe({ alergias: tem, alergia_outra: f.outra ? f.alergia_outra : "" });
      const toca = (id) => this._setForm({ alergias: ALERGIAS.map((a) => a[0]).filter((a) => (a === id ? !tem.includes(a) : tem.includes(a))).join() });
      return html`<div class="field pessoa-alergias">
          <span class="flabel">Alergias${ditas.length ? html`<span class="fl-val">· ${ditas.join(", ")}</span>` : nothing}</span>
          <div class="chip-row">${ALERGIAS.map(([id, nome, ic]) => html`<button type="button" class="pick ${tem.includes(id) ? "on" : ""}" aria-pressed=${tem.includes(id) ? "true" : "false"} @click=${() => toca(id)}>${icon(ic)}${nome}</button>`)}
            <button type="button" class="pick ${f.outra ? "on" : ""}" aria-pressed=${f.outra ? "true" : "false"} @click=${() => this._setForm({ outra: !f.outra })}>${icon("pencil")}Outra</button></div>
          ${f.outra ? html`<input type="text" maxlength="160" aria-label="Outra alergia" placeholder="Ex.: Kiwi, corante" .value=${f.alergia_outra} @input=${(e) => this._setForm({ alergia_outra: e.target.value })} />` : nothing}
          <span class="field-hint">${icon("info")}<span>O EconomIA avisa quando um item da lista de compras tem o que ${clip(f.name, 24)} não pode.</span></span>
        </div>`;
    }

    /** A janela Editar Ana: cada escolha com o título e os botões; no fim, o Apagar (só quem foi posto aqui). */
    _renderPessoaEdit(f) {
      const era = f.era;
      return html`${this._sheetHead(`Editar ${f.name}`)}
        ${f.person ? html`<p class="sheet-note top">O nome e o celular vêm do Home Assistant.</p>` : this._pessoaTipoField(f, (pet) => this._setForm({ pet, perfil: pet === era.pet ? era.perfil : "" }))}
        ${this._pessoaPerfilField(f)}
        ${this._pessoaCalField(f)}
        ${this._pessoaAvisosField(f)}
        ${this._corField(f.cor, (id) => this._setForm({ cor: id }))}
        ${this._pessoaAlergiasField(f)}
        <div class="sheet-actions">
          ${f.daqui ? html`<button class="btn danger lixeira" @click=${() => this._apagarPessoa()} aria-label="Apagar">${icon("trash")}</button>` : nothing}
          <button class="btn primary" @click=${() => this._savePessoa()}>${icon("check")}Salvar</button>
        </div>`;
    }

    _renderPessoaSheet() {
      const f = this._form || {};
      if (f.mode === "edit") return this._renderPessoaEdit(f);
      const ehVoo = f.aba === "voo";
      const stVoo = this._voos || { tem_chave: false };
      return html`${this._sheetHead(ehVoo ? "Novo voo" : "Nova pessoa ou pet", null, ehVoo ? "plane" : "")}
        ${f.fromAvisos
          ? html`<div class="field"><span class="flabel">O que adicionar</span><div class="seg pessoa-tipo" role="tablist" aria-label="O que adicionar">
              <button type="button" class=${ehVoo ? "" : "on"} role="tab" aria-selected=${ehVoo ? "false" : "true"} @click=${() => this._setForm({ aba: "pessoa" })}>${icon("user-round")}<span>Pessoa ou pet</span></button>
              <button type="button" class=${ehVoo ? "on" : ""} role="tab" aria-selected=${ehVoo ? "true" : "false"} @click=${() => this._setForm({ aba: "voo" })}>${icon("plane")}<span>Voo</span></button>
            </div></div>`
          : nothing}
        ${ehVoo
          ? html`<div class="field" data-sem-dobrar>
                <label class="flabel" for="voo-cod">Código do voo</label>
                <input id="voo-cod" type="text" maxlength="10" data-obrigatorio="codigo" aria-required="true" aria-invalid=${this._falta === "codigo" ? "true" : "false"} placeholder="Ex.: LA3021" .value=${f.codigo || ""} @input=${(e) => this._setForm({ codigo: e.target.value })} @keydown=${(e) => e.key === "Enter" && (e.preventDefault(), this._saveVooForm())} />
              </div>
              ${datePickField("Data do voo", f.date || ymd(new Date(this._now || Date.now())), (v) => v && this._setForm({ date: v }), { weekStart: this._app("week_start", 1), bid: "voo-data" })}
              <div class="field">
                <label class="flabel" for="voo-nota">Observações</label>
                ${ ""}
                <textarea id="voo-nota" class="grow" rows="1" maxlength="200" placeholder="Ex.: Ida, Volta" .value=${f.nota || ""} @input=${(e) => this._setForm({ nota: e.target.value })}></textarea>
              </div>
              ${stVoo.tem_chave ? nothing : html`<span class="field-hint">${icon("info")}<span>Para receber avisos de atraso e portão, ligue Voos (AirLabs) em Mais › Configurações › Integrações.</span></span>`}
              <div class="sheet-actions">
                <button type="button" class="btn outline outro" ?disabled=${f.saving} @click=${() => this._saveVooForm(true)}>${icon("plus")}Adicionar e abrir outro</button>
                <button type="button" class="btn primary" ?disabled=${f.saving} @click=${() => this._saveVooForm()}>${icon("plus")}${f.saving ? "Salvando…" : "Adicionar"}</button>
              </div>`
          : html`<label class="field">
          <span class="flabel">Nome</span>
          <textarea class="ev-title-input grow" rows="1" maxlength="40" data-obrigatorio="name" aria-required="true" aria-invalid=${this._falta === "name" ? "true" : "false"} .value=${f.name || ""} placeholder=${f.pet ? "Ex.: Rex" : "Ex.: Ana"}
            @input=${(e) => this._setForm({ name: e.target.value })}
            @keydown=${(e) => e.key === "Enter" && !e.shiftKey && !e.isComposing && e.keyCode !== 229 && (e.preventDefault(), this._savePessoa())}></textarea>
        </label>
        ${this._pessoaTipoField(f, (pet) => this._setForm({ pet, perfil: "" }))}
        ${this._pessoaPerfilField(f)}
        ${this._corField(f.cor, (id) => this._setForm({ cor: id }))}
        <div class="sheet-actions">
          <button class="btn outline outro" @click=${() => this._savePessoa(true)}>${icon("plus")}Adicionar e abrir outro</button>
          <button class="btn primary" @click=${() => this._savePessoa()}>${icon("plus")}Adicionar</button>
        </div>`}`;
    }

    /** O Adicionar da janela: o nome (uma vez na lista: as pessoas do Home Assistant e as daqui), pessoa ou pet. */
    async _savePessoa(outro = false) {
      const f = this._form || {};
      if (f.busy) return; // o segundo toque, antes de gravar
      if (f.mode === "edit") return this._savePessoaEdit(f);
      const name = (f.name || "").trim().replace(/\s+/g, " ").slice(0, 40);
      if (!name) {
        this._showToast("Escreva o nome");
        return this._recusar("name");
      }
      if ((this._ix().people || []).some((p) => foldText(p.name) === foldText(name))) {
        this._showToast(`${name} já está na lista`);
        return this._recusar("name");
      }
      const manual = this._app("people", null) || {};
      const rec = { ...(f.pet ? { pet: true } : {}), ...(f.perfil ? { perfil: f.perfil } : {}), ...(f.cor ? { cor: f.cor } : {}) };
      // Grava antes de fechar ou de limpar: se não deu, o aviso e a janela com o que foi escrito
      this._setForm({ busy: true });
      if ((await this._saveAppPrefs({ people: { ...manual, [name]: rec } })) === false) return this._setForm({ busy: false });
      if (outro) {
        // A janela fica, limpa, com o mesmo tipo (pessoa ou pet)
        return this._abrirOutro(() => this._openSheet("pessoa", { name: "", pet: !!f.pet, perfil: "", cor: this._corNova(), mode: "add" }));
      }
      if (this._janela) {
        // Na janela do CorrerIA, avisa salvo (ele fecha a moldura)
        this._janelaSalvo = true;
        return this._closeSheet();
      }
      await this._closeSheet();
      this._showToast(f.pet ? `Pet adicionado: ${name}` : `Pessoa adicionada: ${name}`);
    }

    /** O Salvar da janela Editar Ana: grava só o que mudou nela (o resto de `app.people[nome]` fica como está). */
    async _savePessoaEdit(f) {
      if (f.pet) f = { ...f, alergias: "", alergia_outra: "" };
      else f = { ...f, alergia_outra: f.outra ? limpaAlergias(f).alergia_outra || "" : "" };
      const mudou = ["pet", "perfil", "cal", "care", "cor", "alergias", "alergia_outra"].filter((k) => f[k] !== f.era[k]);
      if (mudou.length) {
        const joga = (n) => foldText(n) === foldText(f.name);
        this._setForm({ busy: true });
        const s = f.pet && !f.era.pet && this._score ? this._score() : null;
        // a pet leaves Quem faz and the placar
        if (s && (s.participants || []).some(joga)) await this._scorePrefs({ participants: s.participants.filter((n) => !joga(n)) });
        const key = this._pessoaChave(f.name);
        const manual = this._app("people", null) || {};
        const rec = { ...(manual[key] || {}) };
        for (const k of mudou) {
          if (k === "cal") rec.cal = f.cal || false; // Nenhum: nem o que tem o nome dela
          else if (k === "alergias" && f.alergias) rec.alergias = f.alergias.split(",");
          else if (f[k]) rec[k] = f[k];
          else delete rec[k];
        }
        if ((await this._saveAppPrefs({ people: { ...manual, [key]: rec } })) === false) return this._setForm({ busy: false });
      }
      await this._closeSheet();
      this._showToast(`${f.pet ? "Pet salvo" : "Pessoa salva"}: ${f.name}`);
    }

    /** O Apagar da janela: tira da lista quem foi posto aqui, e o nome dele de quem recebia os avisos por ele. */
    _apagarPessoa() {
      const f = this._form;
      this._openSheet("confirm", {
        title: `Apagar “${clip(f.name, 28)}”?`,
        text: f.pet ? "O perfil e a cor se apagam. Se tiver remédio, o nome continua na lista." : "O perfil, o calendário e a cor se apagam. Se tiver remédio ou rotina, o nome continua na lista.",
        label: "Apagar",
        danger: true,
        run: async () => {
          const fora = (n) => foldText(n || "") === foldText(f.name);
          const people = {};
          for (const [n, v] of Object.entries(this._app("people", null) || {})) {
            if (fora(n)) continue;
            people[n] = { ...v };
            if (fora(people[n].care)) delete people[n].care;
          }
          if ((await this._saveAppPrefs({ people: Object.keys(people).length ? people : null })) === false) return;
          await this._closeSheet();
          this._showToast(f.pet ? "Pet apagado" : "Pessoa apagada");
        },
      });
    }
  };
