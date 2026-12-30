/* Configurações › Opções. */
import { recarrega } from "../api/search.js";
import { erroMsg, toast } from "../api/server.js";
import { carregaIAs, carregaUso, pintaUso, quandoCurto } from "../components/ai-usage.js";
import { PRAZOS, ligaPrazo, pintaPrazo, prazoTxt, prontosDias, virgula } from "../components/custom-field.js";
import { IC_PICK } from "../components/icons.js";
import { pintaLado } from "../components/nav.js";
import { $, arr } from "../core/boot.js";
import { salvar } from "../core/save.js";
import { COMB_TIPOS, ETHANOL_LIMIT, ETHANOL_RANGE, MODO, estado, ethanolLimit } from "../core/state.js";
import { daCasa, noSite } from "../shared/house.js";
import { desenhar, html, juntar, nothing, pedacos, travar } from "../shared/lit.js";
import { PALETA } from "../shared/palette.js";
import { MEM, pintaMemoria, setMEM } from "./ai-memory.js";
import { pintaBackups } from "./backups.js";
import { fechaChat } from "./chat.js";
import { AV_PESSOAS, IC_MANDAR, IC_PESSOA, IC_USERS, combSel, pessoasAviso, pintaComb, semRespostaTxt, tentaAqui } from "./fuel.js";
import { pintaIntegSt, recarregaGemini } from "./integrations.js";
import { pintaLista } from "./list.js";
import { garanteListaPadrao } from "./lists.js";
import { pintaOfertasTela } from "./offers.js";
import { pintaRepOpcoes } from "./restock.js";
import { picks } from "./settings-look.js";
import { CHAT, carregaVoz } from "./speak.js";
import { pintaLojas, renderFlyers } from "./stores.js";

