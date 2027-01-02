/* As listas de compras e a janela delas. */
import { sendList, hasToSend, printButton } from "./send-list.js";
import { forNow, whyWaits, wantsNow } from "../helpers/item-wait.js";
import { toast } from "../api/server.js";
import { IC_PICK, icPick } from "../components/icons.js";
import { renderSide } from "../components/nav.js";
import { bIc, svgT } from "../components/title-icons.js";
import { DLG, openDialog, dialogBody, closeDialog, photoJn } from "../components/window.js";
import { $, arr } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { save } from "../core/save.js";
import { LIST_ICONS, NONE_OF_THEM, state, ui } from "../core/state.js";
import { saveUI } from "../core/theme.js";
import { cuts, norm } from "../helpers/format.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, live, nothing, chunks, valorVivo } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { addList } from "./item-window.js";
import { renderList, setRESOPEN } from "./list.js";
import { NAME } from "../shared/text-sizes.js";

// ícone de cada item, para achar o item rolando a lista: pelo tipo de produto; sem tipo conhecido, pelo tipo de loja. Vale a palavra que vem
// primeiro no nome (começando no mesmo lugar, a regra de cima), e cada fruta e cada verdura tem o desenho dela
var ITEM_ICONS = [
  [/\b(agua de coco|leite de coco)/, '🥥'],
  [/\b(cafe|capsula|nescafe)/, '☕'], [/\b(creme de leite|leite|iogurte|bebida lactea)/, '🥛'], [/\b(queijo|requeijao|mussarela)/, '🧀'], [/\b(manteiga|margarina)/, '🧈'],
  [/\bovo/, '🥚'], [/\b(pao|torrada|bisnaguinha)/, '🍞'], [/\b(bolo|torta|panetone)/, '🍰'], [/\b(biscoito|bolacha|cookie|wafer)/, '🍪'], [/\b(chocolate|achocolatado|nescau|toddy)/, '🍫'],
  [/\b(arroz)/, '🍚'], [/\b(feijao|lentilha|grao de bico)/, '🫘'], [/\b(macarrao|massa|espaguete|lasanha|miojo)/, '🍝'], [/\b(farinha|fuba|aveia|granola|cereal)/, '🌾'],
  [/\b(acucar|adocante|mel)\b/, '🍯'], [/\b(sal|tempero|pimenta|caldo)\b/, '🧂'], [/\b(oleo|azeite)/, '🫒'], [/\b(molho|extrato|catchup|ketchup|maionese|mostarda)/, '🥫'],
  [/\b(carne|patinho|alcatra|picanha|acem|bife|linguica|bacon|presunto|salsicha|mortadela)/, '🥩'], [/\b(frango|peito|coxa|sobrecoxa|asa)\b/, '🍗'], [/\b(peixe|atum|sardinha|salmao|tilapia)/, '🐟'],
  [/\bbanana/, '🍌'], [/\b(maca|macas|fruta|frutas)\b/, '🍎'], [/\b(laranja|mexerica|tangerina|bergamota|ponkan)/, '🍊'], [/\buva/, '🍇'], [/\blimao/, '🍋'],
  [/\babacaxi/, '🍍'], [/\bmorango/, '🍓'], [/\bmelancia/, '🍉'], [/\bmelao/, '🍈'], [/\b(manga|mangas|mamao|papaia)\b/, '🥭'], [/\b(pera|peras)\b/, '🍐'],
  [/\b(pessego|nectarina|ameixa)/, '🍑'], [/\bkiwi/, '🥝'], [/\bcoco\b/, '🥥'], [/\babacate/, '🥑'], [/\bcereja/, '🍒'],
  [/\btomate/, '🍅'], [/\bcebola/, '🧅'], [/\bbatata doce/, '🍠'], [/\bbatata/, '🥔'], [/\bcenoura/, '🥕'], [/\balho/, '🧄'], [/\b(brocolis|couve flor)/, '🥦'],
  [/\b(milho|pipoca)/, '🌽'], [/\b(pepino|abobrinha)/, '🥒'], [/\bberinjela/, '🍆'], [/\bpimentao/, '🫑'], [/\babobora/, '🎃'], [/\b(cogumelo|champignon)/, '🍄'],
  [/\b(alface|couve|repolho|rucula|espinafre|legume|verdura|salada)/, '🥬'],
  [/\b(cerveja|chopp)/, '🍺'], [/\b(vinho|espumante)/, '🍷'], [/\b(refrigerante|coca|guarana|agua com gas)/, '🥤'], [/\b(suco|nectar|refresco)/, '🧃'], [/\bagua sanitaria/, '🧹'], [/\b(agua)\b/, '💧'],
  [/\b(sorvete|congelad|pizza)/, '❄️'],
  [/\b(fralda|lenco umedecido|mamadeira|bebe)/, '🍼'], [/\b(papel higienico|papel toalha|guardanapo|lenco)/, '🧻'], [/\b(absorvente)/, '🩷'],
  [/\b(creme dental|pasta de dente|escova de dente|fio dental|enxaguante)/, '🪥'], [/\b(shampoo|condicionador|sabonete|desodorante|hidratante|protetor|creme|locao)/, '🧴'],
  [/\b(detergente|esponja|lava louca|secante)/, '🧽'], [/\b(sabao|amaciante|alvejante|tira manchas|lava roupa)/, '🧺'],
  [/\b(alcool|desinfetante|limpador|multiuso|cloro|lysoform|veja|pinho)/, '🧹'], [/\b(saco de lixo|lixo)/, '🗑️'],
  [/\b(racao|petisco|sache)/, '🐾'], [/\b(areia)\b/, '🐈'], [/\b(gato|felino)/, '🐈'], [/\b(cachorro|cao|caes)\b/, '🐕'],
  [/\b(remedio|comprimido|capsulas|mg|gotas|xarope|dipirona|paracetamol|ibuprofeno|losartana|atorvastatina|vitamina|suplemento)\b/, '💊'],
  [/\b(curativo|band aid|gaze|seringa|termometro)/, '🩹'], [/\b(pilha|bateria|lampada)/, '🔋']
];
var CAT_ICON = {farmacias:'💊', mercados:'🛒', petshops:'🐾', online:'📦'};
export function itemIcon(product, cat){
  var n = norm(product), ic = '', where = n.length;
  ITEM_ICONS.forEach(function(r){ var p = n.search(r[0]); if (p >= 0 && p < where){ where = p; ic = r[1]; } });
  return html`<span class="i-ic" aria-hidden="true">${ic || CAT_ICON[cat] || '🛒'}</span>`;
}
// ===== Listas prontas (Mais › Configurações › Opções › Listas; desligadas de começo): Compra semanal, Compra mensal… Uma lista só de produtos (os
// preços e o histórico de cada um); as listas são atalhos no alto da Minha lista, e um item pode estar em mais de uma. A tela toda (a lista, o cupom
// de economia) segue a lista aberta, que fica no aparelho. Com as listas ligadas não há "Todas": a lista aberta é uma lista pronta ou Nenhuma, os
// itens que não estão em lista nenhuma ('' em ui.listaAtual; no roteiro, NENHUMA). Com as listas ligadas, todo item fica numa lista: Nenhuma só
// aparece enquanto tem item (os de antes de ligar, os de uma lista apagada), para passar para uma lista com Mover itens; sem lista aberta, nada
// entra (canPut).
export function listsOn(){ return !!state.opcoes.listas; }
export function hasNone(){ return state.lista.some(function(it){ return !arr(it.listas).length; }); }
export function ensureDefaultList(preferredId){
  if (!state.listas.length) return null;
  var pad = (preferredId && listObj(preferredId)) || state.listas.filter(function(l){ return l.padrao === true; })[0] || state.listas[0];
  state.listas.forEach(function(l){ if (l === pad) l.padrao = true; else delete l.padrao; });
  return pad;
}
export function defaultList(){ return ensureDefaultList(); }
export function currentList(){
  if (!listsOn()) return '';
  var id = ui.listaAtual || '';
  if (state.listas.some(function(l){ return l.id === id; })) return id;
  var pad = defaultList();
  return id === '' && hasNone() || !pad ? '' : pad.id;
}
export function canPut(){ return !listsOn() || !!addList(); }
export function byBlocked(){ return state.listas.length ? 'Abra uma lista para pôr itens.' : 'Crie uma lista para pôr itens.'; }
// «A, B e C»
export function joinWithAnd(ns){ return ns.length > 1 ? ns.slice(0, -1).join(', ') + ' e ' + ns[ns.length - 1] : ns.join(''); }
/* «Kimbino e Shopee não responderam.»; vazio sem ninguém. */
export function didNotReply(ns){ return arr(ns).length ? joinWithAnd(ns) + (ns.length > 1 ? ' não responderam.' : ' não respondeu.') : ''; }
export function asList(it, id){ return id && id !== NONE_OF_THEM ? arr(it.listas).indexOf(id) >= 0 : !arr(it.listas).length; }
export function inCurrentList(it){ return !listsOn() || asList(it, currentList()); }
// A lista pronta é fixa; o que já foi comprado nesta rodada fica marcado (lista.comprados) até Começar de novo
export function listObj(id){ return state.listas.filter(function(l){ return l.id === id; })[0] || null; }
export function listId(name){ return (norm(name).replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 24) || 'lista') + '-' + Date.now().toString(36).slice(-4); }
export function bought(it, id){ var l = id && listObj(id); return !!l && arr(l.comprados).indexOf(norm(it.produto)) >= 0; }
// o que falta comprar na lista aberta: a análise (cupom, oportunidades, roteiro) olha só para isso
export function toBuy(it){ return inCurrentList(it) && forNow(it); }
export function listName(id){ var l = state.listas.filter(function(x){ return x.id === id; })[0]; return l ? l.nome : id === NONE_OF_THEM || id === '' ? 'Nenhuma' : ''; }
// o nome com o ícone na frente, no que está escrito (o campo fechado); num botão, o icList: o emoji da lista no lugar do ícone
export function icList(id){ var l = listObj(id); return l && l.icone || IC_PICK.lista; }
function listLabel(id){ var l = listObj(id); return (l && l.icone ? l.icone + ' ' : '') + listName(id); }
function listIcons(sel){
  return html`<div class="list-icons" data-sujo="${sel || ''}" role="group" aria-label="Ícone da lista">${LIST_ICONS.map(function(ic){
    return html`<button type="button" class="pick" data-lic="${ic}" aria-pressed="${ic === sel}">${ic}</button>`;
  })}</div>`;
}
var LIST_ED = null;  // o que está aberto embaixo da barra: {novo: true}, {renomear: id}, {apagar: id} ou {mover: id, alvo, sel}
export function renderLists(){
  var on = listsOn();
  if (on) ensureDefaultList();
  var a = currentList();
  $('listasWrap').hidden = !on;
  if (!on){ draw(nothing, $('lists-bar')); draw(nothing, $('lists-extra')); return; }
  var n = function(id){ return state.lista.filter(function(it){ return asList(it, id); }).length; };
  draw(chunks([hasNone() ? html`<button type="button" class="pick" data-la="" aria-pressed="${!a}">${icPick(IC_PICK.lista)}<span>Nenhuma</span> <small class="num">${n('')}</small></button>` : '', state.listas.map(function(l){ return html`<button type="button" class="pick" data-la="${l.id}" aria-pressed="${a === l.id}" title=${l.padrao ? 'Lista padrão' : nothing}>${icPick(icList(l.id))}<span>${l.nome}</span> <small class="num">${n(l.id)}</small></button>`; }), html`<button type="button" class="pick list-new" data-lnova="1"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.PLUS)}</svg>Nova lista</button>`]), $('lists-bar'));
  var ed = LIST_ED, h = '';
  // A Nova lista, o Editar, o Apagar lista e o Mover itens abrem numa janela da família (o título com o ícone, os campos com título que fecham, as
  // escolhas numa grade do mesmo tamanho, o botão verde na largura, sem o Cancelar: o X, o toque fora e o Voltar fecham); embaixo da barra ficam só
  // as ações
  if (ed && (ed.novo || ed.renomear || ed.apagar || ed.mover != null)) renderListDialog(ed);
  else if (DLG && DLG.lista) closeDialog();
  if (!ed){
    var objA = a ? listObj(a) : null;
    var actions = [];
    if (a && arr((objA || {}).comprados).length) actions.push(html`<button type="button" class="ghost big" data-lrecomecar="${a}">${bIc('refresh')}Começar de novo</button>`);
    if (hasToSend(a)) actions.push(html`<button type="button" class="ghost big" data-lmandar="1">${bIc('manda')}Mandar a lista</button>`, printButton());
    if (n(a) && moveTargets(a).length) actions.push(html`<button type="button" class="ghost big" data-lmover="1">${IC_L.para}Mover itens</button>`);
    if (objA && !objA.padrao) actions.push(html`<button type="button" class="ghost big" data-lpadrao="${a}">${IC_L.ok}Definir como padrão</button>`);
    if (a) actions.push(html`<button type="button" class="ghost big" data-lren="${a}">${bIc('edit')}Editar</button>`);
    if (a && state.listas.length > 1) actions.push(html`<button type="button" class="ghost big risk" data-ldel="${a}">${IC_L.lixo}Apagar lista</button>`);
    if (actions.length) h = html`<div class="i-buttons lists-actions">${actions}</div>`;
  }
  draw(h, $('lists-extra'));
}
export var IC_L = {
  tag:html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.TAG)}</svg>`,
  smile:html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.SMILE)}</svg>`,
  seta:html`<svg class="arrow" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHEVRON_DOWN)}</svg>`,
  para:html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.ARROW_RIGHT)}</svg>`,
  lista:html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.LIST)}</svg>`,
  mais:html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.PLUS)}</svg>`,
  ok:html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHECK)}</svg>`,
  lixo:html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.TRASH)}</svg>`,
  todos:html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHECK_CHECK)}</svg>`,
  opcoes:html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.TOGGLE_RIGHT)}</svg>`  // o desenho da aba Opções
};
// um campo da janela que fecha pelo título; fechado, o escolhido ao lado (o aparelho lembra os fechados)
function listField(k, ic, tit, val, body){
  var f = arr(ui.listaFech).indexOf(k) >= 0;
  return html`<div class="window-field foldable${f ? ' is-closed' : ''}" data-lcampo="${k}"><div class="window-heading" role="button" tabindex="-1" aria-expanded="${!f}" data-ldobra="${k}">${
    ic}${tit}<span class="fl-val" .textContent=${live('· ' + val)}></span>${IC_L.seta}</div>${body}</div>`;
}
function renderListDialog(ed){
  var tit, body;
  if (ed.novo || ed.renomear){
    // O nome e o ícone (opcional: tocar de novo tira); a nova com o Adicionar e o Adicionar e abrir outro. Lista padrão (sempre há uma; a
    // atual padrão não desmarca, troca-se marcando outra)
    if (ed.icone === undefined) ed.icone = ed.renomear ? (listObj(ed.renomear) || {}).icone || '' : '';
    if (ed.padrao === undefined) ed.padrao = ed.renomear ? !!(listObj(ed.renomear) || {}).padrao : !state.listas.length;
    var padLock = !!(ed.renomear && (listObj(ed.renomear) || {}).padrao) || (ed.novo && !state.listas.length);
    tit = ed.novo ? 'Nova lista' : 'Editar lista';
    body = html`<form class="window-form list-form" id="list-form" novalidate><div
      class="window-field"><label class="window-heading" for="list-name">${IC_L.tag}Nome</label><input class="field" id="list-name" maxlength="${NAME}" aria-required="true" autocomplete="off" enterkeyhint="done" placeholder="Ex.: Compra semanal" .value=${valorVivo(ed.nome != null ? ed.nome : ed.renomear ? listName(ed.renomear) : '')}></div>${
      listField('icone', IC_L.smile, 'Ícone', ed.icone || 'Nenhum', listIcons(ed.icone))}${
      listField('opcoes', IC_L.opcoes, 'Opções', ed.padrao ? 'Lista padrão' : 'Nenhuma', html`<div class="set-row"><div><h3 class="set-t">${svgT('list')}<label for="list-default">Lista padrão</label></h3><p class="sec-meta">${
        padLock ? 'Esta é a lista padrão. Para trocar, marque outra lista como padrão.' : 'Recebe o item quando você não diz a lista, como num pedido pelo CorrerIA.'}</p></div><input
        type="checkbox" class="switch" role="switch" id="list-default" data-lpad-chk="1" .checked=${live(!!ed.padrao)} ?disabled=${padLock}></div>`)}<div
      class="row-form window-actions">${ed.novo ? html`<button type="submit" class="ghost big other" data-loutro="1">Adicionar e abrir outro</button>` : ''}<button
      class="btn" type="submit">${ed.novo ? IC_L.mais : IC_L.ok}${ed.novo ? 'Adicionar' : 'Salvar'}</button></div></form>`;
  } else if (ed.apagar){
    tit = 'Apagar lista';
    body = html`<div class="window-form"><p class="hint">Apagar a lista ${listName(ed.apagar)}? Os itens não são apagados.</p><div
      class="row-form window-actions"><button type="button" class="ghost big" data-lx="1">Cancelar</button><button type="button" class="ghost big risk" data-lapagar="${ed.apagar}">${IC_L.lixo}Apagar</button></div></div>`;
  } else {
    tit = 'Mover itens';
    var its = state.lista.filter(function(it){ return asList(it, ed.mover); }), targets = moveTargets(ed.mover), k = Object.keys(ed.sel).filter(function(p){ return ed.sel[p]; }).length;
    body = html`<div class="window-form list-move">${
      // As escolhas da família (.seg.choices), 50 px, do mesmo tamanho, a escolhida cheia na cor do app (sem o ✓, como a Lista do Novo item)
      listField('para', IC_L.para, 'Mover para', ed.alvo != null ? listLabel(ed.alvo) : 'Nenhuma', html`<div class="seg choices move-list-targets" role="group" aria-label="Mover para">${targets.map(function(id){
          return html`<button type="button" data-lmalvo="${id}" aria-pressed="${ed.alvo === id}">${icPick(icList(id))}<span>${listName(id)}</span></button>`;
        })}</div>`)}${
      listField('itens', IC_L.lista, 'Itens', k + ' de ' + its.length, html`<div class="seg choices move-list-all"><button type="button" data-lmtodos="1" aria-pressed="${k === its.length && k > 0}">${IC_L.todos}Todos</button></div><ul
        class="photo-items move-list-items">${its.map(function(it){
          var kk = norm(it.produto);
          return html`<li><label class="set-line"><input type="checkbox" class="circle" data-lmit="${kk}" .checked=${live(!!(ed.sel[kk]))}><span>${it.produto}</span></label></li>`;
        })}</ul>`)}<div
      class="row-form window-actions move-list-end"><button type="button" class="btn" data-lmok="1" ?disabled=${!(k && ed.alvo != null)}>${IC_L.para}${k ? 'Mover ' + (k > 1 ? k + ' itens' : '1 item') : 'Mover'}</button></div></div>`;
  }
  if (!DLG || !DLG.lista){
    openDialog(tit, 'listasWrap', body, listsClick);
    DLG.lista = true;
    DLG.aoFechar = function(){ if (LIST_ED){ LIST_ED = null; renderLists(); } };
    if (ed.novo || ed.renomear){ DLG.foto = photoJn(); DLG.salvar = function(){ var f = $('list-form'); if (f) f.requestSubmit(); }; }
  } else { $('window-heading-txt').textContent = tit; dialogBody(body); }
}
// Mover itens: da lista aberta (ou de Nenhuma) para outra lista (Nenhuma não é destino)
function moveTargets(src){ return state.listas.filter(function(l){ return l.id !== src; }).map(function(l){ return l.id; }); }
function changeLists(e){
  var p = e.target.closest('[data-lpad-chk]');
  if (p && LIST_ED){ LIST_ED.padrao = p.checked; p.closest('.window-field').querySelector('.fl-val').textContent = '· ' + (p.checked ? 'Lista padrão' : 'Nenhuma'); return; }
  var c = e.target.closest('[data-lmit]'); if (!c || !LIST_ED || LIST_ED.mover == null) return;
  LIST_ED.sel[c.dataset.lmit] = c.checked; renderLists();
}
$('listasWrap').addEventListener('change', changeLists);
$('window').addEventListener('change', function(e){ if (DLG && DLG.lista) changeLists(e); });
$('listasWrap').addEventListener('click', listsClick);
function listsClick(e){
  var t = e.target.closest('[data-ldobra]');
  if (t){  // Os campos da janela fecham pelo título; o aparelho lembra
    var cp = t.parentNode, f = !cp.classList.contains('is-closed'), l = arr(ui.listaFech).filter(function(x){ return x !== t.dataset.ldobra; });
    cp.classList.toggle('is-closed', f); t.setAttribute('aria-expanded', String(!f));
    if (f) l.push(t.dataset.ldobra);
    ui.listaFech = l; saveUI(); return;
  }
  var b = e.target.closest('button'); if (!b) return;
  if (b.dataset.lmandar) return sendList();
  if (b.dataset.lic && LIST_ED){  // o ícone: o tocado, ou nenhum se já era ele
    LIST_ED.nome = $('list-name').value; LIST_ED.icone = LIST_ED.icone === b.dataset.lic ? '' : b.dataset.lic; renderLists(); return;
  }
  if (b.dataset.lmover){ var al = moveTargets(currentList()); LIST_ED = {mover:currentList(), alvo:al.length === 1 ? al[0] : null, sel:{}}; renderLists(); return; }
  if (b.dataset.lmalvo != null && LIST_ED){ LIST_ED.alvo = b.dataset.lmalvo; renderLists(); return; }
  if (b.dataset.lmtodos && LIST_ED){
    var src = LIST_ED.mover, everyOne = state.lista.filter(function(it){ return asList(it, src); }), mark = everyOne.some(function(it){ return !LIST_ED.sel[norm(it.produto)]; });
    everyOne.forEach(function(it){ LIST_ED.sel[norm(it.produto)] = mark; }); renderLists(); return;
  }
  if (b.dataset.lmok && LIST_ED){
    var ed = LIST_ED, movedItems = state.lista.filter(function(it){ return asList(it, ed.mover) && ed.sel[norm(it.produto)]; });
    movedItems.forEach(function(it){
      var ls = arr(it.listas).filter(function(id){ return id !== ed.mover; });
      if (ed.alvo && ls.indexOf(ed.alvo) < 0) ls.push(ed.alvo);
      if (ls.length) it.listas = ls; else delete it.listas;
    });
    LIST_ED = null; setRESOPEN({});
    save((movedItems.length > 1 ? movedItems.length + ' itens foram' : '"' + movedItems[0].produto + '" foi') + ' para ' + listName(ed.alvo)); renderList(); return;
  }
  if (b.dataset.lpadrao){
    var lp = ensureDefaultList(b.dataset.lpadrao); if (!lp) return;
    save(lp.nome + ' agora é a lista padrão'); renderLists(); return;
  }
  if (b.dataset.lrecomecar){  // Tudo desmarcado para a próxima compra; nenhum item sai da lista
    var lr = listObj(b.dataset.lrecomecar); if (!lr) return;
    lr.comprados = [];
    state.lista.forEach(function(it){ if (asList(it, lr.id) && whyWaits(it) === 'casa') wantsNow(it); });
    save(lr.nome + ': pronta para a próxima compra'); everything(); return;
  }
  if (b.dataset.la != null){ ui.listaAtual = b.dataset.la; saveUI(); LIST_ED = null; setRESOPEN({}); renderList(); renderSide(); return; }  // O Para comprar da barra lateral ficava o da outra lista
  if (b.dataset.lnova){ LIST_ED = {novo:true}; renderLists(); return; }
  if (b.dataset.lren){ LIST_ED = {renomear:b.dataset.lren}; renderLists(); return; }
  if (b.dataset.ldel){ LIST_ED = {apagar:b.dataset.ldel}; renderLists(); return; }
  if (b.dataset.lx){ LIST_ED = null; renderLists(); return; }
  if (b.dataset.lapagar){
    if (state.listas.length <= 1){ toast('Sempre precisa haver uma lista padrão.'); LIST_ED = null; renderLists(); return; }
    var id = b.dataset.lapagar, name = listName(id), wasDefault = !!(listObj(id) || {}).padrao;
    state.listas = state.listas.filter(function(l){ return l.id !== id; });
    var newPad = ensureDefaultList();
    state.lista.forEach(function(it){ if (it.listas){ it.listas = it.listas.filter(function(x){ return x !== id; }); if (!it.listas.length) delete it.listas; } });
    state.roteiro.listas = state.roteiro.listas.filter(function(x){ return x !== id; });
    if (ui.listaAtual === id){ ui.listaAtual = newPad.id; saveUI(); }
    LIST_ED = null; save(wasDefault ? ('Lista ' + name + ' apagada · ' + newPad.nome + ' agora é a padrão') : ('Lista ' + name + ' apagada')); renderList(); return;
  }
}
$('listasWrap').addEventListener('submit', sendsList);
$('window').addEventListener('submit', function(e){ if (DLG && DLG.lista) sendsList(e); });
function sendsList(e){
  if (e.target.id !== 'list-form') return;
  e.preventDefault();
  var other = !!(e.submitter && e.submitter.dataset.loutro);
  var name = cuts($('list-name').value.trim(), NAME), ed = LIST_ED || {};
  var wantsPad = $('list-default') ? $('list-default').checked : !!ed.padrao;
  if (!name){ refuse($('list-name')); return; }
  if (state.listas.some(function(l){ return norm(l.nome) === norm(name) && l.id !== ed.renomear; })){ toast('Já tem uma lista ' + name + '.'); return; }
  if (ed.renomear){
    state.listas.forEach(function(l){ if (l.id === ed.renomear){ l.nome = name; if (ed.icone) l.icone = ed.icone; else delete l.icone; } });
    ensureDefaultList(wantsPad ? ed.renomear : null);
    LIST_ED = null; save('Lista salva'); renderList(); return;
  }
  var id = listId(name);
  var newOne = ed.icone ? {id:id, nome:name, icone:ed.icone} : {id:id, nome:name};
  state.listas.push(newOne);
  ensureDefaultList(wantsPad || state.listas.length === 1 ? id : null);
  ui.listaAtual = id; saveUI();
  // A janela fica aberta, limpa, com o aviso
  if (other){ LIST_ED = {novo:true}; save('Adicionado. Pode adicionar o próximo.'); renderList(); if (DLG) DLG.foto = photoJn(); return; }
  LIST_ED = null;
  save('Lista ' + name + ' criada'); renderList();
}
