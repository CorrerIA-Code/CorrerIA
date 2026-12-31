/* Integrações › Google Places e TomTom › o que já se usou no mês, por tipo de pedido, e o limite que a pessoa pode pôr no lugar do da tabela (o google_quota.py). */
import { errorMsg, read, toast } from "../api/server.js";
import { $, arr } from "../core/boot.js";
import { state } from "../core/state.js";
import { manages } from "../shared/home-assistant.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, nothing, valorVivo } from "../shared/lit.js";
import { FREE_NUMBERS, numberFields } from "../shared/number-field.js";
import { save } from "../core/save.js";
import { numberLook } from "./backups.js";
import { cotaBarra } from "./integrations.js";

/* O passo de travar a cota dentro do Google: quantas buscas de lojas por dia não passam do grátis do mês (o da tabela). */
export function renderDayCap(free){
  var el = $('g-day-cap');
  el.hidden = !free;
  el.textContent = free ? 'Nas buscas de lojas, ' + count(Math.floor(free / 31)) + ' por dia não passam do grátis do mês. ' : '';
}
function count(n){ return Number(n).toLocaleString('pt-BR'); }
/* card: {box, answer (o serviço na resposta do servidor), field (onde os limites da pessoa vão no pedido), shown (quais aparecem), over (além do grátis), help} */
function limitsCard(card){
  var all = [], free = numberFields({html:html, live:valorVivo, look:numberLook(function(){ render(all); }), save:function(key, n){
    state.opcoes[key] = n;
    all.forEach(function(x){ x.padrao = Math.floor(x.gratis * n / 100); if (!x.proprio){ x.limite = x.padrao; x.restam = Math.max(0, x.limite - x.usadas); } });
    render(all); save('Salvo');
  }});
  function render(limits){
    all = arr(limits);
    var rows = all.filter(card.shown), box = $(card.box);
    box.hidden = !rows.length;
    draw(!rows.length ? nothing : html`${rows.map(function(x){
      return html`${cotaBarra(x.nome, x, '')}${x.parou ? html`<p class="ai-st error">${x.parou}</p>` : x.limite > x.gratis ? html`<p class="ai-st error">${card.over(count(x.gratis))}</p>` : ''}`;
    })}${manages() ? html`<details class="ml-how-to"><summary><svg class="t-ic last-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHEVRON_RIGHT)}</svg><svg class="t-ic last-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.GAUGE)}</svg>Mudar os limites do mês</summary>
      <p class="sec-meta">${card.help}</p>
      ${free.field('google_pct', FREE_NUMBERS.google_pct, state.opcoes.google_pct)}
      <div class="sh-row">${rows.map(function(x){
        return html`<label for=${'google-limit-' + x.id}><span>${x.nome}</span><input class="field" id=${'google-limit-' + x.id} data-limit=${x.id} type="text" inputmode="numeric" autocomplete="off" maxlength="7" placeholder=${count(x.padrao)} .value=${x.proprio ? String(x.proprio) : ''}></label>`;
      })}</div></details>` : ''}`, box);
  }
  $(card.box).addEventListener('input', function(e){
    var field = e.target.closest('[data-limit]');
    if (field) field.value = field.value.replace(/\D/g, '');
  });
  $(card.box).addEventListener('change', function(e){
    var field = e.target.closest('[data-limit]'), row = field && all.filter(function(x){ return x.id === field.dataset.limit; })[0], change = {}, body = {};
    if (!row) return;
    change[row.id] = field.value ? Number(field.value) : null;
    body[card.field] = change;
    fetch('api/integracoes', {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)})
      .then(function(r){ return read(r, 'Não consegui salvar. Tente de novo.'); })
      .then(function(j){
        render(((j || {})[card.answer] || {}).limites);
        toast(row.nome + ': ' + (change[row.id] ? 'até ' + count(change[row.id]) + ' por mês' : 'voltou ao limite da tabela'));
      }).catch(function(err){ toast(errorMsg(err)); render(all); });
  });
  return render;
}
export var renderGoogleLimits = limitsCard({box:'gLimits', answer:'google', field:'google_limites',
  shown:function(x){ return x.id !== 'lugares' || state.repor.sair; },  // os endereços só são pedidos pela Hora de sair
  over:function(free){ return 'Depois de ' + free + ' no mês, o Google cobra.'; },
  help:'Sem um número aqui, o EconomIA para antes de o Google cobrar. Se o seu número passar do grátis, o Google cobra a diferença no seu cartão.'});
export var renderTomTomLimits = limitsCard({box:'tLimits', answer:'tomtom', field:'tomtom_limites',
  shown:function(){ return true; },
  over:function(free){ return 'Depois de ' + free + ' no mês, o TomTom gasta os créditos da sua conta.'; },
  help:'Sem um número aqui, o EconomIA para antes do limite grátis. Se o seu número passar do grátis, a diferença gasta os créditos que você comprou no TomTom.'});
