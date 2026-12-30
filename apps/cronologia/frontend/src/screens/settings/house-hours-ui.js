// As horas que a casa escolhe nas Configurações: a de cada aviso no celular, quantos dias antes ele sai, e as partes do dia. As contas são do
// services/house-hours.js. host: o <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { timeField } from "../../components/when-picker.js";
import { otherCloses, otherRightThen } from "../now/other-number.js";
import { icon } from "../../helpers/icon.js";
import { PERIODS } from "../../../../rootfs/app/services/kinds.js";
import { DAY_PARTS, MAX_BEFORE, QUIET, READ_EVERY, chosenDays, cleanDayParts, noticeHour, readEvery } from "../../../../rootfs/app/services/house-hours.js";

const DAYS = { dias: 1, semanas: 7, meses: 30 };
const MAX = { dias: MAX_BEFORE, semanas: Math.floor(MAX_BEFORE / 7), meses: Math.floor(MAX_BEFORE / 30) };
const READY_DAYS = { vacinas: [[3, "3 dias"], [7, "1 semana"], [30, "1 mês"]], documentos: [[180, "6 meses"], [90, "3 meses"], [30, "1 mês"], [7, "1 semana"], [0, "No dia"]] };

/** O Horário do aviso no celular. */
export const noticeHourField = (which, chosen, save) =>
  html`<div class="field" data-aviso=${which}><span class="flabel">Horário</span>${timeField(noticeHour(which, chosen), (v) => v && save(v), { label: "Horário do aviso" })}</div>`;

