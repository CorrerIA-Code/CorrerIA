/* Configurações › Aparência. */
import { pintaPrazo } from "../components/custom-field.js";
import { IC_PICK, IC_TAG, icPick } from "../components/icons.js";
import { $, esc } from "../core/boot.js";
import { gravaCor } from "../core/navigation.js";
import { D, DIAS, INTERESSES, NUNCA, PETS, RESTR, ROTULO_TAG, cap, descrevePets, estado, petsTotal, ui } from "../core/state.js";
import { aplicaCor, aplicaTema, corAtual, corDiaOn, salvarUI, setDiaDaCor } from "../core/theme.js";
import { PALETA, numeroDoDia } from "../shared/palette.js";
import { pintaIA } from "./ai-settings.js";
import { pintaSyncUI } from "./home-assistant-lists.js";
import { pintaCepCasa } from "./settings-house.js";
import { pintaAjustes, pintaOpComb, pintaOpLojas } from "./settings-options.js";

// ===== Perfil =====
export function picks(el, itens, sel){
  $(el).setAttribute('data-sc-grade', '');  // As colunas são as do CSS da .picks
  $(el).innerHTML = itens.map(function(x){ return '<button type="button" class="pick" data-v="' + x.id + '" aria-pressed="' + (sel.indexOf(x.id) >= 0) + '">'
    + icPick(x.ic) + '<span>' + esc(x.nome) + '</span></button>'; }).join('');
}
// "Avisar no celular" fica de fora da tela enquanto o aviso não existe (cotidiano.avisar continua guardado na config)
export function pintaPerfil(){
  if (typeof pintaOpComb === 'function') pintaOpComb();
  if (typeof pintaOpLojas === 'function') pintaOpLojas();
  var p = estado.perfil, r = estado.cotidiano;
  if (estado.cep && document.activeElement !== $('cep')) $('cep').value = estado.cep;
  pintaCepCasa();
  pintaPrazo('raio');
  // a auditoria UX de 9/12: os tipos de loja em botões com a borda, de 50 px, como os outros grupos do Perfil (eram as caixinhas do navegador); a
  // escolha vale no Salvar do Onde
  picks('catsCfg', D.categorias.map(function(c){ return {id:c.id, nome:c.nome, ic:IC_PICK[c.id]}; }), estado.categorias);
  // Os Postos de combustível, junto dos tipos de loja (não entram na busca das lojas)
  $('catsCfg').insertAdjacentHTML('beforeend', '<button type="button" class="pick" data-v="postos" aria-pressed="' + (estado.postos !== false) + '">' + icPick(IC_PICK.comb) + '<span>Postos de combustível</span></button>');
  $('onlineOpcoes').hidden = estado.categorias.indexOf('online') < 0;  // Em Configurações › Casa › Onde
  var semPostos = estado.postos === false;
  $('menu-combustivel').parentNode.hidden = semPostos; $('opCombSec').hidden = semPostos; $('sensGas').hidden = semPostos;
  $('pAdultos').value = p.adultos; $('pCriancas').value = p.criancas; $('pBebes').value = p.bebes;
  PETS.forEach(function(x){ $(x.campo).value = p.pets[x.id]; });
  var tot = petsTotal(), so = p.pets.cachorro && !p.pets.gato ? ' para cães' : p.pets.gato && !p.pets.cachorro ? ' para gatos' : '';
  $('casaHint').textContent = (p.criancas + p.bebes === 0 ? 'Sem crianças: produtos de bebê ficam escondidos. ' : 'Com crianças: produtos infantis aparecem. ')
    + (tot ? 'Com ' + descrevePets(p.pets) + ': aparecem ração, areia e cuidados' + so + '.' : 'Sem pets: ração e itens de pet ficam escondidos.');
  picks('pRestr', RESTR.map(function(r){ return {id:r.id, nome:r.nome, ic:IC_TAG[r.id]}; }), p.restricoes);
  picks('pInt', INTERESSES.map(function(t){ return {id:t, nome:cap(ROTULO_TAG[t]), ic:IC_TAG[t]}; }), p.interesses);
  picks('pNunca', NUNCA.map(function(t){ return {id:t, nome:cap(ROTULO_TAG[t]), ic:IC_TAG[t]}; }), p.nunca);
  $('pNuncaProd').innerHTML = p.nunca_produtos.map(function(t){ return '<button type="button" class="nunca-t" data-termo="' + esc(t) + '" aria-label="Voltar a mostrar ' + esc(t) + '"><span>' + esc(t) + '</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button>'; }).join('');
  picks('dMercado', DIAS.map(function(d){ return {id:d.id, nome:d.n}; }), r.mercado);
  picks('dFarmacia', DIAS.map(function(d){ return {id:d.id, nome:d.n}; }), r.farmacia);
  pintaPrazo('estoque');
  pintaTema(); pintaCores(); pintaSyncUI(); pintaIA(); pintaAjustes();
}
var TAG_SW = 'M8 0h20a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H8L0 13V7z', FURO_SW = 'M9.7 10a2.7 2.7 0 1 0-5.4 0a2.7 2.7 0 1 0 5.4 0z';
export function pintaCores(){
  var atual = corAtual();  // com a Cor do dia, a do dia fica marcada
  $('corDia').checked = corDiaOn();
  $('cores').innerHTML = PALETA.map(function(c){
    var sel = c.id === atual;
    return '<button type="button" class="tsw" role="radio" aria-checked="' + sel + '" style="--a:' + c.fill + '" data-v="' + c.id + '">'
      + '<svg viewBox="-5 -5 40 30" aria-hidden="true"><path class="sw-ring" d="' + TAG_SW + '"/><path class="sw-gap" d="' + TAG_SW + '"/><path class="sw-fill" d="' + TAG_SW + FURO_SW + '"/><path class="sw-check" d="m14.6 10.3 3.2 3.2 6.5-6.9"/></svg>'
      + '<span>' + c.nome + '</span></button>';
  }).join('');
}
$('cores').addEventListener('click', function(e){
  var b = e.target.closest('button[data-v]'); if (!b) return;
  // escolher uma cor desliga a Cor do dia; vale para a casa toda
  ui.cor = estado.cor = b.dataset.v; ui.corDia = estado.cor_dia = false; salvarUI(); aplicaCor(ui.cor); pintaCores(); gravaCor('Cor do app: ' + b.textContent.trim());
});
$('corDia').addEventListener('change', function(){
  ui.corDia = estado.cor_dia = this.checked; setDiaDaCor(numeroDoDia()); salvarUI(); aplicaCor(corAtual()); pintaCores();  // desligada: a última cor escolhida
  gravaCor(this.checked ? 'Cor do dia ligada' : 'Cor do dia desligada');
});
function pintaTema(){
  var atual = ui.tema || 'auto';
  var ic = {auto:'<rect x="6" y="2.5" width="12" height="19" rx="2.5"/><path d="M11 18.5h2"/>',
    claro:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    escuro:'<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>'};
  $('tema').innerHTML = [['auto', 'Sistema'], ['claro', 'Claro'], ['escuro', 'Escuro']].map(function(t){
    return '<button type="button" role="radio" data-v="' + t[0] + '" aria-checked="' + (atual === t[0]) + '"><svg viewBox="0 0 24 24" aria-hidden="true">' + ic[t[0]] + '</svg><span>' + t[1] + '</span></button>';
  }).join('');
}
$('tema').addEventListener('click', function(e){
  var b = e.target.closest('button'); if (!b) return;
  ui.tema = b.dataset.v; salvarUI(); aplicaTema(ui.tema); pintaTema();
});
