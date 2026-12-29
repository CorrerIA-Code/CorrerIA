/* Os backups, as versões anteriores e o Importar. */
import { recarrega } from "../api/search.js";
import { erroMsg, semHA, toast } from "../api/server.js";
import { bIc } from "../components/title-icons.js";
import { JN, abreJanela, corpoJanela, fechaJanela } from "../components/window.js";
import { $, EX, TZ, arr } from "../core/boot.js";
import { tudo } from "../core/navigation.js";
import { DADOS, adota, pintaDados, restaurou } from "../core/save.js";
import { MODO, estado, indexa, setD, setExemplo } from "../core/state.js";
import { daCasa } from "../shared/house.js";
import { attrs, emTexto, html, nothing, travar } from "../shared/lit.js";
import { respostaJson, semRespostaTxt, tentaAqui } from "./fuel.js";
import { setCOMP } from "./offers.js";
import { pintaSync } from "./settings-house.js";

var fmtDataAs = new Intl.DateTimeFormat('pt-BR', {timeZone:TZ, day:'2-digit', month:'2-digit', year:'numeric', hour:'2-digit', minute:'2-digit'});
export function dataAs(iso){ var p = {}; fmtDataAs.formatToParts(new Date(iso)).forEach(function(x){ p[x.type] = x.value; }); return p.day + '/' + p.month + '/' + p.year + ' às ' + p.hour + ':' + p.minute; }
var ICO_REST = html`<svg viewBox="0 0 24 24" aria-hidden="true"><rect width="20" height="5" x="2" y="3" rx="1"/><path d="M4 8v11a2 2 0 0 0 2 2h2"/><path d="M20 8v11a2 2 0 0 1-2 2h-2"/><path d="m9 15 3-3 3 3"/><path d="M12 12v9"/></svg>`;
var ICO_X = html`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>`;
// chave e i: o botão da linha i leva data-<chave>="i", e na pergunta data-<chave>-sim e data-<chave>-nao
function linhaRest(nome, sub, conf, chave, pergunta, i){
  var buildButtonAttrs = function(suffix){ return attrs({['data-' + chave + suffix]:i}); };
  return html`<li><div><b>${nome}</b><span>${sub}</span></div>${
    conf ? html`<span class="conf">${pergunta}<button type="button" class="btn" ${buildButtonAttrs('-sim')}>${ICO_REST}Restaurar</button><button type="button" class="ghost big" ${buildButtonAttrs('-nao')}>${ICO_X}Cancelar</button></span>`
      : html`<button type="button" class="ghost big" ${buildButtonAttrs('')}>${ICO_REST}Restaurar</button>`}</li>`;
}

// ----- Versões anteriores: as 3 cópias mais recentes do config.json, na janela -----
var VERSOES = null, verConf = null;
// O que não veio (o erro do app, sem conexão) nunca é «nenhuma»: a janela diz o que houve, com o Tentar de novo; e o Restaurar que falhou deixa a
// lista embaixo do aviso, para tocar outra vez
var CARREGANDO = html`<p class="hint">Carregando…</p>`;
function erroJanela(e, qual){ return html`<p class="hint err" role="status">${semRespostaTxt(e)}</p><div class="row-form"><button type="button" class="ghost big" data-tenta="${qual}">${bIc('refresh')}Tentar de novo</button></div>`; }
function avisoJanela(msg){ return msg ? html`<p class="hint${msg.err ? ' err' : ''}" role=${msg.err ? 'status' : nothing}>${msg.t}</p>` : ''; }
// a lista de uma janela de restaurar: linha(v) → [o que diz em cima, o que diz embaixo]; conf: a que espera o Sim; m: o data- dela
function listaRest(l, msg, vazia, id, m, conf, pergunta, linha){
  if (msg && !(msg.err && l.length)) return avisoJanela(msg);
  if (!l.length) return html`<p class="hint">${vazia}</p>`;
  return html`${avisoJanela(msg)}<ul class="ver-lista" id="${id}">${l.map(function(v, i){
    var t = linha(v);
    return linhaRest(t[0], t[1], conf === i, m, pergunta, i);
  })}</ul>`;
}
function restaura(rota, v){
  return fetch(rota, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({nome:v.nome})})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'Não consegui restaurar. Tente de novo.'); return j; }); });
}
function htmlVersoes(msg){
  return listaRest(arr(VERSOES), msg, 'Nenhuma versão anterior. A primeira aparece depois que você mudar alguma coisa.', 'verLista', 'ver', verConf, 'Restaurar esta versão?', function(v){
    return [dataAs(v.quando), emTexto(v.motivo) + ' · ' + v.itens + (v.itens === 1 ? ' item' : ' itens') + (v.cep ? ' · CEP ' + emTexto(v.cep) : '')];
  });
}
function cliqueVersoes(e){
  var b = e.target.closest('button'); if (!b) return;
  if (b.dataset.ver){ verConf = +b.dataset.ver; corpoJanela(htmlVersoes()); return; }
  if (b.dataset.verNao){ verConf = null; corpoJanela(htmlVersoes()); return; }
  if (!b.dataset.verSim) return;
  var v = arr(VERSOES)[+b.dataset.verSim]; if (!v) return;
  travar(b);
  restaura('api/versoes/restaurar', v)
    .then(function(j){ restaurou(j.config); fechaJanela(); tudo(); toast('Versão restaurada'); recarrega(true); })  // as ofertas e o histórico de preços voltam junto
    .catch(function(err){ verConf = null; corpoJanela(htmlVersoes({t:erroMsg(err), err:true})); });
}
export function carregaVersoes(){
  corpoJanela(CARREGANDO);
  fetch('api/versoes', {cache:'no-store'}).then(respostaJson).then(function(j){ VERSOES = arr(j.versoes); if (JN && JN.ver) corpoJanela(htmlVersoes()); })
    .catch(function(e){ if (JN && JN.ver) corpoJanela(erroJanela(e, 'versoes')); });
}
$('verBtn').addEventListener('click', function(){
  verConf = null;
  if (MODO !== 'addon'){ abreJanela('Versões anteriores', 'h-ver', htmlVersoes({t:'No Home Assistant, aqui aparecem as cópias.'})); return; }
  abreJanela('Versões anteriores', 'h-ver', '', cliqueVersoes);
  JN.ver = true;
  carregaVersoes();
});

