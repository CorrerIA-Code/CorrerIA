// Criar e mudar um remédio, conta, rotina ou manutenção. Mixed into <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import {
  buildDescription, parseMoney, everyLabel, addEvery, sameDayAfter, foldText, namesOf, PERIODS, EVERY_LIMIT, MAX_TAKE_TURNS, ruleEach,
  rruleOf, nextTurn,
} from "../../../../rootfs/app/services/kinds.js";
import { onRightDay, atMonthEnd } from "../../../../rootfs/app/helpers/recurrence.js";
import { windowEnd, dialogDate, windowRule, inBillMonth, inMonthRow } from "./month-end.js";
import { dayNoSentence } from "../calendar/title-date.js";
import { currentId } from "../../../../rootfs/app/services/take-turns.js";
import { timeField } from "../../components/when-picker.js";
import { datePickField } from "../../components/date-picker.js";
import { otherButton, otherRow, howMuch, isValid } from "../now/other-number.js";
import {
  colorVars, nearestColor, colorById, plural, numberOnly, cap, ymd, hm, fromYmd, startOfDay, addDays, dayDiff, isoLocal, dayLabel, dateShort,
  openedInTurn, seriesDay, inShortMonth, failedMsg, WEEKDAYS, WEEKDAYS_SHORT,
} from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { onCal, calOptions, calColor, personColor } from "../family/calendar-owners.js";
import { KIND_UI, initial, eachCorrect, unitFreq, ruleDays, fromRepeat, EACH_ACCOUNT, EVERY_MAX, WARN_READY, WARN_MAX, rruleToForm } from "./labels.js";

const WD_LETTER = ["D", "S", "T", "Q", "Q", "S", "S"];
// O ícone de cada frequência e de cada duração
export const FREQ_IC = { diario: "repeat", alternado: "repeat", semana: "calendar-days", intervalo: "repeat", mensal: "calendar", depois: "circle-check", uma: "x" };
export const DUR_IC = { sempre: "repeat", dias: "hourglass", ate: "calendar" };
const DOSE_PRESETS = [
  ["1x ao dia", ["08:00"]],
  ["2x", ["08:00", "20:00"]],
  ["3x", ["08:00", "14:00", "20:00"]],
  ["De 8 em 8 h", ["06:00", "14:00", "22:00"]],
];
const EVERY_PRESETS = [
  { n: 1, unit: "meses" },
  { n: 3, unit: "meses" },
  { n: 6, unit: "meses" },
  { n: 1, unit: "anos" },
];
/** Os cômodos escolhidos: os vários ou, na janela que escolhe um só, ele. */
const roomsPicked = (f) => ((f.rooms || []).length ? f.rooms : f.room ? [f.room] : []);
const utcStamp = (d) => d.toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");

