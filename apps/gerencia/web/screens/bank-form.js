/* A janela de um banco. */
import { quandoVoltar } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { bancoPorNome, semAcento } from "../components/photos.js";
import { etiquetasCor, iaOn, tituloLinha } from "../components/search.js";
import { FOLHA, PILHA, abrirFolha, fecharFolha, pintarFolha } from "../components/sheet.js";
import { IAS } from "../components/voice.js";
import { $, BANCOS_BR, BANCOS_COMUNS, CORES_BANCO, corNaPaleta } from "../core/constants.js";
import { api, persistir } from "../core/save.js";
import { S } from "../core/state.js";
import { NF0, OC, RS, brl, brlFora, clone, numDinheiro, plural, uid } from "../helpers/format.js";
import { valorHoje } from "../helpers/investments-math.js";
import { classes, desenhar, emTexto, html, live, nothing, pedacos, renderInto, trechos, valorVivo } from "../shared/lit.js";
import { contaDoBanco, montarIA } from "./ai-reader.js";
import { ADICIONADO, botaoOutro, depoisDoOutro, lixeiraPe } from "./benefit-form.js";
import { botaoBenConta } from "./benefits-reader.js";
import { sugestoesBanco } from "./more-sections.js";
import { URL_OFERTAS, carregarOport, dominioUrl, paginaPronta } from "./opportunities.js";
import { subOpcoes } from "./settings.js";

