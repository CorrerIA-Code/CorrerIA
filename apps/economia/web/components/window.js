/* As janelas: abrir, desenhar, fechar e perguntar se salva. */
import { toast } from "../api/server.js";
import { $, NOVO, arr, setTOQUE_CEDO } from "../core/boot.js";
import { histTela, irPara, naLojas, naOfertas, naReposicao, poeEntrada } from "../core/navigation.js";
import { CONFIG_ABAS, D, estado, setFiltro, ui } from "../core/state.js";
import { salvarUI } from "../core/theme.js";
import { norm } from "../helpers/format.js";
import { filtraMarcas, markBrokenPhoto } from "../screens/brands.js";
import { caminhoDe, mapaTelas } from "../screens/chat.js";
import { abreEnc } from "../screens/flyers.js";
import { abreItemJn } from "../screens/item-window.js";
import { fechaPaineis, painelAberto } from "../screens/list-photo.js";
import { comprado, listaAtual, listasOn, naListaAtual, porBloqueado } from "../screens/lists.js";
import { pintaOfertasTela } from "../screens/offers.js";
import { abreRep } from "../screens/restock-form.js";
import { iaOn } from "../screens/settings-options.js";
import { VOZ_CASA } from "../screens/speak.js";
import { abreLoja } from "../screens/stores.js";
import { caminhoDoHA } from "../shared/home-assistant.js";
import { daCasa } from "../shared/house.js";
import { desenhar, html, keyed, nothing, pedacos } from "../shared/lit.js";
import { cloneIcon } from "./icons.js";
import { MARCAS_JN, irAoItem, pintaLado } from "./nav.js";
import { aplicaBuscaCfg } from "./search-box.js";

