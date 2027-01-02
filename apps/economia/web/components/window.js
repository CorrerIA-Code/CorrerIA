/* As janelas: abrir, desenhar, fechar e perguntar se salva. */
import { openRefuel } from "../screens/refuel-form.js";
import { toast } from "../api/server.js";
import { $, NEW, arr, setEARLYTAP } from "../core/boot.js";
import { histScreen, goTo, inStores, inOffers, inFuel, inRestock, putEntry } from "../core/navigation.js";
import { CONFIG_TABS, D, state, setFilter, ui } from "../core/state.js";
import { saveUI } from "../core/theme.js";
import { norm } from "../helpers/format.js";
import { filterBrands, markBrokenPhoto } from "../screens/brands.js";
import { pathOf, screenMap } from "../screens/chat.js";
import { openEnc } from "../screens/flyers.js";
import { openItemDialog } from "../screens/item-window.js";
import { closePanels, panelOpen } from "../screens/list-photo.js";
import { bought, currentList, listsOn, inCurrentList, byBlocked } from "../screens/lists.js";
import { renderScreenOffers } from "../screens/offers.js";
import { openRepeat } from "../screens/restock-form.js";
import { iaOn } from "../screens/settings-options.js";
import { HOME_VOICE } from "../screens/speak.js";
import { openStore } from "../screens/stores.js";
import { haPath } from "../shared/home-assistant.js";
import { ofHome } from "../shared/house.js";
import { draw, html, keyed, nothing, chunks } from "../shared/lit.js";
import { cloneIcon } from "./icons.js";
import { BRANDS_DLG, goToItem, renderSide } from "./nav.js";
import { applySearchCfg } from "./search-box.js";

