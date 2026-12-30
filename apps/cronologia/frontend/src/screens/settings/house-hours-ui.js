// As horas que a casa escolhe nas Configurações: a de cada aviso no celular, quantos dias antes ele sai, e as partes do dia. As contas são do
// services/house-hours.js. host: o <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { timeField } from "../../components/when-picker.js";
import { otherCloses, otherRightThen } from "../now/other-number.js";
import { icon } from "../../helpers/icon.js";
import { PERIODS } from "../../../../rootfs/app/services/kinds.js";
import { DAY_PARTS, MAX_BEFORE, chosenDays, cleanDayParts, noticeHour } from "../../../../rootfs/app/services/house-hours.js";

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
