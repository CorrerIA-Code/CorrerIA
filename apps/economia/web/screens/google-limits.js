/* Integrações › Google Places › o que já se usou no mês, por tipo de pedido, e o limite que a pessoa pode pôr no lugar do da tabela (o google_quota.py). */
import { erroMsg, lida, toast } from "../api/server.js";
import { $, arr } from "../core/boot.js";
import { estado } from "../core/state.js";
import { administra } from "../shared/home-assistant.js";
import { desenhar, html, nothing } from "../shared/lit.js";
import { cotaBarra } from "./integrations.js";

var LIMITS = [];
function count(n){ return Number(n).toLocaleString('pt-BR'); }
// os endereços só são pedidos pela Hora de sair
function shown(){ return LIMITS.filter(function(x){ return x.id !== 'lugares' || estado.repor.sair; }); }
export function renderGoogleLimits(limits){
  LIMITS = arr(limits);
  var rows = shown(), box = $('gLimits');
  box.hidden = !rows.length;
  desenhar(!rows.length ? nothing : html`${rows.map(function(x){
    return html`${cotaBarra(x.nome, x, '')}${x.parou ? html`<p class="ia-st erro">${x.parou}</p>` : x.limite > x.gratis ? html`<p class="ia-st erro">Depois de ${count(x.gratis)} no mês, o Google cobra.</p>` : ''}`;
  })}${administra() ? html`<details class="ml-como"><summary><svg class="t-ic ult-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg><svg class="t-ic ult-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/></svg>Mudar os limites do mês</summary>
      <p class="sec-meta">Vazio, o EconomIA para antes de o Google cobrar. Com um número maior que o grátis, o que passar vai para o seu cartão.</p>
      <div class="sh-row">${rows.map(function(x){
        return html`<label for=${'gLim-' + x.id}><span>${x.nome}</span><input class="field" id=${'gLim-' + x.id} data-limit=${x.id} type="text" inputmode="numeric" autocomplete="off" maxlength="7" placeholder=${count(x.padrao)} .value=${x.proprio ? String(x.proprio) : ''}></label>`;
      })}</div></details>` : ''}`, box);
}
$('gLimits').addEventListener('input', function(e){
  var field = e.target.closest('[data-limit]');
  if (field) field.value = field.value.replace(/\D/g, '');
});
$('gLimits').addEventListener('change', function(e){
  var field = e.target.closest('[data-limit]'), row = field && LIMITS.filter(function(x){ return x.id === field.dataset.limit; })[0], change = {};
  if (!row) return;
  change[row.id] = field.value ? Number(field.value) : null;
  fetch('api/integracoes', {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify({google_limites:change})})
    .then(function(r){ return lida(r, 'Não consegui salvar. Tente de novo.'); })
    .then(function(j){
      renderGoogleLimits(((j || {}).google || {}).limites);
      toast(row.nome + ': ' + (change[row.id] ? 'até ' + count(change[row.id]) + ' por mês' : 'o limite da tabela'));
    }).catch(function(err){ toast(erroMsg(err)); renderGoogleLimits(LIMITS); });
});
