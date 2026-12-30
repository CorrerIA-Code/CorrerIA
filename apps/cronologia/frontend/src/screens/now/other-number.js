// O último botão da fileira, com o lápis, e a linha que ele abre logo abaixo, com o número e a unidade em botões. O campo fechado diz o escolhido (o
// data-valor, do field-value.js), nunca «Outro».
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { numberOnly, addDays, dateShort, fromYmd, ymd } from "../../helpers/util.js";
import { periodLabel } from "../../../../rootfs/app/services/score.js";
import { datePickField } from "../../components/date-picker.js";

const icon = (name) =>
  html`<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;
const yes = (x) => (x ? "true" : "false");

/** As unidades: uma e várias. */
const TIME = {
  minutos: ["minuto", "minutos"], horas: ["hora", "horas"], dias: ["dia", "dias"], semanas: ["semana", "semanas"], meses: ["mês", "meses"], anos: ["ano", "anos"],
};
/** {n: 10, unit: "dias"} -> «10 dias»; {n: 1, unit: "meses"} -> «1 mês»; sem o número (a pessoa apagou), «… dias». */
export const howMuch = (e) => `${String(e.n) === "" ? "…" : Number(e.n)} ${TIME[e.unit][Number(e.n) === 1 ? 0 : 1]}`;
/** O número escrito vale nessa unidade? max: até quanto vai cada uma ({dias: 365}). */
export const isValid = (e, max, min = 1) => /^\d+$/.test(String(e.n)) && Number(e.n) >= min && Number(e.n) <= Number(max[e.unit] || 0);
/** «De 1 a 365 dias»: o que vale na unidade. */
export const band = (e, max, min = 1) => `De ${min} a ${max[e.unit]} ${TIME[e.unit][1]}`;

/** O botão Outro. seg: dentro de uma .seg (radiogroup); senão, um .pick da .chip-row. */
export const otherButton = ({ on, dito: spoken = "", abre: opens, seg: sec = false }) =>
  sec
    ? html`<button type="button" class=${on ? "on" : ""} role="radio" aria-checked=${yes(on)} data-valor=${on && spoken ? spoken : nothing} @click=${opens}>${icon("pencil")}<span>Outro</span></button>`
    : html`<button type="button" class="pick ${on ? "on" : ""}" aria-pressed=${yes(on)} data-valor=${on && spoken ? spoken : nothing} @click=${opens}>${icon("pencil")}<span>Outro</span></button>`;

/**
 * A linha do Outro: «A cada [10] [dias|semanas|meses]». e: {n, unit} (n como a pessoa escreveu); max: as unidades, na ordem,
 * com o máximo de cada uma; antes: o texto antes do número; depois: o de depois da unidade, quando ela é uma só («45 dias
 * antes»); muda(e): o que ela mudou; sai: ao sair do número. Fora da faixa, o número fica com a borda vermelha e a faixa
 * aparece embaixo.
 */
export function otherRow({ e, max, min = 1, antes: before = "", depois: after = "", rotulo: label, muda: change, sai: leaves = null }) {
  const units = Object.keys(max);
  const bom = isValid(e, max, min);
  return html`<div class="time-row other-row" data-do-outro>
      ${before ? html`<span class="tl">${before}</span>` : nothing}
      <input type="text" inputmode="numeric" maxlength="3" class="num-input" aria-label=${label} aria-invalid=${yes(!bom)} .value=${String(e.n)} @input=${(ev) => change({ ...e, n: numberOnly(ev) })} @change=${() => leaves && leaves()} />
      ${units.length > 1
        ? html`<div class="seg compact" role="radiogroup" aria-label="Unidade">${units.map((u) => html`<button type="button" class=${e.unit === u ? "on" : ""} role="radio" aria-checked=${yes(e.unit === u)} @click=${() => change({ ...e, unit: u })}>${icon(u === "minutos" || u === "horas" ? "clock" : "calendar")}<span>${u}</span></button>`)}</div>`
        : html`<span class="tl">${TIME[units[0]][Number(e.n) === 1 ? 0 : 1]}${after ? ` ${after}` : ""}</span>`}
    </div>
    ${bom ? nothing : html`<span class="field-hint other-strip" role="status">${icon("info")}<span>${band(e, max, min)}.</span></span>`}`;
}

const WAITING = 700; // depois da última tecla, o número grava

/**
 * O Outro de uma configuração, que grava na hora. O que a pessoa escreve fica em host._outros[chave] até ela sair da tela
 * (otherExits, no _go) ou escolher uma das prontas (otherCloses); o que vale grava ao trocar a unidade, ao sair do número ou um
 * instante depois da última tecla; o que não vale fica na tela com a faixa embaixo, e nada se grava.
 *   pronta: o guardado é uma das opções prontas; atual: o guardado, em {n, unit}; inicio: com que ele abre, quando o guardado
 *   não dá um número (o Não), e aí já grava; base: o que grava() recebe de volta como estava ao abrir (o placar conta do
 *   começo do período de quando a pessoa abriu, e não do que um número pela metade deu)
 * Devolve {on, botao, linha}.
 */
export function otherRightThen(host, key, { seg: sec = false, pronta: ready, atual: current, inicio: start = null, max, min = 1, antes: before = "", depois: after = "", rotulo: label, dito: spoken = howMuch, base = null, grava: writes }) {
  const myOne = (host._outros || {})[key];
  const on = !!myOne || !ready;
  const e = myOne ? myOne.e : current;
  const stashes = (newItem) => {
    const old = (host._outros || {})[key];
    if (old) clearTimeout(old.t);
    const reg = { e: newItem, base: old ? old.base : base, feito: old ? old.feito : current ? howMuch(current) : "", t: 0 };
    reg.salva = () => {
      clearTimeout(reg.t);
      if (!isValid(reg.e, max, min) || howMuch(reg.e) === reg.feito) return;
      reg.feito = howMuch(reg.e);
      writes({ n: Number(reg.e.n), unit: reg.e.unit }, reg.base);
    };
    host._outros = { ...host._outros, [key]: reg };
    host.requestUpdate();
    return reg;
  };
  const change = (newItem) => {
    const reg = stashes(newItem);
    if (newItem.unit !== e.unit) reg.salva();
    else reg.t = setTimeout(reg.salva, WAITING);
  };
  // com um número guardado, ele abre com esse, e nada muda até a pessoa escrever; sem (o Não), já grava o do começo
  const opens = () => {
    if (!on) stashes(current || start).salva();
  };
  return {
    on,
    botao: otherButton({ on, seg: sec, abre: opens, dito: on && isValid(e, max, min) ? spoken(e) : "" }),
    linha: on ? otherRow({ e, max, min, antes: before, depois: after, rotulo: label, muda: change, sai: () => (host._outros || {})[key] && host._outros[key].salva() }) : nothing,
  };
}

/** Uma das prontas escolhida: o Outro fecha. */
export function otherCloses(host, key) {
  const { [key]: myOne, ...rest } = host._outros || {};
  if (myOne) clearTimeout(myOne.t);
  host._outros = rest;
  host.requestUpdate();
}

/** A pessoa saiu da tela: o que ela acabou de escrever grava, e na volta cada Outro abre com o guardado. */
export function otherExits(host) {
  for (const reg of Object.values(host._outros || {})) reg.salva();
  host._outros = {};
}

// ---------------------------------------------------------------- o Outro de um período: De e Até

/** O fim acompanha o começo: nunca antes dele nem mais que max dias depois. */
export function untilOf(src, until, max) {
  const ceiling = ymd(addDays(fromYmd(src), max));
  return !until || until < src ? src : until > ceiling ? ceiling : until;
}

/** «1 a 15 de dez», «23 dez a 5 jan»; com o ano, quando não é o de agora: «23 dez 2025 a 5 jan». */
export function datesText(src, until, now = new Date()) {
  const [a, b] = [fromYmd(src), fromYmd(until)];
  const ofThis = (d) => d.getFullYear() === now.getFullYear();
  return ofThis(a) && ofThis(b) ? periodLabel(a, addDays(b, 1)) : src === until ? dateShort(a, now) : `${dateShort(a, now)} a ${dateShort(b, now)}`;
}

/** O De e o Até embaixo dos períodos. max: até quantos dias depois do De vai o Até; limite: a frase, quando ele chegou lá. */
export function datesLine({ de: src, ate: until, max, limite: limit, semana: week = 1, bid, muda: change }) {
  const ceiling = ymd(addDays(fromYmd(src), max));
  return html`<div class="per-dates" data-do-outro>
      ${datePickField("De", src, (v) => v && change({ de: v, ate: untilOf(v, until, max) }), { kind: "nenhum", weekStart: week, bid: `${bid}-from` })}
      ${datePickField("Até", until, (v) => v && change({ de: src, ate: v }), { kind: "nenhum", min: src, max: ceiling, weekStart: week, bid: `${bid}-until` })}
    </div>
    ${until >= ceiling ? html`<span class="field-hint other-strip">${icon("info")}<span>${limit}</span></span>` : nothing}`;
}
