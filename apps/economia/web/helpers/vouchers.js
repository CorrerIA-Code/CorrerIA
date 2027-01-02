/* O vale da casa: em quais lojas ele passa ({loja: [o nome do vale]}), marcado pela casa. A regra é a do app/services/vouchers.py. */
import { arr } from "../core/boot.js";
import { state } from "../core/state.js";
import { norm } from "./format.js";

export function vouchersAt(id){ return arr((state.lojas.vales || {})[id]); }
export function voucherNames(){
  var found = {};
  Object.keys(state.lojas.vales || {}).forEach(function(id){ vouchersAt(id).forEach(function(v){ if (!found[norm(v)]) found[norm(v)] = v; }); });
  return Object.keys(found).sort().map(function(k){ return found[k]; });
}
export function voucherPasses(id, voucher){ return vouchersAt(id).some(function(v){ return norm(v) === norm(voucher); }); }
// «vale Alimentação»; o que já se chama vale não leva outro
export function voucherSaid(v){ return /^vale\b/i.test(v) ? v : 'vale ' + v; }
/* o do Só onde passa o vale, na Preparação do Roteiro; '' sem ele, ou quando nenhuma loja o aceita mais */
export function routeVoucher(){ var kept = state.roteiro.vale; return kept ? voucherNames().filter(function(v){ return norm(v) === norm(kept); })[0] || '' : ''; }
