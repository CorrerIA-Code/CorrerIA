/* Os ícones dos títulos e dos botões da página. */
import { $ } from "../core/boot.js";
import { nadaAchado } from "../screens/offers.js";
import { desenhar, html, svg } from "../shared/lit.js";
import { IC_PICK } from "./icons.js";

// O padrão da família: o ícone antes do título de cada opção e campo de Mais (pelas palavras dele), a seta nas abas que não cabem e toda seção fecha
// e abre pelo cabeçalho (o aparelho lembra, economia.fechadas)
export var T_IC = {
  wheat: svg`<path d="M2 22 16 8"/><path d="M3.47 12.53 5 11l1.53 1.53a3.5 3.5 0 0 1 0 4.94L5 19l-1.53-1.53a3.5 3.5 0 0 1 0-4.94Z"/><path d="M7.47 8.53 9 7l1.53 1.53a3.5 3.5 0 0 1 0 4.94L9 15l-1.53-1.53a3.5 3.5 0 0 1 0-4.94Z"/><path d="M11.47 4.53 13 3l1.53 1.53a3.5 3.5 0 0 1 0 4.94L13 11l-1.53-1.53a3.5 3.5 0 0 1 0-4.94Z"/><path d="M20 2h2v2a4 4 0 0 1-4 4h-2V6a4 4 0 0 1 4-4Z"/><path d="M11.47 17.47 13 19l-1.53 1.53a3.5 3.5 0 0 1-4.94 0L5 19l1.53-1.53a3.5 3.5 0 0 1 4.94 0Z"/><path d="M15.47 13.47 17 15l-1.53 1.53a3.5 3.5 0 0 1-4.94 0L9 15l1.53-1.53a3.5 3.5 0 0 1 4.94 0Z"/><path d="M19.47 9.47 21 11l-1.53 1.53a3.5 3.5 0 0 1-4.94 0L13 11l1.53-1.53a3.5 3.5 0 0 1 4.94 0Z"/>`,
  zap: svg`<path d="M13 2L4.5 13.5H11L10 22l8.5-11.5H12z"/>`, spark: svg`<path d="M11.017 2.814a1 1 0 0 1 1.966 0l1.051 5.558a2 2 0 0 0 1.594 1.594l5.558 1.051a1 1 0 0 1 0 1.966l-5.558 1.051a2 2 0 0 0-1.594 1.594l-1.051 5.558a1 1 0 0 1-1.966 0l-1.051-5.558a2 2 0 0 0-1.594-1.594l-5.558-1.051a1 1 0 0 1 0-1.966l5.558-1.051a2 2 0 0 0 1.594-1.594z"/><path d="M20 2v4"/><path d="M22 4h-4"/><circle cx="4" cy="20" r="2"/>`,
  search: svg`<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/>`, image: svg`<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="M21 15l-5-5L5 21"/>`,
  mic: svg`<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 10a7 7 0 0 0 14 0M12 17v5"/>`, list: svg`<path d="M9 6h11M9 12h11M9 18h11"/><path d="M4 6h.01M4 12h.01M4 18h.01"/>`,
  plus: svg`<path d="M12 5v14M5 12h14"/>`, manda: svg`<path d="M14.536 21.686a.5.5 0 0 0 .937-.024l6.5-19a.496.496 0 0 0-.635-.635l-19 6.5a.5.5 0 0 0-.024.937l7.93 3.18a2 2 0 0 1 1.112 1.11z"/><path d="m21.854 2.147-10.94 10.939"/>`, clock: svg`<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>`, activity: svg`<path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2"/>`,
  calendar: svg`<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>`, store: svg`<path d="M3 9l1.5-5h15L21 9M4 9v11h16V9M3 9h18"/>`,
  tag: svg`<path d="M20.6 13.4l-7.2 7.2a2 2 0 0 1-2.8 0L2 12V2h10l8.6 8.6a2 2 0 0 1 0 2.8z"/><circle cx="7" cy="7" r="1.5"/>`, key: svg`<circle cx="7.5" cy="15.5" r="4.5"/><path d="M10.7 12.3L21 2M17 6l3 3M14 9l2 2"/>`,
  pin: svg`<path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/>`, truck: svg`<path d="M2 6h12v10H2zM14 10h4l3 3v3h-7"/><circle cx="6" cy="18" r="2"/><circle cx="17" cy="18" r="2"/>`,
  file: svg`<path d="M14 3H6a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8z"/><path d="M14 3v5h5"/>`, history: svg`<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/>`,
  user: svg`<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>`, toggle: svg`<rect x="2" y="6" width="20" height="12" rx="6"/><circle cx="16" cy="12" r="3"/>`,
  edit: svg`<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>`, phone: svg`<rect x="6" y="2" width="12" height="20" rx="2"/><path d="M11 18h2"/>`
};
export function svgT(n){ return html`<svg class="t-ic" viewBox="0 0 24 24" aria-hidden="true">${T_IC[n] || T_IC.toggle}</svg>`; }
T_IC.camera = svg`<path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/>`;
T_IC.percent = svg`<path d="M19 5 5 19"/><circle cx="6.5" cy="6.5" r="2.5"/><circle cx="17.5" cy="17.5" r="2.5"/>`;
T_IC.pill = svg`<path d="M10.5 20.5a5 5 0 0 1-7-7l9-9a5 5 0 0 1 7 7z"/><path d="M8.5 8.5l7 7"/>`; T_IC.box = svg`<path d="M21 8l-9-5-9 5v8l9 5 9-5z"/><path d="M3 8l9 5 9-5M12 13v8"/>`;
var T_PAL = [[/^O que lembrar/, 'edit'], [/^Remédios/, 'pill'], [/^Consumíveis/, 'box'], [/^Receitas/, 'list'], [/^Limite do mercado/, 'tag'], [/^Já tem em casa/, 'box'], [/^Alergias da família/, 'wheat'], [/^O mesmo remédio/, 'pill'], [/^ICMS/, 'percent'], [/^Foto do que/, 'camera'], [/^Hora de sair/, 'truck'], [/CorrerIA/, 'zap'], [/^Usar IA/, 'spark'], [/buscar ofertas|pesquisar na internet|^Buscar n[ao] /i, 'search'], [/ler fotos/i, 'image'], [/falar|^Fala para texto/i, 'mic'], [/^Para conversar/, 'chat'],
  [/^Sincronizar/, 'list'], [/novos/i, 'plus'], [/acabando/i, 'clock'], [/sensores/i, 'activity'], [/Cor do dia/, 'calendar'],
  [/lojas|Lojas|loja/, 'store'], [/folhetos|encartes|Encartes/i, 'file'], [/listas|Listas/, 'list'], [/itens|Itens|baixou de preço/, 'tag'], [/App ID|App Key|ID|Chave|Senha|Token|Secret/i, 'key'],
  [/CEP|endereço|Onde|km/i, 'pin'], [/entrega|frete|online/i, 'truck'], [/Nome|nome/, 'edit'], [/Telefone|WhatsApp|celular/i, 'phone'], [/Quem|pessoa/i, 'user']];