// sem o cartão de crédito: Débito ou Pix; numa conta sem cartão de débito (Mais › Bancos), só Pix. Os cartões globais de cada conta (débito
// e crédito, cada um na sua moeda; o de crédito com ou sem adicional)
const MOEDAS_GLOBAL = [['USD', 'Dólar'], ['EUR', 'Euro'], ['GBP', 'Libra']];
// Editar banco: o que cada pessoa tem no banco, em abas: Conta (o nível, o próximo nível e os benefícios), Cartões (débito, crédito e adicionais) e
// Global (débito e crédito global); a aba fica até fechar a janela. Um ponto na aba diz que tem algo ligado lá (o crédito ou um global), para não
// ficar escondido.
function abasConta(c, i) {
  const aba = c._aba || 'conta';
  const tem = { conta: false, cartoes: !!c.cartao, global: !!(c.debito_global || c.credito_global) };
  return html`<div class="seg mini bc-abas" role="tablist" aria-label="Conta de ${c.pessoa || 'quem'}">${[['conta', 'Conta'], ['cartoes', 'Cartões'], ['global', 'Global']].map(([v, t]) =>
    html`<button type="button" role="tab" class="${aba === v ? 'on' : ''}" aria-selected="${aba === v}" data-a="bc-aba" data-i="${i}" data-v="${v}">${ic({ conta: 'bank', cartoes: 'card', global: 'plane' }[v], 'ic-s')}${t}${tem[v] ? html`<i class="bc-ponto" aria-hidden="true"></i>` : ''}</button>`)}</div>`;
}
// Cada cartão num grupo (o quadro com o fundo), com a chave no alto e, ligada, o que é só dele embaixo: no global, a moeda e o adicional (o do
// débito também, com para quem é). O que só vale com o Tem cartão adicional ligado fica no quadro recuado (o subOpcoes), também os adicionais da aba
// Cartões, com a linha fina entre um e outro
const grupoCartao = (g, cab, corpo) => html`<div class="bc-grupo" data-grupo="${g}">${cab}${corpo ? html`<div class="bc-op">${corpo}</div>` : ''}</div>`;
// A cotação de hoje da moeda do cartão global (a PTAX de venda do Banco Central), embaixo da Moeda
function carregarCambio() {
  if (S.cambioPedido) return;
  S.cambioPedido = api.cambio().then(r => r, e => { if (e.semRede) quandoVoltar('cambio', () => { S.cambioPedido = null; carregarCambio(); }); return null; }).then(r => { S.cambio = r || { moedas: {} };
    if (FOLHA && document.querySelector('.bc-moeda-c')) pintarFolha();
  });
}
function linhaCambio(cod) {
  if (S.cambio === undefined) carregarCambio();
  const m = S.cambio && S.cambio.moedas && S.cambio.moedas[cod];
  if (!m || !m.valor) return '';
  const d = String(m.data || '');
  return html`<p class="nota bc-cambio" data-moeda="${cod}">${(MOEDAS_GLOBAL.find(([v]) => v === cod) || [])[1] || cod} hoje: ${Number(m.valor).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', minimumFractionDigits: 4 })} · Banco Central${d.length >= 10 ? ', ' + d.slice(8, 10) + '/' + d.slice(5, 7) : ''}</p>`;
}
function campoGlobal(c, i, k, rotulo) {
  const on = !!c[k], nome = k === 'debito_global' ? 'débito' : 'crédito', ak = k + '_adicional', pk = k + '_para';
  return grupoCartao(k, html`<div class="linha-sw"><div>${tituloLinha('plane', rotulo)}</div><button class="sw${on ? ' on' : ''}" data-a="bc-global" data-k="${k}" data-i="${i}" aria-label="${rotulo.replace('?', '')}"></button></div>`,
    on ? html`<div class="campo bc-moeda-c"><div class="lbl bc-moeda-l">Moeda</div><div class="seg mini bc-moeda" role="radiogroup" aria-label="Moeda do ${nome} global">${MOEDAS_GLOBAL.map(([v, t]) =>
      html`<button type="button" class="${c[k] === v ? 'on' : ''}" role="radio" aria-checked="${c[k] === v}" data-a="bc-moeda" data-k="${k}" data-i="${i}" data-v="${v}">${ic('wallet', 'ic-s')}${t}</button>`)}</div>${linhaCambio(c[k])}</div>
      <div class="linha-sw"><div>${tituloLinha('users', 'Tem cartão adicional?')}</div><button class="sw${c[ak] ? ' on' : ''}" data-a="bc-global-adic" data-k="${ak}" data-i="${i}" aria-label="Tem cartão adicional do ${nome} global"></button></div>
      ${c[ak] ? subOpcoes(html`<div class="campo bc-para"><div class="lbl">Para quem</div><input class="inp" data-fbc="${pk}" data-i="${i}" .value=${valorVivo(c[pk] || '')} placeholder="Nome, ex.: Beto" data-sug="dl-pessoas" autocomplete="off" aria-label="Para quem é o adicional do ${nome} global"></div>`) : ''}` : '');
}
export const semCartao = k => (k && k.debito === false ? 'Pix' : 'Débito ou Pix');
export const pessoasContas = () => [...new Set(S.d.bancos.flatMap(b => (b.contas || []).map(c => c.pessoa)).filter(Boolean))];
// quanto a pessoa da conta tem investido no banco: os investimentos ligados à conta (escolhida por pessoa); os de antes,
// sem a conta, pelos de um terceiro com o nome dela, senão os seus
export function investidoNaConta(c, bancoId, d = S.d) {
  const terc = new Set(d.investimentos.filter(i => i.titular === 'terceiros').map(i => semAcento(i.terceiro)));
  const p = semAcento(c.pessoa), deTerc = p && terc.has(p);
  const contasDoBanco = new Set(((d.bancos.find(b => b.id === bancoId) || {}).contas || []).map(k => k.id));
  return d.investimentos.filter(i => i.banco === bancoId && (i.conta && contasDoBanco.has(i.conta) ? i.conta === c.id
    : deTerc ? i.titular === 'terceiros' && semAcento(i.terceiro) === p : i.titular !== 'terceiros'))
    .reduce((s, i) => s + valorHoje(i), 0);
}
/* Onde se escolhe o banco: um botão por pessoa quando o banco tem mais de uma conta (Banco · Ana, Banco · Beto), senão
   um por banco. [{banco, conta, nome, cor}] */
