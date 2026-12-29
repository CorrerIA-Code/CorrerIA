/* O que só o cartão do OpenRouter tem: os pedidos grátis de hoje (sem a chave, quantos ele dá), os modelos pagos e a outra IA de quando o limite do dia acaba. */
import { rotulo, tituloLinha } from "../core/theme.js";
import { html, live } from "../shared/lit.js";
import { faixaCota } from "./quota.js";

export function openRouterToday(card) {
  const today = card.hoje, cap = card.limites, n = x => x.toLocaleString('pt-BR');
  if (cap) return html`<p class="dica" id="or-limites">Grátis, por dia: ${n(cap.por_dia)} pedidos, até ${n(cap.por_minuto)} por minuto. Quem já comprou ${n(cap.creditos)} créditos na vida tem ${n(cap.por_dia_com_credito)} por dia.</p>`;
  return today ? html`<div class="campo" id="or-hoje">${faixaCota('Pedidos grátis hoje', today.usados, today.limite, 'pedidos')}
      <span class="dica">Recomeça às ${today.vira}. Até ${today.minuto} por minuto. Uma pergunta sobre os módulos gasta 2 pedidos ou mais.</span></div>` : '';
}

export function openRouterOptions(card) {
  const others = card.reservas || [], use = other => `Usar ${other.id === 'ha' ? 'a' : 'o'} ${other.nome}`;
  return html`<div class="linha-sw" id="or-pagos"><div>${tituloLinha('wallet', 'Mostrar os modelos pagos')}<span>Eles gastam o crédito da sua conta no OpenRouter.</span></div>
        <button class="sw${card.pagos ? ' on' : ''}" data-a="or-pagos" role="switch" aria-checked="${!!card.pagos}" aria-label="Mostrar os modelos pagos"></button></div>
      ${others.length ? html`<div class="campo">${rotulo('f-or-reserva', 'hourglass', 'Se o limite do dia acabar')}<select id="f-or-reserva" class="inp" data-or-reserva aria-label="Se o limite do dia acabar">
        <option value="" .selected=${live(!card.reserva)}>Avisar e parar</option>${others.map(o => html`<option value="${o.id}" .selected=${live(o.id === card.reserva)}>${use(o)}</option>`)}</select>
        ${card.reserva ? html`<span class="dica">A resposta começa dizendo qual IA respondeu.</span>` : ''}</div>` : ''}`;
}
