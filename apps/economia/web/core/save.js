/* Salvar as mudanças: juntar com o que outra pessoa mudou, a fila e o Desfazer. */
import { BASE, FILA, FORA, FORA_DO_AR, GRAVANDO, IC_SEM_REDE, KEY_PEND, POR_SALVAR, SALVA_ERRO, copia, igual, juntaTres, salvaT, semHA, setBASE, setFILA, setGRAVANDO, setPOR_SALVAR, setSALVA_ERRO, setSalvaT, tem, toast } from "../api/server.js";
import { norm } from "../helpers/format.js";
import { raioDe } from "../helpers/offers.js";
import { dataAs, pintaBackups } from "../screens/backups.js";
import { FP } from "../screens/benefits.js";
import { pintaLista } from "../screens/list.js";
import { regional } from "../screens/offers.js";
import { chaveLoja, entregaSim, mktDe } from "../screens/stores.js";
import { administra } from "../shared/home-assistant.js";
import { daCasa } from "../shared/house.js";
import * as icons from "../shared/icon-set.js";
import { desenhar, desenhoSvg, html } from "../shared/lit.js";
import { $, NOVO } from "./boot.js";
import { pedeDaLista, tudo } from "./navigation.js";
import { novoGravou } from "./new-from-correria.js";
import { G, GEMEA, KEY, LOJA, MODO, PAGINA, estado, gravarLocal, normaliza, setEstado } from "./state.js";

// cada chave: mudada só por um, fica a dele; tirada por um e intacta no outro, sai; mudada pelos dois, junta (e, no valor, fica o meu)
function juntaChave(b, m, d, k, onde){
  if (tem(m, k) && tem(d, k)) return juntaTres(b[k], m[k], d[k], onde);
  var o = tem(m, k) ? m : d;
  return tem(b, k) && igual(o[k], b[k]) ? undefined : o[k];
}
export function juntaChaves(b, m, d, onde){
  var o = {};
  Object.keys(d).concat(Object.keys(m)).forEach(function(k){
    if (tem(o, k)) return;
    var v = juntaChave(b, m, d, k, onde ? onde + '.' + k : k);
    if (v !== undefined) o[k] = v;
  });
  return o;
}
function chavesLista(l){  // cada coisa da lista pela chave dela: o id, o produto, o nome (com a categoria) ou o próprio valor
  var o = {}, ks = [];
  l.forEach(function(x){
    var ob = x && typeof x === 'object', n = ob ? x.produto || x.nome : '', k = !ob ? 'v:' + JSON.stringify(x)
      : x.id ? 'i:' + x.id : n ? 'n:' + (norm(n) || String(n).toLowerCase()) + '|' + (x.categoria || '') : 'o:' + JSON.stringify(x), i = 1, k0 = k;
    while (tem(o, k)) k = k0 + '#' + (++i);
    o[k] = x; ks.push(k);
  });
  return {o:o, ks:ks};
}
export function juntaLista(base, meu, deles, onde){
  var B = chavesLista(base), M = chavesLista(meu), D3 = chavesLista(deles), v = {}, saida = [];
  M.ks.concat(D3.ks).forEach(function(k){ if (!tem(v, k)) v[k] = juntaChave(B.o, M.o, D3.o, k, onde); });
  var nosTres = function(l){ return l.filter(function(k){ return tem(B.o, k) && tem(M.o, k) && tem(D3.o, k); }).join('\n'); };
  var guia = nosTres(M.ks) !== nosTres(B.ks) ? M : D3, outro = guia === M ? D3 : M;  // a ordem é a minha se fui eu que a mudei
  guia.ks.forEach(function(k){ if (v[k] !== undefined) saida.push(k); });
  outro.ks.forEach(function(k, i){  // o que só o outro tem entra logo depois de quem vinha antes dele
    if (tem(guia.o, k) || v[k] === undefined) return;
    var j = i - 1; while (j >= 0 && saida.indexOf(outro.ks[j]) < 0) j--;
    saida.splice(j < 0 ? 0 : saida.indexOf(outro.ks[j]) + 1, 0, k);
  });
  return saida.map(function(k){ return v[k]; });
}
// o config que o servidor mandou vira a tela: inteiro (abrir, restaurar, Começar do zero) ou com o que mudei desde a BASE
export function adota(cfg){ setEstado(normaliza(cfg)); setBASE(copia(estado)); setPOR_SALVAR(0); setSALVA_ERRO(false); guardaPend(); pintaPorSalvar(); }
/* O arquivo dos dados que estragou. O app voltou sozinho à última versão boa (o aviso fica até alguém da casa tocar em Entendi) ou, sem nenhuma, não
   grava nada por cima até restaurar, importar ou começar do zero; até lá, o Exportar e o Criar backup, que guardariam uma casa vazia, ficam
   apagados. */