/** O Quanto antes: na vacina, um só; no documento, todos os que a pessoa marcar. */
export function daysBeforeField(host, which, chosen, save) {
  const many = which === "documentos";
  const days = chosenDays(which, chosen);
  const ready = READY_DAYS[which];
  const own = days.find((n) => !ready.some(([r]) => r === n));
  const key = `antes-${which}`;
  const swap = (from, to) => save(many ? [...days.filter((n) => n !== from), ...(to === undefined ? [] : [to])] : [to]);
  const other = otherRightThen(host, key, {
    pronta: own === undefined,
    atual: own === undefined ? null : { n: own, unit: "dias" },
    inicio: { n: 60, unit: "dias" },
    max: MAX,
    depois: "antes",
    rotulo: "Quanto antes avisar",
    grava: (e) => swap(own, e.n * DAYS[e.unit]),
  });
  const pick = (n) => {
    if (!many) return otherCloses(host, key), save([n]);
    if (!days.includes(n)) return save([...days, n]);
    if (days.length > 1) save(days.filter((x) => x !== n));
  };
  // o Outro do documento soma aos marcados: um toque nele, aberto, tira o número dele
  const otherOff = () => (otherCloses(host, key), days.length > 1 ? swap(own) : save(null));
  return html`<div class="field" data-antes=${which}><span class="flabel">Quanto antes</span>
    <div class="chip-row" role="group" aria-label="Quanto antes">
      ${ready.map(([n, name]) => {
        const on = days.includes(n) && (many || !other.on);
        return html`<button type="button" class="pick ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${() => pick(n)}>${icon("hourglass")}<span>${name}</span></button>`;
      })}
      ${many && other.on ? html`<button type="button" class="pick on" aria-pressed="true" @click=${otherOff}>${icon("pencil")}<span>Outro</span></button>` : other.botao}
    </div>
    ${other.linha}
  </div>`;
}

/** Configurações › Opções › Partes do dia. */
export function dayPartsPanel(host) {
  const parts = cleanDayParts(host._app("partes_do_dia", null)) || DAY_PARTS;
  const save = (id, v) => {
    if (!v) return;
    const next = { ...parts, [id]: v };
    if (!(next.manha < next.tarde && next.tarde < next.noite)) return host._showToast("A tarde começa depois da manhã, e a noite, depois da tarde.");
    host._saveAppPrefs({ partes_do_dia: next });
  };
  return html`<div class="panel" id="partes-do-dia">
    ${host._secHead("sunrise", "Partes do dia", `Quando começa cada uma, para as rotinas sem horário${host._scoreOn() ? ", o lembrete do placar" : ""} e a Tela cheia.`)}
    ${PERIODS.map((p) => html`<div class="field" data-parte=${p.id}><span class="flabel">${p.label}</span>${timeField(parts[p.id], (v) => save(p.id, v), { label: `${p.label} começa` })}</div>`)}
    ${parts === DAY_PARTS ? nothing : html`<div class="intro-acts"><button type="button" class="btn outline" @click=${() => host._saveAppPrefs({ partes_do_dia: null })}>${icon("rotate-ccw")}Voltar às de início</button></div>`}
  </div>`;
}

const NIGHTS = [["22:00", "07:00"], ["23:00", "08:00"], ["", ""]];

/** O Não avisar entre. Com o CorrerIA, é o de lá: um campo só para os dois. */
export function quietField(host) {
  const now = (host._ix() || {}).nao_avisar || QUIET;
  const text = now.de ? `Das ${now.de} às ${now.ate}` : "Avisar sempre";
  if (now.correria) return html`<div class="field" data-quiet><span class="flabel">Não avisar entre</span><span class="field-hint">${icon("info")}<span>${text}, como no CorrerIA. Mude lá, em Configurações › Opções › Avisos.</span></span></div>`;
  const ready = NIGHTS.findIndex(([a, b]) => a === now.de && b === now.ate);
  const other = !!host._quietOther || ready < 0;
  const save = (de, ate) => host._saveAppPrefs({ nao_avisar: { de, ate } });
  return html`<div class="field" data-quiet><span class="flabel">Não avisar entre</span>
    <div class="chip-row" role="group" aria-label="Não avisar entre">
      ${NIGHTS.map(([a, b], i) => html`<button type="button" class="pick ${!other && i === ready ? "on" : ""}" aria-pressed=${!other && i === ready ? "true" : "false"} @click=${() => ((host._quietOther = false), save(a, b))}>${icon(a ? "moon" : "bell")}<span>${a ? `${a} às ${b}` : "Avisar sempre"}</span></button>`)}
      <button type="button" class="pick ${other ? "on" : ""}" aria-pressed=${other ? "true" : "false"} @click=${() => ((host._quietOther = true), host.requestUpdate())}>${icon("pencil")}<span>Outro</span></button>
    </div>
    ${other ? html`<div class="field"><span class="flabel">De</span>${timeField(now.de || QUIET.de, (v) => v && v !== now.ate && save(v, now.ate || QUIET.ate), { label: "Não avisar de" })}</div>
      <div class="field"><span class="flabel">Até</span>${timeField(now.ate || QUIET.ate, (v) => v && v !== now.de && save(now.de || QUIET.de, v), { label: "Não avisar até" })}</div>` : nothing}
    <span class="field-hint">${icon("info")}<span>O aviso do INMET que pode esperar sai depois desse horário. O remédio e o que está perto passam sempre.</span></span>
  </div>`;
}

const OFTEN = [[15, "15 min"], [30, "30 min"], [60, "1 hora"], [180, "3 horas"], [360, "6 horas"]];
/** Mais opções do Tempo: de quanto em quanto ler os avisos, com o que isso gasta por dia. */
export function readingField(host, bytes) {
  const now = readEvery(host._app("tempo_cada", null));
  const mb = Math.round((bytes * 1440) / now / 1024 / 1024);
  return html`<details class="score-set more-options" style="padding:0"><summary><span>Mais opções</span>${icon("chevron-down")}</summary>
    <div class="field" data-reading><span class="flabel">Ler os avisos a cada</span>
      <div class="chip-row" role="group" aria-label="Ler os avisos a cada">${OFTEN.map(([n, name]) => html`<button type="button" class="pick ${n === now ? "on" : ""}" aria-pressed=${n === now ? "true" : "false"} @click=${() => host._saveAppPrefs({ tempo_cada: n === READ_EVERY.base ? null : n })}>${icon("clock")}<span>${name}</span></button>`)}</div>
      <span class="field-hint">${icon("info")}<span>${bytes ? `Gasta perto de ${mb < 1 ? "1" : mb.toLocaleString("pt-BR")} MB de internet por dia. ` : ""}Um tempo maior gasta menos, e o aviso pode demorar esse tempo para chegar.</span></span>
    </div></details>`;
}
