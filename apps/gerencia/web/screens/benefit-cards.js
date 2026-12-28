/* Os benefícios por cartão e por conta, e os achados. */
import { ic } from "../components/date-field.js";
import { dobrarRot, iaOn, maisCab, maisLead } from "../components/search.js";
import { FOLHA, pintarFolha } from "../components/sheet.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S } from "../core/state.js";
import { contaDe, contas } from "../helpers/cash-math.js";
import { NF0, brl, brlFora, esc, plural, store } from "../helpers/format.js";
import { toast } from "../shared/toast.js";
import { brlCurto, brlCurtoFora, recolhido } from "./bank-form.js";
import { fixosBen, nomeOrigem } from "./benefit-form.js";
import { BLER, abrirLerBeneficios, blerResposta } from "./benefits-reader.js";
import { botaoRedondo, caixaBen, ehMilhas, linhaBeneficio, milhasDe, noCartoes, nomeCartoes, nomeMilhas, origemBeneficio, progressoMeta, semBeneficio } from "./benefits.js";

// os benefícios por origem (o fixo, a conta), com o aviso quando o fixo acabou ou a conta saiu
export function porOrigemBen(lista) {
  const grupos = new Map();
  for (const b of lista) { const k = b.origem || ''; if (!grupos.has(k)) grupos.set(k, []); grupos.get(k).push(b); }
  return [...grupos.values()].map(g => {
    const o = origemBeneficio(g[0]);
    return `<div class="ben-grupo dobra-c" data-dobra="ben-g:${esc(g[0].origem || '')}"><div class="ben-grupo-cab">${ic(o.tipo === 'fixo' ? 'repeat' : o.tipo === 'conta' ? 'card' : 'gift', 'ic-s')}<b>${esc(o.nome || 'Sem origem')}</b>
      ${!o.ativa ? `<em class="ben-acabou">${o.tipo === 'fixo' ? 'o fixo acabou' : 'a conta saiu'}</em>` : ''}<span class="fl-val">${g.length}</span></div>${caixaBen(g.map(linhaBeneficio).join(''))}</div>`;
  }).join('');
}
/* Um grupo por cartão de crédito, com os benefícios dele e o Identificar (o mesmo do Editar banco, só com a IA); o Novo benefício já com a conta do
   cartão; o Procurar de todos (blocoLote); os encerrados no fim. A 1.158.0 punha aqui todas as contas, com e sem cartão. */