export var DADOS = {}, SEM_BANCO = false, IMPORTA = false;
export function setIMPORTA(v) { return (IMPORTA = v); }
export function setSEM_BANCO(v) { return (SEM_BANCO = v); }  // SEM_BANCO: os dados não passaram para o banco
export function pintaDados(d){
  DADOS = d || {};
  var nao = !!DADOS.nao_abriu, dono = administra(), como = dono ? 'Restaure um backup ou importe um arquivo.' : 'Quem administra pode restaurar uma versão.';
  ['cfgImportar', 'cfgVersoes', 'cfgZerar', 'comecarImp', 'expVolta', 'bkVer', 'expBancoLi'].forEach(function(id){ $(id).hidden = !dono; });
  $('bkVer').parentNode.classList.toggle('dois', dono);  // sozinho, o Criar backup é como os outros botões da aba
  $('dadosComo').textContent = como;
  $('dadosAviso').hidden = !nao && !DADOS.voltou;
  $('dadosTxt').textContent = nao ? 'Não consegui abrir os dados guardados. Nada foi apagado. ' + como
    : DADOS.voltou ? 'O arquivo dos dados estragou. Voltei à versão de ' + dataAs(DADOS.voltou).replace(' às ', ', ') + '. O que mudou depois dela se perdeu.' : '';
  $('dadosEntendi').hidden = nao; $('dadosVer').hidden = nao || !dono;
  $('dadosBackups').hidden = !nao || !dono; $('dadosNao').hidden = !nao; $('semBanco').hidden = nao || !SEM_BANCO;
  $('dadosEntendi').parentNode.hidden = nao && !dono;
  ['expXlsx', 'expJson', 'expOf', 'expBanco'].forEach(function(id){
    var a = $(id);
    if (!a.dataset.href) a.dataset.href = a.getAttribute('href');
    if (nao){ a.removeAttribute('href'); a.setAttribute('aria-disabled', 'true'); }
    else { a.setAttribute('href', a.dataset.href); a.removeAttribute('aria-disabled'); }
  });
  pintaBackups();
}
// o Restaurar: o que a pessoa mudou enquanto os dados não abriam entra por cima do que voltou
export function restaurou(cfg){
  if (DADOS.nao_abriu && POR_SALVAR){ juntaCom(cfg); salvar(false); } else adota(cfg);
  pintaDados({});
}
export function juntaCom(cfg){
  var deles = copia(normaliza(cfg));
  setEstado(normaliza(BASE ? juntaTres(BASE, copia(estado), deles) : deles));
  estado.rev = deles.rev; setBASE(deles);
}
// gravado por outra rota (a cor, a ordem dos Gráficos): a BASE também tem
export function gravadoFora(campos, rev){
  if (BASE) Object.keys(campos).forEach(function(k){ BASE[k] = campos[k]; });
  if (rev && rev === estado.rev + 1){ estado.rev = rev; if (BASE) BASE.rev = rev; }
}
export function guardaPend(){
  if (NOVO) return;  // a janela do CorrerIA diz que não salvou, e a pessoa tenta de novo lá
  if (POR_SALVAR || GRAVANDO) gravarLocal(KEY_PEND, {n:POR_SALVAR || 1, base:BASE, estado:estado});
  else { try { localStorage.removeItem(KEY_PEND); } catch { /* sem o armazenamento */ } }
}
export function pintaPorSalvar(){
  var m = $('porSalvar'), n = POR_SALVAR;
  m.hidden = !n;
  desenhar(n ? html`<div class="rot-aviso ra-linha ra-err"><svg class="ra-ic" viewBox="0 0 24 24" aria-hidden="true">${SALVA_ERRO ? desenhoSvg(icons.CIRCLE_ALERT) : IC_SEM_REDE}</svg><span class="ra-t">${
    SALVA_ERRO ? 'O ' + daCasa().onde + ' não gravou' : FORA === 'app' ? 'O EconomIA não respondeu' : FORA === 'sessao' ? FORA_DO_AR.sessao[0].slice(0, -1) : 'Sem conexão'}: ${n}${n === 1 ? ' mudança' : ' mudanças'} por salvar.</span></div>` : '', m);
}
export function salvar(msg){  // devolve a promessa (o Buscar similares busca depois de gravar)
  if (MODO === 'addon') return new Promise(function(pronto){ FILA.push({msg:msg, pronto:pronto}); gravaFila(); });
  var gravou = gravarLocal(KEY, estado);
  if (msg !== false) toast(gravou ? (msg || 'Salvo') : 'Salvo só até fechar a página');
  novoGravou(true);
  return Promise.resolve();
}
var DEPOIS = [];  // O aviso que não pode sumir embaixo do «Adicionado à lista» espera o Salvar que está indo
export function depoisDeGravar(fn){ if (GRAVANDO) DEPOIS.push(fn); else fn(); }
function gravaFila(){
  if (GRAVANDO || !FILA.length) return;
  var lote = FILA, meus = lote.filter(function(x){ return !x.denovo; }).length;
  setFILA([]); setGRAVANDO(true); clearTimeout(salvaT);
  mandaConfig(0).then(function(x){
    setGRAVANDO(false);
    if (x.como === 'cai' && !NOVO){
      // Por cima do aviso com o Desfazer, não: a linha do alto já diz que a mudança espera
      if (meus && !$('toast').classList.contains('com-acao')) toast(x.erro || (FORA === 'sessao' ? semHA() : FORA === 'app' ? 'O EconomIA não respondeu. A mudança vai sozinha daqui a pouco.' : 'Sem conexão. A mudança vai quando a conexão voltar.'));
      setPOR_SALVAR(POR_SALVAR + (meus)); setSALVA_ERRO(!!x.erro);
      setSalvaT(setTimeout(tentaSalvar, x.erro ? 20000 : 5000));
    } else if (x.como === 'ok' || x.como === 'junto'){
      setPOR_SALVAR(0); setSALVA_ERRO(false);
      var ms = lote.map(function(y){ return y.msg; }).filter(function(m){ return m !== false; });  // false: sem aviso
      if (x.como === 'junto') toast('Salvo, junto com o que chegou do Home Assistant');
      else if (ms.length) toast(ms[ms.length - 1] || 'Salvo');
    } else toast(x.erro || (x.como === 'cai' ? semHA() : 'Não consegui salvar. Tente de novo.'));
    guardaPend(); pintaPorSalvar(); pedeDaLista();
    novoGravou(x.como === 'ok' || x.como === 'junto');
    lote.forEach(function(y){ y.pronto(); });
    gravaFila();
    if (!GRAVANDO) DEPOIS.splice(0).forEach(function(f){ f(); });
  });
}
function mandaConfig(vez){
  var foi = copia(estado), vai = copia(foi), c = window.AbortController ? new AbortController() : null, t = setTimeout(function(){ if (c) c.abort(); }, 20000);
  if (IMPORTA) vai.importar = true;  // o único Salvar que grava por cima do arquivo que não abriu
  return fetch('api/config', {method:'PUT', headers:{'Content-Type':'application/json', 'X-Pagina':PAGINA}, body:JSON.stringify(vai), signal:c ? c.signal : undefined})
    .then(function(r){
      if (r.status === 409 && vez < 6) return r.json().then(function(j){  // outro aparelho gravou antes: o que mudei entra por cima e vai de novo
        juntaCom(j.config); tudo();
        return mandaConfig(vez + 1);
      });
      if (r.ok) return r.json().then(function(j){
        var junto = !!(j && j.mesclado && j.config);
        setBASE(foi);
        if (junto){ juntaCom(j.config); tudo(); }  // o servidor juntou o que chegou do Home Assistant ou do CorrerIA
        else BASE.rev = estado.rev = Number(j && j.config && j.config.rev) || estado.rev;
        if (IMPORTA){ IMPORTA = false; pintaDados({}); tudo(); }
        if (j && j.de_graca && JSON.stringify(j.de_graca) !== JSON.stringify(FP.itens)){ FP.itens = j.de_graca; pintaLista(); }  // O item que entrou agora
        return {como:junto ? 'junto' : 'ok'};
      });
      // o Home Assistant sem o app (reiniciando) ou o disco cheio: a mudança espera; o que ele recusa, não
      var espera = r.status >= 500 || r.status === 401 || r.status === 404;
      return r.json().catch(function(){ return null; }).then(function(j){ return {como:espera ? 'cai' : 'recusa', erro:(j && j.erro) || ''}; });
    })
    .catch(function(){ return {como:'cai', erro:''}; })
    .then(function(x){ clearTimeout(t); return x; });
}
export function tentaSalvar(){
  if (!POR_SALVAR || GRAVANDO || !estado) return;
  FILA.push({msg:'Salvo', denovo:true, pronto:function(){}}); gravaFila();
}
window.addEventListener('online', tentaSalvar);
document.addEventListener('visibilitychange', function(){ if (!document.hidden) tentaSalvar(); });
window.addEventListener('pagehide', function(){ if (estado && MODO === 'addon' && (GRAVANDO || POR_SALVAR)) guardaPend(); });

// ---------- regras ----------
export function acompanha(id){
  if (estado.lojas.ignorar.indexOf(id) >= 0) return false;
  if (G[id] && G[id].cat === 'online'){  // desligados em Online: o marketplace fora da busca e os mercados da região
    if (regional(id) && !estado.online.mercados_entrega) return false;
    var mk = mktDe(G[id].nome);
    if (mk && estado.online.marketplaces.indexOf(mk) < 0) return false;
    var lr = LOJA[id];  // O site disse que não entrega no CEP e você não confirmou
    if (regional(id) && lr && lr.entrega && lr.entrega.atende === false && !entregaSim(id)) return false;
  }
  if (estado.lojas.manter.indexOf(id) >= 0) return true;
  var l = LOJA[id];
  if (!l && G[id] && G[id].cat !== 'online'){  // a rede ficou sem loja (o mapa tirou: de outra categoria ou duplicada)
    var gm = GEMEA[G[id].cat + '|' + chaveLoja(G[id].nome)];
    return gm && gm !== id ? acompanha(gm) : false;
  }
  return l ? (l.distancia_km == null || l.distancia_km <= raioDe(id)) : true;
}
