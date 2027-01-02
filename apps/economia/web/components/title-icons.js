/* Os ícones dos títulos e dos botões da página. */
import { $ } from "../core/boot.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html } from "../shared/lit.js";
import { IC_PICK, drawIcon } from "./icons.js";
// A busca que não acha nada: a mesma frase em toda tela e o Limpar, que é o X do campo (o nosso ou o do navegador). Onde o campo está logo em cima
// (a barra lateral), só a frase
export var NOTHING_FOUND = 'Nada com esse nome. Tente outra palavra.';

// O padrão da família: o ícone antes do título de cada opção e campo de Mais (pelas palavras dele), a seta nas abas que não cabem e toda seção fecha
// e abre pelo cabeçalho (o aparelho lembra, economia.fechadas)
export var T_IC = {
  wheat: desenhoSvg(icons.WHEAT),
  zap: desenhoSvg(icons.ZAP), spark: desenhoSvg(icons.SPARKLES),
  search: desenhoSvg(icons.SEARCH), image: desenhoSvg(icons.IMAGE), scan: desenhoSvg(icons.SCAN_TEXT),
  mic: desenhoSvg(icons.MIC), list: desenhoSvg(icons.LIST),
  plus: desenhoSvg(icons.PLUS), manda: desenhoSvg(icons.SEND), clock: desenhoSvg(icons.CLOCK), activity: desenhoSvg(icons.ACTIVITY),
  history: desenhoSvg(icons.HISTORY), route: desenhoSvg(icons.ROUTE), wallet: desenhoSvg(icons.WALLET), calendar: desenhoSvg(icons.CALENDAR), store: desenhoSvg(icons.STORE),
  tag: desenhoSvg(icons.TAG), key: desenhoSvg(icons.KEY),
  sheet: desenhoSvg(icons.SHEET), pin: desenhoSvg(icons.MAP_PIN), truck: desenhoSvg(icons.TRUCK),
  file: desenhoSvg(icons.FILE),
  user: desenhoSvg(icons.USER), toggle: desenhoSvg(icons.TOGGLE_RIGHT),
  edit: desenhoSvg(icons.PENCIL), phone: desenhoSvg(icons.SMARTPHONE)
};
export function svgT(n){ return drawIcon(T_IC[n] || T_IC.toggle, 't-ic'); }
T_IC.camera = desenhoSvg(icons.CAMERA);
T_IC.percent = desenhoSvg(icons.PERCENT);
T_IC.pill = desenhoSvg(icons.PILL); T_IC.box = desenhoSvg(icons.BOX);
var T_PAL = [[/^O que lembrar/, 'edit'], [/^Páginas por folheto/, 'file'], [/^Remédios/, 'pill'], [/^Consumíveis/, 'box'], [/^Receitas/, 'list'], [/^Limite do mercado/, 'tag'], [/^Já tem em casa/, 'box'], [/^Alergias da família/, 'wheat'], [/^O mesmo remédio/, 'pill'], [/^ICMS/, 'percent'], [/^Foto do que/, 'camera'], [/^Hora de sair/, 'truck'], [/CorrerIA/, 'zap'], [/^Usar IA/, 'spark'], [/buscar ofertas|pesquisar na internet|^Buscar n[ao] /i, 'search'], [/ler fotos/i, 'scan'], [/falar|^Passar a fala para texto/i, 'mic'], [/^Para conversar/, 'chat'],
  [/^Sincronizar/, 'list'], [/novos/i, 'plus'], [/acabando/i, 'clock'], [/sensores/i, 'activity'], [/Cor do dia/, 'calendar'],
  [/lojas|Lojas|loja/, 'store'], [/folhetos|encartes|Encartes/i, 'file'], [/listas|Listas/, 'list'], [/itens|Itens|baixou de preço/, 'tag'], [/App ID|App Key|ID|Chave|Senha|Token|Secret/i, 'key'],
  [/CEP|endereço|Onde|km/i, 'pin'], [/entrega|frete|online/i, 'truck'], [/Nome|nome/, 'edit'], [/Telefone|WhatsApp|celular/i, 'phone'], [/Quem|pessoa/i, 'user']];
// O ícone pequeno antes do título de cada campo (.group > h3), também nos que a tela desenha depois
T_IC.pata = IC_PICK.petshops;
/* O ícone posto à mão num título ou num botão, pelo texto dele. O Lit só troca o texto, no mesmo elemento: aqui o ícone acompanha */
var placedIcons = new WeakMap();  // o elemento → o <svg> que se pôs nele e o nome do desenho
function nodeFrom(content){ var fragment = document.createDocumentFragment(); draw(content, fragment); return fragment.firstElementChild; }
function placeIcon(el, name, draw){
  var placed = placedIcons.get(el), present = placed && placed.svg.parentNode === el;
  if (present && placed.name === name) return;
  if (present) placed.svg.remove();
  if (!name){ placedIcons.delete(el); return; }
  el.insertBefore(nodeFrom(draw(name)), el.firstChild);
  placedIcons.set(el, {svg:el.firstElementChild, name:name});
}
// o elemento já traz o seu ícone, do template dele?
function hasOwnIcon(el, selector){ var placed = placedIcons.get(el); return Array.prototype.some.call(el.querySelectorAll(selector), function(x){ return !placed || x !== placed.svg; }); }
var G_PAL = [[/^Loja$/, 'store'], [/^Paradas/, 'pin'], [/^Como você vai/, 'route'], [/passa o vale$/, 'wallet'], [/^Quanto tenho/, 'wallet'], [/^O que comprar|^Compare/, 'list'], [/^O que acompanhar/, 'store'], [/^Pets/, 'pata'], [/^Distância/, 'pin'], [/^Dias/, 'calendar'], [/estoque/i, 'box'],
  [/entrega|online|Online/i, 'truck']];
