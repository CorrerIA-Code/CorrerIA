/* A IA nas Configurações e o Esse preço está bom?. */
import { correriaOn } from "./settings-options.js";
import { errorMsg, read, noHA, toast } from "../api/server.js";
import { AIS, IA_ST, loadsAIs, hubLeft, aiName, renderUsage } from "../components/ai-usage.js";
import { renderVoice, setVOICEST } from "../components/voice.js";
import { $, arr } from "../core/boot.js";
import { save } from "../core/save.js";
import { MODE, state } from "../core/state.js";
import { openLink } from "../helpers/price-math.js";
import { IA_CENTRAL } from "../shared/ai-usage.js";
import { ofHome } from "../shared/house.js";
import { draw, html, intercalar } from "../shared/lit.js";
import { changeMemory } from "./ai-memory.js";
import { PB, PB_ASKS, renderGoodPrice } from "./integrations.js";
import { loadsVoice } from "./speak.js";

export function goodPriceBlock(id){
  if (PB_ASKS[id]) return html`<p class="hint pb" aria-live="polite">Procurando o preço no Brasil…</p>`;
  var r = PB[id];
  if (!r) return '';
  if (!r.ok) return html`<p class="hint pb" aria-live="polite">${r.msg || 'Não consegui saber agora. Tente de novo.'}</p>`;
  var cls = r.veredito === 'bom' ? 'chip seal' : r.veredito === 'caro' ? 'chip warn' : 'chip';
  var sources = intercalar(arr(r.fontes).slice(0, 3).map(function(f){ return openLink({url:f.url}, 'site', f.titulo); }), ' · ');
  return html`<div class="pb" aria-live="polite"><p class="pb-t"><span class="${cls}">${{bom:'Bom', normal:'Normal', caro:'Caro'}[r.veredito] || ''}</span> ${r.texto}</p>${
    sources ? html`<p class="hint">Fontes: ${sources}</p>` : ''}</div>`;
}
// ----- Comparar pelo sentido (o Gemini pelo CorrerIA; A chave da família; O Para reconhecer o mesmo produto do cartão da IA). Sem a central do
// CorrerIA, a caixa fica no Nenhuma, sem toque, e a frase diz o que fazer -----
var SENT_TXT = 'Acerta qual oferta é de cada item: «ovo» não traz «Ovomaltine».';
function sentSt(msg, ok){ var el = $('sentSt'); el.className = 'ai-st' + (ok === true ? ' ok' : ok === false ? ' error' : ''); el.textContent = msg || SENT_TXT; }
export function renderSemantic(j){
  var s = (j && j.sentido) || {}, color = s.correria || {};
  $('ai-direction-row').hidden = !correriaOn() || !$('ai-how-to').hidden;  // só o Gemini do CorrerIA faz isto: sem o Usar com o CorrerIA, nada a escolher
  $('ai-direction').value = s.modo ? 'correria' : 'desligado'; $('ai-direction').disabled = !color.ok;
  if (!color.ok) sentSt(color.msg || '', false);
  else sentSt(s.modo && s.erro ? s.erro : '', s.modo && s.erro ? false : null);
}
// ao escolher o Gemini, um pedido de teste: o que deu fica embaixo da caixa
function testaSentido(){
  sentSt('Testando o Gemini pelo CorrerIA…');
  fetch('api/integracoes/testar', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({servico:'sentido'})})
    .then(function(r){ return r.json(); }).then(function(j){ sentSt(j.msg || 'O Gemini pelo CorrerIA não respondeu. Tente de novo.', !!j.ok); })
    .catch(function(){ sentSt(noHA(true), false); });
}
$('ai-direction').addEventListener('change', function(){
  var el = this, v = el.value, before = v === 'correria' ? 'desligado' : 'correria';
  if (MODE !== 'addon'){ el.value = before; toast('Só no Home Assistant'); return; }
  fetch('api/integracoes', {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify({sentido:v})})
    .then(function(r){ return read(r, 'Não consegui salvar. Tente de novo.'); }).then(function(j){
      state.sentido = v; renderSemantic(j); renderGoodPrice(j);
      toast('IA para reconhecer o mesmo produto nas lojas e ofertas: ' + el.options[el.selectedIndex].text);
      if (v === 'correria' && ((j.sentido || {}).correria || {}).ok) testaSentido();
    }, function(e){ el.value = before; sentSt(errorMsg(e), false); });
});
export function renderAI(){
  var t = (AIS && arr(AIS.tarefas)) || [], a = (AIS && arr(AIS.agentes)) || [], ia = state.ia;
  // os nomes da família («Claude pelo CorrerIA»), os mesmos do Uso da IA e da escolhida que saiu
  var c = ((AIS && arr(AIS.centrais)) || []).map(function(x){ return {id:x.id, nome:IA_CENTRAL[x.id] || x.nome, pesquisar:x.pesquisar === true, imagens:x.imagens !== false}; });
  // O CorrerIA que pesquisa põe o Claude e o Gemini de lá também na de pesquisar, como no InventarIA
  var cp = c.filter(function(x){ return x.pesquisar; }), searchConv = cp.some(function(x){ return x.id === ia.conversa; });
  var opt = function(x, pre){ return html`<option value="${x.id}">${pre + x.nome}</option>`; };
  // A escolhida que saiu fica na caixa só com o nome (o «(não encontrada)» cortava a 390 px); o porquê, no alto do cartão
  var extra = function(v, itemList){ return v && !itemList.some(function(x){ return x.id === v; }) ? html`<option value="${v}">${aiName(v)}</option>` : ''; };
  // A IA de cada uso, como nos outros apps; a de fotos e a de pesquisar vazias são a de conversar. Com o CorrerIA ligado, o Claude e o
  // Gemini de lá em conversar e em ler fotos e PDFs; em pesquisar, só pelo CorrerIA que pesquisa: sem ele, com a de conversar pelo
  // CorrerIA, a de pesquisar vazia é a padrão do Home Assistant
  draw(html`<option value="">${ofHome().ha ? 'Padrão do Home Assistant' : 'Escolha uma'}</option>${t.concat(c).map(function(x){ return opt(x, ''); })}${extra(ia.conversa, t.concat(c))}`, $('ai-conversation'));
  draw(html`<option value="">${IA_CENTRAL[ia.conversa] && !searchConv && ofHome().ha ? 'Padrão do Home Assistant' : 'Igual à de conversar'}</option>${t.map(function(x){ return opt(x, 'Tarefa de IA: '); })}${a.map(function(x){ return opt(x, 'Assistente: '); })}${cp.map(function(x){ return opt(x, ''); })}${extra(ia.busca, t.concat(a, cp))}`, $('ai-search'));
  draw(html`<option value="">Igual à de conversar</option>${t.map(function(x){ return opt(x, x.anexos ? '' : '(não lê imagens) '); })}${c.map(function(x){ return opt(x, x.imagens ? '' : '(não lê imagens) '); })}${extra(ia.fotos, t.concat(c))}`, $('ai-photos'));
  $('ai-conversation').value = ia.conversa || ''; $('ai-search').value = ia.busca; $('ai-photos').value = ia.fotos;
  var disappeared = AIS && !AIS.falhou ? [[ia.conversa, c], [ia.fotos, c], [ia.busca, cp]].filter(function(v){ return IA_CENTRAL[v[0]] && !v[1].some(function(x){ return x.id === v[0]; }); }).map(function(v){ return v[0]; })[0] : '';
  $('ai-how-to').hidden = ofHome().ha || !AIS || !!AIS.falhou || !!(t.length || c.length);  // sem o Home Assistant e sem o CorrerIA: os passos
  [].forEach.call(document.querySelectorAll('#ai-detail .set-row'), function(el){ el.hidden = !$('ai-how-to').hidden || el.id === 'ai-direction-row' && !correriaOn(); });
  $('ai-reason').hidden = !disappeared; $('ai-reason').textContent = disappeared ? hubLeft(disappeared) : '';
  // A dica fixa do Gemini saiu, como nos outros apps; o que ligar no Home Assistant vem no aviso de quando a pesquisa falha (o como_busca)
  var photosC = IA_CENTRAL[ia.fotos || ia.conversa];
  [['busca', 'ai-search-st', 'Toque em Verificar de novo para testar.'], ['fotos', 'ai-photos-st', photosC ? 'Usando o ' + photosC + '.' : ofHome().ha ? 'Usando a IA preferida do Home Assistant.' : 'Escolha a IA em Para conversar.']].forEach(function(x){
    var st = IA_ST[x[0]], el = $(x[1]);
    el.className = 'ai-st' + (st && st.ok === true ? ' ok' : st && st.ok === false ? ' error' : '');
    el.textContent = st ? st.msg : x[2];
  });
  renderUsage();
}
export function testaIA(usage){
  IA_ST[usage] = {ok:null, msg:usage === 'busca' ? 'Testando a busca na web… pode levar até um minuto.' : 'Verificando…'}; renderAI();
  if (MODE !== 'addon'){
    setTimeout(function(){ IA_ST[usage] = {ok:true, msg:usage === 'busca' ? 'Pronta para buscar ofertas.' : 'Pronta para ler fotos.'}; renderAI(); }, 700);
    return;
  }
  fetch('api/testar-ia', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({uso:usage})})
    .then(function(r){ return r.json(); }).then(function(j){ IA_ST[usage] = j; renderAI(); })
    .catch(function(){ IA_ST[usage] = {ok:false, msg:noHA()}; renderAI(); });
}
$('ai-conversation').addEventListener('change', function(){
  state.ia.conversa = this.value; IA_ST.fotos = null; IA_ST.busca = null;
  save('IA para conversar: ' + this.options[this.selectedIndex].text); renderAI();
});
$('ai-search').addEventListener('change', function(){
  state.ia.busca = this.value; IA_ST.busca = null;
  save('IA para pesquisar na internet: ' + this.options[this.selectedIndex].text); renderAI();
  setTimeout(function(){ testaIA('busca'); }, 800);
});
$('ai-photos').addEventListener('change', function(){
  state.ia.fotos = this.value; IA_ST.fotos = null;
  save('IA para ler fotos e PDFs: ' + this.options[this.selectedIndex].text); renderAI();
  setTimeout(function(){ testaIA('fotos'); }, 800);
});
$('ai-test').addEventListener('click', function(){ loadsAIs(); testaIA('busca'); testaIA('fotos'); loadsVoice(); if ($('ai-direction').value === 'correria' && !$('ai-direction').disabled) testaSentido(); });
$('speech-test').addEventListener('click', function(){ setVOICEST(null); renderVoice(); loadsVoice(true); });
$('mem-save').addEventListener('click', function(){ changeMemory({acao:'nova', texto:$('memTexto').value}, 'A IA vai lembrar'); });
$('mem-list').addEventListener('click', function(ev){
  var b = ev.target.closest ? ev.target.closest('[data-mem]') : null;
  if (b) changeMemory({acao:'apagar', id:b.getAttribute('data-mem')}, 'Apagado da memória');
});
$('ai-speech').addEventListener('change', function(){
  state.ia.voz = this.value; setVOICEST(null); renderVoice();
  save('Passar a fala para texto: ' + this.options[this.selectedIndex].text);
  setTimeout(loadsVoice, 800);
});
