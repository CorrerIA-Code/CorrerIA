// A janela do item: o nome, o prazo, a repetição, o calendário, a hora e os detalhes. Mixed into <resolvia-panel>.
import { html, nothing, live } from "../../vendor/lit-all.min.js";
import { campoRecusado } from "../shared/phone-keyboard.js";
import {
  seguinte, primeira, rotulo, DIAS_SEMANA, MESES, voltaDepois, diasEntre, diasDoMes, mesDaPrimeira,
} from "../../../rootfs/app/services/repeat-types.js";
import { stripMark } from "./points.js";
import { passosOk } from "../components/steps.js";
import { tempoTxt } from "./now-extras.js";
import { renderCalendar, monthOf } from "../shared/calendar.js";
import { achaData, fundoMarcado, rolaFundo } from "../shared/date-in-name.js";
import { F, has, colorVars, plural, parseDue, dueInfo, quickDates, shortDate, timeSlots, ymd, soNumero, keyOf, isDone } from "../helpers/util.js";
import { icon, store, quickIc, DEFAULT_TIME } from "../core/keys.js";

const REPEAT_PICKS = [
  { days: 1, label: "Todo dia" },
  { days: 2, label: "2 dias" },
  { days: 3, label: "3 dias" },
  { days: 7, label: "1 semana" },
  { days: 14, label: "2 semanas" },
  { days: 30, label: "1 mês" },
];
// Os jeitos de repetir um item
const REPEAT_MODOS = [
  { id: "nao", label: "Não", ic: "x" },
  { id: "depois", label: "Depois de concluir", ic: "repeat" },
  { id: "semana", label: "Dias da semana", ic: "calendar-days" },
  { id: "mes", label: "Todo mês", ic: "calendar" }, // O nome do CronologIA
  { id: "ano", label: "Todo ano", ic: "calendar-clock" }, // O IPTU, o seguro
  { id: "meses", label: "De meses em meses", ic: "clock-fading" }, // O filtro, a vacina
];
const SEMANA_LETRA = ["D", "S", "T", "Q", "Q", "S", "S"];
const DETALHES_KEY = "resolvia-mais-detalhes"; // Novo item › Mais detalhes aberto, no aparelho