// ----- A janela da família (Backups, Versões anteriores), com uma entrada no histórico: o Voltar, o X, o Esc e o toque fora fecham -----
export var DLG = null, DLG_BACK = null;
export function setJNBACK(v) { return (DLG_BACK = v); }
function histDlg(){ try { return !!(history.state && history.state.janela); } catch { return false; } }
// Larga, a de adicionar ou de editar (o Novo item, a reposição, o Desconto fixo) vai até 1280 px no computador; os Backups e as Versões ficam com os
// 560 px
export function openDialog(tit, icOf, content, onClick, broad){
  if (DLG && DLG.aoFechar) DLG.aoFechar();
  DLG = {clique:onClick};
  document.querySelector('#window .window').classList.toggle('is-wide', !!broad);
  document.querySelector('#window .window').classList.remove('speak', 'purchase');  // O openSpeech põe de novo; E o openPurchase
  $('window-heading-txt').textContent = tit;
  draw(cloneIcon($(icOf) && $(icOf).querySelector('.h-ic')), $('window-ic'));
  dialogBody(content); $('window-body').scrollTop = 0;
  $('window').hidden = false; document.documentElement.classList.add('with-window');
  if (!histDlg()){ var j = DLG; putEntry(function(){ return {tela:histScreen() || undefined, janela:true}; }, function(){ return DLG === j; }); }
  // No computador, o foco vai para a janela (o Tab seguinte é o primeiro campo dela), não fica na tela de trás
  if (window.matchMedia && matchMedia('(hover: hover) and (pointer: fine)').matches){ var dlg = document.querySelector('#window .window'); if (dlg){ dlg.tabIndex = -1; dlg.focus({preventScroll:true}); } }
}
// O Tab preso na janela de cima e as setas nas escolhas (o keyboard-keys.js, o mesmo em todos os apps): o fold-all.js. Nas janelas também, numa
// linha no alto
if (window.dobrarTudo) window.dobrarTudo.observar(document, { janelas: [{ janela: '.window-body', topo: '.window-header', cabecas: '.window-field.foldable > [aria-expanded]' }] });
// Por um instante, as quatro abas das Configurações à vista, e o Abrir tudo e o Fechar tudo tocam em todos os cartões
document.addEventListener('dobrartudo-todas', function(e){
  if (e.detail.liga) CONFIG_TABS.forEach(function(x){ $('mp-' + x).hidden = false; });
  else applySearchCfg();
});
// O botão do meio do mouse (ou Ctrl + clique) numa linha da barra lateral abre a tela numa aba nova (o new-tab.js, o mesmo em todos os apps), pelo
// painel do Home Assistant (/app/<slug>/<caminho>), que passa o resto do endereço por mensagem (home-assistant/properties); a tela abre depois de os
// dados chegarem
if (window.abaNova) window.abaNova.ligar(document);
/* No site do CorrerIA com tudo guardado nele: o que depende do Home Assistant some das Configurações, e a IA e a fala dizem os passos daqui */
(function(){
  if (ofHome().ha) return;
  var steps = function(l){ return chunks(l.map(function(p){ return html`<li>${p}</li>`; })); }, c = ofHome();
  draw(steps(c.passosIa), document.querySelector('#ai-how-to ol'));
  draw(steps(c.passosFala), document.querySelector('#speech-how-to ol'));
  document.querySelector('[aria-labelledby="h-sens"]').hidden = true;
  $('alexa-how-to').hidden = true;
  $('h-ha').lastChild.textContent = 'Lista de tarefas';
  $('sync-incoming').setAttribute('aria-label', 'Lista de tarefas');
  $('syncDesc').textContent = 'O que entrar na lista escolhida aparece aqui. O que você marcar lá conta como Comprei hoje.';
})();
window.appsDoSite.ligar(document); // No site do CorrerIA, o nome do app no alto abre a lista de apps
// Sem o ícone, a linha de baixo, a letra menor (o no-clipping.js, o mesmo em todos os apps)
if (window.semCorte) window.semCorte.observar(document, { botoes: '.seg > button, .btn, .ghost.big, .i-actions > .ic-btn, .pick, .chip' });
if (window.parent !== window && !NEW) {
  var openPath = function(p){
    if (!state || !D){ setTimeout(function(){ openPath(p); }, 300); return; }  // Sem limite (com o sinal ruim, os dados demoram)
    var m = /^\/ofertas\/(.+)$/.exec(p);
    if (m){ var id = m[1]; try { id = decodeURIComponent(id); } catch {} ui.aba = id; saveUI(); setFilter('todas'); goTo('ofertas'); renderScreenOffers(); }
    else if (/^\/item\/./.test(p)){  // O Procurar do CorrerIA, pelo nome do item
      var name = p.slice(6); try { name = decodeURIComponent(name); } catch {}
      var it = state.lista.filter(function(x){ return norm(x.produto) === norm(name); })[0];
      if (!it) toast('Este item não está mais na lista.');
      else {
        if (!inCurrentList(it) || bought(it, currentList())){  // na lista em que falta comprar; senão, na primeira dele
          var ls = arr(it.listas);
          ui.listaAtual = ls.filter(function(l){ return !bought(it, l); })[0] || ls[0] || ''; saveUI(); renderSide();
        }
        goToItem(norm(it.produto));
      }
    }
    else if (p.indexOf('/ir/') === 0) window.abreCaminho.ir(pathOf(p.slice(4)), screenMap());  // O Abrir da Conversa do CorrerIA
    else if (/^\/(agora|roteiro|ofertas|mais)$/.test(p)) goTo(p === '/agora' ? 'lista' : p.slice(1));
    // O toque no aviso das lojas e dos benefícios abre Mais › Lojas
    else if (/^\/(mais\/(lojas|reposicao|combustivel|config|sobre|graficos|relatorio)|graficos|relatorio)$/.test(p)) goTo('mais', p.replace(/^\/(mais\/)?/, ''));
    // /novo/<tipo> (o Adicionar do CorrerIA, sem o endereço da tela): o app de sempre, com o cadastro aberto. O item, também vindo da
    // Reposição (o addNow lá abre a reposição); A janela Novo item, depois de o Voltar da tela de Mais (o markScreen) e o da janela
    // que fechou chegarem (senão, o popstate deles fecharia esta)
    else if (p === '/novo/item'){ goTo('lista'); whenQuiet(function(){ openAdd(); }); }
    else if (p === '/novo/reposicao'){ goTo('mais', 'reposicao'); openRepeat(null); }
  };
  haPath(function(p){ if (p) openPath(p); });
}
if (window.tecladoComputador) window.tecladoComputador({raiz:function(){ return document; }, janelas:'#window .window, #leave-window .leave-box, #chat', grupos:'.seg, .pick-row, .chips, .stores-tabs, .restock-dur, [role=radiogroup], [role=group]',
  principal:'button.btn',
  adicionar:addNow});
