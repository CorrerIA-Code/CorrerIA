// O Ligar e o WhatsApp ao lado do número com DDD, na folha e na resposta da Conversa. São a etiqueta do link (.lnk): o número continua escrito como
// está, e o texto guardado não muda. As regras do que é um telefone ficam no helpers/phone-numbers.js.
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { phonesOf } from "../../../rootfs/app/helpers/phone-numbers.js";

const icon = (name) =>
  html`<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;
const stays = (e) => e.stopPropagation(); // o toque no botão não abre a folha para escrever

/** Os botões de um telefone (telefonesDe): o Ligar e, no celular, o WhatsApp. `live`: entram no caminho do Tab. */
export function phoneButtons({ texto: text, tel, zap }, live = true) {
  const tab = live ? "0" : "-1";
  // o espaço antes fica no fim da linha quando os botões vão para a de baixo
  return html`<span class="tels"> <span><a class="lnk tel" href=${tel} tabindex=${tab} aria-label="Ligar para ${text}" @click=${stays}>${icon("phone")}<span>Ligar</span></a>${zap
    ? html`<a class="lnk tel" href=${zap} target="_blank" rel="noopener noreferrer" tabindex=${tab} aria-label="WhatsApp de ${text}" @click=${stays}>${icon("message-circle")}<span>WhatsApp</span></a>`
    : nothing}</span></span>`;
}

/** Um texto simples (a resposta da Conversa) com os botões ao lado de cada telefone. Sem nenhum, o próprio texto. */
export function withPhones(text) {
  const phoneNums = phonesOf(text);
  if (!phoneNums.length) return text;
  const parts = phoneNums.map((f, i) => html`${text.slice(i ? phoneNums[i - 1].botao : 0, f.botao)}${phoneButtons(f)}`);
  return html`${parts}${text.slice(phoneNums[phoneNums.length - 1].botao)}`;
}
