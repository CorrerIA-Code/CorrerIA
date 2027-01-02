// Uma mensagem («traz 2 leites, detergente e pão») ou uma lista colada, separada em itens sem a IA
var HELLO = /^(amor|vida|oi|ol[aá]|opa|bom dia|boa tarde|boa noite|m[aã]e|pai|querid[ao]|por favor|pfv?|obrigad[ao]|valeu|beijos?|lista( de compras?| do mercado)?)[!.]*$/i;
var ASKS = /^(?:(?:por favor|oi|e|a[ií]|me|voc[eê]|pode|podes|compra|comprar|compre|traz|trazer|traga|pega|pegar|pegue|precisa(?:mos)? de|preciso de|falta|faltam|faltou)[\s,]+)+/i;
var THANKS = /[\s,]+(por favor|pfv?|obrigad[ao]|valeu|pra mim|para mim|ok)[!.]*$/i;
var SIZE_UNITS = '(?:kg|quilos?|kilos?|g|gr|gramas?|mg|ml|l|lt|litros?|cm|m|metros?)';
var WORDS = {um:1, uma:1, dois:2, duas:2, 'três':3, tres:3, quatro:4, cinco:5, seis:6, sete:7, oito:8, nove:9, dez:10, doze:12};
var UNITS = '(?:x|un\\.?|unid\\.?|unidades?|pacotes?|caixas?|latas?|garrafas?|potes?|sacos?)';

// «2 pacotes de café» → {produto:'Café', quantidade:'2 pacotes'}; «500 g de café» → a medida, que o qtyRead põe no nome
function readPart(t){
  var name = t.replace(/^[\s\-–•*·☐✓[\]]+/, '').replace(/^\d{1,2}[.)]\s+(?=\D)/, '').replace(ASKS, '').replace(THANKS, '').trim(), qty = '';
  var m = name.match(new RegExp('^(\\d+(?:[.,]\\d+)?\\s*' + SIZE_UNITS + '|mei[oa]\\s+' + SIZE_UNITS + ')\\s+(?:de\\s+)?(.+)$', 'i'))
    || name.match(new RegExp('^(\\d+\\s*' + UNITS + '?)(?![\\d.,/])\\s*(?:de\\s+)?(\\D.*)$', 'i'));
  if (m){ qty = m[1].trim(); name = m[2]; }
  else if ((m = name.match(/^(\S+)\s+(.+)$/)) && WORDS[m[1].toLowerCase()]){ qty = String(WORDS[m[1].toLowerCase()]); name = m[2].replace(new RegExp('^' + UNITS + '\\s+de\\s+', 'i'), ''); }
  else if ((m = name.match(/^(.+?)\s*(?:\((\d{1,2})\s*x?\)|\bx\s*(\d{1,2})|\b(\d{1,2})\s*x)$/i))){ qty = m[2] || m[3] || m[4]; name = m[1]; }
  name = name.replace(/[.;,!]+$/, '').trim();
  return {produto:name.charAt(0).toUpperCase() + name.slice(1), quantidade:qty};
}
var PARTS = new RegExp(';|,(?!\\d)|\\s+e\\s+(?!mei[oa]\\b(?!\\s+' + SIZE_UNITS + '\\b))', 'i');  // «quilo e meio» não se parte; «e meio quilo de queijo», sim
// Numa lista de várias linhas, o «e» fica no nome («Sabonete de erva doce e camomila»); numa frase, ele separa. A vírgula de um número não separa
export function splitMessage(txt){
  var lines = String(txt || '').split(/\n/).filter(function(l){ return l.trim(); });
  return lines.reduce(function(all, line){
    var phrase = lines.length === 1 || /[,;](?!\d)/.test(line);
    return all.concat(line.replace(/^[^:,]{2,30}:\s*(?=\S)/, '').split(phrase ? PARTS : /;/));
  }, []).filter(function(t){ t = t.trim(); return t && !/:$/.test(t) && !HELLO.test(t); }).map(readPart).filter(function(i){ return i.produto.length > 1 && !HELLO.test(i.produto); });
}
