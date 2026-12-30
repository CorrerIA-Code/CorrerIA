/* O começo da página: o exemplo, a janela aberta pelo CorrerIA e o campo recusado. */
export var EX = JSON.parse(document.getElementById('dados').textContent);
export var TZ = 'America/Sao_Paulo';
/* As datas do exemplo contam a partir de hoje (o gerado_em é o dia em que ele foi feito) */
(function(){
  var today = new Intl.DateTimeFormat('en-CA', {timeZone:TZ, year:'numeric', month:'2-digit', day:'2-digit'}).format(new Date());
  var day = function(iso){ return Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10)); }, advances = day(today) - day(EX.gerado_em);
  var change = function(o){
    Object.keys(o).forEach(function(k){
      var v = o[k];
      if (v && typeof v === 'object') change(v);
      else if (typeof v === 'string' && /^\d{4}-\d{2}-\d{2}(T|$)/.test(v)) o[k] = new Date(day(v) + advances).toISOString().slice(0, 10) + v.slice(10);
    });
  };
  if (advances) change(EX);
})();
export var brl = new Intl.NumberFormat('pt-BR', {style:'currency', currency:'BRL'});
export function $(id){ return document.getElementById(id); }
/* ?novo=<tipo>&janela=1 abre só a janela de cadastro daquele tipo, no quadro do CorrerIA (opensNew). Nesse modo, nenhuma entrada no histórico: quem
   cuida do Voltar é o CorrerIA, que tem a entrada dele. O pushState e o replaceState não fazem nada, para a janela e para as sub-janelas (a câmera,
   o Falar). */
export var NEW = (function(){
  var p = new URLSearchParams(location.search);
  return p.get('janela') === '1' && p.has('novo') ? {tipo:p.get('novo').slice(0, 20), novos:null, fim:false} : null;
})();
if (NEW) history.pushState = history.replaceState = function(){};
// o que se tocou antes de os dados chegarem: o begin() toca de novo
export var EARLY_TAP = null;
export function setEARLYTAP(v) { return (EARLY_TAP = v); }
// um texto de uma linha numa caixa que mostra tudo (textarea.grow): o Enter não quebra a linha
document.addEventListener('keydown', function(e){ if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && e.target.matches && e.target.matches('textarea.grow')) e.preventDefault(); });
export function arr(v){ return Array.isArray(v) ? v : []; }
// uma pintura só no quadro seguinte, para o que chega aos montes (as fotos que não abriram)
var pendingPaints = new Map();
export function paintLater(fn){ if (!pendingPaints.has(fn)) pendingPaints.set(fn, requestAnimationFrame(function(){ pendingPaints.delete(fn); fn(); })); }
export function strip(a, v){ var i = a.indexOf(v); if (i >= 0) a.splice(i, 1); }
export function toggles(a, v){ if (a.indexOf(v) >= 0) strip(a, v); else a.push(v); }