export function opcoesBanco(bancos = S.d.bancos) {
  return bancos.flatMap(b => {
    const cs = (b.contas || []).filter(c => c && c.id);
    return cs.length > 1 ? cs.map(c => ({ banco: b.id, conta: c.id, nome: b.nome + (c.pessoa ? ' · ' + c.pessoa : ''), cor: b.cor }))
      : [{ banco: b.id, conta: cs[0] ? cs[0].id : '', nome: b.nome, cor: b.cor }];
  });
}
// a conta de um investimento: a escolhida; nos de antes, num banco com várias pessoas, a do terceiro dono dele, senão a de
// quem usa o app (ou a primeira)
export function contaDoInvest(f, bancos = S.d.bancos) {
  const b = bancos.find(x => x.id === f.banco), cs = (b && b.contas) || [];
  if (f.conta && cs.some(c => c.id === f.conta)) return f.conta;
  if (cs.length <= 1) return cs[0] ? cs[0].id : '';
  const quem = semAcento(f.titular === 'terceiros' ? f.terceiro : (S.usuario || '').split(' ')[0]);
  return (cs.find(c => quem && semAcento(c.pessoa) === quem) || cs[0]).id;
}
// o banco de um investimento como aparece no card e no relatório: com a pessoa da conta quando o banco tem mais de uma
// (Banco Azul · Ana); igual ao calc.banco_do_invest
export function bancoDoInvest(i, bancos = S.d.bancos) {
  const b = bancos.find(x => x.id === i.banco);
  if (!b) return '';
  const cs = (b.contas || []).filter(c => c && c.id), k = cs.length > 1 && cs.find(c => c.id === contaDoInvest(i, bancos));
  return b.nome + (k && k.pessoa ? ' · ' + k.pessoa : '');
}
// o próximo nível da conta (o nome e quanto ele pede): {nome, pede, tem, falta} ou null
export function metaNivel(c, bancoId) {
  const pede = +c.meta_valor || 0;
  if (!c.meta_nivel || !(pede > 0)) return null;
  const tem = investidoNaConta(c, bancoId);
  return { nome: c.meta_nivel, pede, tem, falta: Math.max(0, pede - tem) };
}
// O brlCurtoFora não esconde (o que um banco ou um cartão pede para dar o nível); o brlCurto, o dinheiro da casa, sim
export const brlCurto = v => S.oculto ? RS + OC : brlCurtoFora(v);
export const brlCurtoFora = v => v >= 1e6 ? `${RS}${(v / 1e6).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}\u00a0mi` : v >= 1e4 ? `${RS}${Math.round(v / 1000)}\u00a0mil` : brlFora(v, 0);
const NIVEIS_SUG = ['Black', 'Platinum', 'Gold', 'Infinite', 'Signature', 'Ultravioleta', 'Personnalité', 'Prime', 'Select', 'Estilo', 'Exclusive', 'One', 'Win'];
/* Inativos no fim, recolhidos (padrão de todos os apps da família): o que está inativo, encerrado ou ignorado de
   propósito fica numa seção no fim, fechada, com o nome e a contagem; abre num toque (a escolha vale até sair do app) */
export const ABERTOS = new Set();
export function recolhido(id, titulo, n, corpo, icone = 'archive', showCount = true) {
  if (!n) return '';
  const on = ABERTOS.has(id);  // A seta e o ícone antes do nome, como as outras linhas
  return html`<div class="recolhido${on ? ' on' : ''}" data-rec="${id}"><button type="button" class="recolhido-t" data-a="recolher" data-v="${id}" aria-expanded="${on}">${ic('chev', 'ic-s')}${ic(icone, 'ic-s')}${titulo}${showCount ? ` (${n})` : ''}</button>
    ${on ? html`<div class="recolhido-c">${typeof corpo === 'function' ? corpo() : corpo}</div>` : ''}</div>`;
}
// o nível (da conta, do cartão, o próximo) em botões, com o Outro para escrever um que não está na lista; um nível escrito antes que não está na
// lista entra nela: os níveis seguem em botões na janela e cada um é um campo que fecha pelo título, como os outros; no Editar banco ele começa
// fechado, com o escolhido ao lado, e no Novo banco, aberto
const nivelQueFecha = (c, i, k, nome) => html`<div class="nivel-c campo dobra-c" data-dobra="nivel:${i}:${k}" ?data-fechado=${FB.id}><div class="lbl">${nome}</div>${campoNivel(c, i, k, nome)}</div>`;
function campoNivel(c, i, k, rotulo) {
  const v = String(c[k] || '');
  if ((c._outro || {})[k]) return html`<input class="inp" data-fbc="${k}" data-i="${i}" .value=${valorVivo(v)} placeholder="Escreva o nível" autocomplete="off" maxlength="30" aria-label="${rotulo}">`;
  // Os níveis em botões, com o Nenhum e o Outro
  const ops = !v || NIVEIS_SUG.includes(v) ? NIVEIS_SUG : [v, ...NIVEIS_SUG];
  const icn = k === 'cartao_nivel' ? 'card' : 'gift';
  const bt = (val, nome, icone) => html`<button type="button" class="chip${val === v ? ' on' : ''}" role="radio" aria-checked="${val === v}" data-a="bc-nivel" data-k="${k}" data-i="${i}" data-v="${val}">${ic(icone, 'ic-s')}${nome}</button>`;
  return html`<div class="chips c2 niveis" role="radiogroup" aria-label="${rotulo}" data-nivel="${k}" data-i="${i}">${bt('', 'Nenhum', 'x')}${ops.map(n => bt(n, n, icn))}${bt('__outro', 'Outro', 'edit')}</div>`;
}