// O ícone pequeno antes do título de cada campo (.group > h3), também nos que a tela desenha depois
T_IC.pata = IC_PICK.petshops;
/* O ícone posto à mão num título ou num botão, pelo texto dele. O Lit só troca o texto, no mesmo elemento: aqui o ícone acompanha */
var placedIcons = new WeakMap();  // o elemento → o <svg> que se pôs nele e o nome do desenho
function nodeFrom(content){ var fragment = document.createDocumentFragment(); desenhar(content, fragment); return fragment.firstElementChild; }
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
var G_PAL = [[/^Loja$/, 'store'], [/^Paradas/, 'pin'], [/^O que comprar|^Compare/, 'list'], [/^O que acompanhar/, 'store'], [/^Pets/, 'pata'], [/^Distância/, 'pin'], [/^Dias/, 'calendar'], [/estoque/i, 'box'],
  [/entrega|online|Online/i, 'truck']];
export function iconesGrupos(raiz){
  if (!T_IC || !T_PAL || !G_PAL) return;  // antes do iniciar, as listas dos ícones ainda não existem: ele chama de novo
  Array.prototype.forEach.call((raiz || document).querySelectorAll('.group > h3'), function(h){
    if (hasOwnIcon(h, '.t-ic')) return;
    var t = h.textContent.trim(), k = h.closest('#lojasCats') ? 'store' : 'tag', l = G_PAL.concat(T_PAL);
    for (var i = 0; i < l.length; i++) if (l[i][0].test(t)){ k = l[i][1]; break; }
    placeIcon(h, k, svgT);
  });
}
export function iconesTitulos(){
  var els = document.querySelectorAll('.panel.settings .set-t, .panel.settings .sh-row > label');
  Array.prototype.forEach.call(els, function(el){
    if (el.querySelector('.t-ic')) return;
    var t = el.textContent.trim(), k = 'toggle';
    for (var i = 0; i < T_PAL.length; i++) if (T_PAL[i][0].test(t)){ k = T_PAL[i][1]; break; }
    // um campo (o título e a caixa dentro do label): o ícone vai na linha do título
    var alvo = el, f = el.firstChild;
    if (el.tagName === 'LABEL'){
      if (f && f.nodeType === 3 && f.textContent.trim()){ alvo = document.createElement('span'); alvo.className = 'lbl-t'; el.insertBefore(alvo, f); alvo.appendChild(f); }
      else if (f && f.nodeType === 1 && f.tagName === 'SPAN') alvo = f;
    }
    alvo.insertBefore(nodeFrom(svgT(k)), alvo.firstChild);
  });
}
// e todo botão com texto, com o ícone do que ele faz (os que ainda não trazem o seu)
T_IC.chat = svg`<path d="M2.992 16.342a2 2 0 0 1 .094 1.167l-1.065 3.29a1 1 0 0 0 1.236 1.168l3.413-.998a2 2 0 0 1 1.099.092 10 10 0 1 0-4.777-4.719"/>`;  // Para conversar
T_IC.check = svg`<path d="M20 6L9 17l-5-5"/>`; T_IC.x = svg`<path d="M18 6L6 18M6 6l12 12"/>`; T_IC.trash = svg`<path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14"/>`;
T_IC.refresh = svg`<path d="M21 12a9 9 0 1 1-2.6-6.4"/><path d="M21 4v5h-5"/>`; T_IC.link = svg`<path d="M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1 1"/><path d="M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1-1"/>`;
T_IC.upload = svg`<path d="M12 3v12"/><path d="m17 8-5-5-5 5"/><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>`; T_IC.columns = svg`<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M12 4v16"/>`;
var B_PAL = [[/^Salvar|^Guardar/, 'check'], [/^Testar/, 'refresh'], [/^Apagar|^Limpar|^Tirar/, 'trash'], [/^Conectar/, 'link'], [/^Cancelar|^Fechar/, 'x'],
  [/^Adicionar|^Pôr|^Nova/, 'plus'], [/IA$|^Ler/, 'spark'], [/^Buscar|^Procurar/, 'search'], [/^Importar/, 'upload'], [/^Comparar/, 'columns'],
  [/^Preencher/, 'edit'], [/^Completa|^Resumida/, 'list'], [/^Já /, 'check'],
  // Os que faltavam
  [/^Esconder|^Só esta|^Nunca|^Nada de/, 'x'], [/^Mover/, 'columns'], [/^Editar|^Ajustar/, 'edit'], [/^Começar de novo/, 'refresh'],
  [/^Mostrar/, 'search'], [/^Digitalizar/, 'spark'],
  // O Pronto da câmera do código de barras e o Avaliar de novo
  [/^Pronto$/, 'check'], [/^Avaliar de novo/, 'refresh']];
