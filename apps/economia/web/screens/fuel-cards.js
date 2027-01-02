/* Os cartões dos Combustíveis: com o que abastecer, cada posto, o gás de cozinha e os abastecimentos. */
import { comma } from "../components/custom-field.js";
import { bIc } from "../components/title-icons.js";
import { arr, brl } from "../core/boot.js";
import { COMB_KINDS, state } from "../core/state.js";
import { brDate, daysUntil, key } from "../helpers/format.js";
import { isKitchenGas, prettyName } from "../helpers/refuels.js";
import * as icons from "../shared/icon-set.js";
import { desenhoSvg, html, nothing } from "../shared/lit.js";
import { restockUpcoming } from "./restock.js";

var IC = {};
Object.entries({check:icons.CHECK, pin:icons.MAP_PIN, fuel:icons.FUEL, flame:icons.FLAME, gauge:icons.GAUGE}).forEach(function(x){ IC[x[0]] = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(x[1])}</svg>`; });
export function fuelCard(id, ic, title, body, cls){
  return html`<section class="panel ${cls || ''}" id="${id}" aria-labelledby="h-${id}"><div class="sec-head"><h2 id="h-${id}"><span class="h-ic" aria-hidden="true">${IC[ic]}</span>${title}</h2></div>${body}</section>`;
}
function percent(v){ return String(v).replace('.', ',') + '%'; }
function dots(l){ return l.filter(Boolean).join(' · '); }

export function answerCard(a){
  if (!a || !a.abasteca) return nothing;
  var ethanol = a.abasteca === 'etanol';
  return fuelCard('fuel-answer', 'check', 'Abasteça com ' + a.abasteca, html`<p class="sec-meta">${ethanol ? 'Custa ' : 'O etanol custa '}${percent(a.pct)} da gasolina. ${ethanol ? 'Até ' : 'Só até '}${a.limite}%, compensa${a.medido ? ' no seu carro' : ''}.</p><p
    class="hint">Pela média ${a.onde.replace(/^nos/, 'dos')}.</p>`);
}

// O Mapa de um posto, pelo nome e o endereço da ANP (a cidade da casa quando o posto é dela), no Google Maps
function stationMap(x, name, c){
  var q = [x.posto, x.rua, x.bairro, x.cidade || c.cidade, c.uf].filter(Boolean).join(', ');
  return html`<a class="src map-a" data-resultado href="https://www.google.com/maps/search/?api=1&amp;query=${encodeURIComponent(q)}" target="_blank" rel="noopener" aria-label="Abrir ${name} no mapa">${IC.pin}Mapa</a>`;
}
export function stationCard(s, c){
  return fuelCard('station-' + key(s.nome + ' ' + s.endereco).replace(/\W+/g, '-'), 'pin', s.nome, html`<p class="sec-meta">${dots([s.km != null && comma(s.km) + ' km', s.bairro, s.endereco, s.cidade, s.data && 'coleta de ' + brDate(s.data)])}</p><ul
    class="fuel-prices">${s.precos.map(function(p){ return html`<li><span class="fuel-name">${IC.fuel}<span>${p.nome}${p.pago ? html`<small>você pagou em ${brDate(p.data)}</small>` : nothing}</span></span><b>${brl.format(p.preco)}</b></li>`; })}</ul>${s.ida
    ? html`<p class="hint">${s.ida}</p>` : nothing}${stationMap(s, s.nome, c)}`, 'fuel-card');
}

// «faltam 12 dias para trocar», pela Reposição; '' sem o botijão nela
function gasDaysTxt(){
  var ends = state.reposicao.filter(function(r){ return isKitchenGas(r.nome); }).map(function(r){ return restockUpcoming(r); }).sort();
  if (!ends.length) return '';
  var days = daysUntil(ends[0]);
  return days < 0 ? 'já passou do dia de trocar' : days ? 'falta' + (days > 1 ? 'm ' : ' ') + days + (days > 1 ? ' dias' : ' dia') + ' para trocar' : 'é hoje o dia de trocar';
}
export function gasCard(c, shops){
  var g = c.gas, days = gasDaysTxt();
  return fuelCard('fuel-gas', 'flame', 'Gás de cozinha', html`<p class="sec-meta">Média de ${brl.format(g.media)} em ${g.n} revenda${g.n === 1 ? '' : 's'} de ${c.cidade}, coleta de ${brDate(g.data)}. É o botijão de 13 kg buscado lá: a entrega custa mais.${days
    ? ' Pela Reposição, ' + days + '.' : ''}</p><ul class="fuel-stations">${shops.map(function(x){
      return html`<li><span class="fuel-p"><b>${prettyName(x.posto)}</b><span>${dots([prettyName(x.bairro), prettyName(x.rua)])}</span>${stationMap(x, prettyName(x.posto), c)}</span><b class="fuel-v">${brl.format(x.preco)}</b></li>`; })}</ul>`);
}

var SHOWN = 5;
function carLine(c){
  var fs = Object.keys(c.combustiveis);
  return fs.length ? html`<p class="sec-meta">${c.carro || 'O carro'} faz ${fs.map(function(f, i){ var v = c.combustiveis[f]; return (i ? (i === fs.length - 1 ? ' e ' : ', ') : '') + comma(v.km_l) + ' km por litro com ' + f + ', a ' + brl.format(v.custo_km) + ' o quilômetro'; })}.${c.limite
    ? ' O etanol compensa até ' + c.limite + '% da gasolina.' : ''}</p>` : nothing;
}
function fuelName(k){ return (COMB_KINDS.filter(function(t){ return t[0] === k; })[0] || ['', k])[1]; }
export function refuelsCard(c, all, onNew, onMore){
  var l = state.abastecimentos.toSorted(function(a, b){ return a.dia < b.dia ? 1 : a.dia > b.dia ? -1 : (b.km || 0) - (a.km || 0); }), cars = arr(c.carros).map(carLine).filter(function(x){ return x !== nothing; });
  return fuelCard('fuel-refuels', 'gauge', 'Abastecimentos', html`${cars.length ? cars : html`<p class="sec-meta">Anote dois tanques de cada combustível, com os quilômetros do painel, e o EconomIA diz quanto o carro faz e quanto custa cada quilômetro.</p>`}${l.length ? html`<ul
    class="refuels">${(all ? l : l.slice(0, SHOWN)).map(function(x){ return html`<li><button type="button" data-refuel="${x.id}"><span class="fuel-p"><b>${fuelName(x.combustivel)}, ${comma(x.litros)} ${x.combustivel === 'gnv' ? 'm³' : 'l'}</b><span>${dots([brDate(x.dia), prettyName(x.posto), x.km && x.km.toLocaleString('pt-BR') + ' km', x.carro])}</span></span><b class="fuel-v">${brl.format(x.valor)}</b></button></li>`; })}</ul>` : nothing}<div
    class="row-form">${l.length > SHOWN && !all ? html`<button type="button" class="ghost big" @click=${onMore}>Ver todos</button>` : nothing}<button type="button" class="ghost big" id="fuel-refuel" @click=${onNew}>${bIc('plus')}Abasteci</button></div>`);
}
