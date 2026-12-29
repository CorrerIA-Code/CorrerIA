// Vacinas em dia: a lista de cada pessoa e pet (Mais › Família), a janela com o que falta marcar, as próximas e as tomadas, o cartão do Agora e as
// opções. A tabela e as contas ficam em services/vaccine-rules.js; o que se marca, em people[nome].
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { calendarVersion, dataBR, diasAte, dosesDe, idadeTexto, marca, nomeDe, nomesDe, pendentes, quandoTexto, repete, resumoDe, somaMeses } from "../../../../rootfs/app/services/vaccine-rules.js";
import { corPessoa } from "./calendar-owners.js";
import { datePickField } from "../../components/date-picker.js";
import { outroBotao, outroLinha, vale } from "../now/other-number.js";
import { fromYmd, plural, ymd } from "../../helpers/util.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;
const inicial = (n) => (n || "?").trim().charAt(0).toUpperCase();
const CADA = { dias: 365, semanas: 104, meses: 120, anos: 30 };
const PRONTAS = [["", "Não repete", null], ["ano", "Todo ano", { n: 1, unit: "anos" }], ["seis", "A cada 6 meses", { n: 6, unit: "meses" }]];
const CAMPOS = ["nasc", "vac", "vacx", "docs"]; // docs: documents-ui.js
const vazio = (v) => !v || (typeof v === "object" && !Object.keys(v).length);

