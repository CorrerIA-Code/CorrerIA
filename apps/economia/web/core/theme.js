/* O tema (claro, escuro, automático) e a cor do app. */
function salvarUI(){ gravarLocal(KEY_UI, ui); }
// tema: Sistema segue o aparelho; Claro e Escuro fixam
function aplicaTema(t){
  var r = document.documentElement;
  if (t === 'claro') r.setAttribute('data-theme', 'light');
  else if (t === 'escuro') r.setAttribute('data-theme', 'dark');
  else if (t === 'auto') r.removeAttribute('data-theme');
}
aplicaTema(ui.tema || 'auto');  // o tema vale só no aparelho e começa em Sistema
// nomes de antes: os da paleta da família; uma cor que não está nela vira a mais próxima (Magenta é Rosa)
var CORES_VELHAS = {amarelo:'ouro', roxo:'lilas', magenta:'rosa', cinza:'grafite'};
function corDaPaleta(c){ c = CORES_VELHAS[c] || c; return PALETA.some(function(x){ return x.id === c; }) ? c : ''; }
function aplicaCor(c){ document.documentElement.setAttribute('data-cor', corDaPaleta(c) || 'verde'); }
function corCss(nome){ return getComputedStyle(document.documentElement).getPropertyValue(nome).trim(); }
function corDiaOn(){ return ui.corDia !== false; }
function corAtual(){ return corDiaOn() ? corDoDia() : (corDaPaleta(ui.cor) || 'verde'); }
aplicaCor(corAtual());
// passou da meia-noite com o app aberto: a cor do dia novo, sem recarregar
var diaDaCor = numeroDoDia();
function confereCorDoDia(){
  if (!corDiaOn() || numeroDoDia() === diaDaCor) return;
  diaDaCor = numeroDoDia(); aplicaCor(corAtual()); if ($('cores')) pintaCores();
}
setInterval(confereCorDoDia, 60000);
window.addEventListener('focus', confereCorDoDia);
document.addEventListener('visibilitychange', function(){ if (!document.hidden) confereCorDoDia(); });
