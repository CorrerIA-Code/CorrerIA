/* Configurações › Dados › Tabelas: o que muda por decisão de fora e vem sozinho (o official_tables.py), com o Atualizar agora. */
import * as allergens from "../../app/tables/allergens.json";
import flyers from "../../app/tables/flyer-sites.json";
import * as limits from "../../app/tables/google-limits.json";
import * as icms from "../../app/tables/medicine-icms.json";
import * as pharmacy from "../../app/tables/popular-pharmacy.json";
import * as storeErrors from "../../app/tables/service-errors.json";
import stores from "../../app/tables/stores.json";
import * as suggestedNames from "../../app/tables/suggested-names.json";
import { reloads } from "../api/search.js";
import { errorMsg, toast } from "../api/server.js";
import { svgT } from "../components/title-icons.js";
import { $, arr } from "../core/boot.js";
import { MODE } from "../core/state.js";
import { yearDate } from "../helpers/format.js";
import { clearBusy, draw, html, markBusy } from "../shared/lit.js";
import { asksGenerics } from "./settings-extras.js";

// Na página solta, os dias e as fontes de verdade. O «* as» leva para a tela só o que se usa de cada tabela, sem as listas
var PLACES = limits.data.servicos.lojas_perto, TOMTOM = limits.data.servicos.tomtom_rotas;
var EXAMPLE = [{nome:'ICMS dos remédios por estado', conferida:icms.updated, fonte:icms.source},
  {nome:'Lista da Farmácia Popular', conferida:pharmacy.updated, fonte:pharmacy.source},
  {nome:'Alimentos das alergias', conferida:allergens.updated, fonte:allergens.source},
  {nome:'Limites do Google', conferida:PLACES.lido, fonte:PLACES.fonte},
  {nome:'Lojas da internet', conferida:stores.updated, fonte:stores.source},
  {nome:'Sites de folhetos', conferida:flyers.updated, fonte:flyers.source},
  {nome:'Clubes das lojas', conferida:suggestedNames.updated, fonte:suggestedNames.source},
  {nome:'Códigos de erro das lojas', conferida:storeErrors.updated, fonte:'https://github.com/CorrerIA-Code/.github/blob/main/tables/' + storeErrors.name + '.json'},
  {nome:'Limites do TomTom', conferida:TOMTOM.lido, fonte:TOMTOM.fonte}];

// uma linha para todas, que abre no toque; a que não veio aparece dita, com a de antes valendo
export function tablesLine(all){
  var bad = all.filter(function(t){ return t.falhou; }), n = all.length;
  return !bad.length ? n === 1 ? 'A tabela está em dia' : 'As ' + n + ' estão em dia' : (bad.length === 1 ? bad[0].nome + ' não veio' : bad.length + ' de ' + n + ' não vieram') + ': continua valendo a de antes';
}
export function renderTables(tables){
  var all = arr(tables || EXAMPLE);
  $('tables-line').textContent = tablesLine(all); $('tables-line').classList.toggle('error', all.some(function(t){ return t.falhou; }));
  draw(html`${all.map(function(t){
    return html`<li><div class="ot"><b>${svgT('sheet')}${t.nome}</b><span>${t.falhou ? 'Não veio na última vez. ' : ''}Conferida em ${yearDate(t.conferida)}. <a class="site" href=${t.fonte} target="_blank" rel="noopener noreferrer" aria-label=${'Ver a fonte: ' + t.nome}>Ver a fonte</a></span></div></li>`;
  })}`, $('tablesList'));
}
// O que mudou e quantas não vieram: uma que falha não esconde as outras
function tablesTxt(j){
  var news = j.changed.length ? 'Tabela nova: ' + j.changed.join(', ') : '', n = j.failed;
  if (!n) return news || 'As tabelas já estão em dia';
  if (!news && n === j.de) return 'Não consegui buscar agora. Continuam valendo as tabelas que estão aqui.';
  return (news ? news + '. ' : '') + (n === 1 ? 'Uma não veio: continua valendo a que está aqui' : n + ' não vieram: continuam valendo as que estão aqui');
}
$('tablesRefresh').addEventListener('click', function(){
  if (MODE !== 'addon'){ toast('No Home Assistant, este botão busca as tabelas na hora.'); return; }
  var button = this;
  markBusy(button, html`${button.querySelector('svg').cloneNode(true)}Buscando…`);
  fetch('api/tabelas', {method:'POST'}).then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || ''); return j; }); }).then(function(j){
    renderTables(j.tables);
    toast(tablesTxt(j));
    if (j.changed.length){ reloads(null, true); asksGenerics(true); }
  }).catch(function(err){ toast(errorMsg(err)); }).then(function(){ clearBusy(button); });
});