// ----- A janela da família (Backups, Versões anteriores), com uma entrada no histórico: o Voltar, o X, o Esc e o toque fora fecham -----
export var JN = null, JN_VOLTA = null;
export function setJN_VOLTA(v) { return (JN_VOLTA = v); }
function histJn(){ try { return !!(history.state && history.state.janela); } catch { return false; } }
// Larga, a de adicionar ou de editar (o Novo item, a reposição, o Desconto fixo) vai até 1280 px no computador; os Backups e as Versões ficam com os
// 560 px
export function abreJanela(tit, icDe, content, aoClicar, larga){
  if (JN && JN.aoFechar) JN.aoFechar();
  JN = {clique:aoClicar};
  document.querySelector('#janela .janela').classList.toggle('larga', !!larga);
  document.querySelector('#janela .janela').classList.remove('falar', 'compra');  // O abreFala põe de novo; E o abreCompra
  $('jnTitTxt').textContent = tit;
  desenhar(cloneIcon($(icDe) && $(icDe).querySelector('.h-ic')), $('jnIc'));
  corpoJanela(content); $('jnCorpo').scrollTop = 0;
  $('janela').hidden = false; document.documentElement.classList.add('com-janela');
  if (!histJn()){ var j = JN; poeEntrada(function(){ return {tela:histTela() || undefined, janela:true}; }, function(){ return JN === j; }); }
  // No computador, o foco vai para a janela (o Tab seguinte é o primeiro campo dela), não fica na tela de trás
  if (window.matchMedia && matchMedia('(hover: hover) and (pointer: fine)').matches){ var jn = document.querySelector('#janela .janela'); if (jn){ jn.tabIndex = -1; jn.focus({preventScroll:true}); } }
}
// O Tab preso na janela de cima e as setas nas escolhas (o keyboard-keys.js, o mesmo em todos os apps): o fold-all.js. Nas janelas também, numa
// linha no alto
if (window.dobrarTudo) window.dobrarTudo.observar(document, { janelas: [{ janela: '.jn-corpo', topo: '.jn-cab', cabecas: '.jn-campo.dobravel > [aria-expanded]' }] });
// Por um instante, as quatro abas das Configurações à vista, e o Abrir tudo e o Fechar tudo tocam em todos os cartões
document.addEventListener('dobrartudo-todas', function(e){
  if (e.detail.liga) CONFIG_ABAS.forEach(function(x){ $('mp-' + x).hidden = false; });
  else aplicaBuscaCfg();
});
// O botão do meio do mouse (ou Ctrl + clique) numa linha da barra lateral abre a tela numa aba nova (o new-tab.js, o mesmo em todos os apps), pelo
// painel do Home Assistant (/app/<slug>/<caminho>), que passa o resto do endereço por mensagem (home-assistant/properties); a tela abre depois de os
// dados chegarem
if (window.abaNova) window.abaNova.ligar(document);
/* No site do CorrerIA com tudo guardado nele: o que depende do Home Assistant some das Configurações, e a IA e a fala dizem os passos daqui */
(function(){
  if (daCasa().ha) return;
  var passos = function(l){ return pedacos(l.map(function(p){ return html`<li>${p}</li>`; })); }, c = daCasa();
  document.querySelector('[aria-labelledby="h-ia"] > .set-head > .sec-meta').textContent = c.ia;
  desenhar(passos(c.passosIa), document.querySelector('#iaComo ol'));
  desenhar(passos(c.passosFala), document.querySelector('#vozComo ol'));
  document.querySelector('[aria-labelledby="h-sens"]').hidden = true;
  $('alexaComo').hidden = true;
  $('h-ha').lastChild.textContent = 'Lista de tarefas';
  $('syncEnt').setAttribute('aria-label', 'Lista de tarefas');
})();
window.appsDoSite.ligar(document); // No site do CorrerIA, o nome do app no alto abre a lista de apps
// Sem o ícone, a linha de baixo, a letra menor (o no-clipping.js, o mesmo em todos os apps)
if (window.semCorte) window.semCorte.observar(document, { botoes: '.seg > button, .btn, .ghost.big, .i-actions > .ic-btn, .pick, .chip' });
if (window.parent !== window && !NOVO) {
  var abrirCaminho = function(p){
    if (!estado || !D){ setTimeout(function(){ abrirCaminho(p); }, 300); return; }  // Sem limite (com o sinal ruim, os dados demoram)
    var m = /^\/ofertas\/(.+)$/.exec(p);
    if (m){ var id = m[1]; try { id = decodeURIComponent(id); } catch {} ui.aba = id; salvarUI(); setFiltro('todas'); irPara('ofertas'); pintaOfertasTela(); }
    else if (/^\/item\/./.test(p)){  // O Procurar do CorrerIA, pelo nome do item
      var nome = p.slice(6); try { nome = decodeURIComponent(nome); } catch {}
      var it = estado.lista.filter(function(x){ return norm(x.produto) === norm(nome); })[0];
      if (!it) toast('Este item não está mais na lista.');
      else {
        if (!naListaAtual(it) || comprado(it, listaAtual())){  // na lista em que falta comprar; senão, na primeira dele
          var ls = arr(it.listas);
          ui.listaAtual = ls.filter(function(l){ return !comprado(it, l); })[0] || ls[0] || ''; salvarUI(); pintaLado();
        }
        irAoItem(norm(it.produto));
      }
    }
    else if (p.indexOf('/ir/') === 0) window.abreCaminho.ir(caminhoDe(p.slice(4)), mapaTelas());  // O Abrir da Conversa do CorrerIA
    else if (/^\/(agora|roteiro|ofertas|mais)$/.test(p)) irPara(p === '/agora' ? 'lista' : p.slice(1));
    // O toque no aviso das lojas e dos benefícios abre Mais › Lojas
    else if (/^\/mais\/(lojas|reposicao|combustivel|config|sobre)$/.test(p)) irPara('mais', p.slice(6));
    // /novo/<tipo> (o Adicionar do CorrerIA, sem o endereço da tela): o app de sempre, com o cadastro aberto. O item, também vindo da
    // Reposição (o adicionarAgora lá abre a reposição); A janela Novo item, depois de o Voltar da tela de Mais (o marcarTela) e o da janela
    // que fechou chegarem (senão, o popstate deles fecharia esta)
    else if (p === '/novo/item'){ irPara('lista'); quandoQuieto(function(){ abreAdd(); }); }
    else if (p === '/novo/reposicao'){ irPara('mais', 'reposicao'); abreRep(null); }
  };
  caminhoDoHA(function(p){ if (p) abrirCaminho(p); });
}
if (window.tecladoComputador) window.tecladoComputador({raiz:function(){ return document; }, janelas:'#janela .janela, #sairJn .sair-caixa, #chat', grupos:'.seg, .pick-row, .chips, .lojas-abas, .rep-dur, [role=radiogroup], [role=group]',
  principal:'button.btn',
  adicionar:adicionarAgora});