export function bIc(k){ return html`<svg class="b-ic" viewBox="0 0 24 24" aria-hidden="true">${T_IC[k]}</svg>`; }
[['cfgBuscaNada', 'cfgBuscaIn'], ['memBuscaNada', 'memBuscaIn'], ['repNada', 'repBusca'], ['combNada', 'combBusca']].forEach(function(p){ desenhar(nadaAchado(p[1]), $(p[0])); });
export function iconesBotoes(raiz){
  Array.prototype.forEach.call((raiz || document).querySelectorAll('button'), function(b){
    // Os links de texto (o Desfazer do aviso, o Editar da lista) ficam como estão
    if (hasOwnIcon(b, 'svg')){ placeIcon(b, ''); return; }
    if (b.closest('.tabbar, .cmp-dia, .uso-chart') || b.classList.contains('link') || b.classList.contains('linkbtn')){ placeIcon(b, ''); return; }
    var t = b.textContent.trim();
    var x = t.length < 2 ? null : B_PAL.filter(function(p){ return p[0].test(t); })[0];
    placeIcon(b, x ? x[1] : '', bIc);
  });
}
// O que a pessoa abre ou fecha num <details>, pelo toque no título (o clique vem antes de ele mudar). O evento toggle dispara também no que já nasce
// aberto (as Inativas no Procurar das Lojas, as Outras opções no Comparar) e guardava aquilo como escolha dela: ficava aberto depois
export function aoAbrir(raiz, fn){
  raiz.addEventListener('click', function(e){
    var s = e.target.closest('summary'), d = s && s.parentElement;
    if (d && d.tagName === 'DETAILS' && !e.defaultPrevented) fn(d, !d.open);
  });
}
export var FECHADAS_KEY = 'economia.fechadas';
export function fechadas(){ try { return JSON.parse(localStorage.getItem(FECHADAS_KEY) || '[]'); } catch { return []; } }
