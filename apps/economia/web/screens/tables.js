/* Configurações › Dados › Tabelas: o que muda por decisão de fora e vem sozinho (o official_tables.py), com o Atualizar agora. */
import flyers from "../../app/tables/flyer-sites.json";
import stores from "../../app/tables/stores.json";
import { recarrega } from "../api/search.js";
import { erroMsg, toast } from "../api/server.js";
import { svgT } from "../components/title-icons.js";
import { $, arr } from "../core/boot.js";
import { MODO } from "../core/state.js";
import { dataAno } from "../helpers/format.js";
import { clearBusy, desenhar, html, markBusy } from "../shared/lit.js";
import { pedeGenericos } from "./settings-extras.js";

var EXAMPLE = [{nome:'ICMS dos remédios por estado', conferida:'2026-12-29', fonte:'https://www.gov.br/anvisa/pt-br/assuntos/medicamentos/cmed/precos'},
  {nome:'Lista da Farmácia Popular', conferida:'2026-10-16', fonte:'https://www.gov.br/saude/pt-br/composicao/sectics/farmacia-popular'},
  {nome:'Alimentos das alergias', conferida:'2026-12-29', fonte:'https://www.gov.br/anvisa/pt-br/centraisdeconteudo/publicacoes/alimentos/perguntas-e-respostas-arquivos/rotulagem-de-alergenicos.pdf'},
  {nome:'Limites do Google', conferida:'2026-12-29', fonte:'https://developers.google.com/maps/billing-and-pricing/pricing'},
  {nome:'Lojas da internet', conferida:stores.updated, fonte:stores.source},
  {nome:'Sites de folhetos', conferida:flyers.updated, fonte:flyers.source},
  {nome:'Limites do TomTom', conferida:'2026-12-29', fonte:'https://docs.tomtom.com/pricing'}];

export function renderTables(tables){
  desenhar(html`${arr(tables || EXAMPLE).map(function(t){
    return html`<li><div class="ot"><b>${svgT('sheet')}${t.nome}</b><span>Conferida em ${dataAno(t.conferida)}. <a class="site" href=${t.fonte} target="_blank" rel="noopener noreferrer" aria-label=${'Ver a fonte: ' + t.nome}>Ver a fonte</a></span></div></li>`;
  })}`, $('tablesList'));
}
$('tablesRefresh').addEventListener('click', function(){
  if (MODO !== 'addon'){ toast('No Home Assistant, este botão busca as tabelas na hora.'); return; }
  var button = this;
  markBusy(button, html`${button.querySelector('svg').cloneNode(true)}Buscando…`);
  fetch('api/tabelas', {method:'POST'}).then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || ''); return j; }); }).then(function(j){
    renderTables(j.tables);
    toast(j.failed ? 'Não consegui buscar agora. Continua valendo a tabela que está aqui.' : j.changed.length ? 'Tabela nova: ' + j.changed.join(', ') : 'As tabelas já estão em dia');
    if (j.changed.length){ recarrega(null, true); pedeGenericos(true); }
  }).catch(function(err){ toast(erroMsg(err)); }).then(function(){ clearBusy(button); });
});