function quemRecebe(k, tipo){
  var P = AV_PESSOAS, para = arr(estado[k + '_para']), eu = P && P.pessoas ? P.pessoas.filter(function(p){ return p.eu; })[0] : null;
  var h = juntar(html`<div class="sub-lbl">${IC_USERS}Quem recebe</div>`);
  if (P === undefined) h = juntar(h, html`<p class="sec-meta">Procurando as pessoas da casa…</p>`);
  else if (!P || !P.pessoas) h = juntar(h, html`<p class="sec-meta">${(P && P.erro) || 'Não consegui ver as pessoas da casa.'}</p>`);
  else if (!P.pessoas.length) h = juntar(h, html`<p class="sec-meta">${daCasa().ha ? 'Nenhuma pessoa da casa no Home Assistant.' : 'Nenhuma pessoa cadastrada no site.'}</p>`);
  else {
    // A pessoa com a cor da CronologIA (p.cor, achada pelo nome no servidor) tem o pontinho no lugar do ícone e, marcada, o fundo clarinho e a borda
    // na cor (.pick.pcor); sem cor, como antes
    h = juntar(h, html`<div class="picks quem" role="group" aria-label="Quem recebe" data-quem="${k}">${P.pessoas.map(function(p){
      var c = PALETA.filter(function(x){ return x.id === p.cor; })[0];
      return html`<button type="button" class="pick${c ? ' pcor' : ''}" style=${c ? '--c:' + c.fill : nothing} data-v="${p.id}" aria-pressed="${para.indexOf(p.id) >= 0}">${c ? html`<span class="pdot" aria-hidden="true"></span>` : IC_PESSOA}<span>${p.nome}</span>${p.celular ? '' : html`<small>sem celular</small>`}</button>`;
    })}</div>`);
    var sem = P.pessoas.filter(function(p){ return para.indexOf(p.id) >= 0 && !p.celular; }).map(function(p){ return p.nome; });
    h = juntar(h, sem.length ? html`<p class="sec-meta">Sem celular para ${sem.join(' e ')}: ${daCasa().comoLigar}</p>` : '');
  }
  // O porquê do Testar desligado numa dica embaixo (no celular o title não aparece), com os textos do CorrerIA no site, o login já é a pessoa: falta
  // só ligar os avisos em A sua conta
  var pq = !P || !P.pessoas ? '' : !eu && daCasa().ha ? 'Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).' : eu && eu.celular ? '' : daCasa().semCelular;
  return juntar(h, html`<div class="row-form larga"><button type="button" class="ghost big" data-testar="${tipo}" ?disabled=${!(eu && eu.celular)}>${IC_MANDAR}Testar no meu celular</button></div>`,
    pq ? html`<p class="sec-meta op-porque">${pq}</p>` : '');
}
export function pintaOpLojas(){
  if (!$('opLojasCada') || !estado) return;
  pintaPrazo('opLojasCada'); pintaPrazo('opBenCada');
  [['lojas', 'opLojas', 'lojas'], ['ben', 'opBen', 'beneficios'], ['baixou', 'opBaixou', 'baixou']].forEach(function(x){
    var cada = x[0] === 'baixou' || estado[x[0] + '_cada'] > 0, av = estado[x[0] + '_aviso'] === true, q = $(x[1] + 'Quem');
    $(x[1] + 'AvisoOp').hidden = !cada;
    $(x[1] + 'Aviso').checked = av;
    q.hidden = !(cada && av);
    if (cada && av){ pessoasAviso(); desenhar(quemRecebe(x[0], x[2]), q); }
  });
}
// as buscas sozinhas: lojas_cada, ben_cada e, comb_cada: os dias, que o servidor confere
[['opLojasCada', 'lojas_cada', 'Encontrar lojas', [0, 7, 15, 30]], ['opBenCada', 'ben_cada', 'Procurar os benefícios', [0, 30, 60, 90]], ['opCombCada', 'comb_cada', 'O preço', [0, 7, 15, 30]]].forEach(function(x){
  ligaPrazo(x[0], {prontos:prontosDias(x[3]), un:['dia'], rot:'A cada quantos dias', valor:function(){ return {n:estado[x[1]] || 0, un:'dia'}; },
    guarda:function(p){ estado[x[1]] = p.n; salvar(p.n ? x[2] + ' a cada ' + prazoTxt(p.n, 'dia') : x[2] + ' só quando você pedir'); pintaOpLojas(); }});
});
[['opLojasAviso', 'lojas'], ['opBenAviso', 'ben'], ['opBaixouAviso', 'baixou']].forEach(function(x){
  $(x[0]).addEventListener('change', function(){
    estado[x[1] + '_aviso'] = this.checked;
    salvar(this.checked ? 'Aviso no celular ligado' : 'Aviso no celular desligado'); pintaOpLojas();
  });
});
$('opLojasSec').addEventListener('click', function(e){
  var b = e.target.closest('[data-quem] .pick');
  if (b){
    var k = b.parentNode.getAttribute('data-quem') + '_para', l = arr(estado[k]).slice(), i = l.indexOf(b.dataset.v);
    if (i >= 0) l.splice(i, 1); else l.push(b.dataset.v);
    estado[k] = l; salvar('Quem recebe salvo'); pintaOpLojas(); return;
  }
  var t = e.target.closest('[data-testar]');
  if (!t) return;
  if (MODO !== 'addon'){ toast('No Home Assistant, o aviso chega no seu celular.'); return; }
  travar(t);
  fetch('api/avisos/testar', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({tipo:t.dataset.testar})})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'O aviso não foi.'); return j; }); })
    .then(function(){ toast('Aviso enviado para o seu celular.'); }, function(err){ toast(erroMsg(err)); })
    .then(function(){ t.disabled = false; });
});
export function pintaOpComb(){
  picks('opComb', COMB_TIPOS.map(function(t){ return {id:t[0], nome:t[1], ic:IC_PICK.comb}; }), combSel());
  pintaPrazo('opCombCada');
  $('opEthanol').placeholder = ETHANOL_LIMIT; $('opEthanol').value = estado.etanol_ate || '';
}
$('opEthanol').addEventListener('input', function(){ var v = this.value.replace(/\D/g, ''); if (v !== this.value) this.value = v; });
$('opEthanol').addEventListener('change', function(){
  var n = ethanolLimit(this.value);
  if (this.value && !n){ toast('Ponha um número de ' + ETHANOL_RANGE[0] + ' a ' + ETHANOL_RANGE[1] + '.'); pintaOpComb(); return; }
  estado.etanol_ate = n;
  salvar('O etanol compensa até ' + (n || ETHANOL_LIMIT) + '% da gasolina'); pintaOpComb();
});
$('opComb').addEventListener('click', function(e){
  var b = e.target.closest('.pick'); if (!b) return;
  var sel = combSel(), k = b.dataset.v, i = sel.indexOf(k);
  if (i >= 0 && sel.length === 1){ toast('Deixe pelo menos um combustível.'); return; }
  if (i >= 0) sel.splice(i, 1); else sel.push(k);
  estado.combustiveis = sel.length === COMB_TIPOS.length ? [] : COMB_TIPOS.map(function(t){ return t[0]; }).filter(function(x){ return sel.indexOf(x) >= 0; });
  salvar('Combustíveis salvos'); pintaOpComb(); pintaComb();
});
export function carregaMemoria(){
  if (!iaOn()){ return; }
  if (MODO !== 'addon'){
    setMEM(MEM || {lista:[{id:'m1', texto:'O café é sempre o da marca azul', em:'2026-11-02T09:30:00-0300', app:'EconomIA', quem:'Ana'}], max:60});
    pintaMemoria(); return;
  }
  fetch('api/memoria-ia', {cache:'no-store', priority:'low'}).then(function(r){ return r.json(); }).then(function(j){ setMEM(j); pintaMemoria(); }).catch(function(){});
}

