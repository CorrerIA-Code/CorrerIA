/* As marcas. */
import { recarrega } from "../api/search.js";
import { erroMsg, toast } from "../api/server.js";
import { quandoCurto } from "../components/ai-usage.js";
import { GOSTO_DESFAZ, ICO_AMAR, ICO_ODIAR, MARCAS_JN, setGOSTO_DESFAZ } from "../components/nav.js";
import { JN, abreFotoLb, corpoJanela, fechaJanela } from "../components/window.js";
import { $, arr, brl, paintLater } from "../core/boot.js";
import { tudo } from "../core/navigation.js";
import { salvar } from "../core/save.js";
import { estado, setToastT, toastT } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { doHistorico, marcaDesde, medidaTxt } from "../helpers/price-math.js";
import { desenhar, emTexto, html, juntar, keyed, keyedRow, keyedRows, travar, valorVivo } from "../shared/lit.js";
import { dobraTxt, temTudo } from "./ai-memory.js";
import { ICO_AMADO } from "./benefits.js";
import { itemDaLista } from "./chat.js";
import { pintaHist, vaiProHistorico } from "./history.js";
import { setSELL_DESFAZ, toastDesfazer } from "./list.js";
import { nadaAchado } from "./offers.js";
import { pintaAvaliacao, setGOSTOS_EM, setGOSTOS_PG } from "./review.js";
import { GEN_RECEITA } from "./settings-extras.js";

