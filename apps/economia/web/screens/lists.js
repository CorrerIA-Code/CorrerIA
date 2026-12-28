/* As listas de compras e a janela delas. */
import { toast } from "../api/server.js";
import { IC_PICK, icPick } from "../components/icons.js";
import { pintaLado } from "../components/nav.js";
import { bIc } from "../components/title-icons.js";
import { JN, abreJanela, corpoJanela, fechaJanela, fotoJn } from "../components/window.js";
import { $, arr, esc } from "../core/boot.js";
import { tudo } from "../core/navigation.js";
import { salvar } from "../core/save.js";
import { ICONES_LISTA, NENHUMA, estado, ui } from "../core/state.js";
import { salvarUI } from "../core/theme.js";
import { corta, norm } from "../helpers/format.js";
import { recusar } from "../shared/refuse-field.js";
import { listaDoAdd } from "./item-window.js";
import { pintaLista, setCOMPRADOS_ABERTO, setRES_ABERTO } from "./list.js";
import { mandaLista, temParaMandar } from "./shopping.js";

// ícone de cada item, para achar o item rolando a lista: pelo tipo de produto; sem tipo conhecido, pelo tipo de loja. Vale a palavra que vem
// primeiro no nome (começando no mesmo lugar, a regra de cima), e cada fruta e cada verdura tem o desenho dela
var ICONES_ITEM = [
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
var ICONE_CAT = {farmacias:'💊', mercados:'🛒', petshops:'🐾', online:'📦'};
export function iconeItem(produto, cat){
  var n = norm(produto), ic = '', onde = n.length;
  ICONES_ITEM.forEach(function(r){ var p = n.search(r[0]); if (p >= 0 && p < onde){ onde = p; ic = r[1]; } });
  return '<span class="i-ic" aria-hidden="true">' + (ic || ICONE_CAT[cat] || '🛒') + '</span>';
}
// ===== Listas prontas (Mais › Configurações › Opções › Listas; desligadas de começo): Compra semanal, Compra mensal… Uma lista só de produtos (os
// preços e o histórico de cada um); as listas são atalhos no alto da Minha lista, e um item pode estar em mais de uma. A tela toda (a lista, o cupom
// de economia) segue a lista aberta, que fica no aparelho. Com as listas ligadas não há "Todas": a lista aberta é uma lista pronta ou Nenhuma, os
// itens que não estão em lista nenhuma ('' em ui.listaAtual; no roteiro, NENHUMA). Com as listas ligadas, todo item fica numa lista: Nenhuma só
// aparece enquanto tem item (os de antes de ligar, os de uma lista apagada), para passar para uma lista com Mover itens; sem lista aberta, nada
// entra (podePor).
export function listasOn(){ return !!estado.opcoes.listas; }
export function temNenhuma(){ return estado.lista.some(function(it){ return !arr(it.listas).length; }); }
export function garanteListaPadrao(preferidaId){
  if (!estado.listas.length) return null;
  var pad = (preferidaId && listaObj(preferidaId)) || estado.listas.filter(function(l){ return l.padrao === true; })[0] || estado.listas[0];
  estado.listas.forEach(function(l){ if (l === pad) l.padrao = true; else delete l.padrao; });
  return pad;
}
export function listaPadrao(){ return garanteListaPadrao(); }
export function listaAtual(){
  if (!listasOn()) return '';
  var id = ui.listaAtual || '';
  if (estado.listas.some(function(l){ return l.id === id; })) return id;
  var pad = listaPadrao();
  return id === '' && temNenhuma() || !pad ? '' : pad.id;
}
export function podePor(){ return !listasOn() || !!listaDoAdd(); }
export function porBloqueado(){ return estado.listas.length ? 'Abra uma lista para pôr itens.' : 'Crie uma lista para pôr itens.'; }
// «A, B e C»
export function juntaE(ns){ return ns.length > 1 ? ns.slice(0, -1).join(', ') + ' e ' + ns[ns.length - 1] : ns.join(''); }
export function emLista(it, id){ return id && id !== NENHUMA ? arr(it.listas).indexOf(id) >= 0 : !arr(it.listas).length; }
export function naListaAtual(it){ return !listasOn() || emLista(it, listaAtual()); }
// A lista pronta é fixa; o que já foi comprado nesta rodada fica marcado (lista.comprados) até Começar de novo
export function listaObj(id){ return estado.listas.filter(function(l){ return l.id === id; })[0] || null; }
export function idLista(nome){ return (norm(nome).replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 24) || 'lista') + '-' + Date.now().toString(36).slice(-4); }
export function comprado(it, id){ var l = id && listaObj(id); return !!l && arr(l.comprados).indexOf(norm(it.produto)) >= 0; }
// o que falta comprar na lista aberta: a análise (cupom, oportunidades, roteiro) olha só para isso
export function paraComprar(it){ return naListaAtual(it) && !comprado(it, listaAtual()); }
export function nomeLista(id){ var l = estado.listas.filter(function(x){ return x.id === id; })[0]; return l ? l.nome : id === NENHUMA || id === '' ? 'Nenhuma' : ''; }
// o nome com o ícone na frente, no que está escrito (o campo fechado); num botão, o icLista: o emoji da lista no lugar do ícone
export function icLista(id){ var l = listaObj(id); return l && l.icone || IC_PICK.lista; }
function rotuloLista(id){ var l = listaObj(id); return (l && l.icone ? l.icone + ' ' : '') + nomeLista(id); }
function iconesLista(sel){
  return '<div class="lista-icones" role="group" aria-label="Ícone da lista">' + ICONES_LISTA.map(function(ic){
    return '<button type="button" class="pick" data-lic="' + ic + '" aria-pressed="' + (ic === sel) + '">' + ic + '</button>';
  }).join('') + '</div>';
}
var LISTA_ED = null;  // o que está aberto embaixo da barra: {novo: true}, {renomear: id}, {apagar: id} ou {mover: id, alvo, sel}
export function pintaListas(){
  var on = listasOn();
  if (on) garanteListaPadrao();
  var a = listaAtual();
  $('listasWrap').hidden = !on;
  if (!on){ $('listasBar').replaceChildren(); $('listasExtra').replaceChildren(); return; }
  var n = function(id){ return estado.lista.filter(function(it){ return emLista(it, id); }).length; };
  $('listasBar').innerHTML = (temNenhuma() ? '<button type="button" class="pick" data-la="" aria-pressed="' + !a + '">' + icPick(IC_PICK.lista) + '<span>Nenhuma</span> <small class="num">' + n('') + '</small></button>' : '')
    + estado.listas.map(function(l){ return '<button type="button" class="pick" data-la="' + esc(l.id) + '" aria-pressed="' + (a === l.id) + '"' + (l.padrao ? ' title="Lista padrão"' : '') + '>' + icPick(icLista(l.id)) + '<span>' + esc(l.nome) + '</span> <small class="num">' + n(l.id) + '</small></button>'; }).join('')
    + (estado.listas.length < 20 ? '<button type="button" class="pick lista-nova" data-lnova="1"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>Nova lista</button>' : '');
  var ed = LISTA_ED, h = '';
  // A Nova lista, o Editar, o Apagar lista e o Mover itens abrem numa janela da família (o título com o ícone, os campos com título que fecham, as
  // escolhas numa grade do mesmo tamanho, o botão verde na largura, sem o Cancelar: o X, o toque fora e o Voltar fecham); embaixo da barra ficam só
  // as ações
  if (ed && (ed.novo || ed.renomear || ed.apagar || ed.mover != null)) pintaJanelaLista(ed);
  else if (JN && JN.lista) fechaJanela();
  if (!ed){
    var objA = a ? listaObj(a) : null;
    var acoes = [];
    if (a && arr((objA || {}).comprados).length) acoes.push('<button type="button" class="ghost big" data-lrecomecar="' + esc(a) + '">' + bIc('refresh') + 'Começar de novo</button>');
    if (temParaMandar(a)) acoes.push('<button type="button" class="ghost big" data-lmandar="1">' + bIc('manda') + 'Mandar a lista</button>');
    if (n(a) && alvosMover(a).length) acoes.push('<button type="button" class="ghost big" data-lmover="1">' + IC_L.para + 'Mover itens</button>');
    if (objA && !objA.padrao) acoes.push('<button type="button" class="ghost big" data-lpadrao="' + esc(a) + '">' + IC_L.ok + 'Definir como padrão</button>');
    if (a) acoes.push('<button type="button" class="ghost big" data-lren="' + esc(a) + '">' + bIc('edit') + 'Editar</button>');
    if (a && estado.listas.length > 1) acoes.push('<button type="button" class="ghost big perigo" data-ldel="' + esc(a) + '">' + IC_L.lixo + 'Apagar lista</button>');
    if (acoes.length) h = '<div class="i-botoes listas-acoes">' + acoes.join('') + '</div>';
  }
  $('listasExtra').innerHTML = h;
}
export var IC_L = {
  tag:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20.6 13.4l-7.2 7.2a2 2 0 0 1-2.8 0L2 12V2h10l8.6 8.6a2 2 0 0 1 0 2.8z"/><circle cx="7" cy="7" r="1.5"/></svg>',
  smile:'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M8.5 14a4 4 0 0 0 7 0M9 9.5h.01M15 9.5h.01"/></svg>',
  seta:'<svg class="seta" viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>',
  para:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>',
  lista:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6h11M9 12h11M9 18h11"/><path d="M4 6h.01M4 12h.01M4 18h.01"/></svg>',
  mais:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>',
  ok:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>',
  lixo:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6M10 11v6M14 11v6"/></svg>',
  todos:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 12l3 3 6-6M13 12l3 3 6-6"/></svg>',
  opcoes:$('aba-opcoes').querySelector('svg').outerHTML  // o desenho da aba Opções
};
// um campo da janela que fecha pelo título; fechado, o escolhido ao lado (o aparelho lembra os fechados)
function campoLista(k, ic, tit, val, corpo){
  var f = arr(ui.listaFech).indexOf(k) >= 0;
  return '<div class="jn-campo dobravel' + (f ? ' fechado' : '') + '" data-lcampo="' + k + '"><div class="jn-tit" role="button" tabindex="-1" aria-expanded="' + !f + '" data-ldobra="' + k + '">'
    + ic + tit + '<span class="fl-val">· ' + esc(val) + '</span>' + IC_L.seta + '</div>' + corpo + '</div>';
}
function pintaJanelaLista(ed){
  var tit, corpo;
  if (ed.novo || ed.renomear){
    // O nome e o ícone (opcional: tocar de novo tira); a nova com o Adicionar e o Adicionar e abrir outro 1.132.0: lista padrão (sempre há uma; a
    // atual padrão não desmarca, troca-se marcando outra)
    if (ed.icone === undefined) ed.icone = ed.renomear ? (listaObj(ed.renomear) || {}).icone || '' : '';
    if (ed.padrao === undefined) ed.padrao = ed.renomear ? !!(listaObj(ed.renomear) || {}).padrao : !estado.listas.length;
    var padTrava = !!(ed.renomear && (listaObj(ed.renomear) || {}).padrao) || (ed.novo && !estado.listas.length);
    tit = ed.novo ? 'Nova lista' : 'Editar lista';
    corpo = '<form class="jn-form lista-form" id="listaForm" novalidate>'
      + '<div class="jn-campo"><label class="jn-tit" for="listaNome">' + IC_L.tag + 'Nome</label><input class="field" id="listaNome" maxlength="30" aria-required="true" autocomplete="off" enterkeyhint="done" placeholder="Ex.: Compra semanal" value="' + esc(ed.nome != null ? ed.nome : ed.renomear ? nomeLista(ed.renomear) : '') + '"></div>'
      + campoLista('icone', IC_L.smile, 'Ícone', ed.icone || 'Nenhum', iconesLista(ed.icone))
      + campoLista('opcoes', IC_L.opcoes, 'Opções', ed.padrao ? 'Lista padrão' : 'Nenhuma', '<div class="set-row"><div><h3 class="set-t">' + IC_L.lista.replace('<svg ', '<svg class="t-ic" ') + '<label for="listaPadrao">Lista padrão</label></h3><p class="sec-meta">'
        + (padTrava ? 'Esta é a lista padrão. Para trocar, marque outra lista como padrão.' : 'Recebe itens quando nenhuma lista é informada (ex.: pelo CorrerIA).') + '</p></div>'
        + '<input type="checkbox" class="switch" role="switch" id="listaPadrao" data-lpad-chk="1"' + (ed.padrao ? ' checked' : '') + (padTrava ? ' disabled' : '') + '></div>')
      + '<div class="row-form jn-acoes">' + (ed.novo ? '<button type="submit" class="ghost big outro" data-loutro="1">Adicionar e abrir outro</button>' : '')
      + '<button class="btn" type="submit">' + (ed.novo ? IC_L.mais + 'Adicionar' : IC_L.ok + 'Salvar') + '</button></div></form>';
  } else if (ed.apagar){
    tit = 'Apagar lista';
    corpo = '<div class="jn-form"><p class="hint">Apagar a lista ' + esc(nomeLista(ed.apagar)) + '? Os itens não são apagados.</p>'
      + '<div class="row-form jn-acoes"><button type="button" class="ghost big" data-lx="1">Cancelar</button><button type="button" class="ghost big perigo" data-lapagar="' + esc(ed.apagar) + '">' + IC_L.lixo + 'Apagar</button></div></div>';
  } else {
    tit = 'Mover itens';
    var its = estado.lista.filter(function(it){ return emLista(it, ed.mover); }), alvos = alvosMover(ed.mover), k = Object.keys(ed.sel).filter(function(p){ return ed.sel[p]; }).length;
    corpo = '<div class="jn-form lista-mover">'
      // As escolhas da família (.seg.escolhas), 50 px, do mesmo tamanho, a escolhida cheia na cor do app (sem o ✓, como a Lista do Novo item)
      + campoLista('para', IC_L.para, 'Mover para', ed.alvo != null ? rotuloLista(ed.alvo) : 'Nenhuma', '<div class="seg escolhas lm-alvos" role="group" aria-label="Mover para">' + alvos.map(function(id){
          return '<button type="button" data-lmalvo="' + esc(id) + '" aria-pressed="' + (ed.alvo === id) + '">' + icPick(icLista(id)) + '<span>' + esc(nomeLista(id)) + '</span></button>';
        }).join('') + '</div>')
      + campoLista('itens', IC_L.lista, 'Itens', k + ' de ' + its.length, '<div class="seg escolhas lm-todos"><button type="button" data-lmtodos="1" aria-pressed="' + (k === its.length && k > 0) + '">' + IC_L.todos + 'Todos</button></div>'
        + '<ul class="foto-itens lm-itens">' + its.map(function(it){
          var kk = norm(it.produto);
          return '<li><label class="set-line"><input type="checkbox" data-lmit="' + esc(kk) + '"' + (ed.sel[kk] ? ' checked' : '') + '><span>' + esc(it.produto) + '</span></label></li>';
        }).join('') + '</ul>')
      + '<div class="row-form jn-acoes lm-fim"><button type="button" class="btn" data-lmok="1"' + (k && ed.alvo != null ? '' : ' disabled') + '>' + IC_L.para + (k ? 'Mover ' + (k > 1 ? k + ' itens' : '1 item') : 'Mover') + '</button></div></div>';
  }
  if (!JN || !JN.lista){
    abreJanela(tit, 'listasWrap', corpo, cliqueListas);
    JN.lista = true;
    JN.aoFechar = function(){ if (LISTA_ED){ LISTA_ED = null; pintaListas(); } };
    if (ed.novo || ed.renomear){ JN.foto = fotoJn(); JN.salvar = function(){ var f = $('listaForm'); if (f) f.requestSubmit(); }; }
  } else { $('jnTitTxt').textContent = tit; corpoJanela(corpo); }
}
// Mover itens: da lista aberta (ou de Nenhuma) para outra lista (Nenhuma não é destino)
function alvosMover(de){ return estado.listas.filter(function(l){ return l.id !== de; }).map(function(l){ return l.id; }); }
function mudaListas(e){
  var p = e.target.closest('[data-lpad-chk]');
  if (p && LISTA_ED){ LISTA_ED.padrao = p.checked; p.closest('.jn-campo').querySelector('.fl-val').textContent = '· ' + (p.checked ? 'Lista padrão' : 'Nenhuma'); return; }
  var c = e.target.closest('[data-lmit]'); if (!c || !LISTA_ED || LISTA_ED.mover == null) return;
  LISTA_ED.sel[c.dataset.lmit] = c.checked; pintaListas();
}
$('listasWrap').addEventListener('change', mudaListas);
$('janela').addEventListener('change', function(e){ if (JN && JN.lista) mudaListas(e); });
$('listasWrap').addEventListener('click', cliqueListas);
function cliqueListas(e){
  var t = e.target.closest('[data-ldobra]');
  if (t){  // Os campos da janela fecham pelo título; o aparelho lembra
    var cp = t.parentNode, f = !cp.classList.contains('fechado'), l = arr(ui.listaFech).filter(function(x){ return x !== t.dataset.ldobra; });
    cp.classList.toggle('fechado', f); t.setAttribute('aria-expanded', String(!f));
    if (f) l.push(t.dataset.ldobra);
    ui.listaFech = l; salvarUI(); return;
  }
  var b = e.target.closest('button'); if (!b) return;
  if (b.dataset.lmandar) return mandaLista();
  if (b.dataset.lic && LISTA_ED){  // o ícone: o tocado, ou nenhum se já era ele
    LISTA_ED.nome = $('listaNome').value; LISTA_ED.icone = LISTA_ED.icone === b.dataset.lic ? '' : b.dataset.lic; pintaListas(); return;
  }
  if (b.dataset.lmover){ var al = alvosMover(listaAtual()); LISTA_ED = {mover:listaAtual(), alvo:al.length === 1 ? al[0] : null, sel:{}}; pintaListas(); return; }
  if (b.dataset.lmalvo != null && LISTA_ED){ LISTA_ED.alvo = b.dataset.lmalvo; pintaListas(); return; }
  if (b.dataset.lmtodos && LISTA_ED){
    var de = LISTA_ED.mover, todas = estado.lista.filter(function(it){ return emLista(it, de); }), marcar = todas.some(function(it){ return !LISTA_ED.sel[norm(it.produto)]; });
    todas.forEach(function(it){ LISTA_ED.sel[norm(it.produto)] = marcar; }); pintaListas(); return;
  }
  if (b.dataset.lmok && LISTA_ED){
    var ed = LISTA_ED, movidos = estado.lista.filter(function(it){ return emLista(it, ed.mover) && ed.sel[norm(it.produto)]; });
    movidos.forEach(function(it){
      var ls = arr(it.listas).filter(function(id){ return id !== ed.mover; });
      if (ed.alvo && ls.indexOf(ed.alvo) < 0) ls.push(ed.alvo);
      if (ls.length) it.listas = ls; else delete it.listas;
    });
    LISTA_ED = null; setRES_ABERTO({});
    salvar((movidos.length > 1 ? movidos.length + ' itens foram' : '"' + movidos[0].produto + '" foi') + ' para ' + nomeLista(ed.alvo)); pintaLista(); return;
  }
  if (b.dataset.lpadrao){
    var lp = garanteListaPadrao(b.dataset.lpadrao); if (!lp) return;
    salvar(lp.nome + ' agora é a lista padrão'); pintaListas(); return;
  }
  if (b.dataset.lrecomecar){  // Tudo desmarcado para a próxima compra; nenhum item sai da lista
    var lr = listaObj(b.dataset.lrecomecar); if (!lr) return;
    lr.comprados = []; setCOMPRADOS_ABERTO(false);
    salvar(lr.nome + ': pronta para a próxima compra'); tudo(); return;
  }
  if (b.dataset.la != null){ ui.listaAtual = b.dataset.la; salvarUI(); LISTA_ED = null; setRES_ABERTO({}); pintaLista(); pintaLado(); return; }  // O Para comprar da barra lateral ficava o da outra lista
  if (b.dataset.lnova){ LISTA_ED = {novo:true}; pintaListas(); return; }
  if (b.dataset.lren){ LISTA_ED = {renomear:b.dataset.lren}; pintaListas(); return; }
  if (b.dataset.ldel){ LISTA_ED = {apagar:b.dataset.ldel}; pintaListas(); return; }
  if (b.dataset.lx){ LISTA_ED = null; pintaListas(); return; }
  if (b.dataset.lapagar){
    if (estado.listas.length <= 1){ toast('Sempre precisa haver uma lista padrão.'); LISTA_ED = null; pintaListas(); return; }
    var id = b.dataset.lapagar, nome = nomeLista(id), eraPad = !!(listaObj(id) || {}).padrao;
    estado.listas = estado.listas.filter(function(l){ return l.id !== id; });
    var novaPad = garanteListaPadrao();
    estado.lista.forEach(function(it){ if (it.listas){ it.listas = it.listas.filter(function(x){ return x !== id; }); if (!it.listas.length) delete it.listas; } });
    estado.roteiro.listas = estado.roteiro.listas.filter(function(x){ return x !== id; });
    if (ui.listaAtual === id){ ui.listaAtual = novaPad.id; salvarUI(); }
    LISTA_ED = null; salvar(eraPad ? ('Lista ' + nome + ' apagada · ' + novaPad.nome + ' agora é a padrão') : ('Lista ' + nome + ' apagada')); pintaLista(); return;
  }
}
$('listasWrap').addEventListener('submit', enviaLista);
$('janela').addEventListener('submit', function(e){ if (JN && JN.lista) enviaLista(e); });
function enviaLista(e){
  if (e.target.id !== 'listaForm') return;
  e.preventDefault();
  var outro = !!(e.submitter && e.submitter.dataset.loutro);
  var nome = corta($('listaNome').value.trim(), 30), ed = LISTA_ED || {};
  var querPad = $('listaPadrao') ? $('listaPadrao').checked : !!ed.padrao;
  if (!nome){ recusar($('listaNome')); return; }
  if (estado.listas.some(function(l){ return norm(l.nome) === norm(nome) && l.id !== ed.renomear; })){ toast('Já tem uma lista ' + nome + '.'); return; }
  if (ed.renomear){
    estado.listas.forEach(function(l){ if (l.id === ed.renomear){ l.nome = nome; if (ed.icone) l.icone = ed.icone; else delete l.icone; } });
    garanteListaPadrao(querPad ? ed.renomear : null);
    LISTA_ED = null; salvar('Lista salva'); pintaLista(); return;
  }
  var id = idLista(nome);
  var nova = ed.icone ? {id:id, nome:nome, icone:ed.icone} : {id:id, nome:nome};
  estado.listas.push(nova);
  garanteListaPadrao(querPad || estado.listas.length === 1 ? id : null);
  ui.listaAtual = id; salvarUI();
  // A janela fica aberta, limpa, com o aviso
  if (outro){ LISTA_ED = {novo:true}; salvar('Adicionado. Pode adicionar o próximo.'); pintaLista(); if (JN) JN.foto = fotoJn(); return; }
  LISTA_ED = null;
  salvar('Lista ' + nome + ' criada'); pintaLista();
}
