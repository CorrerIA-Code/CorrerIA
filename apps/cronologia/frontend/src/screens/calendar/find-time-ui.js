// Combinar um evento com os outros. O Achar um horário livre, no Horário do evento: as pessoas, a duração e a semana, e três horários em que ninguém
// tem nada; o toque num deles volta para o evento com o dia e a hora. E o Mandar, na ficha: a mensagem do WhatsApp para quem não usa o app. As
// contas: services/free-time.js e services/send-invite.js.
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { DURACOES, DUR_MAX, PARTES, horarios, janelasTexto, livres } from "../../../../rootfs/app/services/free-time.js";
import { mensagem } from "../../../../rootfs/app/services/send-invite.js";
import { linkDoZap } from "../../../../rootfs/app/services/cleaner-rules.js";
import { corPessoa } from "../family/calendar-owners.js";
import { outroBotao, outroLinha, quanto, vale } from "../now/other-number.js";
import { addDays, cap, dateShort, dayDiff, dayLabel, fromYmd, hm, splitLinks, startOfDay, ymd } from "../../helpers/util.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;
const DUR = { 30: "30 min", 60: "1 hora", 120: "2 horas", 180: "3 horas" };
const POR_VEZ = 3;
const duracao = (f) => (f.outro ? (vale(f.outro, DUR_MAX) ? Number(f.outro.n) * (f.outro.unit === "horas" ? 60 : 1) : 0) : f.minutos);
const duracaoTexto = (f) => (f.outro ? quanto(f.outro) : DUR[f.minutos]);