export function segueMarcas(){
  var m = MARCAS_JN;
  if (!m) return;
  clearTimeout(m.t);
  if (m.dado.estado === 'fila' || m.dado.estado === 'buscando') m.t = setTimeout(lerMarcas, 2000);
}
function lerMarcas(){
  var m = MARCAS_JN;
  if (!m) return;
  fetch('api/marcas?item=' + encodeURIComponent(m.item) + (m.troca ? '&genericos_de=' + encodeURIComponent(m.troca.produto) : ''), {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
    if (MARCAS_JN !== m || !j || j.erro) return;
    m.dado = j; pintaMarcas(); segueMarcas();
  }).catch(function(){ segueMarcas(); });
}
function pintaMarcas(){  // o foco fica onde estava: o botão (o Amar e o Odiar redesenham a lista) ou o Procurar, com o que se escreve
  var m = MARCAS_JN;
  if (!m || !JN || JN.marcas !== m) return;
  var a = document.activeElement, de = a && a.closest && a.closest('#jnCorpo') ? (a.dataset.gosto ? '[data-gosto="' + a.dataset.gosto + '"][data-chave="' + a.dataset.chave + '"]' : a.dataset.marcas ? '[data-marcas="' + a.dataset.marcas + '"]' : '') : '';
  var cursor = a && a.id === 'marcaBuscaIn' ? a.selectionStart : null;
  corpoJanela(htmlMarcas(m)); filtraMarcas();
  var b = de && document.querySelector('#jnCorpo ' + de), inp = cursor === null ? null : $('marcaBuscaIn');
  if (inp){ inp.focus({preventScroll:true}); inp.setSelectionRange(cursor, cursor); }
  if (b) b.focus({preventScroll:true});
}
var brokenPhotos = {};  // as fotos que não abriram: fica o quadro vazio
export function markBrokenPhoto(im){ brokenPhotos[im.getAttribute('src')] = true; paintLater(pintaMarcas); }
function puMarca(l){ return l.por_unidade ? brl.format(l.por_unidade) + '/' + (l.unidade === 'un' ? 'un.' : l.unidade) : ''; }
export function botaoGosto(l, g){
  var on = g === 'amei' ? !!l.amado : !!l.odiado;
  var lbl = g === 'amei' ? (on ? 'Tirar dos amados' : 'Amar') : (on ? 'Tirar dos odiados' : 'Odiar');
  return html`<button type="button" class="gosto-btn ${g === 'amei' ? 'amar' : 'odiar'}" data-gosto="${g}" data-chave="${l.chave}" aria-pressed="${on}"
    aria-label="${lbl + ': ' + l.nome}" title="${lbl}">${g === 'amei' ? ICO_AMAR : ICO_ODIAR}</button>`;
}
function linhaMarca(l, gostos){
  var am = !!l.amado, od = !l.amado && !!l.odiado;
  // O tamanho, a loja e, no preço, quanto a mais por litro
  var sub = [l.quantidade ? medidaTxt(l.quantidade, {unidade:l.unidade}) : '', l.marca && norm(l.nome).indexOf(norm(l.marca)) < 0 ? l.marca : '', l.loja + (l.lojas > 1 ? ' e mais ' + (l.lojas - 1) : '')].filter(Boolean).join(' · ');
  var unN = l.unidade === 'L' ? 'litro' : l.unidade === 'kg' ? 'quilo' : 'unidade';
  var contra = l.contra == null ? '' : l.contra === 0 ? 'o menor por ' + unN : '+' + l.contra + '% por ' + unN;
  var foto = l.foto && !brokenPhotos['api/marcas/foto?id=' + l.foto] ? html`<img class="marca-foto" src="api/marcas/foto?id=${l.foto}" data-ver-foto="api/marcas/foto?id=${l.foto}&amp;grande=1" data-ver-tit="${l.nome}" alt="" loading="lazy" title="Ver foto maior">` : html`<span class="marca-foto vazia" aria-hidden="true"></span>`;
  var tag = am ? html`<span class="marca-tag">${ICO_AMADO}Vocês amam</span>` : od ? html`<span class="marca-tag odiada">Vocês não gostam</span>` : '';
  return html`<li class="marca-l${am ? ' amada' : od ? ' odiada' : ''}" data-marca-q="${dobraTxt([l.nome, l.marca, l.loja, sub].filter(Boolean).join(' '))}"><button type="button" class="marca-esc" data-marca-esc="${l.chave}" aria-label="${
    'Escolher ' + l.nome + ', ' + brl.format(l.preco) + ' no ' + l.loja + (am ? '. Vocês amam' : od ? '. Vocês não gostam' : '')}">${foto}<span
    class="marca-txt"><b>${l.nome}</b><small>${sub}</small>${tag}</span><span
    class="marca-preco num"><b>${brl.format(l.preco)}</b>${puMarca(l) ? html`<small>${puMarca(l)}</small>` : ''}${contra ? html`<small class="marca-contra">${contra}</small>` : ''}</span></button>${
    gostos ? html`<span class="marca-gostos">${botaoGosto(l, 'amei')}${botaoGosto(l, 'odiei')}</span>` : ''}</li>`;
}
export function filtraMarcas(){
  var q = dobraTxt((MARCAS_JN && MARCAS_JN.q) || ''), x = $('marcaBuscaX'), ul = $('marcaList'), nada = $('marcaNada');
  if (x) x.hidden = !q;
  if (!ul) return;
  var vis = 0;
  [].forEach.call(ul.children, function(li){
    var ok = !q || temTudo(li.dataset.marcaQ || '', q);
    li.hidden = !ok;
    if (ok) vis++;
  });
  if (nada) nada.hidden = !q || vis > 0;
}
export function htmlMarcas(m){
  var j = m.dado || {}, nome = m.item, ls = arr(j.linhas), anda = j.estado === 'fila' || j.estado === 'buscando', q = m.q || '', h = '';
  if (ls.length){
    h = juntar(h, html`<div class="busca-rapida"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg><input
      type="search" id="marcaBuscaIn" class="field" placeholder="Procurar" aria-label="Procurar nas opções" autocomplete="off" enterkeyhint="search" .value=${valorVivo(q)}><button
      type="button" class="busca-x" id="marcaBuscaX" data-marca-bx aria-label="Limpar a busca" ?hidden=${!q}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button></div>`);
  }
  if (anda) h = juntar(h, html`<p class="hint marca-anda" role="status"><svg class="marca-gira" viewBox="0 0 24 24" aria-hidden="true"><path d="M21 12a9 9 0 1 1-3-6.7"/><path d="M21 4v5h-5"/></svg><span>${
    j.estado === 'fila' ? 'Na fila: a busca das marcas de ' + emTexto(nome) + ' começa quando a de agora terminar.' : 'Buscando ' + emTexto(nome.toLowerCase()) + ' nas lojas com busca no site. Leva cerca de 1 minuto.'}</span></p>`);
  else h = juntar(h, (j.estado === 'erro') ? html`<p class="hint err" role="alert">${j.msg || 'A busca falhou. Tente de novo.'}</p>` : '');
  h = juntar(h, j.aviso_gostos ? html`<p class="hint">${j.aviso_gostos}</p>` : '');  // Os amados e os odiados não vêm: diz por quê
  if (ls.length){
    h = juntar(h, html`<p class="hint">Toque no produto para ele entrar na lista no lugar de «${m.troca ? m.troca.produto : nome}».${m.troca && m.troca.receita ? ' ' + GEN_RECEITA : ''}</p>`);
    h = juntar(h, html`<ul class="marca-list" id="marcaList" data-resultados>${keyedRows(ls.map(function(l){ return keyedRow(l.chave, linhaMarca(l, j.gostos)); }))}</ul>`);
    h = juntar(h, html`<div class="busca-nada" id="marcaNada" role="status" hidden>${nadaAchado('marcaBuscaIn')}</div>`);
  } else if (j.em && !anda && j.estado !== 'erro'){
    h = juntar(h, html`<p class="hint">Não achei ${m.troca ? 'um genérico igual' : nome} nas lojas com busca no site${arr(j.lojas).length ? ' (' + emTexto(j.lojas.join(', ')) + ')' : ''}.${m.troca ? '' : ' Tente com outro nome.'}</p>`);
  }
  h = juntar(h, (j.em && (ls.length || !anda)) ? html`<p class="hint marca-info"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/></svg><span>${arr(j.lojas).length ? 'Em ' + emTexto(j.lojas.join(', ')) + ' · ' : ''}busca de ${quandoCurto(j.em)}.</span></p>` : '');
  return html`<div class="marca-corpo">${h}<div class="row-form jn-acoes"><button type="button" class="ghost big" data-marcas="de-novo" ?disabled=${anda}>Buscar de novo</button></div></div>`;
}
function linhaDe(m, chave){ return arr(m.dado.linhas).filter(function(l){ return l.chave === chave; })[0]; }
export function cliqueMarcas(e){
  var m = MARCAS_JN, b;
  if (!m) return;
  if (e.target.closest('[data-marca-bx]')){ m.q = ''; var inp = $('marcaBuscaIn'); if (inp){ inp.value = ''; inp.focus(); } filtraMarcas(); return; }
  var vf = e.target.closest('[data-ver-foto]');
  if (vf){ e.preventDefault(); e.stopPropagation(); abreFotoLb(vf.dataset.verFoto, vf.dataset.verTit || ''); return; }
  if ((b = e.target.closest('[data-gosto]'))){ marcaGosto(linhaDe(m, b.dataset.chave), b.dataset.gosto, b); return; }
  if ((b = e.target.closest('[data-marca-esc]'))){ escolheMarca(m, linhaDe(m, b.dataset.marcaEsc), b); return; }
  if (!(b = e.target.closest('[data-marcas]')) || b.disabled) return;
  travar(b);
  fetch('api/marcas', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({item:m.item, de_novo:true, genericos_de:m.troca ? m.troca.produto : ''})})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'Não consegui começar a busca. Tente de novo.'); return j; }); })
    .then(function(j){ if (MARCAS_JN === m){ m.dado = j; pintaMarcas(); segueMarcas(); } })
    .catch(function(err){ b.disabled = false; toast(erroMsg(err)); });
}
// escolher: o servidor põe os preços da linha com o nome do produto; aqui, o item da lista troca de nome (como o similar)
function escolheMarca(m, l, b){
  if (!l || b.disabled) return;
  var sai = m.troca ? m.troca.produto : m.item;
  if (itemDaLista(sai) < 0){ toast('"' + sai + '" não está mais na lista.'); return; }
  if (norm(l.nome) !== norm(sai) && itemDaLista(l.nome) >= 0){ toast('"' + l.nome + '" já está na lista'); return; }
  travar(b);
  fetch('api/marcas/escolher', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({item:m.item, chave:l.chave})})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'Não consegui guardar a escolha. Tente de novo.'); return j; }); })
    .then(function(j){
      var i = itemDaLista(sai);
      if (i < 0) return;
      var it_ = estado.lista[i], velho = it_.produto;
      setSELL_DESFAZ(JSON.stringify({lista:estado.lista, historico:estado.historico, listas:estado.listas, reposicao:estado.reposicao}));
      vaiProHistorico([{produto:velho, compras:arr(it_.compras).slice(), ean:it_.ean, foto:it_.foto}]);
      doHistorico(it_, j.produto);
      estado.listas.forEach(function(x){ x.comprados = arr(x.comprados).map(function(k){ return k === norm(velho) ? norm(j.produto) : k; }); });
      it_.produto = j.produto; it_.desde = marcaDesde(); delete it_.escolha; delete it_.similares; delete it_.ean; delete it_.foto;
      if (j.ean) it_.ean = j.ean;
      fechaJanela();
      salvar(false).then(function(){ recarrega(true); });
      toastDesfazer('"' + velho + '" trocado por "' + j.produto + '"'); tudo(); pintaHist();
    })
    .catch(function(e){ b.disabled = false; toast(erroMsg(e)); });
}
// o Amar e o Odiar: gravam no InventarIA (pelo servidor); a lista se reordena na hora; o Desfazer manda o de antes
function postGosto(corpo){
  return fetch('api/gostos', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(corpo)})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'O InventarIA não respondeu. Tente de novo.'); return j; }); })
    .then(function(j){ setGOSTOS_PG(Object.assign({}, j.gostos, {ligados:true})); setGOSTOS_EM(Date.now()); lerMarcas(); pintaAvaliacao(); recarrega(true); return j; });
}
export function marcaGosto(l, g, b){
  if (!l || b.disabled) return;
  var on = b.getAttribute('aria-pressed') === 'true', atual = g === 'amei' ? l.amado : l.odiado;
  var corpo = on ? {nome:atual.nome, tipo:atual.tipo || 'produto', gosto:''} : {nome:l.nome, tipo:'produto', gosto:g};
  var onde = g === 'amei' ? 'amados' : 'odiados';
  travar(b);
  postGosto(corpo).then(function(j){
    var antes = Object.assign({nome:corpo.nome, tipo:corpo.tipo}, j.antes || {gosto:''});
    toastGosto('"' + corpo.nome + '" ' + (on ? 'saiu dos ' : 'entrou nos ') + onde, function(){ postGosto(antes).then(function(){ toast('Desfeito'); }).catch(function(e){ toast(erroMsg(e)); }); });
  }).catch(function(e){ b.disabled = false; toast(erroMsg(e)); });
}
function toastGosto(msg, desfazer){
  var t = $('toast');
  desenhar(keyed({}, html`${msg} <button type="button" class="link toast-a" id="gostoDesfazer"><svg class="toast-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 14 4 9l5-5"/><path d="M4 9h11a5 5 0 0 1 0 10h-3"/></svg>Desfazer</button>`), t);
  t.hidden = false; t.classList.add('com-acao'); setGOSTO_DESFAZ(desfazer);
  clearTimeout(toastT); setToastT(setTimeout(function(){ t.hidden = true; t.classList.remove('com-acao'); }, 7000));
}
$('toast').addEventListener('click', function(e){
  if (!e.target.closest('#gostoDesfazer') || !GOSTO_DESFAZ) return;
  var f = GOSTO_DESFAZ; setGOSTO_DESFAZ(null);
  this.hidden = true; this.classList.remove('com-acao');
  f();
});