const contasCartaoBen = () => contas().filter(c => c.cartao);
export const ehDeCartao = b => { const o = String(b.origem || ''); return o.startsWith('conta:') && !!(contaDe(o.slice(6)) || {}).cartao; };
// Só os cartões com benefício valendo; os outros, pelo Todos e Os que faltam ou pelo Adicionar
export function cardCartoesBen(encerrado) {
  const cs = contasCartaoBen(), L = S.d.beneficios.filter(b => !ehMilhas(b) && ehDeCartao(b));
  if (!cs.length) return '';
  const vale = L.filter(b => !encerrado(b)), fora = L.filter(encerrado);
  const comBen = cs.filter(c => vale.some(b => b.origem === 'conta:' + c.id));
  const grupos = comBen.map(c => {
    const o = 'conta:' + c.id, l = vale.filter(b => b.origem === o);
    const id = iaOn() ? `<div class="ben-id-pe"><button class="btn peq out ben-id" data-a="ben-identificar" data-v="${esc(o)}">${ic('ia', 'ic-s')}Identificar</button></div>` : '';
    return `<div class="ben-grupo dobra-c" data-dobra="ben-g:${esc(o)}"><div class="ben-grupo-cab">${ic('card', 'ic-s')}<b>${esc(origemBeneficio({ origem: o }).nome)}</b><span class="fl-val">${l.length}</span></div>${caixaBen(l.map(linhaBeneficio).join('') + id)}</div>`;
  }).join('');
  return `<section class="card" id="ben-cartoes">${maisCab('card', 'Benefícios de Cartões', '', comBen.length ? dobrarRot('#ben-cartoes > .ben-grupo > .ben-grupo-cab', '#ben-cartoes') : '')}${maisLead('O que cada cartão de crédito dá: salas VIP, seguros, milhas e créditos. Toque no ✓ para descontar.')}
    ${grupos || semBeneficio(fora)}${blocoLote('cartoes')}${recolhido('ben-cartoes-encerrados', 'Encerrados', fora.length, porOrigemBen(fora))}</section>`;
}
// as origens de cada grupo do Procurar de todos, como o origens_lote do servidor: cartoes, as contas com cartão; gerais, as
// contas sem cartão e os fixos de gasto
export function origensLote(grupo) {
  // Metas, o Para ganhar mais, todas as contas e os fixos
  const cs = contas().filter(c => grupo === 'metas' || !!c.cartao === (grupo === 'cartoes')).map(c => ['conta:' + c.id, nomeOrigem('conta:' + c.id)]);
  return grupo === 'cartoes' ? cs : cs.concat(fixosBen(''));
}
// o Procurar de todos: o estado vem do servidor (o lote de agora e o que ele achou para conferir); enquanto anda, de 1,5 em 1,5 s
let LOTE_T = 0;
export function pedirLoteBen(forcar) {
  if (!iaOn() || (S.loteBen && !forcar)) return;
  S.loteBen = S.loteBen || { lote: null, achados: {} };
  api.beneficiosLote().then(loteChegou).catch(() => {});
}
export function loteChegou(r) {
  const andava = !!(S.loteBen && S.loteBen.lote && S.loteBen.lote.andando);
  S.loteBen = r && typeof r === 'object' ? r : { lote: null, achados: {} };
  const l = S.loteBen.lote;
  clearTimeout(LOTE_T);
  if (l && l.andando) LOTE_T = setTimeout(() => api.beneficiosLote().then(loteChegou).catch(() => {}), 1500);
  else if (andava && l) toast(l.erro || (l.achou ? (l.achou === 1 ? 'Pronto: 1 para conferir' : `Pronto: ${l.achou} para conferir`) : 'A IA não achou benefícios.'));
  if (S.ui.tab === 'mais' && S.ui.maisTela === 'beneficios' && !FOLHA) render();
}
export function loteComecar(corpo) {
  api.beneficiosLoteComecar(corpo).then(loteChegou).catch(e => toast(e.message));
}
// o bloco do Procurar de todos: o que a IA achou para conferir, o Todos e o Os que faltam e o andamento com o Parar: o Para conferir em cima; os
// dois botões das Pesquisas da IA do InventarIA (o loteHtml), com o nome Vários de uma vez nos dois cartões; o Escolher quais e a janela dele saíram
export function blocoLote(grupo) {
  if (!iaOn() || !origensLote(grupo).length) return '';
  const l = (S.loteBen || {}).lote, anda = !!(l && l.andando), aqui = anda && (l.grupo === grupo || l.grupo === 'todos');
  const job = aqui ? `<div class="ben-lote-job" aria-live="polite"><p><span class="giro mini"></span><span>${esc(l.atual ? `Procurando ${l.atual}…` : 'Começando…')} ${l.feitos} de ${l.total}</span></p>
      <span class="ben-barra" role="progressbar" aria-label="Andamento" aria-valuemin="0" aria-valuemax="${l.total}" aria-valuenow="${l.feitos}"><i style="width:${(l.total ? l.feitos / l.total * 100 : 0).toFixed(1)}%"></i></span>
      <button class="btn out" data-a="lote-parar">${ic('x')}Parar</button></div>` : '';
  // Sem a ajuda do «A IA procura… um por um» e o link do Procurar sozinho (fica em Mais › Opções)
  return `${achadosHtml(grupo)}<div class="ben-lote" data-grupo="${grupo}"><div class="lbl">${ic('ia', 'ic-s')}Vários de uma vez</div>
    <div class="btns-2"><button class="btn out" data-a="lote-todos" data-v="${grupo}"${anda ? ' disabled' : ''}>${ic('list-checks')}Todos</button><button class="btn out" data-a="lote-faltam" data-v="${grupo}"${anda ? ' disabled' : ''}>${ic('ia')}Os que faltam</button></div>
    ${job}</div>`;
}
// o que o Procurar de todos achou e ainda não foi conferido: o toque no nome abre a conferência (a mesma do Identificar)
function achadosHtml(grupo) {
  // No Para ganhar mais, só os que acharam oportunidade ou o próximo nível
  const a = (S.loteBen || {}).achados || {}, ok = new Set(origensLote(grupo).map(([o]) => o));
  const ks = Object.keys(a).filter(o => ok.has(o) && (grupo !== 'metas' || (a[o].oportunidades || []).length || a[o].proximo));
  if (!ks.length) return '';
  const linhas = ks.map(o => {
    const r = a[o], nb = (r.beneficios || []).length, nm = (r.oportunidades || []).length;
    const sub = [nb ? plural(nb, 'benefício', 'benefícios') : '', nm ? plural(nm, 'oportunidade', 'oportunidades') : '', r.proximo ? 'o próximo nível' : ''].filter(Boolean).join(' e ');
    return `<div class="ben-row achado-row"><button class="ben-t" data-a="achado-ver" data-v="${esc(o)}"><b>${esc(nomeOrigem(o) || r.nome || 'Sem nome')}</b><span>${esc('Achou ' + (sub || 'nada'))}</span></button>
      ${botaoRedondo('achado-tirar', 'x', 'Descartar', `data-v="${esc(o)}"`)}</div>`;
  }).join('');
  // A faixa de alerta retrátil (PADROES.md), aberta de início (o que a IA achou fica à vista), com a contagem na pílula; o aparelho lembra
  return `<details class="aviso-det ben-achados"${store.get('achados-aberto', true) ? ' open' : ''}><summary>${ic('alert', 'ic-s')}<span class="av-t">Para conferir</span><span class="av-n">${ks.length}</span><svg class="av-ch" viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg></summary>
    <div class="av-corpo">${caixaBen(linhas)}</div></details>`;
}
export function conferirAchado(o) {
  const r = ((S.loteBen || {}).achados || {})[o];
  if (!r) return;
  abrirLerBeneficios(o, false, '', true);
  BLER.achado = o;
  blerResposta(BLER, r);
  pintarFolha();
}
export function tirarAchado(o) {
  api.beneficiosAchadoTirar(o).then(r => { loteChegou(r); toast('Descartado'); }).catch(e => toast(e.message));
}
// Oportunidades: as cadastradas (ou achadas pela IA na leitura) e o próximo nível de cada conta; as que faltam, da mais
// perto para a mais longe; depois as sem como saber e as que já dão
export const MSG_SEM_META = { origem: 'Diga de onde vem', cartao: 'A conta não tem esse cartão', faturas: 'Sem gastos nos últimos 3 meses' };
function condMeta(m, p) {
  if (m.tipo === 'investido') return `com ${brlCurtoFora(p.pede)} investidos${(Array.isArray(m.cartoes) && m.cartoes.length) ? ' · ' + nomeCartoes(m.cartoes) : ''}`;
  if (m.tipo === 'gasto') return `gastando ${brlCurtoFora(p.pede)} por mês ${noCartoes(m.cartoes)}`;
  if (m.tipo === 'milhas') { const b = S.d.beneficios.find(x => x.id === m.milhas), u = b && milhasDe(b).proximo; return `com ${NF0.format(p.pede)} ${u ? u.unidade : 'milhas'} qualificáveis`; }
  return `${m.plano ? m.plano + ' ' : ''}por ${brlFora(p.pede)} por mês`;
}
export function linhaMeta(m) {
  const p = progressoMeta(m), o = origemBeneficio(m), mb = m.tipo === 'milhas' ? S.d.beneficios.find(x => x.id === m.milhas) : null;
  const sub = [mb ? nomeMilhas(mb) : o.nome || 'Sem origem', condMeta(m, p)].join(' · ');
  const barra = p.tem != null && m.tipo !== 'plano' ? `<span class="ben-barra" aria-hidden="true"><i style="width:${p.pct}%"></i></span>` : '';
  const un = mb ? (milhasDe(mb).proximo || {}).unidade || 'milhas' : '';
  const quanto = m.tipo === 'gasto' ? 'média ' + brlCurto(p.tem || 0) : mb ? `tem ${NF0.format(p.tem || 0)}` : 'tem ' + brlCurto(p.tem || 0);
  if (mb) {  // milhas: faltam 14.500 milhas, tem 12.300; o toque abre o programa
    const v = p.ja ? `<b class="meta-ja">${ic('check', 'ic-s')}Já dá</b><small>${esc(quanto)}</small>` : `<b>faltam ${esc(NF0.format(p.falta))}</b><small>${esc(un)} · ${esc(quanto)}</small>`;
    return `<div class="ben-row meta-row${p.ja ? ' ja' : ''}"><button class="ben-t" data-a="ben-editar" data-id="${esc(mb.id)}"><b>${esc('Nível ' + m.ganha)}</b><span>${esc(sub)}</span>${barra}</button>
    <div class="ben-v">${v}</div></div>`;
  }
  const v = p.sem ? `<small>${esc(MSG_SEM_META[p.sem])}</small>`
    : p.ja ? `<b class="meta-ja">${ic('check', 'ic-s')}Já dá</b>${m.tipo !== 'plano' ? `<small>${esc(quanto)}</small>` : ''}`
    : m.tipo === 'plano' ? `<b>+${esc(brl(p.falta))}</b><small>por mês</small>` : `<b>faltam ${esc(brlCurto(p.falta))}</b><small>${esc(quanto)}</small>`;
  const banco = m.nivel ? (contaDe(String(m.origem).slice(6)) || {}).banco : '';
  const acao = m.nivel ? `data-a="banco" data-id="${esc(banco)}"` : `data-a="meta-editar" data-id="${esc(m.id)}"`;
  return `<div class="ben-row meta-row${p.ja ? ' ja' : ''}"><button class="ben-t" ${acao}><b>${esc(m.nivel ? 'Nível ' + m.ganha : m.ganha)}</b><span>${esc(sub)}</span>${barra}</button>
    <div class="ben-v">${v}</div></div>`;
}
