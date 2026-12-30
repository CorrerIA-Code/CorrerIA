/* Integrações › Google Places e TomTom › o que já se usou no mês, por tipo de pedido, e o limite que a pessoa pode pôr no lugar do da tabela (o google_quota.py). */
import { erroMsg, lida, toast } from "../api/server.js";
import { $, arr } from "../core/boot.js";
import { estado } from "../core/state.js";
import { administra } from "../shared/home-assistant.js";
import * as icons from "../shared/icon-set.js";
import { desenhar, desenhoSvg, html, nothing } from "../shared/lit.js";
import { cotaBarra } from "./integrations.js";

function count(n){ return Number(n).toLocaleString('pt-BR'); }
/* card: {box, answer (o serviço na resposta do servidor), field (onde os limites da pessoa vão no pedido), shown (quais aparecem), over (além do grátis), help} */
function limitsCard(card){
  var all = [];
  function render(limits){
    all = arr(limits);
    var rows = all.filter(card.shown), box = $(card.box);
    box.hidden = !rows.length;
    desenhar(!rows.length ? nothing : html`${rows.map(function(x){
      return html`${cotaBarra(x.nome, x, '')}${x.parou ? html`<p class="ia-st erro">${x.parou}</p>` : x.limite > x.gratis ? html`<p class="ia-st erro">${card.over(count(x.gratis))}</p>` : ''}`;
    })}${administra() ? html`<details class="ml-como"><summary><svg class="t-ic ult-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHEVRON_RIGHT)}</svg><svg class="t-ic ult-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.GAUGE)}</svg>Mudar os limites do mês</summary>
      <p class="sec-meta">${card.help}</p>
      <div class="sh-row">${rows.map(function(x){
        return html`<label for=${'gLim-' + x.id}><span>${x.nome}</span><input class="field" id=${'gLim-' + x.id} data-limit=${x.id} type="text" inputmode="numeric" autocomplete="off" maxlength="7" placeholder=${count(x.padrao)} .value=${x.proprio ? String(x.proprio) : ''}></label>`;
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
      .then(function(r){ return lida(r, 'Não consegui salvar. Tente de novo.'); })
      .then(function(j){
        render(((j || {})[card.answer] || {}).limites);
        toast(row.nome + ': ' + (change[row.id] ? 'até ' + count(change[row.id]) + ' por mês' : 'voltou ao limite da tabela'));
      }).catch(function(err){ toast(erroMsg(err)); render(all); });
  });
  return render;
}
export var renderGoogleLimits = limitsCard({box:'gLimits', answer:'google', field:'google_limites',
  shown:function(x){ return x.id !== 'lugares' || estado.repor.sair; },  // os endereços só são pedidos pela Hora de sair
  over:function(free){ return 'Depois de ' + free + ' no mês, o Google cobra.'; },
  help:'Sem um número aqui, o EconomIA para antes de o Google cobrar. Se o seu número passar do grátis, o Google cobra a diferença no seu cartão.'});
export var renderTomTomLimits = limitsCard({box:'tLimits', answer:'tomtom', field:'tomtom_limites',
  shown:function(){ return true; },
  over:function(free){ return 'Depois de ' + free + ' no mês, o TomTom gasta os créditos da sua conta.'; },
  help:'Sem um número aqui, o EconomIA para antes do limite grátis. Se o seu número passar do grátis, a diferença gasta os créditos que você comprou no TomTom.'});