export const KindForm = (Base) =>
  class extends Base {
    // ------------------------------------------------------------ forms

    /** A calendar for a model: one named like it ("Remédios", "Casa"…), else the default one. */
    _kindCal(kind) {
      const w = this._writable();
      const re = { remedio: /rem[eé]dio|medica|sa[uú]de/i, conta: /conta|finan|pagar|boleto/i, rotina: /casa|lar|rotina|tarefa/i, manutencao: /manuten|casa|lar/i }[kind];
      const hit = re && w.find((c) => re.test(c.name) && c.canUpdate);
      return (hit || w.find((c) => c.id === this._defaultCal()) || w[0] || {}).id || null;
    }

    /** O Adicionar com um exemplo da lista vazia; o que veio nele não conta como mudança (fechar não pergunta). */
    _openSample(x) {
      this._openKindForm({ kind: x.kind });
      this._setForm(structuredClone(x));
      this._storeOpened();
    }

    _openKindForm({ kind = "remedio", ev = null, copy = false, date = null, ini = {} } = {}) {
      const writable = this._writable();
      const g = this._ix().gerencia || {};
      if (!writable.length && !(kind === "conta" && g.ligado) && !(ev && !copy)) {
        this._openSheet("nocal", {});
        return;
      }
      const today = startOfDay(new Date());
      const d = date ? startOfDay(date) : today;
      let f = {
        mode: "add",
        kind,
        cal: this._kindCal(kind),
        title: "",
        date: ymd(d),
        times: kind === "rotina" ? ["19:00"] : ["08:00"],
        allDay: kind !== "remedio",
        ...rruleToForm(kind === "conta" ? "" : "FREQ=DAILY", d),
        dose: "",
        tem: null, // O Tenho em casa e o Quantos vão em cada dose; null, a pessoa não mexeu (stock-ui.js)
        sai: null,
        who: "",
        reveza: null, // Quem se reveza, na ordem do toque; null, uma pessoa só ou ninguém
        vez: "",
        perfil: "",
        medInfo: null,
        medInfoFor: "",
        medInfoWho: "",
        medBusy: false,
        medErr: "",
        alert: true,
        alto: false, // Tocar no silencioso
        etiqueta: "", // A lida no Adicionar (touch-tag-ui.js)
        aparelho: null, // O escolhido no Adicionar (device-ui.js)
        value: "",
        repeat: "mensal",
        cada: { n: 2, unit: "meses" },
        dest: g.ligado ? "gerencia" : "cal",
        categoria: "",
        every: { n: 6, unit: "meses" },
        afterN: 2,
        afterU: "dias",
        period: "",
        skipHolidays: false,
        last: ymd(today),
        warn: 7,
        history: [],
        ...this._kmForm(),
        ...this._sheetForm(ev),
        points: this._scoreOn() && (kind === "rotina" || kind === "manutencao") ? (kind === "rotina" ? 10 : 30) : 0,
        notes: "",
        location: "",
        // vazios já ao abrir: o que falta aqui não conta como mudança, e fechar perdia o arquivo e o cômodo escolhidos sem perguntar
        anexosNovos: [],
        rooms: [],
        room: null,
        equips: [],
        ...ini,
      };
      if (ev) {
        const k = ev.kind;
        const r = rruleToForm(ev.rrule, ev.start);
        // o remédio não tem o Todo mês: o de todo mês abre no A cada…
        if (k.kind === "remedio" && r.freq === "mensal") Object.assign(r, { freq: "intervalo", interval: 1, intervalU: "meses" });
        const eachAccount = ruleEach(ev.rrule);
        const t = k.reveza ? (this._ix().vezes || {})[currentId(ev.cal, ev)] || { ordem: k.reveza } : {};
        f = {
          ...f,
          ...r,
          mode: copy ? "add" : "edit",
          dup: copy, // O Duplicar, sem o Adicionar e abrir outro
          kind: k.kind,
          cal: copy ? (this._cal(ev.cal) && this._cal(ev.cal).canCreate ? ev.cal : this._kindCal(k.kind)) : ev.cal,
          origCal: ev.cal,
          uid: ev.uid,
          rid: copy ? null : ev.rid,
          raw: ev.raw, // Como estava ao abrir, para o Salvar saber se outra pessoa mudou (edit-conflict.js)
          title: ev.summary,
          date: ymd(ev.start),
          times: ev.allDay ? ["09:00"] : [hm(ev.start)],
          allDay: ev.allDay,
          dose: k.dose || "",
          who: k.who || "",
          reveza: t.ordem || null,
          vez: t.vez || "",
          perfil: k.kind === "remedio" && this._personMeta ? this._personMeta(k.who || "").perfil : "",
          medInfo: k.kind === "remedio" && this._medInfoOf ? this._medInfoOf(ev.summary, k.who || "") : null,
          medInfoFor: ev.summary || "",
          medInfoWho: k.who || "",
          medBusy: false,
          medErr: "",
          alert: k.alert !== false,
          alto: !!k.alto,
          value: k.value != null ? String(k.value.toFixed(2)).replace(".", ",") : "",
          repeat: !eachAccount ? "nao" : eachAccount.n > 1 || !EACH_ACCOUNT[eachAccount.unit] ? "outro" : eachAccount.unit === "anos" ? "anual" : "mensal",
          cada: eachAccount && (eachAccount.n > 1 || !EACH_ACCOUNT[eachAccount.unit]) ? eachAccount : f.cada,
          dest: "cal",
          every: k.every || f.every,
          warn: k.warn ?? 7,
          history: k.history || [],
          ...this._kmForm(k),
          dataEra: ymd(ev.start),
          last: (k.history && k.history[0]) || f.last,
          points: k.points || 0,
          period: (ev.allDay && k.period) || "",
          skipHolidays: !!k.skipHolidays,
          notes: k.notes || "",
          location: ev.location || "",
          // the names, kept when the lists of the ResolvIA are not here
          roomNames: namesOf(k.rooms, k.room),
          equipNames: namesOf(k.equips, k.equip),
          equips: [],
        };
        if ((k.kind === "manutencao" || k.kind === "rotina") && (f.roomNames.length || f.equipNames.length)) {
          const { rooms, items } = this._invLists();
          // by the name: the item in the first room, else in one of the rooms, else any
          const pick = (n) => {
            const same = items.filter((x) => foldText(x.nome) === foldText(n));
            return same.find((x) => foldText(x.roomName) === foldText(f.roomNames[0] || "")) || same.find((x) => f.roomNames.some((r) => foldText(x.roomName) === foldText(r))) || same[0];
          };
          f.equips = [...new Set(f.equipNames.map((n) => (pick(n) || {}).id).filter(Boolean))];
          // every room by its name (a maintenance can have several); the first one is f.room
          f.rooms = f.roomNames.map((n) => (rooms.find((c) => foldText(c.nome) === foldText(n)) || {}).id).filter(Boolean);
          f.room = f.rooms[0] || null;
        }
        // a routine that comes back N days after done (one event, no repetition rule)
        if (k.kind === "rotina" && k.after && !ev.rrule) Object.assign(f, { freq: "depois", afterN: k.after.n, afterU: k.after.unit });
        f.wasAfter = f.freq === "depois";
        f.serie = f.mode === "edit" && !!(ev.rrule || ev.rid); // Uma que se repete, que pode virar a Depois de feita
        // A regra como está na agenda (os dias, o fim, o que a janela não mostra): fica, se a repetição não muda
        f.regra = String(ev.rrule || "").replace(/^RRULE:/, "");
        f.regraDe = fromRepeat(f);
        f.noMesDe = f.noMes;
        Object.assign(f, openedInTurn(f.regra, f.date));
      }
      if (!ev) f = this._withStart(f);
      if (f.mode === "edit" && this._whatExisted) this._whatExisted(ev);
      this._openSheet("form", f);
      if (f.mode === "add") {
        this.updateComplete.then(() => {
          const ta = this.renderRoot.querySelector(".sheet .ev-title-input");
          if (ta) ta.focus();
        });
      }
    }

    /** `first`: o dia da primeira dose deste horário, de onde o «Por N dias» conta. */
    _kindRrule(f, allDay, start, first = start) {
      const right = (r) => onRightDay(r, ymd(start), seriesDay(f)); // Do dia 29 em diante, o último dos meses curtos
      if (f.regra && f.regraDe === fromRepeat(f)) return right(f.regra);
      let r;
      if (f.freq === "diario") r = "FREQ=DAILY";
      else if (f.freq === "alternado") r = "FREQ=DAILY;INTERVAL=2";
      else if (f.freq === "intervalo") {
        const c = eachCorrect({ n: f.interval, unit: f.intervalU || "dias" }, EVERY_LIMIT, "A cada");
        r = rruleOf(c) + (c.unit === "semanas" ? ruleDays(f.byday) : "");
      } else if (f.freq === "semana") r = `FREQ=WEEKLY${ruleDays(f.byday)}`;
      else if (f.freq === "mensal") r = "FREQ=MONTHLY";
      else return null;
      r = windowRule(r, f);
      if (f.dur !== "sempre") {
        const end = f.dur === "ate" ? fromYmd(f.until) : addDays(first, Math.max(1, Number(f.days) || 1) - 1);
        if (end < start) throw new Error("A data final é antes do começo");
        r += allDay ? `;UNTIL=${ymd(end).replace(/-/g, "")}` : `;UNTIL=${utcStamp(new Date(end.getFullYear(), end.getMonth(), end.getDate(), 23, 59, 59))}`;
      }
      return right(r);
    }

    /** The form as Home Assistant events (one per time of day). */
    _kindEvents(f, { keepRrule = true } = {}) {
      const title = (f.title || "").trim();
      if (!title) throw Object.assign(new Error(f.kind === "remedio" ? "Qual é o remédio?" : "Dê um nome"), { campo: "title" });
      const k = { kind: f.kind, notes: f.notes };
      if (f.kind === "remedio") Object.assign(k, { dose: f.dose, who: f.who, alert: f.alert, ...(f.alto ? { alto: true } : {}) });
      else if (f.kind === "rotina") {
        const order = f.freq === "uma" ? null : f.reveza;
        if (order && order.length < 2) throw Object.assign(new Error("Escolha 2 pessoas ou mais para revezar"), { campo: "who" });
        Object.assign(k, { who: order ? "" : f.who, reveza: order, points: Math.max(0, Math.round(Number(f.points) || 0)), period: f.allDay ? f.period || "" : "" });
        if (f.freq === "depois") Object.assign(k, { after: eachCorrect({ n: f.afterN, unit: f.afterU || "dias" }, EVERY_LIMIT, "Volta"), history: f.mode === "edit" ? f.history || [] : [] });
        // the rooms (only rooms for a routine, one or several; an equipment written in the calendar stays)
        const { rooms } = this._invLists();
        const picked = roomsPicked(f).map((id) => rooms.find((c) => c.id === id)).filter(Boolean);
        k.rooms = picked.length ? picked.map((c) => c.nome) : rooms.length ? [] : f.roomNames || [];
        k.equips = f.equipNames || [];
        if (f.skipHolidays) k.skipHolidays = true; // Pular feriados
      }
      else if (f.kind === "conta") {
        k.value = parseMoney(f.value);
        if (!k.value) throw Object.assign(new Error("Coloque o valor"), { campo: "value" });
      } else {
        if (!f.every) throw new Error("Escolha de quanto em quanto tempo");
        const every = eachCorrect(f.every, EVERY_MAX, "A cada");
        Object.assign(k, this._kmFromForm(f, true)); // Os quilômetros
        const warn = eachCorrect({ n: f.warn, unit: "dias" }, WARN_MAX, "Mostrar na tela inicial").n;
        Object.assign(k, { who: f.who, every, warn, history: f.mode === "edit" ? f.history : f.last ? [f.last] : [], points: Math.max(0, Math.round(Number(f.points) || 0)) });
        // the rooms and the equipments, by name; with equipments, the rooms are theirs; without the lists of
        // the ResolvIA here, what it had stays
        const { rooms, items } = this._invLists();
        const equips = (f.equips || []).map((id) => items.find((x) => x.id === id)).filter(Boolean);
        // several rooms without equipments; with equipments, the rooms are theirs
        const picked = roomsPicked(f).map((id) => rooms.find((c) => c.id === id)).filter(Boolean);
        k.equips = items.length ? equips.map((x) => x.nome) : f.equipNames || [];
        k.rooms = equips.length ? [...new Set(equips.map((x) => x.roomName).filter(Boolean))] : picked.length ? picked.map((c) => c.nome) : rooms.length ? [] : f.roomNames || [];
      }
      const base = { summary: title, description: buildDescription(k) };
      if ((f.location || "").trim()) base.location = f.location.trim();
      if (f.kind === "manutencao") {
        const km = this._kmNext(f, k.every); // Pelo tempo ou pelos quilômetros, o que vier primeiro
        const due = km ? fromYmd(km.dia) : f.mode === "edit" ? fromYmd(f.date) : addEvery(fromYmd(f.last || ymd(new Date())), k.every);
        return [{ ...base, start: ymd(due), end: ymd(addDays(due, 1)) }];
      }
      if (f.kind === "conta") {
        const data = dialogDate(f, keepRrule);
        const ev = { ...base, start: data, end: ymd(addDays(fromYmd(data), 1)) };
        // Sem mexer na repetição, a regra de antes inteira (uma conta com fim perdia o fim ao mudar o valor)
        const ruleDef = () => (f.regra && f.regraDe === fromRepeat(f) ? f.regra : windowRule(f.repeat === "outro" ? rruleOf(eachCorrect(f.cada, EVERY_LIMIT, "Repete a cada")) : f.repeat === "anual" ? "FREQ=YEARLY" : "FREQ=MONTHLY", f));
        if (keepRrule && f.repeat !== "nao") ev.rrule = onRightDay(ruleDef(), f.date, seriesDay(f));
        return [ev];
      }
      let day = fromYmd(dialogDate(f, keepRrule));
      const byWeek = f.freq === "semana" || (f.freq === "intervalo" && f.intervalU === "semanas");
      if (byWeek) {
        if (!f.byday.length) throw new Error("Escolha os dias da semana");
        if (f.mode === "add") for (let i = 0; i < 7 && !f.byday.includes(day.getDay()); i++) day = addDays(day, 1);
      }
      const allDay = f.kind === "rotina" && f.allDay;
      const extra = (first) => {
        const rrule = keepRrule ? this._kindRrule(f, allDay, day, first) : null;
        return rrule ? { rrule } : {};
      };
      if (allDay) return [{ ...base, start: ymd(day), end: ymd(addDays(day, 1)), ...extra(day) }];
      const times = [...new Set((f.times || []).filter((t) => /^\d{2}:\d{2}$/.test(t)))].sort();
      if (!times.length) throw new Error("Escolha o horário");
      const len = f.kind === "remedio" ? 15 : 30;
      // Starting today, a time that already passed starts on the next day of the rule
      // (so a remédio created at 19h does not show this morning's dose as late).
      const nextDay = (d) => {
        if (f.freq === "alternado") return addDays(d, 2);
        if (f.freq === "intervalo" && !byWeek) return nextTurn(d, { n: Number(f.interval) || 1, unit: f.intervalU || "dias" });
        if (f.freq === "mensal") return sameDayAfter(d, 1);
        if (byWeek) {
          // o próximo dia marcado; a cada 2 semanas ou mais, os da semana de d e depois os da semana daqui a N (a segunda abre a semana)
          let n = addDays(d, 1);
          for (let i = 0; i < 7 && !f.byday.includes(n.getDay()); i++) n = addDays(n, 1);
          const skips = f.freq === "semana" ? 0 : Number(f.interval) - 1;
          return (n.getDay() + 6) % 7 > (d.getDay() + 6) % 7 && dayDiff(n, d) < 7 ? n : addDays(n, 7 * skips);
        }
        return addDays(d, 1);
      };
      const now = new Date();
      return times.map((t) => {
        const [h, m] = t.split(":").map(Number);
        let d = day;
        if (f.mode === "add" && f.freq !== "uma" && f.freq !== "depois" && new Date(d.getFullYear(), d.getMonth(), d.getDate(), h, m) < now) {
          const next = atMonthEnd(ymd(nextDay(d)), windowEnd(f));
          // Passando do «Até uma data», ela fica na de hoje: na seguinte, o horário não teria nenhuma
          if (f.dur !== "ate" || next <= f.until) d = fromYmd(next);
        }
        const s = new Date(d.getFullYear(), d.getMonth(), d.getDate(), h, m);
        return { ...base, start: isoLocal(s), end: isoLocal(new Date(s.getTime() + len * 60000)), ...extra(d) };
      });
    }

    async _saveKindForm(other = false) {
      // a revisão: o Enter de novo (ou a tecla repetida) enquanto grava não salva duas vezes
      if (this._form.saving) return;
      let f = this._stripSentence(); // O nome sem a data que ele disse
      if (f.kind === "tarefa") return this._saveTodoForm(other);
      if (f.kind === "conta" && f.dest === "gerencia" && f.mode === "add") {
        const value = parseMoney(f.value);
        if (!(f.title || "").trim()) { this._showToast("Dê um nome à conta"); return this._refuse("title"); }
        if (!value) { this._showToast("Coloque o valor"); return this._refuse("value"); }
        // O Outro: o GerencIA guarda de N em N meses
        let repeats = { repete: f.repeat };
        if (f.repeat === "outro") {
          try {
            const c = eachCorrect(f.cada, EACH_ACCOUNT, "Repete a cada");
            const each = c.unit === "anos" ? 12 * c.n : c.n;
            repeats = each === 1 ? { repete: "mensal" } : each === 12 && !windowEnd(f) ? { repete: "anual" } : { repete: "meses", cada: each };
          } catch (err) {
            return this._showToast(err.message);
          }
        }
        const here = this._ofThisWindow({ saving: true });
        try {
          await this.api.newBill({ descricao: f.title.trim(), valor: value, vencimento: dialogDate(f), ...repeats, ...inBillMonth(f), categoria: f.categoria || "" });
          if (other && here()) return this._openOther(() => this._openKindForm({ kind: "conta" }));
          this._haptic("success");
          this._closeSheet(here);
          this._showToast("Conta criada no GerencIA");
        } catch (err) {
          if (here()) this._setForm({ saving: false });
          this._showToast(failedMsg("O GerencIA não criou", err));
        }
        return;
      }
      const wrong = this._stockError(f);
      if (wrong) return this._showToast(wrong);
      const label = KIND_UI[f.kind].label;
      const o = ["rotina", "manutencao", "conta"].includes(f.kind) ? "a" : "o"; // Rotina criada, Remédio criado
      // o que não é da agenda: ela fica como está
      const sheetOnly = this._sheetOnly(f);
      if (sheetOnly || this._stockOnly(f)) {
        const here = this._ofThisWindow({ saving: true });
        const failure = (sheetOnly && (await this._saveSheetFromForm(f))) || (await this._saveStockFromForm(f));
        if (!failure) return this._done(`${label} salv${o}`, f.cal, null, null, here);
        if (here()) this._setForm({ saving: false });
        return this._showToast(failure);
      }
      let evs;
      try {
        // O Adicionar de novo (edit-conflict.js) põe de volta o da janela, com o dia e os dias feitos dela
        evs = this._kindEvents(f.deNovo ? { ...f, mode: "edit" } : f);
      } catch (err) {
        this._showToast(err.message);
        this._refuse(err.campo);
        return;
      }
      const cal = this._cal(f.cal);
      if (!cal) return this._showToast("Escolha o calendário");
      if (await this._otherChanged(f)) return;
      f = this._form;
      const ev = evs[0];
      // Uma rotina que se repete vira a que volta N dias depois de feita: um evento só, no dia desta vez (o ev, sem a regra), e a série sai daqui em
      // diante (com o rid; sem ele, a série toda)
      if (f.mode === "edit" && f.kind === "rotina" && f.freq === "depois" && !f.wasAfter && f.serie) {
        const here = this._ofThisWindow({ saving: true });
        try {
          await this._changeEvent(f, ev, { outro: true, ...(f.rid ? { recurrenceId: f.rid, range: "THISANDFUTURE" } : {}) });
          this._done(`Rotina salva · volta ${howMuch({ n: f.afterN, unit: f.afterU || "dias" })} depois de feita`, f.cal, ev.start, null, here);
        } catch (err) {
          if (here()) this._setForm({ saving: false });
          this._showToast(failedMsg("Não consegui salvar", err));
        }
        return;
      }
      if (f.mode === "edit" && f.rid && cal.canUpdate) {
        this._openSubSheet("scope", { action: "edit", ...f, event: ev }); // o X da pergunta volta para esta janela
        return;
      }
      const here = this._ofThisWindow({ saving: true });
      if (f.kind === "manutencao" && !(await this._kmLast(f))) return;
      // a revisão: com vários horários, os já criados ficam anotados no formulário; o Salvar de novo cria só o resto
      const createdList = [...(f.criados || [])];
      const key = (e) => `${f.cal}|${e.summary}|${e.start}`;
      try {
        if (f.mode === "add") {
          const { pedido: request, deNovo: again } = this._saveNumber(f);
          for (const e of evs) {
            if (createdList.includes(key(e))) continue;
            await this.api.createEvent(f.cal, e, { pedido: `${request}|${e.start}`, deNovo: again, etiqueta: f.etiqueta, aparelho: f.kind === "rotina" ? f.aparelho : null, folha: f.folha });
            createdList.push(key(e));
          }
          // Os anexos escolhidos vão para o item novo (o primeiro horário; os outros veem os mesmos)
          if ((f.anexosNovos || []).length && this._attachNew) this._attachNew(f, ev);
          // Guarda as Informações médicas buscadas no cadastro (e o perfil escolhido para quem toma)
          if (f.kind === "remedio" && this._saveMedInfoFromForm) await this._saveMedInfoFromForm(f);
          const failure = await this._saveStockFromForm(f);
          // O Adicionar e abrir outro: o mesmo tipo, no mesmo calendário
          if (other && here()) {
            this._openOther(() => {
              this._openKindForm({ kind: f.kind });
              if (this._form && this._cal(f.cal)) {
                this._form = { ...this._form, cal: f.cal };
                this._storeOpened();
              }
            }, f.cal);
            if (failure) this._showToast(failure);
          } else this._done(failure ? failure : evs.length > 1 ? `${label} criad${o}: ${evs.length} horários ${onCal(this, cal, 20)}` : `${label} criad${o} ${onCal(this, cal)}`, f.cal, ev.start, null, here);
        } else {
          await this._changeEvent(f, ev);
          if (f.kind === "remedio" && this._saveMedInfoFromForm) await this._saveMedInfoFromForm(f);
          const failure = await this._saveStockFromForm(f);
          this._done(failure ? failure : f.cal !== f.origCal ? `${label} movid${o} ${onCal(this, cal, 24, "para")}` : `${label} salv${o}${f.rid && !cal.canUpdate ? " · a série recomeça neste dia" : ""}`, f.cal, ev.start, null, here);
        }
      } catch (err) {
        if (here()) this._setForm({ saving: false, criados: createdList });
        const done = evs.filter((e) => createdList.includes(key(e))).length;
        this._showToast(done && f.mode === "add" ? `Criei ${done} de ${evs.length} horários. ${failedMsg("Não consegui o resto", err)}` : failedMsg("Não consegui salvar", err));
      }
    }

    /** Model chips at the top of "Adicionar": pick one and the form changes. */
    _renderModelChips(current) {
      const f = this._form;
      return html`<div class="field model-field"><span class="flabel">Tipo<span class="fl-val">· ${(KIND_UI[current] || KIND_UI[""]).label}</span></span><div class="model-strip" role="radiogroup" aria-label="Modelo">
        ${Object.entries(KIND_UI)
          // "evento" is only for marking a plain event Feito: the Evento of this strip is ""
          .filter(([k]) => k !== "evento" && (k !== "tarefa" || this._todoLists().length))
          .map(
            ([k, ui]) => html`<button class="model ${current === k ? "on" : ""}" role="radio" aria-checked=${current === k ? "true" : "false"} @click=${() => {
              if (current === k) return;
              const date = f.date ? fromYmd(dayNoSentence(f)) : null;
              // O que foi escrito segue para a janela do outro tipo
              const carry = Object.fromEntries(["title", "location", "notes"].filter((c) => String(f[c] || "").trim()).map((c) => [c, f[c]]));
              if (k === "tarefa") this._openTodoForm({ date });
              else if (k) this._openKindForm({ kind: k, date });
              else this._openForm({ date });
              if (Object.keys(carry).length) this._setForm(carry);
              if (carry.title) this._setForm({ fraseNao: f.fraseNao, ...this._dateFromTitle(carry.title) }); // A data do nome, na janela nova
            }}>${icon(ui.icon)}<span>${ui.label}</span></button>`,
          )}
      </div></div>`;
    }

    /** The date of a form: the shortcuts and Outra data, with the month right under them (date-picker.js). kind: "futuro"
     * (Hoje, Amanhã, Sábado, Próx. semana) or "passado" (Hoje and Ontem, nothing after today). */
    _dateField(label, value, onPick, id, { kind = "futuro" } = {}) {
      return datePickField(label, value, (v) => v && onPick(v), { kind, max: kind === "passado" ? ymd(new Date()) : "", weekStart: this._app("week_start", 1), bid: id });
    }

    /** pets: whether pets are among the choices (they take medicines, but do no chores). */
    _whoField(label, { pets = false } = {}) {
      const f = this._form;
      const all = this._ix().people || [];
      const isPet = (n) => all.some((p) => p.pet && foldText(p.name) === foldText(n));
      // Revezar, na rotina que se repete: as pessoas na ordem do toque, com o número de cada uma
      const order = f.kind === "rotina" && f.freq !== "uma" ? f.reveza : null;
      const names = [...new Set([...all.filter((p) => pets || !p.pet).map((p) => p.name), ...(f.who ? [f.who] : []), ...(order || [])])];
      const takesTurns = () => this._setForm(order ? { reveza: null, who: order.includes(f.vez) ? f.vez : order[0] || "" } : { reveza: f.who ? [f.who] : [], who: "" });
      const pickWho = (n) => {
        if (order) return this._setForm({ reveza: order.includes(n) ? order.filter((x) => x !== n) : [...order, n].slice(0, MAX_TAKE_TURNS) });
        const who = f.who === n ? "" : n;
        if (f.kind === "remedio" && this._personMeta) {
          const profile = who ? this._personMeta(who).perfil : "";
          return this._setForm({ who, perfil: profile });
        }
        return this._setForm({ who });
      };
      return html`<div class="field">
        <span class="flabel">${label}</span>
        <div class="chip-row" role="group" aria-label=${label} data-obrigatorio="who">
          ${names.map((n) => {
            const i = order ? order.indexOf(n) : -1;
            const on = order ? i >= 0 : f.who === n;
            return html`<button class="pick person list ${on ? "on" : ""}" style=${personColor(this, n)} aria-pressed=${on ? "true" : "false"} @click=${() => pickWho(n)}><span class="avatar sm">${i >= 0 ? i + 1 : isPet(n) ? icon("paw-print") : initial(n)}</span><span>${n}</span></button>`;
          })}
          ${f.kind === "rotina" && f.freq !== "uma" && (names.length > 1 || order) ? html`<button class="pick person everyone ${order ? "on" : ""}" aria-pressed=${order ? "true" : "false"} @click=${takesTurns}><span class="avatar sm">${icon("repeat")}</span><span>Revezar</span></button>` : nothing}
        </div>
        ${order ? html`<div class="field-hint">${icon("info")}<span>Toque nas pessoas na ordem da vez. Quando a rotina fica feita, a vez passa para a próxima.</span></div>` : nothing}
      </div>`; // Sem o «Outra pessoa: adicione em Mais › Avisos»
    }

    _freqField(label = "Repete") {
      const f = this._form;
      const opts = [
        ["diario", "Todo dia"],
        ["alternado", "Dia sim, dia não"],
        ["semana", "Dias da semana"],
        ["intervalo", "A cada…"],
        ...(f.kind === "rotina" ? [["mensal", "Todo mês"], ["depois", "Depois de feita"]] : []),
        ["uma", "Só uma vez"],
      ];
      // editing: a routine that comes back after done stays one; uma que se repete pode virar uma (o _saveKindForm)
      const allowed = f.mode === "edit" && f.kind === "rotina" && f.wasAfter ? opts.filter(([k]) => k === "depois") : opts;
      const each = { n: f.interval, unit: f.intervalU || "dias" };
      const back = { n: f.afterN, unit: f.afterU || "dias" };
      return html`<div class="field">
        <span class="flabel">${label}</span>
        ${(() => {
          // two lines at most: 7 -> 4 + 3, 5 or 6 -> 3 + the rest; the last one fills the gap
          const grid = (itemList) => {
            const n = itemList.length;
            const cols = n <= 4 ? n : n <= 6 ? 3 : 4;
            const span = n % cols ? cols - (n % cols) + 1 : 1;
            return html`<div class="seg seg-grid" role="radiogroup" aria-label=${label} data-n=${n} style="grid-template-columns:repeat(${cols},1fr)">${itemList.map(
              ([k, l], i) => html`<button class=${f.freq === k ? "on" : ""} role="radio" aria-checked=${f.freq === k ? "true" : "false"} data-valor=${f.freq !== k ? nothing : k === "intervalo" ? `A cada ${howMuch(each)}` : k === "depois" ? `Volta ${howMuch(back)} depois de feita` : nothing} style=${i === n - 1 && span > 1 ? `grid-column:span ${span}` : ""} @click=${() => this._setForm({ freq: k })}>${icon(FREQ_IC[k])}<span>${l}</span></button>`,
            )}</div>`;
          };
          // No computador, o que abre número fica embaixo das outras escolhas, com o número ao lado dele (como ao editar a rotina Depois de feita)
          const beside = this._desk && allowed.length > 1 && (f.freq === "intervalo" || f.freq === "depois");
          return beside ? [grid(allowed.filter(([k]) => k !== f.freq)), grid(allowed.filter(([k]) => k === f.freq))] : grid(allowed);
        })()}
        ${/* Em dias, semanas, meses ou anos (o Outro das frequências); a de semanas também com os dias */ ""}
        ${f.freq === "intervalo" ? otherRow({ e: each, max: EVERY_LIMIT, antes: "A cada", rotulo: "De quanto em quanto tempo", muda: (e) => this._setForm({ interval: e.n, intervalU: e.unit }) }) : nothing}
        ${f.freq === "depois" ? otherRow({ e: back, max: EVERY_LIMIT, antes: "Volta em", rotulo: "Tempo depois de feita", muda: (e) => this._setForm({ afterN: e.n, afterU: e.unit }) }) : nothing}
        ${inMonthRow(f, (inMonth) => this._setForm({ noMes: inMonth }))}
        ${this._shorts(f.freq === "mensal" ? "MONTHLY" : f.freq === "intervalo" ? unitFreq(each.unit) : "")}
        ${f.freq === "semana" || (f.freq === "intervalo" && each.unit === "semanas")
          ? html`<div class="wdp-row" role="group" aria-label="Dias da semana">
              ${[0, 1, 2, 3, 4, 5, 6].map((d) => {
                const on = f.byday.includes(d);
                return html`<button class="wdp ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} aria-label=${WEEKDAYS_SHORT[d]} @click=${() => this._setForm({ byday: on ? f.byday.filter((x) => x !== d) : [...f.byday, d] })}><span class="wdp-l">${WD_LETTER[d]}</span><span class="wdp-n">${cap(WEEKDAYS[d])}</span></button>`;
              })}
            </div>`
          : nothing}
      </div>`;
    }

    /** Do dia 29 em diante, o que acontece nos meses sem o dia (embaixo do Repete). */
    _shorts(freq) {
      const t = !windowEnd(this._form) && inShortMonth(freq, this._form);
      return t ? html`<div class="field-hint">${icon("info")}<span>${t}</span></div>` : nothing;
    }

    /** Points for whoever does it (Recompensas). */
    _pointsField() {
      if (!this._scoreOn()) return nothing; // os pontos que a rotina já tinha ficam nela
      const f = this._form;
      const n = Number(f.points) || 0;
      const other = !!f.ptsOutro || ![0, 5, 10, 20, 30, 50].includes(n);
      return html`<div class="field">
        <span class="flabel">Pontos para quem fizer</span>
        <div class="chip-row c4 pts-row">
          ${[0, 5, 10, 20, 30, 50].map((v) => html`<button class="pick ${n === v && !other ? "on" : ""}" @click=${() => this._setForm({ points: v, ptsOutro: false })}>${icon(v ? "trophy" : "x")}<span>${v ? `+${v}` : "Sem pontos"}</span></button>`)}
          <button class="pick ${other ? "on" : ""}" @click=${() => this._setForm({ ptsOutro: true })}>${icon("pencil")}<span>Outro</span></button>
        </div>
        ${other ? html`<div class="time-row"><input type="text" inputmode="numeric" maxlength="4" class="num-input" .value=${String(n)} aria-label="Outro valor de pontos" @input=${(e) => this._setForm({ points: numberOnly(e), ptsOutro: true })} /><span class="tl">pontos</span></div>` : nothing}
      </div>`;
    }

    _durField(label) {
      const f = this._form;
      if (f.freq === "uma") return nothing;
      const opts = f.kind === "remedio" ? [["sempre", "Uso contínuo"], ["dias", "Por alguns dias"], ["ate", "Até uma data"]] : [["sempre", "Sem data para acabar"], ["ate", "Até uma data"]];
      return html`<div class="field">
        <span class="flabel">${label}</span>
        <div class="chip-row dur-op" data-n=${opts.length}>${opts.map(([k, l]) => html`<button class="pick ${f.dur === k ? "on" : ""}" data-valor=${f.dur !== k ? nothing : k === "dias" ? `Por ${plural(Number(f.days) || 1, "dia", "dias")}` : k === "ate" && f.until ? `Até ${dateShort(fromYmd(f.until), new Date(this._now || Date.now()))}` : nothing} @click=${() => this._setForm({ dur: k })}>${icon(DUR_IC[k])}<span>${l}</span></button>`)}</div>
        ${f.dur === "dias" ? html`<div class="time-row" data-do-outro><span class="tl">Por</span><input type="text" inputmode="numeric" maxlength="3" class="num-input" .value=${String(f.days)} @input=${(e) => this._setForm({ days: numberOnly(e) })} /><span class="tl">dias</span></div>` : nothing}
        ${f.dur === "ate" ? html`<date-pick class="dp-until" .value=${f.until || ""} kind="nenhum" .min=${f.date} .weekStart=${this._app("week_start", 1)} .bid=${"kf-until"} .label=${"Até"} @pick=${(e) => e.detail.value && this._setForm({ until: e.detail.value })}></date-pick>` : nothing}
      </div>`;
    }

    _calField() {
      const f = this._form;
      const writable = this._writable();
      const targets = f.mode === "edit" ? (f.rid ? writable.filter((c) => c.id === f.cal) : writable.filter((c) => c.id === f.origCal || (this._cal(f.origCal) && this._cal(f.origCal).canDelete))) : writable;
      if (targets.length <= 1) return nothing;
      const op = calOptions(this, targets); // A pessoa no lugar do calendário dela
      return html`<div class="field">
        <span class="flabel">${op.pessoas ? "De quem" : "Calendário"}</span>
        <div class="chip-row">${op.lista.map(({ c, label }) => html`<button class="pick list ${f.cal === c.id ? "on" : ""}" style=${calColor(this, c)} @click=${() => this._setForm({ cal: c.id })}><span class="dot"></span><span>${label}</span></button>`)}</div>
      </div>`;
    }

    _renderKindForm() {
      const f = this._form;
      if (f.kind === "tarefa") return this._renderTodoForm();
      const K = f.kind;
      const ui = KIND_UI[K];
      const now = new Date();
      const g = this._ix().gerencia || {};
      const toGerencia = K === "conta" && f.dest === "gerencia" && f.mode === "add";
      const otherBill = !toGerencia || (g.repete || []).includes("meses");
      const titles = {
        remedio: ["Remédio", "Ex.: Cálcio 50 mg"],
        conta: ["Conta", "Ex.: Conta de luz, Internet"],
        rotina: ["Rotina", "Ex.: Regar as plantas, Tirar o lixo"], // A Tarefa é outro tipo (a do ResolvIA)
        manutencao: ["O que fazer", "Ex.: Trocar o filtro de água"],
      }[K];
      const notes = html`<div class="field fold-txt"><span class="flabel">Observações${(f.notes || "").trim() ? html`<span class="fl-val">· ${f.notes.trim().split("\n")[0]}</span>` : nothing}</span><textarea rows="2" aria-label="Observações" .value=${f.notes} placeholder=${K === "remedio" ? "Ex.: tomar em jejum, depois do almoço" : "Detalhes"} @input=${(e) => this._setForm({ notes: e.target.value })}></textarea></div>`;
      let body;
      if (K === "remedio") {
        const timeEdit = f.mode === "add";
        const doseVal = [(f.dose || "").trim(), (f.times || []).join(", ")].filter(Boolean).join(" · ");
        const doseInput = html`<input type="text" aria-label="Dose" .value=${f.dose} placeholder="Ex.: 1 comprimido, 10 gotas, 1 sachê" @input=${(e) => this._setForm({ dose: e.target.value })} />`;
        const timesBox = html`<div class="times">
          ${f.times.map(
            (t, i) => html`<span class="time-pill">${timeField(t, (v) => this._setForm({ times: f.times.map((x, j) => (j === i ? v : x)) }), { label: `Horário ${i + 1}` })}${f.times.length > 1 ? html`<button class="icon-btn mini" aria-label="Tirar horário" @click=${() => this._setForm({ times: f.times.filter((_, j) => j !== i) })}>${icon("x")}</button>` : nothing}</span>`,
          )}
          ${timeEdit ? html`<button class="pick ghost" @click=${() => this._setForm({ times: [...f.times, "12:00"] })}>${icon("plus")}<span>Horário</span></button>` : nothing}
        </div>`;
        body = html`
          <div class="field">
            <span class="flabel">${timeEdit ? "Dose e horários" : "Dose e horário"}${doseVal ? html`<span class="fl-val">· ${doseVal}</span>` : nothing}</span>
            ${timeEdit
              ? html`${doseInput}<div class="med-times"><div class="chip-row with-bottom">${DOSE_PRESETS.map(([l, t]) => html`<button class="pick ${f.times.join() === t.join() ? "on" : ""}" @click=${() => this._setForm({ times: [...t] })}>${icon("clock")}<span>${l}</span></button>`)}</div>${timesBox}</div>`
              : html`<div class="med-dose-row">${doseInput}${timesBox}</div>`}
          </div>
          ${this._whoField("Quem toma", { pets: true })}
          ${/* Repete e Começa, como no evento e na rotina, também ao editar */ ""}
          ${this._freqField()}
          ${this._dateField("Começa", f.date, (v) => this._setForm({ date: v }), "kf-date")}
          ${this._durField("Por quanto tempo")}
          ${this._calField()}
          ${/* O aviso de cada remédio segue Mais › Avisos; o que estava gravado (sem aviso) continua valendo */ ""}
          ${notes}
          ${this._renderMedInfoForm ? this._renderMedInfoForm(f) : nothing}`;
      } else if (K === "conta") {
        body = html`
          <label class="field"><span class="flabel">Valor</span><span class="money"><span>R$</span><input type="text" inputmode="decimal" data-obrigatorio="value" aria-required="true" aria-invalid=${this._missing === "value" ? "true" : "false"} .value=${f.value} placeholder="0,00" @input=${(e) => this._setForm({ value: e.target.value })} /></span></label>
          ${this._dateField(f.repeat === "nao" ? "Vence" : "Primeiro vencimento", dialogDate(f), (v) => this._setForm({ date: v }), "kf-date")}
          ${/* O Outro, a cada N; na que vai para o GerencIA, em meses ou anos, e só no que aceita */ ""}
          <div class="field"><span class="flabel">Repete</span>
            <div class="chip-row ${otherBill ? "c4" : "c3"}">${[["nao", "Não"], ["mensal", "Todo mês"], ["anual", "Todo ano"]].map(([k, l]) => html`<button class="pick ${f.repeat === k ? "on" : ""}" @click=${() => this._setForm({ repeat: k })}>${icon(k !== "nao" ? "repeat" : "x")}<span>${l}</span></button>`)}${otherBill ? otherButton({ on: f.repeat === "outro", dito: `A cada ${howMuch(f.cada)}`, abre: () => this._setForm({ repeat: "outro" }) }) : nothing}</div>
            ${f.repeat === "outro" ? otherRow({ e: f.cada, max: toGerencia ? EACH_ACCOUNT : EVERY_LIMIT, antes: "A cada", rotulo: "De quanto em quanto tempo a conta vence", muda: (each) => this._setForm({ cada: each }) }) : nothing}
            ${toGerencia && !(g.no_mes || []).length ? nothing : inMonthRow(f, (inMonth) => this._setForm({ noMes: inMonth }))}
            ${this._shorts(f.repeat === "mensal" ? "MONTHLY" : f.repeat === "anual" ? "YEARLY" : f.repeat === "outro" ? unitFreq(f.cada.unit) : "")}
          </div>
          ${ ""}
          ${toGerencia && (g.categorias || []).length
            ? html`<div class="field"><span class="flabel">Categoria</span><div class="chip-row cat-pick">
                <button class="pick ${f.categoria ? "" : "on"}" @click=${() => this._setForm({ categoria: "" })}>${icon("x")}<span>Sem categoria</span></button>
                ${/* Botões com a cor de cada uma, como nos outros apps */ ""}
                ${g.categorias.map((c) => html`<button class="pick list ${f.categoria === c.id ? "on" : ""}" style=${colorVars(nearestColor(c.cor) || colorById("grafite"), this._dark)} title=${c.nome} @click=${() => this._setForm({ categoria: c.id })}><span class="cat-dot" aria-hidden="true"></span><span>${c.nome}</span></button>`)}
              </div></div>`
            : nothing}
          ${toGerencia ? nothing : html`${this._calField()}${notes}`}`;
      } else if (K === "rotina") {
        body = html`
          ${this._whoField("Quem faz")}
          ${this._renderRoomEquipFields(f, { equips: false, multiRoom: true })}
          <div class="field"><span class="flabel">Horário</span>
            <div class="chip-row">
              <button class="pick ${f.allDay && !f.period ? "on" : ""}" @click=${() => this._setForm({ allDay: true, period: "" })}>${icon("clock")}<span>Qualquer hora</span></button>
              <button class="pick ${!f.allDay ? "on" : ""}" @click=${() => this._setForm({ allDay: false, period: "" })}>${icon("clock")}<span>Num horário</span></button>
              ${!f.allDay ? timeField(f.times[0] || "19:00", (v) => this._setForm({ times: [v] }), { label: "Horário", cls: "inline-time" }) : nothing}
            </div>
            <div class="chip-row c3 per-row" role="group" aria-label="Período do dia">
              ${PERIODS.map((p) => html`<button class="pick ${f.allDay && f.period === p.id ? "on" : ""}" @click=${() => this._setForm({ allDay: true, period: p.id })}>${icon(p.icon)}<span>${p.label}</span></button>`)}
            </div>
          </div>
          ${this._pointsField()}
          ${this._freqField()}
          ${this._dateField(f.freq === "depois" ? (f.mode === "add" ? "Primeira vez" : "Próxima vez") : "Começa", dialogDate(f), (v) => this._setForm({ date: v }), "kf-date")}
          ${f.freq === "depois" ? nothing : this._durField("Até quando")}
          ${this._calField()}
          ${notes}`;
      } else {
        const everyOk = isValid(f.every, EVERY_MAX);
        const byKm = everyOk ? this._kmNext(f, f.every) : null;
        const next = byKm ? fromYmd(byKm.dia) : f.mode === "edit" ? fromYmd(f.date) : everyOk ? addEvery(fromYmd(f.last || ymd(now)), f.every) : null;
        const everyOther = !!f.everyOutro || !EVERY_PRESETS.some((p) => p.n === f.every.n && p.unit === f.every.unit);
        const warnOther = !!f.warnOutro || !WARN_READY.includes(f.warn);
        body = html`
          ${this._whoField("Quem faz")}
          ${this._renderRoomEquipFields(f, { multiRoom: true })}
          <div class="field"><span class="flabel">A cada<span class="fl-val">· ${howMuch(f.every)}</span></span>
            <div class="chip-row five-cols">${EVERY_PRESETS.map((p) => { const on = !everyOther && f.every.n === p.n && f.every.unit === p.unit; return html`<button type="button" class="pick ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${() => this._setForm({ every: { ...p }, everyOutro: false })}>${icon("repeat")}<span>${everyLabel(p)}</span></button>`; })}${otherButton({ on: everyOther, abre: () => this._setForm({ everyOutro: true }) })}</div>
            ${everyOther ? otherRow({ e: f.every, max: EVERY_MAX, antes: "A cada", rotulo: "De quanto em quanto tempo", muda: (e) => this._setForm({ every: { n: e.n === "" ? "" : Number(e.n), unit: e.unit }, everyOutro: true }) }) : nothing}
          </div>
          ${f.mode === "add"
            ? this._dateField("Feito pela última vez", f.last, (v) => this._setForm({ last: v }), "kf-last", { kind: "passado" })
            : this._dateField("Próxima vez", f.date, (v) => this._setForm({ date: v }), "kf-date")}
          ${this._renderKmField()}
          ${next ? html`<p class="next-line with-prev">${icon("calendar-check")}<span>Próxima: <b>${cap(dayLabel(next, now, { long: false }))}</b>${dayDiff(next, now) > 1 ? ` · em ${plural(dayDiff(next, now), "dia", "dias")}` : ""}${byKm && byKm.por === "km" ? ", pelos quilômetros" : ""}</span></p>` : nothing}
          ${this._pointsField()}
          <div class="field"><span class="flabel">Mostrar na tela inicial, antes da data</span>
            <div class="seg seg-grid six-cols" role="radiogroup" aria-label="Mostrar na tela inicial">${WARN_READY.map((n) => { const on = !warnOther && f.warn === n; return html`<button type="button" class=${on ? "on" : ""} role="radio" aria-checked=${on ? "true" : "false"} @click=${() => this._setForm({ warn: n, warnOutro: false })}>${icon("bell")}<span>${n === 1 ? "1 dia" : `${n} dias`}</span></button>`; })}${otherButton({ seg: true, on: warnOther, dito: howMuch({ n: f.warn, unit: "dias" }), abre: () => this._setForm({ warnOutro: true }) })}</div>
            ${warnOther ? otherRow({ e: { n: f.warn, unit: "dias" }, max: WARN_MAX, depois: "antes", rotulo: "Dias antes da data", muda: (e) => this._setForm({ warn: e.n === "" ? "" : Number(e.n) }) }) : nothing}
          </div>
          ${this._calField()}
          ${notes}`;
      }
      return html`
        ${this._sheetHead(f.mode === "add" ? "Adicionar" : `Editar ${ui.label.toLowerCase()}`)}
        ${f.mode === "add" ? this._renderModelChips(K) : nothing}
        ${/* O nome antes do Trazer de mensagem ou foto */ ""}
        ${this._titleField(titles[0], titles[1])}
        ${f.mode === "add" && this._aiOn && this._aiOn() ? this._renderImportTiles() : nothing}
        ${body}
        ${!toGerencia && this._renderAttachmentsForm ? this._renderAttachmentsForm(f) : nothing}
        ${/* As chaves da janela, no último campo. Só com Configurações › Opções › Feriados ligado */ ""}
        ${K === "remedio" ? this._renderStockForm(f) : nothing}
        ${this._renderSheetForm(f)}
        ${K === "rotina"
          ? html`<div class="field" data-f="opcoes">
              <span class="flabel">Opções${[this._tagOf(f) && "etiqueta", this._deviceFrom(f) && "aparelho"].some(Boolean) ? html`<span class="fl-val">· com ${[this._tagOf(f) && "etiqueta", this._deviceFrom(f) && "aparelho"].filter(Boolean).join(" e ")}</span>` : nothing}</span>
              <div class="opt-rows">
                ${this._app("feriados", true) !== false
                  ? html`<div class="row">
                      <div class="grow"><div class="label">Pular feriados</div><div class="hint">No feriado nacional, não fica pendente nem atrasada.</div></div>
                      <label class="switch"><input type="checkbox" switch role="switch" .checked=${!!f.skipHolidays} @change=${(e) => this._setForm({ skipHolidays: e.target.checked })} aria-label="Pular feriados" /><span class="track"></span></label>
                    </div>`
                  : nothing}
                ${this._renderTag(f)}
                ${this._renderDevice(f)}
              </div>
            </div>`
          : nothing}
        <div class="sheet-actions">
          ${f.mode === "add" && !f.dup ? html`<button class="btn outline other" ?disabled=${f.saving} @click=${() => this._saveKindForm(true)}>${icon("plus")}Adicionar e abrir outro</button>` : nothing}
          <button class="btn primary" ?disabled=${f.saving} @click=${() => this._saveKindForm()}>${icon(f.mode === "add" ? "plus" : "check")}${f.saving ? "Salvando…" : f.mode === "add" ? (toGerencia ? "Adicionar no GerencIA" : "Adicionar") : "Salvar"}</button>
        </div>`;
    }
  };