// F2 e o /novo/item: o Agora, com o foco no campo do produto novo
$('tabAdd').addEventListener('click', function(){ adicionarAgora(); });
export function adicionarAgora(){
  if (!estado){ setTOQUE_CEDO($('tabAdd')); return; }  // O F2 de antes de os dados chegarem
  if (naReposicao()){ abreRep(null); return; }
  if (naLojas()){ abreLoja(); return; }
  if (naOfertas() && iaOn()){ abreEnc(); return; }
  abreAdd();
}
/* A janela Novo item, como a do ResolvIA, sobre a tela onde a pessoa está. Abre na lista que o Agora mostra; a Lista da janela troca. */
export function abreAdd(semFoco){
  if (JN && JN.add) return;
  if (listasOn() && !estado.listas.length){ toast(porBloqueado()); return; }
  abreItemJn();
  if (!semFoco) $('novoItem').focus({preventScroll:true});
}
// o keyed: a mesma janela só se atualiza; outra, mesmo aberta por cima dela, nasce de novo
export function corpoJanela(content){ if (JN) desenhar(keyed(JN, content), $('jnCorpo')); }
export function fechaJanela(peloVoltar){
  if (!JN) return;
  var depois = JN.aoFechar; JN = null; var tirou = depois ? depois() === true : false;  // true: o aoFechar já cuidou do histórico
  $('janela').hidden = true; desenhar(nothing, $('jnCorpo')); document.documentElement.classList.remove('com-janela');
  if (!peloVoltar && !tirou && histJn()){ JN_VOLTA = true; try { history.back(); } catch { JN_VOLTA = null; } }
  $('sairJn').hidden = true;
}
/* A janela com Salvar guarda a foto dos campos ao abrir (JN.foto, JN.salvar); mudou, o X, o Cancelar, o fundo, o Esc e o Voltar perguntam «Salvar as
   mudanças?», sem entrada no histórico. No Voltar, o app volta para a entrada da janela com o history.forward (JN_PULA); o Voltar com a pergunta
   aberta fecha a janela sem salvar. */
