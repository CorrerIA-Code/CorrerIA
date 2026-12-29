// O Ligar e o WhatsApp ao lado do número com DDD, na folha e na resposta da Conversa. São a etiqueta do link (.lnk): o número continua escrito como
// está, e o texto guardado não muda. As regras do que é um telefone ficam no helpers/phone-numbers.js.
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { telefonesDe } from "../../../rootfs/app/helpers/phone-numbers.js";

const icon = (name) =>
  html`<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;
const fica = (e) => e.stopPropagation(); // o toque no botão não abre a folha para escrever

/** Os botões de um telefone (telefonesDe): o Ligar e, no celular, o WhatsApp. `live`: entram no caminho do Tab. */
export function botoesDoTelefone({ texto, tel, zap }, live = true) {
  const tab = live ? "0" : "-1";
  // o espaço antes fica no fim da linha quando os botões vão para a de baixo
  return html`<span class="tels"> <span><a class="lnk tel" href=${tel} tabindex=${tab} aria-label="Ligar para ${texto}" @click=${fica}>${icon("phone")}<span>Ligar</span></a>${zap
    ? html`<a class="lnk tel" href=${zap} target="_blank" rel="noopener noreferrer" tabindex=${tab} aria-label="WhatsApp de ${texto}" @click=${fica}>${icon("message-circle")}<span>WhatsApp</span></a>`
    : nothing}</span></span>`;
}

/** Um texto simples (a resposta da Conversa) com os botões ao lado de cada telefone. Sem nenhum, o próprio texto. */
export function comTelefones(text) {
  const fones = telefonesDe(text);
  if (!fones.length) return text;
  const partes = fones.map((f, i) => html`${text.slice(i ? fones[i - 1].botao : 0, f.botao)}${botoesDoTelefone(f)}`);
  return html`${partes}${text.slice(fones[fones.length - 1].botao)}`;
}