// ----- Usar IA, Sensores no Home Assistant e Opções: valem para todos os aparelhos -----
export function iaOn(){ return !estado || estado.usar_ia !== false; }
export function pintaAjustes(){
  var on = iaOn();
  document.documentElement.classList.toggle('sem-ia', !on);
  if (!on && CHAT && CHAT.aberto) fechaChat();
  $('usarIA').checked = on; $('iaDet').hidden = !on;
  $('usarIATxt').textContent = 'Buscar preços na internet, ler fotos e encartes, Conversar e Falar.';
  $('sensores').checked = estado.sensores;
  pintaCorreria();
  $('bkOnde').textContent = daCasa().backups('EconomIA');
if (noSite()) $('dadosOnde').textContent = daCasa().dados('economia');
if (!daCasa().ha) $('zeroLista').textContent = 'do site';
$('sensoresTxt').textContent = 'O que o EconomIA acompanha aparece no Home Assistant, para usar em painéis e automações.';  // O texto da família
  $('sensLista').hidden = !estado.sensores;
  $('opItens').checked = estado.opcoes.itens_sem_preco; $('opEncartes').checked = estado.opcoes.encartes_auto; $('opListas').checked = estado.opcoes.listas;
  $('opDiretas').checked = estado.opcoes.lojas_diretas; $('opFolhetos').checked = estado.opcoes.folhetos; $('bkAuto').checked = estado.opcoes.backup_auto !== false;
  pintaRepOpcoes();
  $('onEntrega').checked = estado.online.mercados_entrega;
  pintaEntregaKm();
  pintaEtapas();
}
// a ordem da busca (fim de Mais › Lojas) mostra só as etapas ligadas em Mais › Configurações › Opções
function pintaEtapas(){
  var r = document.documentElement, o = estado.opcoes;
  r.classList.toggle('sem-diretas', !o.lojas_diretas); r.classList.toggle('sem-folhetos', !o.folhetos); r.classList.toggle('sem-itens', !o.itens_sem_preco);
}
// lojas com busca direta: se atendem o CEP e qual loja
var DIRETAS = null;
export function carregaDiretas(){
  var el = $('opDiretasSt'), det = $('opDiretasLojas');
  det.hidden = true;
  if (MODO !== 'addon'){ el.className = 'ia-st ok'; el.textContent = 'No Home Assistant, aqui aparece qual loja de cada mercado atende o seu CEP.'; return; }
  if (!estado.cep){ el.className = 'ia-st'; el.textContent = 'Salve o CEP em Configurações › Casa para ver as lojas.'; return; }
  el.className = 'ia-st'; el.textContent = 'Verificando as lojas do seu CEP…';
  fetch('api/lojas-diretas', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
    DIRETAS = arr(j.lojas); tentaAqui(el);
    var ok = DIRETAS.filter(function(l){ return l.atende || l.paginas; });
    el.className = 'ia-st' + (ok.length ? ' ok' : '');
    // Cada loja numa linha, recolhidas em Lojas (n): abertas, só se a pessoa quiser ver
    el.textContent = !DIRETAS.length ? 'Nenhuma loja com busca direta.' : ok.length === DIRETAS.length ? (ok.length === 1 ? '1 loja com preço direto.' : 'Todas as ' + ok.length + ' lojas com preço direto.') : ok.length + ' de ' + DIRETAS.length + (DIRETAS.length === 1 ? ' loja' : ' lojas') + ' com preço direto.';
    det.hidden = !DIRETAS.length;
    det.querySelector('summary').textContent = 'Lojas (' + DIRETAS.length + ')';
    desenhar(pedacos(DIRETAS.map(function(l){ return html`<li><b>${l.nome}</b>: ${l.paginas ? 'pelas páginas de produto' : l.atende ? (l.loja ? 'loja ' + l.loja : 'atende o seu CEP') : l.atende === false ? 'não atende o seu CEP' : 'sem resposta agora'}</li>`; })), det.querySelector('ul'));
  }).catch(function(e){ el.className = 'ia-st'; el.textContent = semRespostaTxt(e); tentaAqui(el, 'diretas'); });
}
$('usarIA').addEventListener('change', function(){
  estado.usar_ia = this.checked;
  var sv = salvar(this.checked ? 'IA ligada' : 'IA desligada');
  if (sv && sv.then) sv.then(recarregaGemini);  // O Para reconhecer o mesmo produto e o Esse preço está bom? valem com o Usar IA
  pintaAjustes(); carregaVoz(); carregaMemoria(); pintaLista(); pintaLado(); pintaLojas(); pintaIntegSt(); pintaOfertasTela();
  if (this.checked){ carregaIAs(); carregaUso(); }
});
// ----- CorrerIA: os apps no WhatsApp e em qualquer IA com MCP (sem depender da IA daqui) -----
export var CORRERIA_ST = null;
export function setCORRERIA_ST(v) { return (CORRERIA_ST = v); }
export function pintaCorreria(){
  var on = !!(estado && estado.correria), u = CORRERIA_ST && CORRERIA_ST.ultimo;
  $('correria').checked = on;
  // embaixo da chave, o que o recurso faz (nunca «Ligado» ou «Desligado»). O que a pessoa faz; ligado, o último uso ou, sem uso, o que
  // fazer
  $('correriaTxt').textContent = 'Veja e mude a lista de compras pela Conversa do CorrerIA, pelo WhatsApp ou por outra IA.';
  $('correriaUso').hidden = !on;
  $('correriaUso').textContent = !on ? '' : u ? 'Último uso: ' + u.app + ', ' + quandoCurto(u.em) + '.' : 'Nenhum pedido. Faça um pedido na Conversa do CorrerIA.';
}
$('correria').addEventListener('change', function(){
  estado.correria = this.checked;
  if (CORRERIA_ST) CORRERIA_ST.ligada = this.checked;
  // O Claude e o Gemini do CorrerIA vêm e vão nas caixas das IAs. O Gemini pelo CorrerIA do Para reconhecer o mesmo produto depende desta
  salvar(this.checked ? 'CorrerIA ligado' : 'CorrerIA desligado').then(function(){ if (estado.usar_ia){ carregaIAs(); carregaVoz(); } recarregaGemini(); }); pintaCorreria();
});
$('sensores').addEventListener('change', function(){
  estado.sensores = this.checked; salvar(this.checked ? 'Sensores ligados' : 'Sensores desligados'); pintaAjustes(); pintaUso();
});
$('opItens').addEventListener('change', function(){ estado.opcoes.itens_sem_preco = this.checked; salvar('Opção salva'); pintaEtapas(); });
$('opListas').addEventListener('change', function(){
  estado.opcoes.listas = this.checked;
  if (this.checked){
    if (!estado.listas.length) estado.listas.push({id:'compras', nome:'Compras', padrao:true, comprados:[]});
    else garanteListaPadrao();
  }
  salvar(this.checked ? 'Listas ligadas' : 'Listas desligadas'); pintaLista();
});
$('opEncartes').addEventListener('change', function(){ estado.opcoes.encartes_auto = this.checked; salvar('Opção salva'); });
$('bkAuto').addEventListener('change', function(){ estado.opcoes.backup_auto = this.checked ? undefined : false; pintaBackups(); salvar(this.checked ? 'Backup sozinho ligado' : 'Backup sozinho desligado'); });
$('opDiretas').addEventListener('change', function(){ estado.opcoes.lojas_diretas = this.checked; salvar(this.checked ? 'Busca direta ligada' : 'Busca direta desligada'); pintaEtapas(); pintaLista(); });
$('opFolhetos').addEventListener('change', function(){ estado.opcoes.folhetos = this.checked; salvar(this.checked ? 'Folhetos ligados' : 'Folhetos desligados'); pintaEtapas(); renderFlyers(); });
$('onEntrega').addEventListener('change', function(){
  estado.online.mercados_entrega = this.checked; salvar(this.checked ? 'Mercados que entregam: ligado' : 'Mercados que entregam: desligado');
  pintaEntregaKm(); if (this.checked) atualizaRegiao();
});
// Até quantos km procurar os mercados que entregam (só as distâncias maiores que a da casa); Em botões, e pelo Outro qualquer uma maior que a da
// casa, até 50 km (o entrega_km do servidor)
function kmsEntrega(){ return [10, 15, 20, 30, 50].filter(function(k){ return k > estado.raio_km; }); }
export function kmEntrega(){ var ks = kmsEntrega(), k = estado.online.entrega_km; return k > estado.raio_km && k <= 50 ? k : ks.indexOf(15) >= 0 ? 15 : ks[0]; }
export function kmProntos(ks){ return ks.map(function(k){ return {id:String(k), n:k, un:'km'}; }); }
function pintaEntregaKm(){
  var c = PRAZOS.entregaKm, ks = kmsEntrega();
  if (c.prontos.length !== ks.length){ c.prontos = kmProntos(ks); desenhar(nothing, $('entregaKm')); }  // a da casa mudou
  pintaPrazo('entregaKm');
  $('entregaKmG').hidden = !estado.online.mercados_entrega || !ks.length;
}
export function atualizaRegiao(){
  if (MODO !== 'addon') return;
  var msg = $('entregaMsg'); msg.className = 'hint'; msg.textContent = 'Procurando mercados até ' + virgula(kmEntrega()) + ' km e se entregam no seu CEP…';
  fetch('api/regiao/atualizar', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({entrega_km:kmEntrega(), mercados_entrega:estado.online.mercados_entrega})})
    .then(function(r){ return r.json(); })
    .then(function(j){ msg.className = 'hint ' + (j.ok ? 'ok' : 'err'); msg.textContent = j.msg || ''; recarrega(); })
    .catch(function(e){ msg.className = 'hint err'; msg.textContent = erroMsg(e); });
}