var JN_PULA = 0, JN_DEPOIS = null;
// Depois dos history.back a caminho (60 ms sem popstate), ou logo, se nenhum
function quandoQuieto(fn){
  var feito = false, t = 0;
  var vai = function(){ if (feito) return; clearTimeout(t); t = setTimeout(function(){ feito = true; window.removeEventListener('popstate', vai); fn(); }, 60); };
  window.addEventListener('popstate', vai); vai();
}
// Abrir outra janela só depois de a entrada desta sair do histórico (o history.back dela chega no popstate)
export function depoisDaJanela(fn){ JN_DEPOIS = fn; setTimeout(function(){ if (JN_DEPOIS === fn && !JN_VOLTA){ JN_DEPOIS = null; fn(); } }, 0); }
export function fotoJn(){
  if (JN && JN.fotoDe) return JN.fotoDe();  // O Novo item conta só o Item, o Onde comprar e a Lista
  return JSON.stringify([].map.call($('jnCorpo').querySelectorAll('input, textarea, select, [data-sujo]'), function(x){ return x.dataset && x.dataset.sujo != null ? x.dataset.sujo : x.type === 'checkbox' || x.type === 'radio' ? x.checked : x.value; }));  // E as linhas da Nova reposição
}
function mudouJn(){ return !!(JN && JN.foto && fotoJn() !== JN.foto); }
export function sairAberto(){ return !$('sairJn').hidden; }
export function pedeFechar(){ if (mudouJn()){ $('sairJn').hidden = false; return; } fechaJanela(); }
$('sairJn').addEventListener('click', function(e){ if (e.target === this) this.hidden = true; });
$('sairDescartar').addEventListener('click', function(){ $('sairJn').hidden = true; if (JN) JN.foto = null; fechaJanela(); });
// A foto põe a entrada dela no toque que a abriu, por cima do que estiver aberto (a tela, a janela), e o Voltar fecha só ela
function histFoto(){ try { return !!(history.state && history.state.fotoLb); } catch { return false; } }
function fotoAberta(){ return !$('fotoLb').hidden; }
export function abreFotoLb(src, tit, sub){
  if (!src) return;
  $('fotoLbTit').textContent = tit || 'Foto';
  $('fotoLbSub').textContent = sub || ''; $('fotoLbSub').hidden = !sub;  // O preço da última compra
  $('fotoLbImg').src = src;
  $('fotoLbImg').alt = tit || '';
  $('fotoLb').hidden = false;
  if (!histFoto()) poeEntrada(function(){ return Object.assign({}, history.state || {}, {fotoLb:true}); }, function(){ return fotoAberta() && !histFoto(); });
}
function fechaFotoLb(){
  $('fotoLb').hidden = true; $('fotoLbImg').src = '';
  if (histFoto()){ try { history.back(); } catch { /* sem histórico */ } }  // pelo Voltar, a entrada já saiu
}
window.addEventListener('popstate', function(){ if (fotoAberta() && !histFoto()) fechaFotoLb(); });
$('fotoLbX').addEventListener('click', fechaFotoLb);
$('fotoLb').addEventListener('click', function(e){ if (e.target === this) fechaFotoLb(); });
$('jnCorpo').addEventListener('error', function(e){
  var im = e.target;
  if (im && im.classList && im.classList.contains('marca-foto')) markBrokenPhoto(im);
}, true);
$('jnCorpo').addEventListener('input', function(e){
  if (e.target && e.target.id === 'marcaBuscaIn' && MARCAS_JN){
    MARCAS_JN.q = e.target.value;
    filtraMarcas();
  }
});
$('sairSalvar').addEventListener('click', function(){ $('sairJn').hidden = true; if (JN && JN.salvar) JN.salvar(); });
$('jnX').addEventListener('click', function(){ pedeFechar(); });
$('janela').addEventListener('click', function(e){
  if (e.target === this){ pedeFechar(); return; }
  if (JN && JN.clique) JN.clique(e);
});
document.addEventListener('keydown', function(e){
  if (e.key === 'Escape' && fotoAberta()){ e.preventDefault(); fechaFotoLb(); return; }
  if (e.key === 'Escape' && sairAberto()){ e.preventDefault(); $('sairJn').hidden = true; return; }
  if (e.key === 'Escape' && JN){ e.preventDefault(); pedeFechar(); }
});
window.addEventListener('popstate', function(){
  if (JN_PULA){ JN_PULA--; return; }
  if (JN_VOLTA){ JN_VOLTA = null; if (JN_DEPOIS){ var f = JN_DEPOIS; JN_DEPOIS = null; f(); } return; }
  // Com a pergunta aberta, o Voltar fecha a janela sem salvar
  if (JN && !histJn() && sairAberto()){ $('sairJn').hidden = true; JN.foto = null; fechaJanela(true); return; }
  // No Novo item, com uma caixa aberta (Colar mensagem, Histórico, Código de barras, fotos), o Voltar fecha só ela
  if (JN && JN.add && !histJn() && painelAberto() && !VOZ_CASA){
    fechaPaineis();
    JN_PULA++;
    try { history.forward(); } catch { JN_PULA--; }
    return;
  }
  if (JN && !histJn() && mudouJn()){
    $('sairJn').hidden = false;
    JN_PULA++;
    try { history.forward(); } catch { JN_PULA--; }
    return;
  }
  if (JN && !histJn()) fechaJanela(true);
});