// um endereço de e-mail (ou um domínio) longo quebra a linha depois do @ e dos pontos, sem sair do botão
export const quebraEnd = t => trechos(t, /([@.])/g, (m) => html`${m[1]}<wbr>`);
export let FB = null;
// sobre: aberto por cima de outra janela (o + Banco do Conferir lançamentos), volta para ela ao salvar ou cancelar
// um banco novo: a próxima cor livre e, em Quem tem conta, as pessoas (de início, quem usa o app; no Adicionar e abrir
// outro, as do banco de antes)
function bancoNovo(nome, pessoas) {
  const usadas = S.d.bancos.map(x => x.cor);
  const eu = S.usuario ? S.usuario.split(' ')[0] : (pessoasContas()[0] || '');
  return { id: null, nome: nome || '', cor: CORES_BANCO.find(c => !usadas.includes(c)) || CORES_BANCO[0], obs: '',
    contas: (pessoas && pessoas.length ? pessoas : [eu]).map(p => ({ id: 'k-' + uid(), pessoa: p, cartao: false, fechamento: '', vencimento: '' })) };
}
// A lista oficial dos bancos (a do servidor, ou a dos comuns até ela chegar), os comuns primeiro
const bancosBr = () => S.bancosBr || BANCOS_BR;
const bancoBrPorCodigo = c => bancosBr().find(b => b.codigo === c) || null;
// pelo nome igual (o amigável ou o oficial); senão o nome de um comum dentro do nome («Inter da Ana»), o mais comprido
export function bancoBrPorNome(nome) {
  const n = semAcento(nome).replace(/[^a-z0-9]+/g, ' ').trim(), so = t => semAcento(t).replace(/[^a-z0-9]+/g, ' ').trim();
  if (!n) return null;
  const igual = bancosBr().find(b => so(b.nome) === n || (b.oficial && so(b.oficial) === n));
  if (igual) return igual;
  const dentro = bancosBr().filter(b => b.comum && ` ${n} `.includes(` ${so(b.nome)} `));
  return dentro.sort((a, b) => b.nome.length - a.nome.length)[0] || null;
}
function carregarBancosBr() {
  if (S.bancosBr || S.bancosBrPedido) return;
  S.bancosBrPedido = true;
  api.bancosLista().then(r => {
    const l = (Array.isArray(r && r.bancos) ? r.bancos : []).filter(b => b && /^\d{3}$/.test(b.codigo) && b.nome);
    if (!l.length) return;
    S.bancosBr = [...l.filter(b => b.comum), ...l.filter(b => !b.comum)];
    const dl = document.getElementById('dl-b');
    if (dl) desenhar(opcoesBancosBr(), dl);
  }).catch(() => {}).finally(() => { S.bancosBrPedido = false; });
}
// as sugestões do nome: «Inter · 077» (escolher guarda o código) e os comuns que não têm código (Rico, Viacredi)
function opcoesBancosBr() {
  const l = bancosBr(), nomes = new Set(l.map(b => semAcento(b.nome)));
  return pedacos([...l.map(b => `${b.nome} · ${b.codigo}`), ...BANCOS_COMUNS.filter(x => !nomes.has(semAcento(x)))].map(x => html`<option value="${x}">`));
}
const textoCodigoBanco = f => f.codigo ? `Código ${f.codigo}${(bancoBrPorCodigo(f.codigo) || {}).oficial ? ` · ${bancoBrPorCodigo(f.codigo).oficial}` : ''}` : '';
// o nome escrito ou escolhido: «Inter · 077» fica só Inter e guarda o código; um nome da lista também guarda
export function bancoNomeDigitado(el) {
  const m = /^(.+) · (\d{3})$/.exec(el.value.trim()), o = m ? bancoBrPorCodigo(m[2]) : bancoBrPorNome(el.value);
  if (m) el.value = m[1];
  FB.nome = el.value;
  if (o) Object.assign(FB, { codigo: o.codigo, ispb: o.ispb || '' }); else { delete FB.codigo; delete FB.ispb; }
  const p = $('.folha .banco-cod');
  if (p) p.textContent = textoCodigoBanco(FB);
}
export function abrirBanco(id, nome, sobre) {
  const b = id && S.d.bancos.find(x => x.id === id);
  FB = b ? clone(b) : bancoNovo(nome);
  const o = !b && nome ? bancoBrPorNome(nome) : null;
  if (o) Object.assign(FB, { codigo: o.codigo, ispb: o.ispb || '' });
  carregarBancosBr();
  if (!FB.contas || !FB.contas.length) FB.contas = bancoNovo().contas;
  FB.erro = ''; FB.erroOf = '';
  abrirFolha(() => {
    const n = FB.id ? S.d.investimentos.filter(i => i.banco === FB.id).length : 0;
    return {
      titulo: FB.id ? 'Editar banco' : 'Novo banco',
      corpo: html`<div class="campo"><label for="b-nome">Nome</label><input id="b-nome" class="inp" ${classes({ erro: FB.erro })} data-fb="nome" aria-required="true" .value=${valorVivo(FB.nome)} placeholder="Ex.: o nome do seu banco" data-sug="dl-b" autocomplete="off">
          <datalist id="dl-b" ${renderInto(opcoesBancosBr())}></datalist>${FB.erro ? html`<div class="msg-erro">${FB.erro}</div>` : ''}<p class="ajuda banco-cod" .textContent=${live(textoCodigoBanco(FB))}></p>${FB.id ? '' : sugestoesBanco()}</div>
        <div class="campo dobra-c" data-dobra="banco-cor"><div class="lbl">Cor<span class="fl-val cor-val" style="--c:${FB.cor}" aria-hidden="true"></span></div>${etiquetasCor(corNaPaleta(FB.cor), 'b-cor', 'Cor do banco')}</div>
        <div class="campo" data-valor="pessoas"><div class="lbl">Quem tem conta neste banco</div>
          ${FB.contas.map((c, i) => html`<div class="conta-ed">
            <div class="conta-l"><input class="inp" data-fbc="pessoa" data-i="${i}" .value=${valorVivo(c.pessoa || '')} placeholder="Nome, ex.: Ana" data-sug="dl-pessoas" autocomplete="off" aria-label="Nome da pessoa">
              ${FB.contas.length > 1 ? html`<button class="icbtn" data-a="bc-rm" data-i="${i}" tabindex="-1" aria-label="Tirar esta pessoa">${ic('trash', 'ic-s')}</button>` : ''}</div>
            ${abasConta(c, i)}
            ${(c._aba || 'conta') === 'conta' ? html`${nivelQueFecha(c, i, 'nivel', 'Nível da conta')}
            ${nivelQueFecha(c, i, 'meta_nivel', 'Próximo nível')}
            <div class="nivel-c campo"><div class="lbl">Investimento pedido</div><div class="pref"><span>R$</span><input inputmode="decimal" data-fbc="meta_valor" data-i="${i}" .value=${valorVivo(typeof c.meta_valor === 'number' ? NF0.format(c.meta_valor) : c.meta_valor || '')} placeholder="0" aria-label="Investimento pedido"></div></div>
            <p class="ajuda nivel-meta" data-meta="${i}" ${renderInto(textoMeta(c, FB.id))}></p>
            ${botaoBenConta(c)}` : ''}
            ${c._aba === 'cartoes' ? html`${grupoCartao('debito', html`<div class="linha-sw"><div>${tituloLinha('card', 'Tem cartão de débito?')}</div><button class="sw${c.debito !== false ? ' on' : ''}" data-a="bc-debito" data-i="${i}" aria-label="Tem cartão de débito"></button></div>`)}
            ${grupoCartao('credito', html`<div class="linha-sw"><div>${tituloLinha('card', 'Tem cartão de crédito?')}</div><button class="sw${c.cartao ? ' on' : ''}" data-a="bc-cartao" data-i="${i}" aria-label="Tem cartão de crédito"></button></div>`,
            c.cartao ? html`<div class="duo"><div><div class="lbl">Fecha dia</div><div class="pref"><input inputmode="numeric" data-fbc="fechamento" data-i="${i}" aria-label="Fecha dia" .value=${valorVivo(c.fechamento || '')} placeholder="3"></div></div>
              <div><div class="lbl">Vence dia</div><div class="pref"><input inputmode="numeric" data-fbc="vencimento" data-i="${i}" aria-label="Vence dia" .value=${valorVivo(c.vencimento || '')} placeholder="10"></div></div></div>
            ${FB.id ? html`<p class="ajuda">Mudar o dia vale para as compras em aberto. As já pagas ficam na fatura delas.</p>` : ''}
            ${nivelQueFecha(c, i, 'cartao_nivel', 'Nível do cartão')}
            <div class="duo nivel-l"><div><div class="lbl">Limite</div><div class="pref"><span>R$</span><input inputmode="decimal" data-fbc="limite" data-i="${i}" .value=${valorVivo(typeof c.limite === 'number' ? NF0.format(c.limite) : c.limite || '')} placeholder="0" aria-label="Limite do cartão"></div></div></div>
            <p class="ajuda limite-disp" data-lim="${i}" ${renderInto(textoLimite(c))}></p>
            <div class="linha-sw"><div>${tituloLinha('users', 'Tem cartão adicional?')}</div><button class="sw${(c.adicionais || []).length ? ' on' : ''}" data-a="bc-adic" data-i="${i}" aria-label="Tem cartão adicional"></button></div>
            ${(c.adicionais || []).length ? subOpcoes(html`${c.adicionais.map((a, j) => html`<div class="adic-item"><div class="duo nivel-l adic"><div><div class="lbl">Para quem</div><input class="inp" data-fba="pessoa" data-i="${i}" data-j="${j}" .value=${valorVivo(a.pessoa || '')} placeholder="Nome, ex.: Beto" data-sug="dl-pessoas" autocomplete="off" aria-label="Para quem é o adicional"></div>
              <div><div class="lbl">Limite</div><div class="adic-l"><div class="pref${a.mesmo_limite ? ' ro' : ''}"><span>R$</span><input inputmode="decimal" data-fba="limite" data-i="${i}" data-j="${j}" .value=${valorVivo(a.mesmo_limite ? (numDinheiro(c.limite) > 0 ? NF0.format(numDinheiro(c.limite)) : '') : typeof a.limite === 'number' ? NF0.format(a.limite) : a.limite || '')} placeholder="${a.mesmo_limite ? 'o do principal' : '0'}" ?readonly=${a.mesmo_limite} aria-readonly=${a.mesmo_limite ? 'true' : nothing} aria-label="Limite do adicional"></div>
                <button class="icbtn" data-a="bc-adic-rm" data-i="${i}" data-j="${j}" tabindex="-1" aria-label="Tirar este adicional">${ic('trash', 'ic-s')}</button></div></div></div>
            <div class="linha-sw adic-mesmo"><div>${tituloLinha('card', 'Mesmo limite do principal')}</div><button class="sw${a.mesmo_limite ? ' on' : ''}" data-a="bc-adic-mesmo" data-i="${i}" data-j="${j}" aria-label="Mesmo limite do cartão principal"></button></div></div>`)}
            <button class="chip add adic-add" data-a="bc-adic-add" data-i="${i}">${ic('plus', 'ic-s')}Outro adicional</button>`) : ''}` : '')}` : ''}
            ${c._aba === 'global' ? html`${campoGlobal(c, i, 'debito_global', 'Tem cartão de débito global?')}
            ${campoGlobal(c, i, 'credito_global', 'Tem cartão de crédito global?')}` : ''}
          </div>`)}
          <button class="chip add" data-a="bc-add">${ic('plus', 'ic-s')}Outra pessoa</button>
          <datalist id="dl-pessoas">${pessoasContas().map(p => html`<option value="${p}">`)}</datalist></div>
        <div class="campo dobra-c" data-dobra="banco-obs"><div class="lbl">Observação${(FB.obs || '').trim() ? html`<span class="fl-val">· ${FB.obs.trim().split('\n')[0]}</span>` : ''}</div>
          <textarea id="b-obs" class="inp grow" rows="1" data-fb="obs" placeholder="Agência, conta, gerente…" autocomplete="off" aria-label="Observação" .value=${valorVivo(FB.obs || '')}></textarea></div>
        ${iaOn() ? html`<div class="campo dobra-c" data-dobra="banco-ofertas"><div class="lbl">Página de ofertas${(FB.ofertas || '').trim() ? html`<span class="fl-val">· ${dominioUrl(FB.ofertas.trim())}</span>` : ''}</div>
          <input id="b-ofertas" class="inp" ${classes({ erro: FB.erroOf })} data-fb="ofertas" aria-label="Página de ofertas" type="url" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" .value=${valorVivo(FB.ofertas || '')}
            placeholder="${paginaPronta(FB.nome) ? 'Automática: ' + emTexto(dominioUrl(paginaPronta(FB.nome))) : 'https://…'}">
          ${FB.erroOf ? html`<div class="msg-erro">${FB.erroOf}</div>` : html`<p class="ajuda">As taxas desta página entram nas Oportunidades.</p>`}</div>` : ''}
        ${n ? html`<p style="color:var(--muted);margin:0">${plural(n, 'investimento usa', 'investimentos usam')} este banco.</p>` : ''}`,
      pe: html`${FB.id ? lixeiraPe('b-excluir') : ''}${FB.id || sobre ? '' : botaoOutro('b-salvar')}<button class="btn pri" data-a="b-salvar">${FB.id ? html`${ic('check')}Salvar` : html`${ic('plus')}Adicionar`}</button>`,
    };
  }, null, sobre);
}
// o banco cadastrado do Conferir lançamentos: as linhas sem conta vão para ele (no cartão, se a IA viu compra no cartão)
function usarBancoNaRevisao(b) {
  const s = IAS;
  if (!s || !s.itens) return;
  for (const it of s.itens) {
    if (it.conta) continue;
    const doBanco = bancoPorNome(it.banco)?.id === b.id;
    const c = contaDoBanco(b, doBanco ? it.cartao : s.cartaoMaioria);
    if (!c) continue;
    it.conta = c.id;
    it.noCartao = !it.desconsiderado && !!c.cartao && (doBanco ? it.cartao === true : s.cartaoMaioria && it.cartao !== false);
  }
  const c = contaDoBanco(b, s.cartaoMaioria);
  if (c) Object.assign(s, { conta: c.id, cartao: s.cartaoMaioria && !!c.cartao });
  s.bancoNovo = '';
}
// o limite do cartão: o que está usado são as compras ainda não pagas nele (também as parcelas que ainda vêm), menos os
// estornos; o resto está disponível (como no app do banco, aproximado pelo que foi lançado aqui)
function limiteUsado(contaId, d = S.d) {
  return Math.max(0, d.lancamentos.filter(l => l.conta === contaId && l.cartao && !l.pago && !l.pulado && !l.ajuste)
    .reduce((s, l) => s + (l.tipo === 'receita' ? -1 : 1) * (+l.valor || 0), 0));
}
export function textoLimite(c) {
  const lim = numDinheiro(c.limite) || 0;
  if (!(lim > 0)) return '';
  const usado = limiteUsado(c.id), livre = lim - usado;
  return usado > 0 ? `Usado ${brl(usado, 0)}; ${livre >= 0 ? `disponível ${brl(livre, 0)}` : `passou ${brl(-livre, 0)} do limite`}.` : `Disponível ${brl(lim, 0)}.`;
}
// "Você tem R$ 60 mil aqui; o Black pede R$ 100 mil. Faltam R$ 40 mil." (no formulário, enquanto digita)
export function textoMeta(c, bancoId) {
  const pede = numDinheiro(c.meta_valor) || 0;
  if (!bancoId || !c.meta_nivel || !(pede > 0)) return bancoId ? `Você tem ${brl(investidoNaConta(c, bancoId), 0)} investidos aqui.` : '';
  const tem = investidoNaConta(c, bancoId), falta = pede - tem;
  return `Você tem ${brl(tem, 0)} aqui; o ${emTexto(c.meta_nivel)} pede ${brl(pede, 0)}. ${falta > 0 ? `Faltam ${brl(falta, 0)}.` : 'Já dá.'}`;
}
export function salvarBanco(eOutro) {
  const nome = (FB.nome || '').trim();
  if (!nome) { FB.erro = 'Dê um nome ao banco.'; pintarFolha(); return; }
  if (S.d.bancos.some(b => b.id !== FB.id && b.nome.toLowerCase() === nome.toLowerCase())) { FB.erro = 'Já existe um banco com esse nome.'; pintarFolha(); return; }
  // a página de ofertas do banco (o endereço sem o https:// ganha o https://)
  let ofertas = String(FB.ofertas || '').trim();
  if (ofertas && !/^[a-z]+:/i.test(ofertas) && /^(www\.)?[a-z0-9-]+(\.[a-z0-9-]+)+(\/\S*)?$/i.test(ofertas)) ofertas = 'https://' + ofertas;
  FB.erroOf = ofertas && !(URL_OFERTAS.test(ofertas) && ofertas.length <= 400) ? 'Use o endereço da página, começando com https://' : '';
  if (FB.erroOf) { pintarFolha(); return; }
  const dia = (v, p) => Math.min(31, Math.max(1, parseInt(v, 10) || p));
  const b = { id: FB.id || 'b-' + uid(), nome, cor: FB.cor, obs: (FB.obs || '').trim(),
    contas: FB.contas.map(c => {
      const k = { id: c.id, pessoa: (c.pessoa || '').trim(), cartao: !!c.cartao, fechamento: dia(c.fechamento, 1), vencimento: dia(c.vencimento, 10) };
      if (c.debito === false) k.debito = false; // sem cartão de débito (de começo, tem: como antes)
      for (const g of ['debito_global', 'credito_global']) if (MOEDAS_GLOBAL.some(([v]) => v === c[g])) k[g] = c[g];
      // O adicional do crédito global e para quem é; O do débito global também
      for (const g of ['debito_global', 'credito_global']) {
        if (k[g] && c[g + '_adicional']) k[g + '_adicional'] = true;
        if (k[g + '_adicional'] && String(c[g + '_para'] || '').trim()) k[g + '_para'] = String(c[g + '_para']).trim().slice(0, 30);
      }
      const txt = x => String(x || '').trim().slice(0, 30);
      if (txt(c.nivel)) k.nivel = txt(c.nivel);
      if (k.cartao && txt(c.cartao_nivel)) k.cartao_nivel = txt(c.cartao_nivel);
      const lim = Math.round((numDinheiro(c.limite) || 0) * 100) / 100;
      if (k.cartao && lim > 0) k.limite = lim;
      const adic = k.cartao ? (c.adicionais || []).map(a => {
        const x = { id: a.id || 'a-' + uid(), pessoa: String(a.pessoa || '').trim().slice(0, 40) };
        const la = Math.round((numDinheiro(a.limite) || 0) * 100) / 100;
        if (a.mesmo_limite) x.mesmo_limite = true;  // Divide o limite do cartão principal
        else if (la > 0) x.limite = la;
        return x;
      }).filter(a => a.pessoa) : [];
      if (adic.length) k.adicionais = adic;
      const pede = Math.round((numDinheiro(c.meta_valor) || 0) * 100) / 100;
      if (txt(c.meta_nivel) && pede > 0) Object.assign(k, { meta_nivel: txt(c.meta_nivel), meta_valor: pede });
      return k;
    }) };
  if (ofertas) b.ofertas = ofertas;
  if (/^\d{3}$/.test(FB.codigo || '')) { b.codigo = FB.codigo; if (/^\d{8}$/.test(FB.ispb || '')) b.ispb = FB.ispb; }
  const naRevisao = !FB.id && PILHA.length && PILHA[PILHA.length - 1].montar === montarIA && IAS;
  const outro = !FB.id && !naRevisao && !!eOutro;
  persistir(d => { const k = d.bancos.findIndex(x => x.id === b.id); if (k >= 0) d.bancos[k] = b; else d.bancos.push(b); }, FB.id ? 'Banco salvo' : outro ? ADICIONADO : 'Banco cadastrado')
    .then(ok => {
      if (!ok) return;
      if (outro) {  // O próximo com as mesmas pessoas
        FB = Object.assign(bancoNovo('', b.contas.map(c => c.pessoa).filter(Boolean)), { erro: '', erroOf: '' });
        depoisDoOutro('#b-nome');
      } else if (naRevisao) { usarBancoNaRevisao(b); fecharFolha(false, true); } else fecharFolha();
      if (S.oport !== undefined) carregarOport();  // um banco novo ou outra página: as ofertas dele
    });
}
