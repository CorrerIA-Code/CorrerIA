/* Exportar e importar. */
import { copia, erroMsg, igual, toast } from "../api/server.js";
import { $, arr } from "../core/boot.js";
import { tudo } from "../core/navigation.js";
import { DADOS, salvar, setIMPORTA } from "../core/save.js";
import { MODO, estado, normaliza } from "../core/state.js";
import { corta, norm } from "../helpers/format.js";
import { guardarVersao } from "./integrations.js";
import { garanteListaPadrao, idLista, juntaE, listaObj } from "./lists.js";
import { pintaAjustes } from "./settings-options.js";

// exportar e importar a lista
['expXlsx', 'expJson', 'expOf', 'expBanco'].forEach(function(id){
  $(id).addEventListener('click', function(e){
    if (MODO !== 'addon'){ e.preventDefault(); toast('No Home Assistant, este botão baixa o arquivo da sua lista.'); }
  });
});
$('impArq').addEventListener('change', function(){
  var inp = this, f = inp.files && inp.files[0], msg = $('impMsg');
  if (!f) return;
  if (/\.xlsx$/i.test(f.name) || /spreadsheetml/.test(f.type || '')){ importaPlanilha(f); inp.value = ''; return; }
  var leitor = new FileReader();
  leitor.onload = function(){
    inp.value = '';
    var dado;
    try { dado = JSON.parse(leitor.result); } catch { msg.className = 'hint err'; msg.textContent = 'Este arquivo não é do EconomIA. Escolha o .json ou a planilha de um Exportar.'; return; }
    guardarVersao('importar').then(function(){ importa(dado); }).catch(function(err){ msg.className = 'hint err'; msg.textContent = erroMsg(err); });
  };
  leitor.readAsText(f);
});
// a planilha do Exportar (Excel): o servidor lê os itens e as datas de compra; daí é igual ao JSON
function importaPlanilha(f){
  var msg = $('impMsg');
  if (MODO !== 'addon'){ msg.className = 'hint'; msg.textContent = 'No Home Assistant, a planilha do Exportar volta para a lista.'; return; }
  // 1.121.0 (o texto da família): o servidor aceita até 8 MB em base64, uns 5 MB de planilha
  if (f.size > 5 * 1024 * 1024){ msg.className = 'hint err'; msg.textContent = 'O arquivo passa de 5 MB, o máximo para importar.'; return; }
  var leitor = new FileReader();
  leitor.onload = function(){
    var b64 = String(leitor.result).split(',')[1] || '';
    fetch('api/importar/planilha', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({xlsx:b64})})
      .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'Não consegui ler a planilha. Tente de novo.'); return j; }); })
      .then(function(dado){ return guardarVersao('importar').then(function(){ importa(dado); }); })
      .catch(function(err){ msg.className = 'hint err'; msg.textContent = erroMsg(err); });
  };
  leitor.readAsDataURL(f);
}
/* Voltam também a quantidade, o setor, as listas, o Histórico, a Reposição, os cupons e o perfil. O que a casa já tem fica como está: a lista de
   mesmo nome é a dela, e o perfil do arquivo só entra se o daqui está vazio */
function importa(dado){
  var msg = $('impMsg'), cru = Array.isArray(dado) ? {lista:dado} : dado && typeof dado === 'object' ? dado : {}, vazia = normaliza({});
  var tem = function(l, campo, v){ return l.some(function(x){ return norm(x[campo]) === norm(v); }); };
  var d = normaliza({listas:cru.listas, historico:cru.historico, reposicao:cru.reposicao, cupons_meus:cru.cupons_meus, perfil:cru.perfil, cotidiano:cru.cotidiano,
    lista:arr(cru.lista).filter(Boolean).map(function(i){ return typeof i === 'string' ? i : Object.assign({}, i, {qtd:i.qtd || i.quantidade}); })});
  var novos = 0, juntados = 0, mais = [], ids = {}, semListas = !estado.listas.length;
  d.listas.forEach(function(l){
    var daqui = estado.listas.filter(function(x){ return norm(x.nome) === norm(l.nome); })[0];
    if (!daqui){
      if (estado.listas.length >= 20) return;
      daqui = Object.assign({}, l, {id:listaObj(l.id) ? idLista(l.nome) : l.id});
      if (!semListas) delete daqui.padrao;  // a padrão é a da casa
      estado.listas.push(daqui);
    }
    ids[l.id] = daqui.id;
  });
  if (semListas && estado.listas.length){ estado.opcoes.listas = true; garanteListaPadrao(); }
  d.lista.forEach(function(i){
    var nome = corta(i.produto.trim(), 120);
    if (nome.length < 3) return;
    var compras = i.compras.filter(function(x){ return /^\d{4}-\d{2}-\d{2}$/.test(x); });
    var ex = estado.lista.filter(function(x){ return norm(x.produto) === norm(nome); })[0];
    if (ex){ compras.forEach(function(x){ if (ex.compras.indexOf(x) < 0){ ex.compras.push(x); juntados++; } }); return; }
    var ls = arr(i.listas).map(function(id){ return ids[id]; }).filter(Boolean);
    estado.lista.push({produto:nome, compras:compras, qtd:i.qtd, setor:i.setor, ean:i.ean, similares:i.similares, listas:ls.length ? ls : undefined}); novos++;
  });
  var junta = function(k, novos, um, varios){
    novos = novos.map(function(x, i){ return x.id && estado[k].some(function(y){ return y.id === x.id; }) ? Object.assign({}, x, {id:'r' + i + Date.now().toString(36)}) : x; });
    estado[k] = estado[k].concat(novos);
    if (novos.length) mais.push(novos.length === 1 ? '1 ' + um : novos.length + ' ' + varios);
  };
  junta('historico', d.historico.filter(function(x){ return !tem(estado.historico, 'produto', x.produto) && !tem(estado.lista, 'produto', x.produto); }), 'item do Histórico', 'itens do Histórico');
  junta('reposicao', d.reposicao.filter(function(x){ return !tem(estado.reposicao, 'nome', x.nome); }).slice(0, Math.max(0, 200 - estado.reposicao.length)), 'item da Reposição', 'itens da Reposição');
  junta('cupons_meus', d.cupons_meus.filter(function(c){ return !estado.cupons_meus.some(function(x){ return x.rede === c.rede && norm(x.beneficio) === norm(c.beneficio) && (x.codigo || '') === (c.codigo || ''); }); }), 'cupom', 'cupons');
  var vazio = function(c){ return ['perfil', 'cotidiano'].every(function(k){ return igual(copia(c[k]), copia(vazia[k])); }); };
  if (vazio(estado) && !vazio(d)){ estado.perfil = d.perfil; estado.cotidiano = d.cotidiano; mais.push('o perfil'); }
  if (!novos && !juntados && !mais.length){ msg.className = 'hint err'; msg.textContent = 'Não achei itens novos nesse arquivo.'; return; }
  msg.className = 'hint ok';
  var jt = juntados ? juntados + (juntados === 1 ? ' data de compra foi juntada' : ' datas de compra foram juntadas') : '';
  msg.textContent = [novos ? (novos === 1 ? '1 item novo entrou' : novos + ' itens novos entraram') + ' na lista' + (jt ? ', e ' + jt : '') + '.' : jt && jt + '.',
    mais.length ? (novos || jt ? 'Vieram também ' : 'Vieram ') + juntaE(mais) + '.' : ''].filter(Boolean).join(' ');
  setIMPORTA(!!DADOS.nao_abriu);
  salvar('Lista importada'); tudo(); pintaAjustes();
}