export const EditItem = (Base) => class extends Base {
  _openEdit(list, item, semCrono = false) {
    // A tarefa que a CronologIA guarda aqui abre o Editar dela, na CronologIA (cronologia-tasks.js); sem como, a de só ver
    if (!semCrono && this._mirrored(list.id, item.uid) && this._abrirCrono(list, item)) return;
    const due = parseDue(item.due);
    const rule = this._ruleFor(list.id, item);
    this._openSheet("item", {
      mode: "edit",
      listId: list.id,
      key: keyOf(item),
      target: list.id,
      summary: item.summary || "",
      description: stripMark(item.description),
      // Observações off: the field stays for an item that already has notes (to see or clear them)
      hadNotes: !!stripMark(item.description).trim(),
      mirrored: this._mirrored(list.id, item.uid),
      due: item.due || null,
      date: due ? due.date : null,
      time: due ? due.time : null,
      // Como o item estava ao abrir (o Salvar manda só o que a pessoa mudou) e os outros com o mesmo nome (save.js)
      de: {
        summary: item.summary || "",
        description: stripMark(item.description).trim(),
        date: due ? due.date : null,
        time: due ? due.time : null,
        iguais: (list.items || []).filter((i) => i !== item && !isDone(i) && i.summary === item.summary).map(keyOf),
      },
      ...this._repForm(rule),
      points: this._rawPoints(list.id, item.summary),
      pointsOrig: this._rawPoints(list.id, item.summary),
      room: this._roomIdOf(list.id, item.summary),
      rooms: this._roomIdsOf(list.id, item.summary),
      roomsOrig: this._roomIdsOf(list.id, item.summary),
      equips: this._equipIdsOf(list.id, item.summary),
      equipsOrig: this._equipIdsOf(list.id, item.summary),
      // what is kept, even with Serviços externos off (no field then): a rename or a move takes it along
      ext: this._externalRaw(list.id, item.summary),
      extOrig: this._externalRaw(list.id, item.summary),
      passos: this._passosOf(list.id, item.summary),
      passosOrig: this._passosOf(list.id, item.summary),
      tempo: this._tempoRaw(list.id, item.summary),
      tempoOrig: this._tempoRaw(list.id, item.summary),
      dono: this._donoTarefa(list.id, item.summary) || null,
      donoOrig: this._donoTarefa(list.id, item.summary) || null,
      folha: this._guardado("folhas", list.id, item.summary),
      folhaOrig: this._guardado("folhas", list.id, item.summary),
      chegar: this._chegarOf(list.id, item.summary),
      chegarOrig: this._chegarOf(list.id, item.summary),
      photos: this._photosOf(list.id, item.summary),
      photosOrig: this._photosOf(list.id, item.summary),
      // Where the saved attachments are (Apagar takes one out of the task right away)
      photosAt: { list: list.id, summary: item.summary },
    });
    this._semLugar = undefined;
    this._loadPoints();
  }

  /**
   * O Salvar recusou o campo vazio (o data-obrigatorio dele); ele fica com a borda vermelha (aria-invalid, até a pessoa escrever) e, no computador,
   * com o foco; no celular, nunca o foco: só a rolagem até ele, quando está fora da tela.
   */
  async _recusar(campo) {
    this._falta = campo;
    await this.updateComplete;
    campoRecusado(this.renderRoot && this.renderRoot.querySelector(`.sheet [data-obrigatorio="${campo}"]`));
  }

  /** Embaixo do campo recusado, o que falta; some quando a pessoa escreve. */
  _oQueFalta(campo, texto) {
    return this._falta === campo ? html`<span class="field-hint" id="falta-${campo}" role="alert">${texto}</span>` : nothing;
  }

  _setForm(changes) {
    // a date the person chose is not the one the repetition filled in
    if ("date" in changes && !("dateAuto" in changes)) changes = { ...changes, dateAuto: false };
    // Mexeu num campo depois de um Salvar que não foi: o aviso de antes sai (save.js)
    const f = this._form;
    if (f && (f.erro || f.aviso) && !["busy", "erro", "aviso"].some((k) => k in changes) && Object.keys(changes).some((k) => !this._guarda || this._guarda.chaves.includes(k)))
      changes = { ...changes, erro: "", aviso: "" };
    this._form = { ...f, ...changes };
  }

  /** O que a lista do formulário guarda de um prazo: o dia e a hora. */
  _guardaPrazo(f) {
    const feat = (this._list(f.target) || {}).features;
    return { dia: this._dueOn() && (has(feat, F.DUE_DATE) || has(feat, F.DUE_DATETIME)), hora: has(feat, F.DUE_DATETIME) };
  }

  /**
   * O que muda no Novo item com o nome que a pessoa escreve. A data escrita no nome vira o prazo; o prazo que ela já tinha escolhido fica como está,
   * e apagada a data do nome, o prazo sai junto.
   */
  _dataDoNome(summary) {
    const f = this._form;
    const { dia, hora } = this._guardaPrazo(f);
    if (f.mode !== "add" || !dia || (f.date && !f.frase)) return { summary };
    const a = achaData(summary, { hora, nao: f.fraseNao || "" });
    if (!a) return f.frase ? { summary, frase: null, date: null, time: null, cal: null } : { summary };
    // o mesmo trecho: fica o dia ou a hora que a pessoa trocou nos botões
    if (f.frase === a.trecho) return { summary };
    return { summary, frase: a.trecho, date: a.date, time: a.time, cal: null };
  }

  /** O trecho do nome que é o prazo ({ini, fim, trecho, nome, diz}), ou null: sem o prazo, o nome fica como foi escrito. */
  _fraseDe(f) {
    const { dia, hora } = f.frase && f.date ? this._guardaPrazo(f) : {};
    const a = dia ? achaData(f.summary, { hora }) : null;
    const diz = a && dueInfo(f.time && hora ? `${f.date}T${f.time}:00` : f.date).text;
    return a && { ...a, diz: diz.charAt(0).toLowerCase() + diz.slice(1) };
  }

  /** The repetition of a rule as the item form keeps it (rmodo: nao, depois, semana, mes, ano or meses). */
  _repForm(rule) {
    const days = rule && !rule.tipo ? rule.days || 0 : 0;
    const f = {
      rmodo: !rule ? "nao" : rule.tipo || "depois",
      repeat: days,
      repeatCustom: !!days && !REPEAT_PICKS.some((p) => p.days === days),
      rdias: rule && rule.tipo === "semana" ? [...rule.dias] : [],
      rdia: (rule && rule.dia) || null,
      rmes: (rule && rule.mes) || null, // Todo ano
      rcada: (rule && rule.cada) || null, // De meses em meses, e o mês de onde se conta
      rdesde: (rule && rule.desde) || null,
      ruteis: !!(rule && rule.uteis),
    };
    return { ...f, repeatOrig: this._repKey(f) };
  }

  /** What the form says about repeating: null, {days} or a fixed one (services/repeat-types.js). */
  _repSpec(f) {
    const u = f.ruteis ? { uteis: true } : {}; // Somente dias úteis
    if (f.rmodo === "depois" && f.repeat > 0) return { days: f.repeat, ...u };
    if (f.rmodo === "semana" && (f.rdias || []).length) return { tipo: "semana", dias: f.rdias.toSorted((a, b) => a - b), ...u };
    if (f.rmodo === "mes" && f.rdia >= 1 && f.rdia <= 31) return { tipo: "mes", dia: f.rdia, ...u };
    if (f.rmodo === "ano" && f.rdia && f.rmes) return { tipo: "ano", dia: f.rdia, mes: f.rmes, ...u };
    if (f.rmodo === "meses" && f.rdia && f.rcada === 1) return { tipo: "mes", dia: f.rdia, ...u };
    // conta do prazo escolhido à mão ou, sem ele, da próxima vez que o dia chega
    if (f.rmodo === "meses" && f.rdia && f.rcada)
      return { tipo: "meses", cada: f.rcada, dia: f.rdia, desde: f.rdesde || (f.date && !f.dateAuto ? f.date.slice(0, 7) : mesDaPrimeira(f.rdia, ymd(new Date()))), ...u };
    return null;
  }

  _repKey(f) {
    return JSON.stringify(this._repSpec(f));
  }

  /** The repetition of a saved rule, to send again (a move to another list). */
  _ruleSpec(rule) {
    const s = rule.tipo ? Object.fromEntries(["tipo", "dias", "dia", "mes", "cada", "desde"].filter((k) => rule[k] != null).map((k) => [k, rule[k]])) : { days: rule.days };
    return rule.uteis ? { ...s, uteis: true } : s;
  }

  /**
   * A fixed repetition on an item without a deadline starts on its first day (with the deadlines on in that list);
   * the date filled in this way follows the days chosen, and goes when the repetition goes.
   */
  _repDate(f, feat) {
    const spec = this._repSpec(f);
    const canDue = this._dueOn() && (has(feat, F.DUE_DATE) || has(feat, F.DUE_DATETIME));
    if (spec && spec.tipo && canDue && (!f.date || f.dateAuto)) return { date: primeira(spec, ymd(new Date())), dateAuto: true };
    if ((!spec || !spec.tipo) && f.dateAuto) return { date: null, time: null, dateAuto: false };
    return {};
  }

  _setRepModo(id, feat) {
    const f = this._form;
    const base = f.date ? new Date(`${f.date}T12:00:00`) : new Date();
    const next = { ...f, rmodo: id };
    if (id === "depois" && !f.repeat) next.repeat = 7;
    if (id === "semana" && !(f.rdias || []).length) next.rdias = [base.getDay()];
    if ((id === "mes" || id === "meses") && !f.rdia) next.rdia = base.getDate();
    if (id === "meses" && !f.rcada) next.rcada = 6;
    if (id === "ano" && !f.rmes) [next.rdia, next.rmes] = [base.getDate(), base.getMonth() + 1];
    this._setForm({ rmodo: id, repeat: next.repeat, rdias: next.rdias, rdia: next.rdia, rmes: next.rmes, rcada: next.rcada, ...this._repDate(next, feat) });
  }

  /** O dia, o mês (Todo ano) e de quantos em quantos meses. Mudou quantos: a conta recomeça do prazo de agora. */
  _setRepData(muda, feat) {
    const f = { ...this._form, ...muda };
    const max = f.rmodo === "ano" ? diasDoMes(2024, f.rmes - 1) : 31; // 2024 tem o 29 de fevereiro
    const rep = { rmes: f.rmes, rdia: Math.max(0, Math.min(max, f.rdia || 0)) || null, rcada: Math.max(0, Math.min(120, f.rcada || 0)) || null };
    if ("rcada" in muda) rep.rdesde = null;
    this._setForm({ ...rep, ...this._repDate({ ...f, ...rep }, feat) });
  }

  /** Somente dias úteis; a data que a repetição pôs (a primeira) segue. */
  _setRepUteis(on, feat) {
    this._setForm({ ruteis: on, ...this._repDate({ ...this._form, ruteis: on }, feat) });
  }

  _toggleRepDia(i, feat) {
    const f = this._form;
    const rdias = (f.rdias || []).includes(i) ? f.rdias.filter((d) => d !== i) : [...(f.rdias || []), i].sort((a, b) => a - b);
    this._setForm({ rdias, ...this._repDate({ ...f, rdias }, feat) });
  }

  _setRepDia(n, feat) {
    const rdia = Math.max(0, Math.min(31, n || 0)) || null;
    this._setForm({ rdia, ...this._repDate({ ...this._form, rdia }, feat) });
  }

  /** After done: when it comes back (N days later) or its next day (a fixed one: the day the server puts, seguinte). */
  _voltaTexto(rule, item) {
    if (!rule.tipo) {
      const hoje = ymd(new Date());
      return `volta ${this._returnLabel(this._reopenAt(rule.uteis ? diasEntre(hoje, voltaDepois(rule, hoje)) : rule.days))}`;
    }
    const due = parseDue(item && item.due);
    return `próxima ${this._returnLabel(this._diaMs(seguinte(rule, due && due.date, ymd(new Date()))))}`;
  }

  /** A completed task that repeats: when it comes back, or its next day (a fixed one). */
  _voltaDe(rule) {
    return rule.next_due ? `próxima ${this._returnLabel(this._diaMs(rule.next_due))}` : `volta ${this._returnLabel(rule.reopen_at)}`;
  }

  _diaMs(s) {
    const [y, m, d] = String(s).split("-").map(Number);
    return new Date(y, m - 1, d).getTime();
  }

  // A janela não leva mais a cor da lista escolhida (o _sheetStyle saiu); a cor fica só no que mostra a lista, cada um com o seu style: os botões
  // .pick.list, o .imp-dest, as amostras e o .icon-grid do Personalizar.

  /**
   * A maintenance or routine kept by the CronologIA: read only (the CronologIA writes the name, date and notes back).
   * Its points only when they are given (Recompensas on and the scoreboard of the CronologIA on).
   */
  _renderMirroredSheet(src) {
    const f = this._form;
    const m = f.mirrored;
    const pts = this._pointsOf(src.id, f.summary, f.key);
    const due = dueInfo(f.due);
    const canDelete = has(src.features, F.DELETE);
    return html`
      <div class="sheet-head">
        <h3 class="display">${icon(m.tipo === "rotina" ? "house" : "wrench", "sh-ic")}${m.tipo === "rotina" ? "Rotina da casa" : "Manutenção"}</h3>
        <button class="icon-btn" tabindex="-1" @click=${() => this._fechar()} aria-label="Fechar">${icon("x")}</button>
      </div>
      <div class="ro-item">
        <b>${f.summary}</b>
        <div class="ro-tags">
          ${due ? html`<span class="tag ${src.noDue ? "info" : due.tone}">${icon("calendar")}${due.text}</span>` : nothing}
          ${pts ? html`<span class="tag pts">${icon("trophy")}+${pts}</span>` : nothing}
          <span class="tag">${src.name}</span>
        </div>
        ${f.description ? html`<p>${f.description}</p>` : nothing}
      </div>
      ${this._botaoLembrar(f)}
      <p class="sheet-note with-icon">${icon("calendar-clock")}<span>Vem do CronologIA: concluir aqui marca como feito lá${pts ? ` (${pts} pontos)` : ""}. Para editar, use o CronologIA.</span></p>
      <div class="sheet-actions">
        ${canDelete ? html`<button class="btn danger" @click=${() => this._deleteItem()} aria-label="Apagar">${icon("trash")}</button>` : nothing}
        <button class="btn primary" @click=${() => this._closeSheet()}>${icon("check")}Fechar</button>
      </div>
    `;
  }

  /** Outra data: the month of the app opens (or closes) under the choices of Prazo, on the month of the date. */
  _toggleCal() {
    const f = this._form;
    if (!f) return;
    this._setForm({ cal: f.cal ? null : monthOf(f.date), calMonths: false });
    // the month comes into view, inside the sheet
    if (this._form.cal)
      this.updateComplete.then(() => {
        const cal = this.renderRoot.querySelector(".sheet .cal");
        if (cal) cal.scrollIntoView({ block: "nearest", behavior: "smooth" });
      });
  }

  _renderCal(value, onPick) {
    const f = this._form;
    return renderCalendar({ icon, month: f.cal, value, today: ymd(new Date()), onPick, onMonth: (m) => this._setForm({ cal: m }), months: f.calMonths || false, onMonths: (on) => this._setForm({ calMonths: on }) });
  }

  /**
   * The box of Outro horário (out of sight): its times open in the sheet of the app, never the clock of the phone.
   * When the sheet closes it gives the focus back to the box, and the box to the button.
   */
  _timeBox(id, time) {
    return html`<select id=${id} class="time-box" tabindex="-1" aria-label="Horário" @focus=${(e) => {
      const b = e.target.parentNode.querySelector(".time-other");
      if (b) b.focus({ preventScroll: true });
    }} @change=${(e) => this._setForm({ time: e.target.value || null })}>
      <option value="" hidden></option>
      ${timeSlots(time).map((t) => html`<option value=${t}>${t}</option>`)}
    </select>`;
  }

  /** Outro horário: the sheet of select-sheet.js with the box of the times, the one it has marked; Dia todo: it starts at 08:00. */
  _pickTime(sel) {
    const box = this.renderRoot.querySelector(sel);
    const ss = window.__selectSheet;
    if (!box || !ss || !ss.open) return;
    box.value = (this._form && this._form.time) || "";
    ss.open(box);
    if (box.value) return;
    requestAnimationFrame(() =>
      requestAnimationFrame(() => {
        const opt = [...document.querySelectorAll(".ss-wrap .ss-opt")].find((b) => b.textContent.trim() === DEFAULT_TIME);
        if (opt) opt.scrollIntoView({ block: "center" });
      }),
    );
  }

  _renderItemSheet() {
    const f = this._form;
    // A lista que some com a janela aberta (o Home Assistant recarregando, uma lista apagada): a janela fica com a última vista, e o que foi escrito
    // também
    const src = this._list(f.listId) || (this._srcVista && this._srcVista.id === f.listId ? this._srcVista : null);
    const target = this._list(f.target) || src;
    if (!src || !target) return nothing;
    this._srcVista = src;
    if (f.mirrored && f.mode === "edit") return this._renderMirroredSheet(src);
    const novo = f.mode === "add" || !!f.sumiu; // o que foi apagado em outro aparelho entra de novo como um item novo
    const feat = target.features;
    const canDesc = has(feat, F.DESCRIPTION);
    // Mais › Configurações › Opções › Controlar prazos off: no deadline field (an item keeps the date it has)
    const canDate = this._dueOn() && (has(feat, F.DUE_DATE) || has(feat, F.DUE_DATETIME));
    const canTime = has(feat, F.DUE_DATETIME);
    const canDelete = !novo && has(src.features, F.DELETE);
    const quick = quickDates();
    const isQuick = quick.some((q) => q.date === f.date);
    const frase = this._fraseDe(f);
    const targets =
      novo
        ? this._L.filter((l) => has(l.features, F.CREATE) && !l.unavailable && (!l.hidden || l.id === f.target))
        : has(src.features, F.DELETE)
          ? // A lista onde o item está vem sempre, marcada (mesmo uma que não aceita item novo, como a do Alexa)
            this._L.filter((l) => l.id === src.id || (has(l.features, F.CREATE) && !l.unavailable && !l.hidden))
          : [];
    // Cada campo com o seu nome: o Novo item e o Editar item põem os mesmos campos, cada um na sua ordem
    const fixo = ((s) => s && ["ano", "meses"].includes(s.tipo) && { tipo: s.tipo, diz: rotulo(s).replace(/^./, (c) => c.toUpperCase()) })(this._repSpec(f));
    /* O Item é o primeiro campo da janela, e as fotos vêm logo abaixo dele, no Novo item e no Editar item */
    const tiles = f.mode === "add" && this._canImport()
      ? this._renderImportTiles({
          // As fotos e a câmera abrem daqui; o Ler com IA só abre por cima com a foto escolhida (desistiu: fica o Novo item, sem a tela do meio)
          text: () => this._openImport(f.target, "text", true),
          photos: () => this._pickFiles("photos"),
          scan: () => this._openCamera(),
        })
      : nothing;
    /* Os Anexos são o mesmo campo no Novo item, com e sem a IA, e no Editar item */
    const anexos = this._renderPhotosField(f);
    const onde = this._renderWhere(f);
    const repete = this._rulesOk && this._repeatOn() && !f.mirrored && (has(feat, F.UPDATE) || has(feat, F.CREATE))
      ? html`<div class="field">
          <span class="flabel">${icon("repeat", "lbl-ic")}Repete</span>
          <div class="chip-row grid rep-modos">
            ${REPEAT_MODOS.map(
              (m) => html`<button class="pick ${(f.rmodo || "nao") === m.id ? "on" : ""}" data-valor=${fixo && fixo.tipo === m.id ? fixo.diz : nothing} @click=${() => this._setRepModo(m.id, feat)}>${icon(m.ic)}<span>${m.label}</span></button>`,
            )}
          </div>
          ${f.rmodo === "depois"
            ? html`<div class="chip-row grid rep-sub">
                  ${REPEAT_PICKS.map(
                    (p) => html`<button class="pick ${f.repeat === p.days && !f.repeatCustom ? "on" : ""}" @click=${() => this._setForm({ repeat: p.days, repeatCustom: false })}>${icon("repeat")}<span>${p.label}</span></button>`,
                  )}
                  <button class="pick ${f.repeatCustom ? "on" : ""}" @click=${() => this._setForm({ repeatCustom: true, repeat: f.repeat || 4 })}>${icon("pencil")}<span>Outro</span></button>
                </div>
                ${f.repeatCustom
                  ? html`<div class="time-row">
                      <span class="tl">A cada</span>
                      <input type="text" inputmode="numeric" maxlength="3" class="num" .value=${String(f.repeat || "")} @input=${(e) => this._setForm({ repeat: Math.max(0, Math.min(365, parseInt(soNumero(e), 10) || 0)) })} />
                      <span class="tl">dias</span>
                    </div>`
                  : nothing}`
            : nothing}
          ${f.rmodo === "semana"
            ? html`<div class="wdp-row" role="group" aria-label="Dias da semana">
                  ${[0, 1, 2, 3, 4, 5, 6].map((i) => {
                    const on = (f.rdias || []).includes(i);
                    return html`<button type="button" class="wdp ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} aria-label=${DIAS_SEMANA[i]} @click=${() => this._toggleRepDia(i, feat)}>${SEMANA_LETRA[i]}</button>`;
                  })}
                </div>`
            : nothing}
          ${f.rmodo === "mes"
            ? html`<div class="time-row">
                  <span class="tl">Todo dia</span>
                  <input type="text" inputmode="numeric" maxlength="2" class="num" aria-label="Dia do mês" .value=${String(f.rdia || "")} @input=${(e) => this._setRepDia(parseInt(soNumero(e), 10), feat)} />
                </div>
                ${f.rdia > 28 ? html`<div class="field-hint">${icon("info")}<span>Num mês mais curto, no último dia.</span></div>` : nothing}`
            : nothing}
          ${/* 2.183.0 (a ideia «Repetir todo ano e a cada tantos meses») */ ""}
          ${f.rmodo === "ano"
            ? html`<div class="time-row">
                  <span class="tl">Todo dia</span>
                  <input type="text" inputmode="numeric" maxlength="2" class="num" aria-label="Dia" .value=${String(f.rdia || "")} @input=${(e) => this._setRepData({ rdia: parseInt(soNumero(e), 10) }, feat)} />
                  <span class="tl">de</span>
                  <select class="select rep-mes" aria-label="Mês" .value=${live(String(f.rmes))} @change=${(e) => this._setRepData({ rmes: Number(e.target.value) }, feat)}>
                    ${MESES.map((m, i) => html`<option value=${i + 1} ?selected=${f.rmes === i + 1}>${m}</option>`)}
                  </select>
                </div>
                ${f.rdia === 29 && f.rmes === 2 ? html`<div class="field-hint">${icon("info")}<span>Nos anos sem 29 de fevereiro, no dia 28.</span></div>` : nothing}`
            : nothing}
          ${f.rmodo === "meses"
            ? html`<div class="time-row">
                  <span class="tl">A cada</span>
                  <input type="text" inputmode="numeric" maxlength="3" class="num" aria-label="De quantos em quantos meses" .value=${String(f.rcada || "")} @input=${(e) => this._setRepData({ rcada: parseInt(soNumero(e), 10) }, feat)} />
                  <span class="tl">${f.rcada === 1 ? "mês" : "meses"}, no dia</span>
                  <input type="text" inputmode="numeric" maxlength="2" class="num" aria-label="Dia do mês" .value=${String(f.rdia || "")} @input=${(e) => this._setRepData({ rdia: parseInt(soNumero(e), 10) }, feat)} />
                </div>
                ${f.rdia > 28 ? html`<div class="field-hint">${icon("info")}<span>Num mês mais curto, no último dia.</span></div>` : nothing}`
            : nothing}
          ${f.rmodo && f.rmodo !== "nao"
            ? html`<div class="row switch-row rep-uteis">
                <div class="grow"><div class="label">Somente dias úteis</div><div class="hint" style="white-space:normal">No fim de semana ou feriado, volta no dia útil seguinte.</div></div>
                <label class="switch"><input type="checkbox" switch role="switch" .checked=${!!f.ruteis} @change=${(e) => this._setRepUteis(e.target.checked, feat)} aria-label="Somente dias úteis" /><span class="track"></span></label>
              </div>`
            : nothing}
        </div>`
      : nothing;
    const prazo = canDate
      ? html`<div class="field" data-vazio="Sem prazo">
          <span class="flabel">${icon("calendar", "lbl-ic")}Prazo</span>
          <div class="chip-row grid">
            ${quick.map((q) => html`<button class="pick ${f.date === q.date ? "on" : ""}" @click=${() => this._setForm({ date: f.date === q.date ? null : q.date, cal: null })}>${icon(quickIc(q.label))}<span>${q.label}</span></button>`)}
            <button class="pick ${f.date && !isQuick ? "on" : ""}" aria-expanded=${f.cal ? "true" : "false"} @click=${() => this._toggleCal()}>
              ${icon("calendar")}<span>${f.date && !isQuick ? shortDate(f.date) : "Outra data"}</span>
            </button>
            ${f.date ? html`<button class="pick ghost" @click=${() => this._setForm({ date: null, time: null, cal: null })}>${icon("x")}<span>Sem prazo</span></button>` : nothing}
          </div>
          ${f.cal ? this._renderCal(f.date, (d) => this._setForm({ date: d, cal: null })) : nothing}
        </div>`
      : nothing;
    const horario = canDate && canTime && f.date
      ? html`<div class="field">
          <span class="flabel">${icon("clock", "lbl-ic")}Horário</span>
          <div class="chip-row grid">
            <button class="pick ${!f.time ? "on" : ""}" @click=${() => this._setForm({ time: null })}>${icon("sun")}<span>Dia todo</span></button>
            <button class="pick ${f.time === DEFAULT_TIME ? "on" : ""}" @click=${() => this._setForm({ time: DEFAULT_TIME })}>${icon("clock")}<span>${DEFAULT_TIME}</span></button>
            <button class="pick time-other ${f.time && f.time !== DEFAULT_TIME ? "on" : ""}" @click=${() => this._pickTime("#rv-time")}>
              ${icon("clock-fading")}<span>${f.time && f.time !== DEFAULT_TIME ? f.time : "Outro horário"}</span>
            </button>
          </div>
          ${this._timeBox("rv-time", f.time)}
        </div>`
      : nothing;
    const lugar = [this._renderRoomField(f, false), this._renderEquipField(f), this._renderExternalField(f, target.appDue ? feat & ~(F.DUE_DATE | F.DUE_DATETIME) : feat), this._renderPointsField(f)];
    const notas = canDesc && (this._notesOn() || f.hadNotes)
      ? // Logo acima de Lista, e fecha e abre pelo título como os outros campos; fechado, mostra o começo do que há
        // ao lado do título (o field-value.js)
        html`<div class="field notes-field">
          <span class="flabel">${icon("notebook-pen", "lbl-ic")}Observações</span>
          <textarea rows="3" data-fold aria-label="Observações" .value=${f.description} @input=${(e) => this._setForm({ description: e.target.value })} placeholder="Detalhes, links…"></textarea>
        </div>`
      : nothing;
    const passos = this._renderPassosField(f);
    const chegar = this._renderChegarField(f);
    const tempo = this._renderTempoField(f);
    const dono = this._renderDonoField(f);
    const folha = f.mirrored ? nothing : this._renderFolhaField(f);
    const lista = targets.length > 1
      ? html`<div class="field">
          <span class="flabel">${icon("list-todo", "lbl-ic")}Lista</span>
          <div class="chip-row grid">
            ${targets.map((t) => html`<button class="pick list ${f.target === t.id ? "on" : ""}" style=${colorVars(t.color, this._dark)} @click=${() => this._setForm({ target: t.id })}><span class="dot"></span><span>${t.name}</span></button>`)}
          </div>
        </div>`
      : nothing;
    return html`
      <div class="sheet-head">
        <h3 class="display">${icon(f.mode === "add" ? "plus" : "pencil", "sh-ic")}${f.mode === "add" ? "Novo item" : "Editar item"}</h3>
        <button class="icon-btn" tabindex="-1" @click=${() => this._fechar()} aria-label="Fechar">${icon("x")}</button>
      </div>
      <label class="field">
        <span class="flabel">${icon("pencil", "lbl-ic")}Item</span>
        <span class="com-marca">${fundoMarcado(html, f.summary, frase)}<textarea rows="2" data-obrigatorio="summary" aria-required="true" aria-invalid=${this._falta === "summary" ? "true" : "false"} aria-describedby="falta-summary" .value=${f.summary} @scroll=${rolaFundo} @input=${(e) => ((this._falta = ""), this._setForm(this._dataDoNome(e.target.value)))} @keydown=${(e) => e.key === "Enter" && !e.shiftKey && !e.isComposing && e.keyCode !== 229 && (e.preventDefault(), this._saveItem())} placeholder="O que precisa ser resolvido?"></textarea></span>
        ${frase
          ? html`<button type="button" class="pick marca-acao" aria-label="Prazo: ${frase.diz}. Tirar o prazo e deixar “${frase.trecho}” no nome" @click=${(e) => (e.preventDefault(), this._setForm({ frase: null, fraseNao: frase.trecho, date: null, time: null, cal: null }))}>${icon("calendar")}<span>Prazo: ${frase.diz}</span>${icon("x")}</button>`
          : nothing}
        ${this._oQueFalta("summary", "Escreva o nome do item.")}
      </label>
      ${f.mode === "add"
        ? html`${lista}${prazo}${horario}${this._renderDetalhes(f, [tiles, anexos, passos, folha, onde, repete, tempo, dono, chegar, ...lugar, notas])}`
        : html`${anexos}${passos}${folha}${onde}${repete}${prazo}${horario}${tempo}${dono}${chegar}${lugar}${notas}${lista}${this._botaoLembrar(f)}`}
      ${this._avisoSalvar(f)}
      <div class="sheet-actions">
        ${canDelete ? html`<button class="btn danger" ?disabled=${!!f.busy} @click=${() => this._deleteItem()} aria-label="Apagar">${icon("trash")}</button>` : nothing}
        ${f.mode === "add"
          ? html`<button class="btn outline outro" ?disabled=${!!f.busy} @click=${() => this._saveItem(true)}>${this._icSalva(f, "outro", "plus")}Adicionar e abrir outro</button>`
          : nothing}
        <button class="btn primary" ?disabled=${!!f.busy} @click=${() => this._saveItem()}>${this._icSalva(f, "salvar", novo ? "plus" : f.target !== f.listId ? "arrow-right-left" : "check")}${f.sumiu ? "Adicionar de novo" : novo ? "Adicionar" : f.target !== f.listId ? "Mover" : "Salvar"}</button>
      </div>
    `;
  }

  /**
   * 2.183.0 (a ideia «Adicionar uma tarefa numa linha só»): o Novo item abre com o Item, a Lista e o Prazo; os outros campos
   * ficam em Mais detalhes, e o aparelho lembra se ele fica aberto. Fechado, a linha diz o que já está escolhido.
   */
  _renderDetalhes(f, campos) {
    if (campos.every((c) => c === nothing)) return nothing;
    const aberto = store.get(DETALHES_KEY, false) === true;
    const diz = aberto ? "" : this._detalhesDiz(f);
    return html`<button type="button" class="filters-label agrupar-l det-linha" tabindex="-1" aria-expanded=${aberto ? "true" : "false"} @click=${(e) => this._alternaDetalhes(e.currentTarget)}>${icon("sliders-horizontal", "lbl-ic")}Mais detalhes${diz ? html`<span class="filters-val">· ${diz}</span>` : nothing}</button>
      <div class="det-campos" ?hidden=${!aberto}>${campos}</div>`;
  }

  /** Já na tela, antes do desenho: o Abrir tudo procura em seguida os títulos de dentro. */
  _alternaDetalhes(linha) {
    const abre = linha.getAttribute("aria-expanded") !== "true";
    this._haptic("light");
    store.set(DETALHES_KEY, abre);
    linha.setAttribute("aria-expanded", abre ? "true" : "false");
    linha.nextElementSibling.hidden = !abre;
    this.requestUpdate();
  }

  _detalhesDiz(f) {
    const repete = this._rulesOk && this._repeatOn() && this._repSpec(f);
    const t = [
      (f.photos || []).length && plural(f.photos.length, "anexo", "anexos"),
      passosOk(f.passos).length && plural(passosOk(f.passos).length, "passo", "passos"),
      repete && `repete ${rotulo(repete)}`,
      this._tempoOn() && f.tempo && tempoTxt(f.tempo.m),
      this._dividirOn() && f.dono && `de ${f.dono}`,
      this._folhasOn() && f.folha && "com a folha",
      this._lugaresDizem(f.chegar) && `ao chegar em ${this._lugaresDizem(f.chegar)}`,
      ...(this._roomsOn() ? this._formRooms(f).map((id) => this._roomName(id)) : []),
      ...(this._equipsOn() ? (f.equips || []).map((id) => (this._equipOf(id) || {}).nome) : []),
      this._extOn() && f.ext && (f.ext === true ? "Serviço externo" : f.ext),
      f.points && plural(f.points, "ponto", "pontos"),
      (f.description || "").trim() && "observações",
    ].filter(Boolean).join(", ");
    return t.charAt(0).toUpperCase() + t.slice(1);
  }
};
