/* A IA nas Configurações e o Esse preço está bom?. */
import { erroMsg, lida, semHA, toast } from "../api/server.js";
import { IAS, IA_ST, carregaIAs, centralSaiu, nomeIA, pintaUso } from "../components/ai-usage.js";
import { pintaVoz, setVOZ_ST } from "../components/voice.js";
import { $, arr, esc } from "../core/boot.js";
import { salvar } from "../core/save.js";
import { MODO, estado } from "../core/state.js";
import { abreLink } from "../helpers/price-math.js";
import { IA_CENTRAL } from "../shared/ai-usage.js";
import { daCasa } from "../shared/house.js";
import { mudaMemoria } from "./ai-memory.js";
import { PB, PB_PEDE, pintaPrecoBom } from "./integrations.js";
import { carregaVoz } from "./speak.js";

export function blocoPrecoBom(id){
  if (PB_PEDE[id]) return '<p class="hint pb" aria-live="polite">Procurando o preço no Brasil…</p>';
  var r = PB[id];
  if (!r) return '';
  if (!r.ok) return '<p class="hint pb" aria-live="polite">' + esc(r.msg || 'Não consegui saber agora. Tente de novo.') + '</p>';
  var cls = r.veredito === 'bom' ? 'chip selo' : r.veredito === 'caro' ? 'chip warn' : 'chip';
  var fontes = arr(r.fontes).slice(0, 3).map(function(f){ return abreLink({url:f.url}, 'site', esc(f.titulo)); }).join(' · ');
  return '<div class="pb" aria-live="polite"><p class="pb-t"><span class="' + cls + '">' + esc({bom:'Bom', normal:'Normal', caro:'Caro'}[r.veredito] || '') + '</span> ' + esc(r.texto) + '</p>'
    + (fontes ? '<p class="hint">Fontes: ' + fontes + '</p>' : '') + '</div>';
}
// ----- Comparar pelo sentido (o Gemini pelo CorrerIA; A chave da família; O Para reconhecer o mesmo produto do cartão da IA). Sem a central do
// CorrerIA, a caixa fica no Nenhuma, sem toque, e a frase diz o que fazer -----
var SENT_TXT = 'Acerta qual oferta é de cada item: «ovo» não traz «Ovomaltine».';
function sentSt(msg, ok){ var el = $('sentSt'); el.className = 'ia-st' + (ok === true ? ' ok' : ok === false ? ' erro' : ''); el.textContent = msg || SENT_TXT; }
export function pintaSentido(j){
  var s = (j && j.sentido) || {}, cor = s.correria || {};
  $('iaSentido').value = s.modo ? 'correria' : 'desligado'; $('iaSentido').disabled = !cor.ok;
  if (!cor.ok) sentSt(cor.msg || '', false);
  else sentSt(s.modo && s.erro ? s.erro : '', s.modo && s.erro ? false : null);
}
// ao escolher o Gemini, um pedido de teste: o que deu fica embaixo da caixa
function testaSentido(){
  sentSt('Testando o Gemini pelo CorrerIA…');
  fetch('api/integracoes/testar', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({servico:'sentido'})})
    .then(function(r){ return r.json(); }).then(function(j){ sentSt(j.msg || 'O Gemini pelo CorrerIA não respondeu. Tente de novo.', !!j.ok); })
    .catch(function(){ sentSt(semHA(true), false); });
}
$('iaSentido').addEventListener('change', function(){
  var el = this, v = el.value, antes = v === 'correria' ? 'desligado' : 'correria';
  if (MODO !== 'addon'){ el.value = antes; toast('Só no Home Assistant'); return; }
  fetch('api/integracoes', {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify({sentido:v})})
    .then(function(r){ return lida(r, 'Não consegui salvar. Tente de novo.'); }).then(function(j){
      estado.sentido = v; pintaSentido(j); pintaPrecoBom(j);
      toast('IA para reconhecer o mesmo produto nas lojas e ofertas: ' + el.options[el.selectedIndex].text);
      if (v === 'correria' && ((j.sentido || {}).correria || {}).ok) testaSentido();
    }, function(e){ el.value = antes; sentSt(erroMsg(e), false); });
});
export function pintaIA(){
  var t = (IAS && arr(IAS.tarefas)) || [], a = (IAS && arr(IAS.agentes)) || [], ia = estado.ia;
  // os nomes da família («Claude pelo CorrerIA»), os mesmos do Uso da IA e da escolhida que saiu
  var c = ((IAS && arr(IAS.centrais)) || []).map(function(x){ return {id:x.id, nome:IA_CENTRAL[x.id] || x.nome, pesquisar:x.pesquisar === true}; });
  // O CorrerIA que pesquisa (o 1.138.0) põe o Claude e o Gemini de lá também na de pesquisar, como no InventarIA 1.188.0
  var cp = c.filter(function(x){ return x.pesquisar; }), convPesq = cp.some(function(x){ return x.id === ia.conversa; });
  var opt = function(x, pre){ return '<option value="' + esc(x.id) + '">' + esc(pre + x.nome) + '</option>'; };
  // A escolhida que saiu fica na caixa só com o nome (o «(não encontrada)» cortava a 390 px); o porquê, no alto do cartão
  var extra = function(v, lista){ return v && !lista.some(function(x){ return x.id === v; }) ? '<option value="' + esc(v) + '">' + esc(nomeIA(v)) + '</option>' : ''; };
  // A IA de cada uso, como nos outros apps; a de fotos e a de pesquisar vazias são a de conversar 1.119.0: com o CorrerIA ligado, o Claude e o
  // Gemini de lá em conversar e em ler fotos e PDFs; em pesquisar, só pelo CorrerIA que pesquisa: sem ele, com a de conversar pelo CorrerIA, a de
  // pesquisar vazia é a padrão do Home Assistant
  $('iaConversa').innerHTML = '<option value="">' + (daCasa().ha ? 'Padrão do Home Assistant' : 'Escolha uma') + '</option>' + t.concat(c).map(function(x){ return opt(x, ''); }).join('') + extra(ia.conversa, t.concat(c));
  $('iaBusca').innerHTML = '<option value="">' + (IA_CENTRAL[ia.conversa] && !convPesq && daCasa().ha ? 'Padrão do Home Assistant' : 'Igual à de conversar') + '</option>' + t.map(function(x){ return opt(x, 'Tarefa de IA: '); }).join('') + a.map(function(x){ return opt(x, 'Assistente: '); }).join('') + cp.map(function(x){ return opt(x, ''); }).join('') + extra(ia.busca, t.concat(a, cp));
  $('iaFotos').innerHTML = '<option value="">Igual à de conversar</option>' + t.map(function(x){ return opt(x, x.anexos ? '' : '(não lê imagens) '); }).join('') + c.map(function(x){ return opt(x, ''); }).join('') + extra(ia.fotos, t.concat(c));
  $('iaConversa').value = ia.conversa || ''; $('iaBusca').value = ia.busca; $('iaFotos').value = ia.fotos;
  var sumiu = IAS && !IAS.falhou ? [[ia.conversa, c], [ia.fotos, c], [ia.busca, cp]].filter(function(v){ return IA_CENTRAL[v[0]] && !v[1].some(function(x){ return x.id === v[0]; }); }).map(function(v){ return v[0]; })[0] : '';
  $('iaComo').hidden = daCasa().ha || !IAS || !!IAS.falhou || !!(t.length || c.length);  // sem o Home Assistant e sem o CorrerIA: os passos
  [].forEach.call(document.querySelectorAll('#iaDet .set-row'), function(el){ el.hidden = !$('iaComo').hidden; });
  $('iaMotivo').hidden = !sumiu; $('iaMotivo').textContent = sumiu ? centralSaiu(sumiu) : '';
  // A dica fixa do Gemini saiu, como nos outros apps; o que ligar no Home Assistant vem no aviso de quando a pesquisa falha (o como_busca)
  var fotosC = IA_CENTRAL[ia.fotos || ia.conversa];
  [['busca', 'iaBuscaSt', 'Toque em Verificar de novo para testar.'], ['fotos', 'iaFotosSt', fotosC ? 'Usando o ' + fotosC + '.' : daCasa().ha ? 'Usando a IA preferida do Home Assistant.' : 'Escolha a IA em Para conversar.']].forEach(function(x){
    var st = IA_ST[x[0]], el = $(x[1]);
    el.className = 'ia-st' + (st && st.ok === true ? ' ok' : st && st.ok === false ? ' erro' : '');
    el.textContent = st ? st.msg : x[2];
  });
  pintaUso();
}
export function testaIA(uso){
  IA_ST[uso] = {ok:null, msg:uso === 'busca' ? 'Testando a busca na web… pode levar até um minuto.' : 'Verificando…'}; pintaIA();
  if (MODO !== 'addon'){
    setTimeout(function(){ IA_ST[uso] = {ok:true, msg:uso === 'busca' ? 'Pronta para buscar ofertas.' : 'Pronta para ler fotos.'}; pintaIA(); }, 700);
    return;
  }
  fetch('api/testar-ia', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({uso:uso})})
    .then(function(r){ return r.json(); }).then(function(j){ IA_ST[uso] = j; pintaIA(); })
    .catch(function(){ IA_ST[uso] = {ok:false, msg:semHA()}; pintaIA(); });
}
$('iaConversa').addEventListener('change', function(){
  estado.ia.conversa = this.value; IA_ST.fotos = null; IA_ST.busca = null;
  salvar('IA para conversar: ' + this.options[this.selectedIndex].text); pintaIA();
});
$('iaBusca').addEventListener('change', function(){
  estado.ia.busca = this.value; IA_ST.busca = null;
  salvar('IA para pesquisar na internet: ' + this.options[this.selectedIndex].text); pintaIA();
  setTimeout(function(){ testaIA('busca'); }, 800);
});
$('iaFotos').addEventListener('change', function(){
  estado.ia.fotos = this.value; IA_ST.fotos = null;
  salvar('IA para ler fotos e PDFs: ' + this.options[this.selectedIndex].text); pintaIA();
  setTimeout(function(){ testaIA('fotos'); }, 800);
});
$('iaTestar').addEventListener('click', function(){ carregaIAs(); testaIA('busca'); testaIA('fotos'); carregaVoz(); if ($('iaSentido').value === 'correria' && !$('iaSentido').disabled) testaSentido(); });
$('vozTestar').addEventListener('click', function(){ setVOZ_ST(null); pintaVoz(); carregaVoz(true); });
$('memSalvar').addEventListener('click', function(){ mudaMemoria({acao:'nova', texto:$('memTexto').value}, 'A IA vai lembrar'); });
$('memLista').addEventListener('click', function(ev){
  var b = ev.target.closest ? ev.target.closest('[data-mem]') : null;
  if (b) mudaMemoria({acao:'apagar', id:b.getAttribute('data-mem')}, 'Apagado da memória');
});
$('iaVoz').addEventListener('change', function(){
  estado.ia.voz = this.value; setVOZ_ST(null); pintaVoz();
  salvar('Fala para texto: ' + this.options[this.selectedIndex].text);
  setTimeout(carregaVoz, 800);
});