export function groupIcons(root){
  if (!T_IC || !T_PAL || !G_PAL) return;  // antes do iniciar, as listas dos ícones ainda não existem: ele chama de novo
  Array.prototype.forEach.call((root || document).querySelectorAll('.group > h3'), function(h){
    if (hasOwnIcon(h, '.t-ic')) return;
    var t = h.textContent.trim(), k = h.closest('#stores-cats') ? 'store' : 'tag', l = G_PAL.concat(T_PAL);
    for (var i = 0; i < l.length; i++) if (l[i][0].test(t)){ k = l[i][1]; break; }
    placeIcon(h, k, svgT);
  });
}
export function titleIcons(){
  var els = document.querySelectorAll('.panel.settings .set-t, .panel.settings .sh-row > label');
  Array.prototype.forEach.call(els, function(el){
    if (el.querySelector('.t-ic')) return;
    var t = el.textContent.trim(), k = 'toggle';
    for (var i = 0; i < T_PAL.length; i++) if (T_PAL[i][0].test(t)){ k = T_PAL[i][1]; break; }
    // um campo (o título e a caixa dentro do label): o ícone vai na linha do título
    var target = el, f = el.firstChild;
    if (el.tagName === 'LABEL'){
      if (f && f.nodeType === 3 && f.textContent.trim()){ target = document.createElement('span'); target.className = 'lbl-t'; el.insertBefore(target, f); target.appendChild(f); }
      else if (f && f.nodeType === 1 && f.tagName === 'SPAN') target = f;
    }
    target.insertBefore(nodeFrom(svgT(k)), target.firstChild);
  });
}
// e todo botão com texto, com o ícone do que ele faz (os que ainda não trazem o seu)
T_IC.chat = desenhoSvg(icons.MESSAGE_CIRCLE);  // Para conversar
T_IC.check = desenhoSvg(icons.CHECK); T_IC.x = desenhoSvg(icons.X); T_IC.trash = desenhoSvg(icons.TRASH);
T_IC.refresh = desenhoSvg(icons.ROTATE_CW); T_IC.link = desenhoSvg(icons.LINK);
T_IC.upload = desenhoSvg(icons.UPLOAD); T_IC.columns = desenhoSvg(icons.COLUMNS_2);
var B_PAL = [[/^Salvar|^Guardar/, 'check'], [/^Testar/, 'refresh'], [/^Apagar|^Limpar|^Tirar/, 'trash'], [/^Conectar/, 'link'], [/^Cancelar|^Fechar/, 'x'],
  [/^Adicionar|^Pôr|^Nova/, 'plus'], [/IA$|^Ler/, 'spark'], [/^Buscar|^Procurar/, 'search'], [/^Importar/, 'upload'], [/^Comparar/, 'columns'],
  [/^Preencher/, 'edit'], [/^Completa|^Resumida/, 'list'], [/^Já /, 'check'],
  // Os que faltavam
  [/^Esconder|^Só esta|^Nunca|^Nada de/, 'x'], [/^Mover/, 'columns'], [/^Editar|^Ajustar/, 'edit'], [/^Começar de novo/, 'refresh'],
  [/^Mostrar/, 'search'], [/^Digitalizar/, 'spark'],
  // O Pronto da câmera do código de barras e o Avaliar de novo
  [/^Pronto$/, 'check'], [/^Avaliar de novo/, 'refresh']];
export function bIc(k){ return drawIcon(T_IC[k], 'b-ic'); }
[['cfg-search-nothing', 'cfg-search-in'], ['mem-search-nothing', 'mem-search-in'], ['restock-nothing', 'restock-search'], ['fuel-nothing', 'fuel-search']].forEach(function(p){ draw(nothingFound(p[1]), $(p[0])); });
export function buttonIcons(root){
  Array.prototype.forEach.call((root || document).querySelectorAll('button'), function(b){
    // Os links de texto (o Desfazer do aviso, o Editar da lista) ficam como estão
    if (hasOwnIcon(b, 'svg')){ placeIcon(b, ''); return; }
    if (b.closest('.tabbar, .cmp-day, .usage-chart') || b.classList.contains('link') || b.classList.contains('linkbtn')){ placeIcon(b, ''); return; }
    var t = b.textContent.trim();
    var x = t.length < 2 ? null : B_PAL.filter(function(p){ return p[0].test(t); })[0];
    placeIcon(b, x ? x[1] : '', bIc);
  });
}
// O que a pessoa abre ou fecha num <details>, pelo toque no título (o clique vem antes de ele mudar). O evento toggle dispara também no que já nasce
// aberto (as Inativas no Procurar das Lojas, as Outras opções no Comparar) e guardava aquilo como escolha dela: ficava aberto depois
export function onOpen(root, fn){
  root.addEventListener('click', function(e){
    var s = e.target.closest('summary'), d = s && s.parentElement;
    if (d && d.tagName === 'DETAILS' && !e.defaultPrevented) fn(d, !d.open);
  });
}
export var CLOSED_KEY = 'economia.fechadas';
export function closedList(){ try { return JSON.parse(localStorage.getItem(CLOSED_KEY) || '[]'); } catch { return []; } }
export function nothingFound(field){ return html`<p>${NOTHING_FOUND}</p><button type="button" class="ghost big" data-limpa-busca="${field}">${bIc('x')}Limpar</button>`; }
