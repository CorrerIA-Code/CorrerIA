/* Os abastecimentos que a casa anota e o botijão de gás na Reposição. As contas do consumo são do servidor (services/refuels.py). */
import { NAME } from "../shared/text-sizes.js";
import { cuts, norm } from "./format.js";

export var CAR_FUELS = ['gasolina', 'gasolina aditivada', 'etanol', 'diesel', 'diesel s10', 'gnv'], GAS = 'gas de cozinha';
export var LITER_RANGE = [1, 50];  // em reais: fora disso, os litros ou o valor foram escritos errados
var CAR_SIZE = 40;
function words(v, most){ return cuts(String(v || '').replace(/\s+/g, ' ').trim(), most); }

export function readRefuels(l){
  return (Array.isArray(l) ? l : []).map(function(x, i){
    x = x || {};
    var liters = Number(x.litros), paid = Number(x.valor), km = Number(x.km), each = paid / liters;
    if (CAR_FUELS.indexOf(x.combustivel) < 0 || !/^\d{4}-\d{2}-\d{2}$/.test(String(x.dia || '')) || !(liters > 0 && liters <= 1000) || !(each >= LITER_RANGE[0] && each <= LITER_RANGE[1])) return null;
    var o = {id:/^[a-z0-9]{4,24}$/.test(String(x.id || '')) ? String(x.id) : 'a' + i + Date.now().toString(36), dia:x.dia, combustivel:x.combustivel, litros:liters, valor:paid};
    if (km > 0 && km < 1e7) o.km = km;
    if (x.parcial === true) o.parcial = true;  // não encheu o tanque
    [['posto', 80], ['rua', 80], ['carro', CAR_SIZE]].forEach(function(f){ var v = words(x[f[0]], f[1]); if (v) o[f[0]] = v; });
    return o;
  }).filter(Boolean);
}
export function readCars(l){
  var out = [];
  (Array.isArray(l) ? l : []).forEach(function(n){ n = words(n, Math.min(CAR_SIZE, NAME)); if (n && !out.some(function(x){ return norm(x) === norm(n); })) out.push(n); });
  return out;
}

// «Posto Da Ana» → «Posto da Ana»: a pesquisa da ANP manda tudo em maiúsculas (o servidor faz igual: fuel_choice.pretty)
export function prettyName(t){ return String(t || '').replace(/(\s)(Da|De|Do|Das|Dos|E)(?=\s)/g, function(w){ return w.toLowerCase(); }); }
export function isKitchenGas(name){ return /\b(?:botijao|bujao|gas de cozinha|gas glp|glp)\b|^gas(?: p ?13)?$/.test(norm(name)); }  // a água com gás não é ele