// ----- Backup na pasta share (como nos outros apps): o Criar backup no cartão e, no Ver backups, a janela -----
var BACKUPS = null, bkConf = null;
function tamanhoTxt(n){ return n >= 1048576 ? (n / 1048576).toFixed(1).replace('.', ',') + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB'; }
export function pintaBackups(){
  $('bkCriar').disabled = $('bkAuto').disabled = !!DADOS.nao_abriu || !!(BACKUPS && BACKUPS.disponivel === false);
  $('bkMsg').className = 'hint'; tentaAqui($('bkMsg'));
  $('bkMsg').textContent = BACKUPS && BACKUPS.disponivel === false ? daCasa().semPasta('EconomIA')
    : BACKUPS && BACKUPS.sem_espaco && estado.opcoes.backup_auto !== false ? 'O backup sozinho está parado: há menos de 2\u00a0GB livres no ' + daCasa().maquina + '. Libere espaço.' : '';
}
function htmlBackups(msg){
  return listaRest(arr(BACKUPS && BACKUPS.backups), msg, 'Nenhum backup. Toque em Criar backup.', 'bkLista', 'bk', bkConf, 'Restaurar este backup?', function(v){
    return [dataAs(v.quando), tamanhoTxt(v.tamanho) + ' · ' + emTexto(v.nome)];
  });
}
export function carregaBackups(){
  if (MODO !== 'addon'){ $('bkMsg').className = 'hint'; $('bkMsg').textContent = 'No Home Assistant, o backup vai para a pasta share/economia.'; return; }
  var na = JN && JN.bk ? JN : null;
  if (na && na.semLista) corpoJanela(CARREGANDO);  // o Tentar de novo da janela
  fetch('api/backups', {cache:'no-store'}).then(respostaJson).then(function(j){
    var muda = JSON.stringify(j) !== JSON.stringify(BACKUPS) || !!(JN && JN.semLista);
    BACKUPS = j; pintaBackups();
    if (!muda) return;  // A mesma lista (a resposta que chega depois do toque tirava o «Restaurar este backup?» da tela)
    bkConf = null; if (JN && JN.bk){ JN.semLista = false; corpoJanela(htmlBackups()); }
  })
    .catch(function(e){
      $('bkMsg').className = 'hint err'; $('bkMsg').textContent = semRespostaTxt(e); tentaAqui($('bkMsg'), 'backups');
      // A lista de antes fica; sem nenhum backup nela, vale o erro (o que não respondeu não é «Nenhum backup.»)
      if (JN && JN.bk && !arr(BACKUPS && BACKUPS.backups).length){ JN.semLista = true; corpoJanela(erroJanela(e, 'backups')); }
    });
}
function cliqueBackups(e){
  var b = e.target.closest('button'); if (!b) return;
  if (b.dataset.bk){ bkConf = +b.dataset.bk; corpoJanela(htmlBackups()); return; }
  if (b.dataset.bkNao){ bkConf = null; corpoJanela(htmlBackups()); return; }
  if (!b.dataset.bkSim) return;
  var v = arr(BACKUPS && BACKUPS.backups)[+b.dataset.bkSim]; if (!v) return;
  travar(b);
  restaura('api/backup/restaurar', v)
    .then(function(j){
      var nao = !!DADOS.nao_abriu;
      restaurou(j.config); bkConf = null; fechaJanela(); tudo(); toast('Backup restaurado' + (nao ? '' : '. Uma cópia de antes ficou em Versões anteriores.')); recarrega(true);
    })
    .catch(function(err){ bkConf = null; corpoJanela(htmlBackups({t:erroMsg(err), err:true})); });
}
$('bkVer').addEventListener('click', function(){
  bkConf = null;
  if (MODO !== 'addon'){ abreJanela('Backups', 'h-bk', htmlBackups({t:'No Home Assistant, aqui aparecem os backups da pasta share/economia.'})); return; }
  abreJanela('Backups', 'h-bk', BACKUPS ? htmlBackups() : '', cliqueBackups);
  JN.bk = true; JN.semLista = !BACKUPS;
  carregaBackups();
});
$('bkCriar').addEventListener('click', function(){
  if (MODO !== 'addon'){ toast('No Home Assistant, este botão grava o backup na pasta share/economia.'); return; }
  var b = this; travar(b);
  fetch('api/backup', {method:'POST'})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'Não consegui criar o backup. Tente de novo.'); return j; }); })
    .then(function(j){ BACKUPS = j; bkConf = null; pintaBackups(); toast('Backup criado'); })
    .catch(function(err){ $('bkMsg').className = 'hint err'; $('bkMsg').textContent = erroMsg(err); })
    .then(function(){ b.disabled = !!(BACKUPS && BACKUPS.disponivel === false); });
});