// F2 e o /novo/item: o Agora, com o foco no campo do produto novo
$('tabAdd').addEventListener('click', function(){ addNow(); });
export function addNow(){
  if (!state){ setEARLYTAP($('tabAdd')); return; }  // O F2 de antes de os dados chegarem
  if (inRestock()){ openRepeat(null); return; }
  if (inStores()){ openStore(); return; }
  if (inFuel()){ openRefuel(); return; }
  if (inOffers() && iaOn()){ openEnc(); return; }
  openAdd();
}
/* A janela Novo item, como a do ResolvIA, sobre a tela onde a pessoa está. Abre na lista que o Agora mostra; a Lista da janela troca. */
export function openAdd(noFocus){
  if (DLG && DLG.add) return;
  if (listsOn() && !state.listas.length){ toast(byBlocked()); return; }
  openItemDialog();
  if (!noFocus) $('new-item').focus({preventScroll:true});
}
// o keyed: a mesma janela só se atualiza; outra, mesmo aberta por cima dela, nasce de novo
export function dialogBody(content){ if (DLG) draw(keyed(DLG, content), $('window-body')); }
export function closeDialog(viaGoBack){
  if (!DLG) return;
  var after = DLG.aoFechar; DLG = null; var didRemove = after ? after() === true : false;  // true: o aoFechar já cuidou do histórico
  $('window').hidden = true; draw(nothing, $('window-body')); document.documentElement.classList.remove('with-window');
  if (!viaGoBack && !didRemove && histDlg()){ DLG_BACK = true; try { history.back(); } catch { DLG_BACK = null; } }
  $('leave-window').hidden = true;
}
/* A janela com Salvar guarda a foto dos campos ao abrir (JN.foto, JN.salvar); mudou, o X, o Cancelar, o fundo, o Esc e o Voltar perguntam «Salvar as
   mudanças?», sem entrada no histórico. No Voltar, o app volta para a entrada da janela com o history.forward (DLG_SKIP); o Voltar com a pergunta
   aberta fecha a janela sem salvar. */
