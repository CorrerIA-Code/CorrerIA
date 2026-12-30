// Dois editando o mesmo compromisso. Antes valia o último Salvar, e o que o outro mudou se perdia sem ninguém saber. Agora o Salvar de um que já
// existe lê o de agora no calendário e compara com o que a janela abriu. Se mudou, ou se não está mais lá, pergunta por cima da janela: a seta e o X
// voltam para ela, com o que a pessoa escreveu. O calendário do Google não edita: a mudança do outro cria e apaga, e o evento tem outro uid. O
// servidor sabe de qual uid veio qual (data/swap-event.js); o que mudou por fora do app é achado pelo que é, entre os que não havia ao abrir a janela.
import { html, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { toEvent } from "../../core/events.js";
import { KIND_UI, rruleToForm } from "../routines/labels.js";
import { foldText } from "../../../../rootfs/app/services/kinds.js";
import { similar } from "../../../../rootfs/app/data/series.js";
import { addDays, startOfDay, dayDiff, dateShort, fromYmd, hm, ymd, clip, withAnd } from "../../helpers/util.js";

const icon = (name) =>
  html`<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;

/** Quanto o Salvar espera pelo de agora: um calendário lento não segura quem está salvando. */
export const WAIT_MS = 5000;

const text = (v) => String(v || "").replace(/\r\n?/g, "\n").trim();
const ruleDef = (v) => String(v || "").replace(/^RRULE:/i, "");

/** O que mudou de um para o outro (os eventos como o Home Assistant dá), com as palavras da pergunta; nada mudou: []. */
export function whatChanged(before, now) {
  const [a, b] = [before, now].map((r) => toEvent("", r));
  const days = a.allDay && b.allDay && dayDiff(a.end, a.start) !== dayDiff(b.end, b.start);
  // O outro mudou Só este: a mesma vez da série, que o calendário dá sem a regra
  const thisOnly = a.uid === b.uid && !!a.rid && a.rid === b.rid && !b.rrule;
  const time = (e) => (e.allDay ? "" : `${hm(e.start)} ${e.end - e.start}`);
  return [
    text(before.summary) !== text(now.summary) && "o nome",
    (ymd(a.start) !== ymd(b.start) || days) && "a data",
    time(a) !== time(b) && "o horário",
    !thisOnly && ruleDef(a.rrule) !== ruleDef(b.rrule) && "a repetição",
    text(a.location) !== text(b.location) && "o local",
    text(a.description) !== text(b.description) && (a.kind || b.kind ? "os detalhes" : "as observações"),
  ].filter(Boolean);
}

const beginning = (raw) => toEvent("", raw).start;
/** Dois nomes com mais da metade das palavras em comum: «Consulta da Ana» e «Consulta da Ana (Beto leva)». */
function nearName(a, b) {
  const [x, y] = [a, b].map((s) => foldText(s || "").split(/[^a-z0-9]+/).filter((p) => p.length > 2));
  return x.filter((p) => y.includes(p)).length * 2 > Math.min(x.length, y.length);
}
/** O mesmo dia com outro nome, mas na mesma hora, no mesmo lugar ou com as mesmas observações. */
function clue(a, b) {
  const [x, y] = [a, b].map((r) => toEvent("", r));
  const isEqual = (field) => !!text(a[field]) && text(a[field]) === text(b[field]);
  return (!x.allDay && !y.allDay && +x.start === +y.start && +x.end === +y.end) || isEqual("location") || (!x.kind && isEqual("description"));
}
/** A janela f passa a ser deste evento: o Salvar grava nele. Se ele foi para outro calendário, e a pessoa não escolheu um, fica lá. */
const becomes = (f, e, cal) => ({ uid: e.uid, rid: e.recurrence_id || null, raw: e, origCal: cal, ...(f.cal === f.origCal ? { cal } : {}) });
/** A janela aberta num dia de uma série, sem a repetição: a série continua no calendário. */
const thisDayOnly = (f) => (!f.rid || f.freq === "depois" ? {} : !f.kind ? { repeat: "", rrule: "", cada: null } : f.kind === "conta" ? { repeat: "nao" } : { ...rruleToForm("", fromYmd(f.date)), regra: "" });

export const ChangedMixin = (Base) =>
  class extends Base {
    /**
     * Ao abrir a janela de um que já existe: o que o app já conhecia do calendário dele, com o dia dele lido, se ainda não estava.
     * Só valem as leituras em que ele está: a que não o tem é de depois de o outro mudar, e o novo pareceria um que já havia.
     */
    async _whatExisted(ev) {
      this._havia = null;
      try {
        const ix = this._ix();
        const { uids, dias: days } = this._store.lidos(ev.cal, ev.uid);
        const ofIndex = [...(ix.catalog || []).filter((c) => c.cal === ev.cal).map((c) => c.uid), ...(ix.copias || []).map((k) => k.split("|")[1])];
        this._havia = { cal: ev.cal, uids, dias: days, indice: ofIndex.includes(ev.uid) };
        if (this._havia.indice) for (const u of ofIndex) uids.add(u);
        const d = startOfDay(ev.start);
        if (days.some(([src, until]) => d >= src && d < until)) return;
        const { events } = await this.api.listEvents(ev.cal, d.toISOString(), addDays(d, 1).toISOString());
        if (!events.some((e) => e.uid === ev.uid)) return;
        for (const e of events) uids.add(e.uid);
        days.push([d, addDays(d, 1)]);
      } catch {
        /* sem saber o que havia, o que aparecer com outro uid é só uma dica */
      }
    }

    /**
     * Este já estava no calendário quando a janela abriu: true, false ou null, o app não sabe (o índice só tem os modelos, e da
     * rotina pausada nas férias, que são duas séries, só uma).
     */
    _alreadyExisted(f, e) {
      const h = this._havia;
      if (!h || h.cal !== f.origCal) return null;
      if (h.uids.has(e.uid)) return true;
      const { start, kind } = toEvent("", e);
      return h.dias.some(([src, until]) => start >= src && start < until) || (h.indice && !!kind && !e.rrule && start >= startOfDay(new Date())) ? false : null;
    }

    /**
     * O da janela com outro uid: {agora} é ele com certeza, {talvez} pode ser, {} não há. O que já havia ao abrir é outro, mesmo
     * com o nome igual (a dose das 20 h, a conta do outro mês): o Salvar o meu gravaria por cima dele.
     */
    _withOtherUid(f, itemList) {
      const isEqual = itemList.find((e) => !whatChanged(f.raw, e).length);
      if (isEqual) return { agora: isEqual };
      // o mesmo tipo, nome, pessoa e cômodo, no dia mais perto (data/series.js)
      const sameName = (l) => {
        const [dele, loose] = [{ ...f.raw, rrule: "" }, new Map(l.map((e) => [{ ...e, rrule: "" }, e]))];
        return loose.get(similar([{ serie: dele, la: null }], [...loose.keys()]).get(dele));
      };
      const kind = (e) => (toEvent("", e).kind || {}).kind;
      const onDay = (l) => l.filter((e) => ymd(beginning(e)) === ymd(beginning(f.raw)) && kind(e) === kind(f.raw));
      const almost = (l) => sameName(onDay(l)) || sameName(l) || onDay(l).find((e) => nearName(e.summary, f.raw.summary));
      const [newOnes, doubt] = [false, null].map((v) => itemList.filter((e) => this._alreadyExisted(f, e) === v));
      const now = almost(newOnes);
      if (now) return { agora: now };
      // em outro dia, com outra pessoa, outro cômodo ou o nome um pouco diferente; no mesmo dia, com outro nome: só uma dica
      const far = (e) => Math.abs(beginning(e) - beginning(f.raw));
      const otherItems = [...newOnes, ...doubt].filter((e) => kind(e) === kind(f.raw)).sort((a, b) => far(a) - far(b));
      const maybe = almost(doubt) || otherItems.find((e) => foldText(e.summary) === foldText(f.raw.summary) || (newOnes.includes(e) && nearName(e.summary, f.raw.summary))) || onDay(otherItems).find((e) => clue(e, f.raw));
      return maybe ? { talvez: maybe } : {};
    }

    /**
     * O compromisso da janela como está agora: {agora: o evento, cal: o calendário dele}; {talvez: um que pode ser ele} ou {}, não
     * está mais lá; null, não deu para ler. continua: a série de antes segue depois deste dia.
     */
    async _howItIs(f) {
      const was = beginning(f.raw);
      const search = async () => {
        const { entity_id: cal, uid, recurrence_id: rid = null } = await this.api.currentEvent(f.origCal, f.uid, f.rid);
        const read = async (src, until) => (await this.api.listEvents(cal, src.toISOString(), until.toISOString())).events;
        const ofDay = (d) => read(startOfDay(d), addDays(startOfDay(d), 1));
        const today = startOfDay(new Date());
        const [src, until] = [addDays(today, -200), addDays(today, 600)];
        const thisItem = (e) => e.uid === uid && (e.recurrence_id || null) === rid;
        const doUid = (l) => l.filter((e) => e.uid === uid).sort((a, b) => Math.abs(beginning(a) - was) - Math.abs(beginning(b) - was))[0];
        // no dia dele (com outra hora, a vez da série tem outro id); se não está ali, foi para outro: o que o app já sabe (uma
        // manutenção feita vai para daqui a anos) ou a procura
        const catalog = (this._ix().catalog || []).filter((c) => c.cal === cal).map((c) => ({ ...c, recurrence_id: c.rid }));
        const onDay = await ofDay(was);
        const fromHere = catalog.find((c) => c.uid === uid);
        const now = onDay.find(thisItem) || doUid(onDay) || (fromHere && (await ofDay(beginning(fromHere))).find(thisItem));
        if (now) return { agora: now, cal };
        const allItems = await read(src, until);
        const wasDone = allItems.find(thisItem) || (!rid && doUid(allItems));
        if (wasDone) return { agora: wasDone, cal };
        const far = catalog.filter((c) => beginning(c) < src || beginning(c) >= until);
        return { ...this._withOtherUid(f, [...onDay, ...allItems, ...far].filter((e) => e.uid !== uid)), cal, continua: allItems.some((e) => e.uid === uid && beginning(e) > was) };
      };
      let t;
      const tookLong = new Promise((r) => (t = setTimeout(() => r(null), WAIT_MS)));
      return Promise.race([search().catch(() => null), tookLong]).finally(() => clearTimeout(t));
    }

    /** Antes de salvar um que já existe: true quando a pergunta abriu (ou a janela fechou no meio), e o Salvar para ali. */
    async _otherChanged(f) {
      if (f.mode !== "edit" || !f.raw || !f.uid || f.porCima) return false;
      this._setForm({ saving: true });
      const r = await this._howItIs(f);
      if (this._sheet !== "form" || !this._form || this._form.raw !== f.raw) return true;
      this._setForm({ saving: false });
      if (!r) return false;
      const { agora: now = null, talvez: maybe = null, continua: continues = false, cal } = r;
      const whatItIs = now ? [...(cal === f.origCal ? [] : ["o calendário"]), ...whatChanged(f.raw, now)] : [];
      if (now && (!whatItIs.length || (f.pedi && !whatChanged(f.pedi, now).length))) {
        // o mesmo, com outro id, ou como esta janela já tinha pedido (a resposta se perdeu): a janela passa a ser dele, sem perguntar
        if (whatItIs.length || now.uid !== f.uid || (now.recurrence_id || null) !== (f.rid || null)) this._setForm(becomes(f, now, cal));
        return false;
      }
      this._openSubSheet("mudou", { saiu: !now, oQue: whatItIs, agora: now, talvez: maybe, outro: !!now && now.uid !== f.uid, umDia: !!f.rid, continua: continues, cal, dia: beginning(maybe || f.raw), tipo: f.kind || "" });
      return true;
    }

    /** Ver o novo: a janela do compromisso como está agora. */
    _viewNew() {
      const { cal, agora: now } = this._form;
      this._backToParent();
      this._openForm({ ev: toEvent(cal, now) });
    }

    /**
     * Salvar o meu (por cima do novo) ou, do que não está mais lá, Adicionar de novo: de um dia de uma série, só ele (antes, criava
     * outra série ao lado da que continua).
     */
    async _saveMine() {
      const { saiu: hasLeft, agora: now, continua: continues, cal } = this._form;
      const parent = this._parentSheet.form;
      const oneDay = thisDayOnly(parent);
      this._backToParent(hasLeft ? { mode: "add", dup: true, deNovo: true, uid: null, rid: null, raw: null, ...oneDay } : { porCima: true, ...becomes(parent, now, cal), ...(continues && !now.rrule ? oneDay : {}) }, true);
      await this._saveForm(); // (a da série, «Só este compromisso», abre no lugar desta)
      this._leftoverGoes();
    }

    _renderChanged() {
      const f = this._form;
      const thisItem = `${["", "remedio"].includes(f.tipo) ? "Este" : "Esta"} ${KIND_UI[f.tipo].label.toLowerCase()}`;
      const which = (r) => `“${clip(r.summary, 40)}”, ${dateShort(beginning(r))}${toEvent("", r).allDay ? "" : ` às ${hm(beginning(r))}`}`;
      const opt = (ic, title, sub, fn) => html`<button class="imp-opt" @click=${fn}>
        <span class="imp-ic">${icon(ic)}</span>
        <span class="imp-tx"><b>${title}</b><small>${sub}</small></span>${icon("chevron-right")}
      </button>`;
      return html`
        ${this._sheetHead(`${thisItem} ${f.saiu ? "saiu do calendário" : "mudou"}`, () => this._requestClose(), "users")}
        <p class="sheet-note top">Outra pessoa ${f.saiu ? "apagou ou mudou de calendário" : `mudou ${withAnd(f.oQue)}`} com a sua janela aberta.${f.outro ? ` Agora é ${which(f.agora)}.` : f.talvez ? ` Talvez agora seja ${which(f.talvez)}.` : ""}</p>
        <div class="imp-options">
          ${f.saiu
            ? [opt("calendar-days", "Ver o dia", "Abre o Calendário. O que você escreveu se perde.", () => this._openDay(f.dia)), opt("plus", "Adicionar de novo", `Cria ${f.umDia ? "só este dia, " : ""}com o que está na sua janela.`, () => this._saveMine())]
            : [opt("eye", "Ver o novo", "Abre como está agora. O que você escreveu se perde.", () => this._viewNew()), opt("check", "Salvar o meu", "Vale o que está na sua janela.", () => this._saveMine())]}
        </div>
      `;
    }
  };