$('dadosVer').addEventListener('click', function(){ $('verBtn').click(); });
$('dadosBackups').addEventListener('click', function(){ $('bkVer').click(); });
$('dadosEntendi').addEventListener('click', function(){
  var b = this; travar(b);
  fetch('api/dados/entendi', {method:'POST'}).then(function(r){ if (!r.ok) throw new Error(); pintaDados({}); })
    .catch(function(){ toast(semHA()); }).then(function(){ b.disabled = false; });
});

// ----- Começar do zero: apaga tudo com uma confirmação em vermelho; antes, uma versão do que existe -----
$('zeroBtn').addEventListener('click', function(){
  var n = estado.lista.length, h = arr(estado.historico).length;
  $('zeroTxt').textContent = DADOS.nao_abriu ? 'A lista, o perfil e as configurações começam vazios. O arquivo que não abriu continua guardado.' : 'Saem ' + n + (n === 1 ? ' item' : ' itens') + ' da lista' + (h ? ', ' + h + ' do histórico' : '') + ', o perfil, as lojas e as ofertas. Uma cópia fica em Versões anteriores.';
  $('zeroConf').hidden = false; $('zeroBtn').hidden = true; $('zeroMsg').textContent = '';
});
$('zeroNao').addEventListener('click', function(){ $('zeroConf').hidden = true; $('zeroBtn').hidden = false; });
$('zeroSim').addEventListener('click', function(){
  var b = this, fim = function(){ $('zeroConf').hidden = true; $('zeroBtn').hidden = false; b.disabled = false; };
  if (MODO !== 'addon'){ fim(); toast('No Home Assistant, este botão apaga tudo (com uma cópia em Versões anteriores).'); return; }
  travar(b);
  fetch('api/zerar', {method:'POST'})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'Não consegui apagar. Tente de novo.'); return j; }); })
    .then(function(j){
      // sem a última busca, as ofertas voltam a ser as do exemplo, como numa instalação nova
      var nao = !!DADOS.nao_abriu;
      adota(j.config); pintaDados({}); setD(EX); setExemplo(true); setCOMP({}); indexa(); fim(); pintaSync(); tudo();
      toast('Tudo apagado' + (nao ? '' : '. Uma cópia ficou em Versões anteriores.'));
    })
    .catch(function(err){ fim(); $('zeroMsg').className = 'hint err'; $('zeroMsg').textContent = erroMsg(err); });
});
