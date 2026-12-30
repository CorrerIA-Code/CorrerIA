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
var SOURCES = $('fontes').closest('.panel'), FOUND_SOURCE = null;
function searchSources(q){
  var ls = [].filter.call($('fontes').children, function(l){ return !l.hidden; }), topEdge = foldTxt(SOURCES.firstElementChild.textContent);
  var everyOne = !q || hasAll(topEdge, q), didFind = everyOne ? [] : ls.filter(function(l){ return hasAll(topEdge + ' ' + foldTxt(l.textContent), q); });
  ls.forEach(function(l){ l.classList.toggle('busca-fora', !everyOne && didFind.indexOf(l) < 0); });
  var so = didFind.length === 1 ? didFind[0] : null, someOne = didFind.length > 0;
  if (FOUND_SOURCE && FOUND_SOURCE.l !== so){ openSource(FOUND_SOURCE.l, FOUND_SOURCE.aberta); FOUND_SOURCE = null; }
  if (so && !FOUND_SOURCE){ FOUND_SOURCE = {l:so, aberta:!so.classList.contains('fechado')}; openSource(so, true); }
  if (SOURCES.classList.contains('buscando') !== someOne){ SOURCES.classList.toggle('buscando', someOne); appliesFolds(); }
  return everyOne || someOne;
}
export var CFG_Q = '';
export function setCFGQ(v) { return (CFG_Q = v); }
export function applySearchCfg(){
  var q = foldTxt(CFG_Q), na = ui.view === 'mais' && ui.maisTela === 'config', someOne = false;
  $('cfgBuscaX').hidden = !CFG_Q;
  var tabs = $('maisAbas').parentElement.classList.contains('abas-wrap') ? $('maisAbas').parentElement : $('maisAbas');
  if (na) tabs.hidden = !!q;
  // Procurando, a aba só tem a altura dos cartões achados, e a que não tem nenhum some
  CONFIG_TABS.forEach(function(x){
    var mp = $('mp-' + x), here = false;
    if (na) mp.hidden = q ? false : x !== ui.maisAba;
    mp.classList.toggle('achados', !!q);
    [].forEach.call(mp.querySelectorAll('section.panel'), function(sec){
      var ok = sec === SOURCES ? searchSources(q) : !q || hasAll(foldTxt(sec.textContent), q);
      sec.classList.toggle('busca-fora', !ok);
      if (ok && q && sec.offsetParent !== null) here = true;
    });
    if (na && q) mp.hidden = !here;
    someOne = someOne || here;
  });
  $('cfgBuscaNada').hidden = !na || !q || someOne;
}
$('cfgBuscaIn').addEventListener('input', function(){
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
$('cfgBuscaX').addEventListener('click', function(){ CFG_Q = ''; $('cfgBuscaIn').value = ''; if (ui.view === 'mais' && ui.maisTela === 'config') configTab(ui.maisAba); applySearchCfg(); });