var DLG_SKIP = 0, DLG_AFTER = null;
// Depois dos history.back a caminho (60 ms sem popstate), ou logo, se nenhum
function whenQuiet(fn){
  var done = false, t = 0;
  var goes = function(){ if (done) return; clearTimeout(t); t = setTimeout(function(){ done = true; window.removeEventListener('popstate', goes); fn(); }, 60); };
  window.addEventListener('popstate', goes); goes();
}
// Abrir outra janela só depois de a entrada desta sair do histórico (o history.back dela chega no popstate)
export function afterWindow(fn){ DLG_AFTER = fn; setTimeout(function(){ if (DLG_AFTER === fn && !DLG_BACK){ DLG_AFTER = null; fn(); } }, 0); }
export function photoJn(){
  if (DLG && DLG.fotoDe) return DLG.fotoDe();  // O Novo item conta só o Item, o Onde comprar e a Lista
  return JSON.stringify([].map.call($('window-body').querySelectorAll('input, textarea, select, [data-sujo]'), function(x){ return x.dataset && x.dataset.sujo != null ? x.dataset.sujo : x.type === 'checkbox' || x.type === 'radio' ? x.checked : x.value; }));  // E as linhas da Nova reposição
}
function dlgChanged(){ return !!(DLG && DLG.foto && photoJn() !== DLG.foto); }
export function leaveOpen(){ return !$('leave-window').hidden; }
export function asksClose(){ if (dlgChanged()){ $('leave-window').hidden = false; return; } closeDialog(); }
$('leave-window').addEventListener('click', function(e){ if (e.target === this) this.hidden = true; });
$('leave-discard-button').addEventListener('click', function(){ $('leave-window').hidden = true; if (DLG) DLG.foto = null; closeDialog(); });
// A foto põe a entrada dela no toque que a abriu, por cima do que estiver aberto (a tela, a janela), e o Voltar fecha só ela
function histPhoto(){ try { return !!(history.state && history.state.fotoLb); } catch { return false; } }
function openPhoto(){ return !$('photo-lb').hidden; }
export function openPhotoLb(src, tit, sub){
  if (!src) return;
  $('photo-lb-heading').textContent = tit || 'Foto';
  $('photo-lb-sub').textContent = sub || ''; $('photo-lb-sub').hidden = !sub;  // O preço da última compra
  $('photo-lb-img').src = src;
  $('photo-lb-img').alt = tit || '';
  $('photo-lb').hidden = false;
  if (!histPhoto()) putEntry(function(){ return Object.assign({}, history.state || {}, {fotoLb:true}); }, function(){ return openPhoto() && !histPhoto(); });
}
function closePhotoLb(){
  $('photo-lb').hidden = true; $('photo-lb-img').src = '';
  if (histPhoto()){ try { history.back(); } catch { /* sem histórico */ } }  // pelo Voltar, a entrada já saiu
}
window.addEventListener('popstate', function(){ if (openPhoto() && !histPhoto()) closePhotoLb(); });
$('photo-lb-x').addEventListener('click', closePhotoLb);
$('photo-lb').addEventListener('click', function(e){ if (e.target === this) closePhotoLb(); });
$('window-body').addEventListener('error', function(e){
  var im = e.target;
  if (im && im.classList && im.classList.contains('brand-photo')) markBrokenPhoto(im);
}, true);
$('window-body').addEventListener('input', function(e){
  if (e.target && e.target.id === 'brand-search-in' && BRANDS_DLG){
    BRANDS_DLG.q = e.target.value;
    filterBrands();
  }
});
$('leave-save-button').addEventListener('click', function(){ $('leave-window').hidden = true; if (DLG && DLG.salvar) DLG.salvar(); });
$('window-x').addEventListener('click', function(){ asksClose(); });
$('window').addEventListener('click', function(e){
  if (e.target === this){ asksClose(); return; }
  if (DLG && DLG.clique) DLG.clique(e);
});
document.addEventListener('keydown', function(e){
  if (e.key === 'Escape' && openPhoto()){ e.preventDefault(); closePhotoLb(); return; }
  if (e.key === 'Escape' && leaveOpen()){ e.preventDefault(); $('leave-window').hidden = true; return; }
  if (e.key === 'Escape' && DLG){ e.preventDefault(); asksClose(); }
});
window.addEventListener('popstate', function(){
  if (DLG_SKIP){ DLG_SKIP--; return; }
  if (DLG_BACK){ DLG_BACK = null; if (DLG_AFTER){ var f = DLG_AFTER; DLG_AFTER = null; f(); } return; }
  // Com a pergunta aberta, o Voltar fecha a janela sem salvar
  if (DLG && !histDlg() && leaveOpen()){ $('leave-window').hidden = true; DLG.foto = null; closeDialog(true); return; }
  // No Novo item, com uma caixa aberta (Colar mensagem, Histórico, Código de barras, fotos), o Voltar fecha só ela
  if (DLG && DLG.add && !histDlg() && panelOpen() && !HOME_VOICE){
    closePanels();
    DLG_SKIP++;
    try { history.forward(); } catch { DLG_SKIP--; }
    return;
  }
  if (DLG && !histDlg() && dlgChanged()){
    $('leave-window').hidden = false;
    DLG_SKIP++;
    try { history.forward(); } catch { DLG_SKIP--; }
    return;
  }
  if (DLG && !histDlg()) closeDialog(true);
});