export const VacinasMixin = (Base) =>
  class extends Base {
    _vacOpcoes() {
      return { on: false, avisar: false, ...(this._app("vacinas", null) || {}) };
    }

    _vacHoje() {
      return ymd(new Date(this._now || Date.now()));
    }

    /** O que se guarda de uma pessoa ou de um pet, com o perfil e o pet do índice (quem é do Home Assistant pode não ter registro). */
    _vacDe(nome) {
      const p = (this._ix().people || []).find((x) => x.name === nome) || {};
      const r = (this._app("people", null) || {})[this._pessoaChave(nome)] || {};
      return { ...r, pet: !!(p.pet || r.pet), perfil: r.perfil || p.perfil || "" };
    }

    /** O que pede uma ação, por pessoa: [{quem, pet, doses}]; vazio com a opção desligada. */
    _vacPendentes() {
      return this._vacOpcoes().on ? pendentes(this._app("people", null) || {}, this._vacHoje()) : [];
    }

    /** Grava o nascimento, as doses ou as de fora da lista; com aviso, o Desfazer volta só esses campos. */
    async _vacGrava(nome, ch, aviso = "") {
      const key = this._pessoaChave(nome);
      const people = this._app("people", null) || {};
      const era = people[key] || {};
      const com = (r, novo) => {
        const rec = { ...r };
        for (const k of CAMPOS) {
          if (k in novo) rec[k] = novo[k];
          if (vazio(rec[k])) delete rec[k];
        }
        return rec;
      };
      if ((await this._saveAppPrefs({ people: { ...people, [key]: com(era, ch) } })) === false) return false;
      if (aviso) {
        const volta = Object.fromEntries(CAMPOS.filter((k) => k in ch).map((k) => [k, era[k]]));
        this._showToast(aviso, {
          label: "Desfazer",
          run: () => {
            const agora = this._app("people", null) || {};
            return this._saveAppPrefs({ people: { ...agora, [key]: com(agora[key] || {}, volta) } });
          },
        });
      }
      return true;
    }

    // ---------------------------------------------------------------- Mais › Família

    _renderVacinasPainel() {
      const people = this._ix().people || [];
      if (!this._vacOpcoes().on || !people.length) return nothing;
      const hoje = this._vacHoje();
      return html`<div class="panel" id="vacinas">
        ${this._secHead("syringe", "Vacinas")}
        <div class="field people-field">
          ${people.map(
            (p) => html`<button type="button" class="row person-row" @click=${() => this._abreVacinas(p.name)}>
              <span class="avatar pc" style=${corPessoa(this, p.name)} aria-hidden="true">${p.pet ? icon("paw-print") : inicial(p.name)}</span>
              <span class="grow"><div class="label">${p.name}</div><div class="hint">${resumoDe(this._vacDe(p.name), hoje)}</div></span>
              ${icon("chevron-right")}
            </button>`,
          )}
        </div>
      </div>`;
    }

    // ---------------------------------------------------------------- a janela

    _abreVacinas(quem) {
      this._openSheet("vacinas", { quem, aberta: "", lida: null });
    }

    _renderVacinasSheet() {
      const f = this._form;
      const p = this._vacDe(f.quem);
      const hoje = this._vacHoje();
      const doses = dosesDe(p, hoje);
      const conferir = doses.filter((d) => d.grupo === "conferir");
      const proximas = doses.filter((d) => d.grupo === "proximas");
      const feitas = doses.filter((d) => d.grupo === "feitas");
      const ano = somaMeses(hoje, 12);
      const perto = agrupa(proximas.filter((d) => d.quando <= ano));
      const longe = agrupa(proximas.filter((d) => d.quando > ano));
      const ai = this._ai || {};
      const sec = (titulo, corpo, acao = nothing) => html`<div class="field vac-sec"><div class="vac-cab"><h4 class="flabel">${titulo}</h4>${acao}</div>${corpo}</div>`;
      return html`${this._sheetHead(`Vacinas de ${f.quem}`, null, "syringe")}
        ${p.pet
          ? nothing
          : datePickField("Nascimento", p.nasc || "", (v) => this._vacGrava(f.quem, { nasc: v }), { kind: "nenhum", max: hoje, weekStart: this._app("week_start", 1), bid: "vac-nasc" })}
        ${!p.pet && !p.nasc ? html`<span class="field-hint vac-dica">${icon("info")}<span>As vacinas do SUS aparecem pela data de nascimento.</span></span>` : nothing}
        ${this._aiOn() && ai.ready && ai.images && !f.lida && (p.pet || p.nasc)
          ? html`<div class="field imp-field"><span class="flabel">Ler a caderneta com IA</span><div class="imp-tiles">
              <button type="button" class="imp-tile" @click=${() => this._pickFiles("photos")}>${icon("images")}<span>Escolher fotos ou PDF</span></button>
              <button type="button" class="imp-tile ${this._camOk() ? "" : "no-cam"}" @click=${() => this._openCamera()}>${icon("scan-text")}<span>Tirar foto</span>${this._camOk() ? nothing : html`<small>Precisa de endereço seguro</small>`}</button>
            </div></div>`
          : nothing}
        ${f.lida ? this._renderCaderneta(f) : nothing}
        ${conferir.length
          ? sec(
              "Confira na caderneta",
              html`<div class="vac-lista">${conferir.map((d) => this._renderVacDose(d, p, hoje))}</div>`,
              conferir.length > 1 ? html`<button type="button" class="text-btn" @click=${() => this._vacTodas(f.quem, conferir)}>${icon("list-checks")}Já tomou todas</button>` : nothing,
            )
          : nothing}
        ${proximas.length
          ? sec(
              "Próximas",
              html`${[...perto].map(
                ([dia, l]) => html`<div class="vac-dia"><div><b>${dataBR(dia)}</b><span>${[l.every((d) => d.idade === l[0].idade) && l[0].idade != null ? idadeTexto(l[0].idade) : "", diasAte(dia, hoje) <= 14 ? quandoTexto(dia, hoje) : ""].filter(Boolean).join(" · ")}</span></div>
                    <button type="button" class="text-btn" @click=${() => this._vacAgenda(f.quem, dia, l)} aria-label="Pôr na agenda: ${dataBR(dia)}">${icon("calendar-plus")}Pôr na agenda</button></div>
                  <div class="vac-lista">${l.map((d) => this._renderVacDose(d, p, hoje))}</div>`,
              )}
              ${longe.size ? html`<div class="vac-longe">${[...longe].map(([dia, l]) => html`<div class="vac-dia"><div><b>${dataBR(dia)}</b><span>${nomesDe(l, 9)}</span></div></div>`)}</div>` : nothing}`,
            )
          : nothing}
        ${feitas.length ? sec("Tomadas", html`<div class="vac-lista">${feitas.map((d) => this._renderVacDose(d, p, hoje))}</div>`) : nothing}
        ${doses.length ? html`<span class="field-hint">${icon("info")}<span>${p.pet ? "O veterinário decide a dose e a data." : `Pelo calendário do SUS de ${calendarVersion()}. O posto ou o médico decide a dose e a data.`}</span></span>` : nothing}
        <div class="sheet-actions"><button type="button" class="btn outline" @click=${() => this._openSubSheet("vacina", { quem: f.quem, nome: "", data: hoje, rep: "", outro: null })}>${icon("plus")}Outra vacina</button></div>`;
    }

    /** Uma dose: o toque abre o quando; na tomada, o Desmarcar. */
    _renderVacDose(d, p, hoje) {
      const f = this._form;
      const chave = `${d.grupo}:${d.id}`;
      const aberta = f.aberta === chave;
      const feita = d.grupo === "feitas";
      const crianca = p.nasc && hoje < somaMeses(p.nasc, 120);
      const fim = !feita && d.ate && diasAte(d.ate, hoje) <= 60 ? `só até ${dataBR(d.ate)}` : "";
      const frase = feita
        ? d.feita === "nao" ? "Não precisa" : d.feita === "sim" ? `Tomada${d.semData ? ". Com o dia, a próxima aparece aqui" : ""}` : dataBR(d.feita)
        : [d.grupo === "conferir" && d.idade != null && crianca ? idadeTexto(d.idade) : d.grupo === "conferir" && d.idade == null && d.quando < hoje ? `desde ${dataBR(d.quando)}` : "", d.contra].filter(Boolean).join(" · ");
      const muda = (valor) => this._vacMarca(f.quem, d, valor);
      return html`<button type="button" class="row vac-dose" aria-expanded=${aberta ? "true" : "false"} @click=${() => this._setForm({ aberta: aberta ? "" : chave })}>
          <span class="sel-mark ${feita ? "on" : ""}" aria-hidden="true">${feita ? icon(d.feita === "nao" ? "x" : "check") : nothing}</span>
          <span class="grow"><div class="vac-nome">${d.nome}${d.dose ? html` <span>${d.dose}</span>` : nothing}</div>${frase || fim ? html`<div class="hint">${frase}${frase && fim ? " · " : ""}${fim ? html`<span class="late">${fim}</span>` : nothing}</div>` : nothing}</span>
        </button>
        ${aberta
          ? html`<div class="vac-abre">
              ${feita && d.feita !== "nao" && !repete(d.id) ? datePickField("Quando tomou", d.feita === "sim" ? "" : d.feita, muda, { kind: "nenhum", min: p.nasc, max: hoje, bid: "vac-quando" }) : nothing}
              ${feita ? nothing : datePickField("Quando tomou", "", muda, { kind: "passado", min: p.nasc, max: hoje, bid: "vac-quando" })}
              <div class="chip-row">
                ${feita
                  ? html`<button type="button" class="pick" @click=${() => muda("")}>${icon("undo-2")}<span>${repete(d.id) && d.feita !== "nao" ? "Desmarcar a última" : "Desmarcar"}</span></button>`
                  : html`<button type="button" class="pick" @click=${() => muda("sim")}>${icon("check")}<span>Tomou, sem o dia</span></button>
                      ${d.minha ? html`<button type="button" class="pick" @click=${() => this._vacTira(f.quem, d)}>${icon("x")}<span>Tirar da lista</span></button>` : html`<button type="button" class="pick" @click=${() => muda("nao")}>${icon("x")}<span>Não precisa</span></button>`}`}
                ${feita && d.minha ? html`<button type="button" class="pick" @click=${() => this._vacTira(f.quem, d)}>${icon("x")}<span>Tirar da lista</span></button>` : nothing}
              </div>
            </div>`
          : nothing}`;
    }

    async _vacMarca(quem, d, valor) {
      // o dia trocado numa já tomada: não é uma dose a mais
      const ch = marca(this._vacDe(quem), d.id, valor);
      this._setForm({ aberta: "" });
      const nome = `${d.nome}${d.dose && !repete(d.id) ? ` (${d.dose})` : ""}`;
      if (await this._vacGrava(quem, ch, `${nome}: ${valor === "" ? "desmarcada" : valor === "nao" ? "não precisa" : "marcada"}`)) this._haptic("success");
    }

    _vacTodas(quem, doses) {
      const p = this._vacDe(quem);
      const novo = doses.reduce((r, d) => ({ ...r, ...marca(r, d.id, "sim") }), p);
      return this._vacGrava(quem, { vac: novo.vac, vacx: novo.vacx }, `${plural(doses.length, "dose marcada", "doses marcadas")}`);
    }

    _vacTira(quem, d) {
      this._setForm({ aberta: "" });
      return this._vacGrava(quem, { vacx: (this._vacDe(quem).vacx || []).filter((x) => x.id !== d.id) }, `${d.nome}: fora da lista`);
    }

    /** O Novo evento já preenchido: a pessoa escolhe a hora e o lugar. */
    _vacAgenda(quem, dia, doses) {
      this._openForm({ date: fromYmd(dia) });
      if (this._sheet !== "form") return;
      this._setForm({ title: `Vacina: ${quem}`, notes: doses.map((d) => `${d.nome}${d.dose ? `, ${d.dose}` : ""}`).join("\n") });
      this._guardaAbriu();
    }

    // ---------------------------------------------------------------- a caderneta lida pela IA

    _renderCaderneta(f) {
      const { itens } = f.lida;
      const n = itens.filter((x) => x.on).length;
      return html`<div class="field vac-sec">
        <h4 class="flabel">Lidas na caderneta</h4>
        <div class="vac-lista">${itens.map(
          (x, i) => html`<button type="button" class="row vac-dose" role="checkbox" aria-checked=${x.on ? "true" : "false"} @click=${() => this._setForm({ lida: { itens: itens.map((y, j) => (j === i ? { ...y, on: !y.on } : y)) } })}>
            <span class="sel-mark ${x.on ? "on" : ""}" aria-hidden="true">${x.on ? icon("check") : nothing}</span>
            <span class="grow"><div class="vac-nome">${x.nome || nomeDe(x.id)}</div><div class="hint">${dataBR(x.data)}</div></span>
          </button>`,
        )}</div>
        <div class="vac-lida-acts">
          <button type="button" class="btn outline" @click=${() => this._setForm({ lida: null })}>${icon("x")}Descartar</button>
          <button type="button" class="btn primary" ?disabled=${!n} @click=${() => this._vacGuardaLidas()}>${icon("check")}${n ? `Marcar ${n}` : "Marcar"}</button>
        </div>
      </div>`;
    }

    /** O que a IA leu vira a lista para conferir; o que já está marcado com o mesmo dia fica de fora. */
    _vacLidas(item, f) {
      const p = this._vacDe(f.quem);
      const vac = p.vac || {};
      const doses = item.doses
        .filter((x) => (repete(x.id) ? !(Array.isArray(vac[x.id]) && vac[x.id].includes(x.data)) : vac[x.id] !== x.data))
        .filter((x) => !!p.pet === (x.id === "raiva"))
        .map((x) => ({ ...x, on: true }));
      const outras = item.outras.filter((x) => !(p.vacx || []).some((y) => y.nome.toLowerCase() === x.nome.toLowerCase() && y.datas.includes(x.data))).map((x) => ({ ...x, on: true }));
      return [...doses, ...outras].sort((a, b) => a.data.localeCompare(b.data));
    }

    async _vacGuardaLidas() {
      const f = this._form;
      const itens = f.lida.itens.filter((x) => x.on);
      let r = this._vacDe(f.quem);
      for (const x of itens) r = { ...r, ...(x.id ? marca(r, x.id, x.data) : poeMinha(r, x.nome, x.data, null)) };
      if (await this._vacGrava(f.quem, { vac: r.vac, vacx: r.vacx }, plural(itens.length, "dose marcada", "doses marcadas"))) {
        this._haptic("success");
        if (this._sheet === "vacinas") this._setForm({ lida: null });
      }
    }

    // ---------------------------------------------------------------- Outra vacina

    _renderVacinaSheet() {
      const f = this._form;
      const hoje = this._vacHoje();
      const rep = f.outro ? "outro" : f.rep;
      return html`${this._sheetHead("Outra vacina", () => this._voltarAoPai(), "syringe")}
        <label class="field"><span class="flabel">Nome</span>
          <input type="text" id="vac-nome" maxlength="60" data-obrigatorio="nome" aria-required="true" aria-invalid=${this._falta === "nome" ? "true" : "false"} placeholder=${this._vacDe(f.quem).pet ? "Ex.: V10" : "Ex.: Herpes-zóster"} .value=${f.nome} @input=${(e) => this._setForm({ nome: e.target.value })} /></label>
        <div class="field"><span class="flabel">Repete</span>
          <div class="chip-row">
            ${PRONTAS.map(([id, nome]) => html`<button type="button" class="pick ${rep === id ? "on" : ""}" aria-pressed=${rep === id ? "true" : "false"} @click=${() => this._setForm({ rep: id, outro: null })}>${icon(id ? "repeat" : "x")}<span>${nome}</span></button>`)}
            ${outroBotao({ on: !!f.outro, abre: () => !f.outro && this._setForm({ outro: { n: 3, unit: "anos" } }) })}
          </div>
          ${f.outro ? outroLinha({ e: f.outro, max: CADA, antes: "A cada", rotulo: "De quanto em quanto tempo", muda: (e) => this._setForm({ outro: e }) }) : nothing}
        </div>
        ${datePickField("Quando tomou", f.data, (v) => this._setForm({ data: v }), { kind: "passado", max: hoje, bid: "vac-data", none: "Vai tomar" })}
        ${f.data ? nothing : datePickField("Quando vai tomar", f.para || "", (v) => this._setForm({ para: v }), { kind: "futuro", min: hoje, bid: "vac-para" })}
        <div class="sheet-actions"><button type="button" class="btn primary" @click=${() => this._saveVacina()}>${icon("plus")}Adicionar</button></div>`;
    }

    async _saveVacina() {
      const f = this._form;
      const nome = (f.nome || "").replace(/\s+/g, " ").trim();
      if (!nome) {
        this._showToast("Escreva o nome da vacina");
        return this._recusar("nome");
      }
      if (f.outro && !vale(f.outro, CADA)) return this._showToast("Confira de quanto em quanto tempo ela repete");
      const cada = f.outro ? { n: Number(f.outro.n), unit: f.outro.unit } : (PRONTAS.find(([id]) => id === f.rep) || [])[2];
      const ch = poeMinha(this._vacDe(f.quem), nome, f.data, cada, f.data ? "" : f.para || "");
      if (await this._vacGrava(f.quem, { vacx: ch.vacx }, `${nome}: na lista`)) this._voltarAoPai();
    }

    // ---------------------------------------------------------------- o Agora e as opções

    _renderVacinasAgora() {
      const l = this._vacPendentes();
      if (!l.length) return nothing;
      const hoje = this._vacHoje();
      return html`<div class="panel vacinas" id="vacinas-agora">
        ${this._panelHead("syringe", "accent", "Vacinas")}
        ${l.map(({ quem, pet, doses }) => {
          const passou = doses[0].quando < hoje;
          return html`<button type="button" class="bill gav vac-agora" @click=${() => this._abreVacinas(quem)}>
            <span class="avatar pc" style=${corPessoa(this, quem)} aria-hidden="true">${pet ? icon("paw-print") : inicial(quem)}</span>
            <span class="bill-tx"><b>${quem}</b><small class=${passou ? "late" : ""}>${nomesDe(doses)}${passou ? "" : ` · ${quandoTexto(doses[0].quando, hoje)}`}</small></span>
            ${icon("chevron-right")}
          </button>`;
        })}
      </div>`;
    }

    /** Configurações › Opções › Família (até a 1.244.0, Saúde da família). */
    _renderSaudeOpcoes() {
      const o = this._vacOpcoes();
      const chave = (id, nome, frase) => html`<div class="row switch-row">
        <div class="grow"><div class="label">${nome}</div><div class="hint">${frase}</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${o[id]} @change=${(e) => this._saveAppPrefs({ vacinas: { ...o, [id]: e.target.checked } })} aria-label=${nome} /><span class="track"></span></label>
      </div>`;
      return html`<div class="panel" id="saude-familia">
        ${this._secHead("users", "Família")}
        ${chave("on", "Vacinas", "A lista de cada pessoa e pet em Mais › Família. As que faltam aparecem no Agora.")}
        ${o.on ? html`<div class="sub-op"><div class="sub-box di-op">${chave("avisar", "Avisar das vacinas no celular", "Uma semana antes de cada dose.")}</div></div>` : nothing}
        ${this._renderMedidasOpcoes()}
        ${this._renderDocumentosOpcoes()}
        ${this._renderMalaOpcao()}
        ${this._renderCarrosOpcoes()}
      </div>`;
    }
  };

/** As próximas por dia: Map dia → doses, na ordem. */
function agrupa(l) {
  const m = new Map();
  for (const x of l) m.set(x.quando, [...(m.get(x.quando) || []), x]);
  return m;
}

/** {vacx} com uma de fora da lista: a do mesmo nome ganha a data; a nova entra com o próximo id. */
export function poeMinha(p, nome, data, cada, para = "") {
  const l = p.vacx || [];
  const tem = l.find((x) => x.nome.toLowerCase() === nome.toLowerCase());
  const datas = data ? [data] : [];
  if (tem) return { vacx: l.map((x) => (x === tem ? { ...x, datas: [...x.datas, ...datas], ...(cada ? { cada } : {}), ...(para ? { para } : {}) } : x)) };
  const id = `x${1 + Math.max(0, ...l.map((x) => Number(x.id.slice(1))))}`;
  return { vacx: [...l, { id, nome, datas, ...(cada ? { cada } : {}), ...(para ? { para } : {}) }] };
}