export const CombinarMixin = (Base) =>
  class extends Base {
    // ---------------------------------------------------------------- Opções › Adicionar e a ficha

    _renderCombinarOpcoes() {
      const chave = (id, nome, frase) => html`<div class="row switch-row">
        <div class="grow"><div class="label">${nome}</div><div class="hint">${frase}</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${this._app(id, false) === true} @change=${(e) => this._saveAppPrefs({ [id]: e.target.checked ? true : null })} aria-label=${nome} /><span class="track"></span></label>
      </div>`;
      return html`${chave("horario_livre", "Achar um horário livre", "Ao adicionar um evento, sugere três horários em que ninguém tem nada.")}
      ${chave("mandar_on", "Mandar para quem é de fora", "No evento, o WhatsApp abre com o dia, o endereço e um link para a agenda.")}
      ${chave("contagem_on", "Contar os dias", "No evento, escolha uma figura: os dias que faltam aparecem no Agora e na Tela cheia.")}`;
    }

    // ---------------------------------------------------------------- Achar um horário livre

    _renderLivreBotao() {
      if (this._app("horario_livre", false) !== true || !this._peopleCals().length) return nothing;
      return html`<button type="button" class="btn outline livre-abre" id="horario-livre" @click=${() => this._abreLivre()}>${icon("calendar-search")}Achar um horário livre</button>`;
    }

    _abreLivre() {
      const f = this._form;
      const noDia = (h) => Number(h.slice(0, 2)) * 60 + Number(h.slice(3));
      const min = f.allDay || f.endDate || !(f.end > f.start) ? 60 : noDia(f.end) - noDia(f.start);
      const hoje = startOfDay(new Date(this._now));
      const quem = this._peopleCals().map((x) => x.name);
      const semana = dayDiff(this._semanaDe(hoje)[1], hoje) > 2 ? "esta" : "vem"; // no fim da semana, a que vem
      this._openSubSheet("livre", {
        quem, semana, dia: "", parte: "", pula: 0, uid: f.mode === "edit" ? f.uid : "",
        minutos: DURACOES.includes(min) ? min : 60, outro: !DURACOES.includes(min) && min <= DUR_MAX.minutos ? (min % 60 ? { n: min, unit: "minutos" } : { n: min / 60, unit: "horas" }) : null,
      });
    }

    /** A semana de um dia: [o primeiro dia, o primeiro da seguinte]. */
    _semanaDe(d) {
      const de = addDays(startOfDay(d), -((d.getDay() - this._app("week_start", 1) + 7) % 7));
      return [de, addDays(de, 7)];
    }

    _livreDias(f) {
      const hoje = startOfDay(new Date(this._now));
      const [de, ate] = this._semanaDe(f.semana === "outra" && f.dia ? fromYmd(f.dia) : addDays(hoje, f.semana === "vem" ? 7 : 0));
      return [de < hoje ? hoje : de, ate];
    }

    /**
     * O que ocupa as pessoas em [de, ate): os eventos do calendário de cada uma e os dos calendários da casa (o de ninguém que dá para
     * mudar; o dos feriados e o de um time, só de leitura, não). Os remédios, as rotinas, as contas e as tarefas não ocupam.
     */
    _livreEventos(quem, de, ate, uid = "") {
      const donos = this._donosCal();
      const cals = this._writable().filter((c) => !c.hidden && (donos.has(c.id) ? quem.includes(donos.get(c.id)) : true)).map((c) => c.id);
      this._store.ensure(de, ate);
      const l = this._store.query(de, ate, cals).filter((e) => !e.kind && !(uid && e.uid === uid));
      return { cals, eventos: l.map((e) => ({ inicio: e.start, fim: e.end, diaTodo: e.allDay, titulo: e.summary })) };
    }

    _livreFora(dia) {
      const a = this._away();
      return !!a && ymd(dia) >= a.from && ymd(dia) <= a.to;
    }

    _renderLivreSheet() {
      const f = this._form;
      const muda = (ch) => this._setForm({ pula: 0, ...ch });
      const now = new Date(this._now);
      const pessoas = this._peopleCals();
      const pick = (on, ic, nome, run, papel = "radio") => html`<button type="button" class="pick ${on ? "on" : ""}" role=${papel} aria-checked=${on ? "true" : "false"} @click=${run}>${icon(ic)}<span>${nome}</span></button>`;
      const troca = (n) => muda({ quem: f.quem.includes(n) ? f.quem.filter((x) => x !== n) : [...f.quem, n] });
      const [de, ate] = this._livreDias(f);
      return html`${this._sheetHead("Achar um horário livre", () => this._voltarAoPai(), "calendar-search")}
        <div class="field">
          <span class="flabel">Quem vai</span>
          <div class="chip-row grid" role="group" aria-label="Quem vai">${pessoas.map(({ name }) => html`<button type="button" class="pick list ${f.quem.includes(name) ? "on" : ""}" style=${corPessoa(this, name)} role="checkbox" aria-checked=${f.quem.includes(name) ? "true" : "false"} @click=${() => troca(name)}><span class="dot"></span><span>${name}</span></button>`)}</div>
        </div>
        <div class="field">
          <span class="flabel">Duração<span class="fl-val">· ${duracaoTexto(f)}</span></span>
          <div class="chip-row dur c3" role="radiogroup" aria-label="Duração">${DURACOES.map((m) => pick(!f.outro && f.minutos === m, "hourglass", DUR[m], () => muda({ minutos: m, outro: null })))}
            ${outroBotao({ on: !!f.outro, dito: f.outro && vale(f.outro, DUR_MAX) ? quanto(f.outro) : "", abre: () => !f.outro && muda({ outro: { n: 4, unit: "horas" } }) })}</div>
          ${f.outro ? outroLinha({ e: f.outro, max: DUR_MAX, rotulo: "Quanto tempo", muda: (outro) => muda({ outro }) }) : nothing}
        </div>
        <div class="field">
          <span class="flabel">Quando<span class="fl-val">· ${this._livreSemana(f)}</span></span>
          <div class="chip-row c3" role="radiogroup" aria-label="Quando">${pick(f.semana === "esta", "calendar-days", "Esta semana", () => muda({ semana: "esta" }))}${pick(f.semana === "vem", "calendar-days", "Semana que vem", () => muda({ semana: "vem" }))}${pick(f.semana === "outra", "pencil", "Outra semana", () => muda({ semana: "outra", dia: f.dia || ymd(addDays(startOfDay(now), 14)) }))}</div>
          ${f.semana === "outra" ? html`<date-pick .value=${f.dia} kind="nenhum" .min=${ymd(now)} .weekStart=${this._app("week_start", 1)} .bid=${"livre-dia"} .label=${"Um dia da semana"} @pick=${(e) => e.detail.value && muda({ dia: e.detail.value })}></date-pick>` : nothing}
        </div>
        <div class="field">
          <span class="flabel">Parte do dia<span class="fl-val">· ${PARTES.find((p) => p.id === f.parte).label}</span></span>
          <div class="chip-row grid" role="radiogroup" aria-label="Parte do dia">${PARTES.map((p) => pick(f.parte === p.id, p.icon, p.label, () => muda({ parte: p.id })))}</div>
        </div>
        <div class="field livre-lista">
          <span class="flabel">Horários livres</span>
          ${this._renderLivreLista(f, de, ate, now)}
        </div>`;
    }

    _livreSemana(f) {
      const [de, ate] = this._livreDias(f);
      const now = new Date(this._now);
      return f.semana === "esta" ? "Esta semana" : `${dateShort(de, now)} a ${dateShort(addDays(ate, -1), now)}`;
    }

    _renderLivreLista(f, de, ate, now) {
      const aviso = (ic, texto) => html`<div class="field-hint">${icon(ic)}<span>${texto}</span></div>`;
      const minutos = duracao(f);
      if (!f.quem.length) return aviso("info", "Marque quem vai.");
      if (!minutos) return aviso("info", "Diga quanto tempo.");
      const { cals, eventos } = this._livreEventos(f.quem, de, ate, f.uid);
      if (this._store.loading(de, ate)) return aviso("hourglass", "Lendo a agenda…");
      const erros = this._store.errors();
      const falhou = cals.filter((c) => erros.has(c)).map((c) => this._calLabel(c));
      const l = horarios({ eventos, de, ate, minutos, parte: f.parte, agora: now, fora: (d) => this._livreFora(d) });
      const vez = l.slice(f.pula, f.pula + POR_VEZ);
      return html`${vez.map((x) => html`<button type="button" class="livre-op" @click=${() => this._livreEscolhe(x)}>${icon("calendar-check")}<span><b>${cap(dayLabel(x.inicio, now))}</b><small>${hm(x.inicio)} – ${hm(x.fim)}${x.junto.length ? ` · no dia: ${x.junto.join(", ")}` : ""}</small></span>${icon("chevron-right", "sm")}</button>`)}
        ${l.length ? nothing : aviso("info", `Nenhum horário de ${duracaoTexto(f)}. Escolha outra semana, outra parte do dia ou menos tempo.`)}
        ${falhou.length ? aviso("triangle-alert", `Não consegui ler o calendário de ${falhou.join(" e de ")}.`) : nothing}
        ${l.length > POR_VEZ ? html`<button type="button" class="btn outline" @click=${() => this._setForm({ pula: f.pula + POR_VEZ < l.length ? f.pula + POR_VEZ : 0 })}>${icon("chevron-down")}Mostrar outros</button>` : nothing}
        ${aviso("info", "Só conta o que está na agenda de cada pessoa.")}`;
    }

    _livreEscolhe({ inicio, fim }) {
      this._voltarAoPai({ date: ymd(inicio), start: hm(inicio), end: hm(fim), endDate: "", allDay: false });
    }

    /** Para a Conversa: o que está livre para todos nas próximas duas semanas, já calculado (a IA erra a conta). */
    _livresParaIa() {
      const pessoas = this._app("horario_livre", false) === true ? this._peopleCals().map((x) => x.name) : [];
      if (!pessoas.length) return [];
      const now = new Date(this._now);
      const [de, ate] = [startOfDay(now), addDays(startOfDay(now), 14)];
      const { eventos } = this._livreEventos(pessoas, de, ate);
      if (this._store.loading(de, ate)) return [];
      return livres({ eventos, de, ate, agora: now, fora: (d) => this._livreFora(d) }).map((d) => ({ data: ymd(d.dia), livre: janelasTexto(d.janelas) }));
    }

    // ---------------------------------------------------------------- Mandar

    /** O Mandar: ligado, num compromisso que não acabou. */
    _renderMandarBotao(e) {
      if (this._app("mandar_on", false) !== true || e.end <= new Date(this._now)) return nothing;
      return html`<button type="button" class="btn outline kind-act" id="mandar" @click=${() => this._openSubSheet("mandar", { ev: e, notas: false })}>${icon("send")}Mandar</button>`;
    }

    _renderMandarSheet() {
      const { ev: e, notas } = this._form;
      const obs = (e.description || "").trim();
      const texto = mensagem({ titulo: e.summary, inicio: e.start, fim: e.end, diaTodo: e.allDay, local: e.location, notas: notas ? obs : "" }, new Date(this._now));
      return html`${this._sheetHead("Mandar", () => this._voltarAoPai(), "send")}
        <div class="field">
          <span class="flabel">Mensagem</span>
          <div class="mandar-texto">${splitLinks(texto.replace(/^\*(.+)\*$/m, "$1")).map((p) => (p.url ? html`<a href=${p.url} target="_blank" rel="noopener noreferrer">${new URL(p.url).host}/…</a>` : p.text))}</div>
          <div class="field-hint">${icon("info")}<span>Quem recebe toca no último link e põe na agenda. Se o evento mudar, mande de novo.</span></div>
        </div>
        ${obs
          ? html`<div class="row switch-row"><div class="grow"><div class="label">Com as observações</div><div class="hint">${obs.length > 90 ? `${obs.slice(0, 90)}…` : obs}</div></div>
              <label class="switch"><input type="checkbox" switch role="switch" .checked=${notas} @change=${(ev) => this._setForm({ notas: ev.target.checked })} aria-label="Com as observações" /><span class="track"></span></label></div>`
          : nothing}
        <div class="sheet-actions">
          <button type="button" class="btn outline" @click=${() => this._copiaTexto(texto, "Mensagem copiada")}>${icon("copy")}Copiar</button>
          <a class="btn primary" href=${linkDoZap("", texto)} target="_blank" rel="noopener noreferrer">${icon("message-circle")}WhatsApp</a>
        </div>`;
    }
  };
