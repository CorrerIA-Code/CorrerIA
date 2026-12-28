/* O campo de busca e a busca dentro das Configurações. */
import { $ } from "../core/boot.js";
import { abaConfig } from "../core/navigation.js";
import { CONFIG_ABAS, ui } from "../core/state.js";
import { dobraTxt, temTudo } from "../screens/ai-memory.js";
import { carregaBackups } from "../screens/backups.js";
import { abreFonte, carregaShopee } from "../screens/integrations.js";
import { carregaRepFontes } from "../screens/restock.js";
import { carregaDiretas } from "../screens/settings-options.js";
import { USO, carregaUso } from "./ai-usage.js";
import { aplicaDobras } from "./folds.js";

// Procurando um serviço do Mais fontes de preço, o cartão aparece aberto só com as linhas achadas; a que for a única, aberta também. Ao limpar, tudo
// volta a como estava
var FONTES = $('fontes').closest('.panel'), FONTE_ACHADA = null;
function buscaFontes(q){
  var ls = [].filter.call($('fontes').children, function(l){ return !l.hidden; }), alto = dobraTxt(FONTES.firstElementChild.textContent);
  var todas = !q || temTudo(alto, q), achou = todas ? [] : ls.filter(function(l){ return temTudo(alto + ' ' + dobraTxt(l.textContent), q); });
  ls.forEach(function(l){ l.classList.toggle('busca-fora', !todas && achou.indexOf(l) < 0); });
  var so = achou.length === 1 ? achou[0] : null, algum = achou.length > 0;
  if (FONTE_ACHADA && FONTE_ACHADA.l !== so){ abreFonte(FONTE_ACHADA.l, FONTE_ACHADA.aberta); FONTE_ACHADA = null; }
  if (so && !FONTE_ACHADA){ FONTE_ACHADA = {l:so, aberta:!so.classList.contains('fechado')}; abreFonte(so, true); }
  if (FONTES.classList.contains('buscando') !== algum){ FONTES.classList.toggle('buscando', algum); aplicaDobras(); }
  return todas || algum;
}
export var CFG_Q = '';
export function setCFG_Q(v) { return (CFG_Q = v); }
export function aplicaBuscaCfg(){
  var q = dobraTxt(CFG_Q), na = ui.view === 'mais' && ui.maisTela === 'config', algum = false;
  $('cfgBuscaX').hidden = !CFG_Q;
  var abas = $('maisAbas').parentElement.classList.contains('abas-wrap') ? $('maisAbas').parentElement : $('maisAbas');
  if (na) abas.hidden = !!q;
  // Procurando, a aba só tem a altura dos cartões achados, e a que não tem nenhum some
  CONFIG_ABAS.forEach(function(x){
    var mp = $('mp-' + x), aqui = false;
    if (na) mp.hidden = q ? false : x !== ui.maisAba;
    mp.classList.toggle('achados', !!q);
    [].forEach.call(mp.querySelectorAll('section.panel'), function(sec){
      var ok = sec === FONTES ? buscaFontes(q) : !q || temTudo(dobraTxt(sec.textContent), q);
      sec.classList.toggle('busca-fora', !ok);
      if (ok && q && sec.offsetParent !== null) aqui = true;
    });
    if (na && q) mp.hidden = !aqui;
    algum = algum || aqui;
  });
  $('cfgBuscaNada').hidden = !na || !q || algum;
}
$('cfgBuscaIn').addEventListener('input', function(){
  var antes = !!dobraTxt(CFG_Q);
  CFG_Q = this.value;
  if (!antes && dobraTxt(CFG_Q)){  // procurando: os cartões que se carregam numa aba também
    if (USO) carregaUso();
    carregaBackups();
    if (typeof carregaShopee === 'function') carregaShopee();
    if (typeof carregaDiretas === 'function') carregaDiretas();
    if (typeof carregaRepFontes === 'function') carregaRepFontes();
  }
  aplicaBuscaCfg();
});
$('cfgBuscaX').addEventListener('click', function(){ CFG_Q = ''; $('cfgBuscaIn').value = ''; if (ui.view === 'mais' && ui.maisTela === 'config') abaConfig(ui.maisAba); aplicaBuscaCfg(); });
