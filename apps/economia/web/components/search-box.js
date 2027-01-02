/* O campo de busca e a busca dentro das Configurações. */
import { $ } from "../core/boot.js";
import { configTab } from "../core/navigation.js";
import { CONFIG_TABS, ui } from "../core/state.js";
import { foldTxt, hasAll } from "../screens/ai-memory.js";
import { loadsBackups } from "../screens/backups.js";
import { openSource, loadsShopee } from "../screens/integrations.js";
import { loadsRepeatSources } from "../screens/restock.js";
import { loadsDirect } from "../screens/settings-options.js";
import { USAGE, loadsUsage } from "./ai-usage.js";
import { appliesFolds } from "./folds.js";

// Procurando um serviço do Mais fontes de preço, o cartão aparece aberto só com as linhas achadas; a que for a única, aberta também. Ao limpar, tudo
// volta a como estava
var SOURCES = ['sources', 'map-sources'].map(function(id){ return $(id).closest('.panel'); }), FOUND_SOURCE = null;
function searchSources(card, q){
  var ls = [].filter.call(card.querySelector('.sources').children, function(l){ return !l.hidden; }), topEdge = foldTxt(card.firstElementChild.textContent);
  var everyOne = !q || hasAll(topEdge, q), didFind = everyOne ? [] : ls.filter(function(l){ return hasAll(topEdge + ' ' + foldTxt(l.textContent), q); });
  ls.forEach(function(l){ l.classList.toggle('search-outside', !everyOne && didFind.indexOf(l) < 0); });
  var so = didFind.length === 1 ? didFind[0] : null, someOne = didFind.length > 0;
  if (FOUND_SOURCE && FOUND_SOURCE.l !== so && card.contains(FOUND_SOURCE.l)){ openSource(FOUND_SOURCE.l, FOUND_SOURCE.aberta); FOUND_SOURCE = null; }
  if (so && !FOUND_SOURCE){ FOUND_SOURCE = {l:so, aberta:!so.classList.contains('is-closed')}; openSource(so, true); }
  if (card.classList.contains('searching') !== someOne){ card.classList.toggle('searching', someOne); appliesFolds(); }
  return everyOne || someOne;
}
export var CFG_Q = '';
export function setCFGQ(v) { return (CFG_Q = v); }
export function applySearchCfg(){
  var q = foldTxt(CFG_Q), na = ui.view === 'mais' && ui.maisTela === 'config', someOne = false;
  $('cfg-search-x').hidden = !CFG_Q;
  var tabs = $('more-tabs').parentElement.classList.contains('tab-row-wrap') ? $('more-tabs').parentElement : $('more-tabs');
  if (na) tabs.hidden = !!q;
  // Procurando, a aba só tem a altura dos cartões achados, e a que não tem nenhum some
  CONFIG_TABS.forEach(function(x){
    var mp = $('mp-' + x), here = false;
    if (na) mp.hidden = q ? false : x !== ui.maisAba;
    mp.classList.toggle('findings', !!q);
    [].forEach.call(mp.querySelectorAll('section.panel'), function(sec){
      var ok = SOURCES.indexOf(sec) >= 0 ? searchSources(sec, q) : !q || hasAll(foldTxt(sec.textContent), q);
      sec.classList.toggle('search-outside', !ok);
      if (ok && q && sec.offsetParent !== null) here = true;
    });
    if (na && q) mp.hidden = !here;
    someOne = someOne || here;
  });
  $('cfg-search-nothing').hidden = !na || !q || someOne;
}
$('cfg-search-in').addEventListener('input', function(){
  var before = !!foldTxt(CFG_Q);
  CFG_Q = this.value;
  if (!before && foldTxt(CFG_Q)){  // procurando: os cartões que se carregam numa aba também
    if (USAGE) loadsUsage();
    loadsBackups();
    if (typeof loadsShopee === 'function') loadsShopee();
    if (typeof loadsDirect === 'function') loadsDirect();
    if (typeof loadsRepeatSources === 'function') loadsRepeatSources();
  }
  applySearchCfg();
});
$('cfg-search-x').addEventListener('click', function(){ CFG_Q = ''; $('cfg-search-in').value = ''; if (ui.view === 'mais' && ui.maisTela === 'config') configTab(ui.maisAba); applySearchCfg(); });
