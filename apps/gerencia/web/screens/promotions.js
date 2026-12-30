/* As assinaturas em promoção. */
import { MISSING, missingCard } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { iaOn, moreHeader, moreSection } from "../components/search.js";
import { TOP_SHEET } from "../components/sheet.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S } from "../core/state.js";
import { brl, outsideBrl, daysBetween, fDataC, today, iso, pData, plural } from "../helpers/format.js";
import { asText, html, doMerge, chunks } from "../shared/lit.js";
import { collapsed } from "./bank-form.js";
import { checkNumber } from "./home.js";
import { joinAnd, didNotCheck, progConf } from "./saving-tips.js";

/* --------- Assinaturas em promoção: as assinaturas de vídeo, música e jogos que funcionam nos aparelhos do InventarIA, com o preço conferido na
   página oficial (o servidor lê uma vez por dia; promotion_search.py). Ficam no alto das Oportunidades; a nova (dos últimos 7 dias) entra também nos Avisos
   da Agora. Vêm com as Dicas de economia e a IA. */
// As Oportunidades ligam e desligam também as assinaturas em promoção
export const oportOn = () => S.d.ajustes.oportunidades !== false;
export const promosOn = () => iaOn() && oportOn();  // A frequência e o aviso são os das oportunidades (Mais › Configurações › Opções)
// Os motivos escritos pelo que acontece (o site que recusa o app; o preço que só aparece no navegador); a busca da IA tenta antes de cair aqui
const ST_PROMO = { sem_acesso: 'o site não deixa o GerencIA abrir a página', sem_precos: 'o preço em reais só aparece no navegador', erro_ia: 'a IA não respondeu',
  nao_confere: 'os preços não bateram com a página', sem_ia: 'sem IA no Home Assistant', ia_desligada: 'IA desligada', pendente: 'falta conferir',
  busca_vazia: 'nem a busca da IA achou o preço por mês', sem_busca: 'a IA não busca na web' };
let promosRequest = null, promosTimer = null;
export function loadPromos(force) {
  if (promosRequest && !force) return promosRequest;
  const before = S.promos;
  promosRequest = (force ? api.promosCheck() : api.promocoes()).then(r => {
    if (!force && S.promos !== before) return;  // mudou enquanto esperava (os testes trocam): a resposta atrasada não volta
    S.promos = r;
    clearTimeout(promosTimer);
    if (r && r.conferindo) promosTimer = setTimeout(() => loadPromos(), 3000);
    if (!TOP_SHEET && (S.ui.tab === 'inicio' || moreSection() === 'beneficios')) render(); else checkNumber();
  }).catch(e => didNotCheck('promos', e, force, loadPromos)).finally(() => { promosRequest = null; });
  return promosRequest;
}
export const newPromo = (x, h = today()) => !!x.visto && daysBetween(pData(x.visto), h) < 7;
export const monthsTxt = m => m ? `por ${m} ${m === 1 ? 'mês' : 'meses'}` : '';
function promoRow(x) {
  // O plano de vários meses com o desconto escrito na página («no plano de 12 meses · R$ 200,00 · 44% a menos»)
  const per = x.periodo ? [`no plano de ${x.meses} meses`, x.total ? outsideBrl(x.total) : '', x.pct ? `${x.pct}% a menos` : ''] : [monthsTxt(x.meses)];
  const sub = [x.plano, ...per, x.quem, x.ate ? 'até ' + fDataC(pData(x.ate)) : '', x.paga ? `você paga ${brl(x.paga)}` : '',
    x.onde ? 'em ' + x.onde : x.busca ? 'pela busca da IA' : ''].filter(Boolean).join(' · ');  // Não conferida na página (o site só mostra no navegador); A de um parceiro diz onde
  return html`<div class="benefit-row promo-row"><a class="benefit-t" href="${x.url}" target="_blank" rel="noopener"><b>${x.nome}${newPromo(x) ? html`<i class="promo-new">nova</i>` : ''}</b><span>${sub}</span></a>
    <div class="benefit-v"><b>${outsideBrl(x.preco)}</b><small>${x.normal ? 'de ' + asText(outsideBrl(x.normal)) : 'por mês'}</small></div></div>`;
}
// O site que só se monta num navegador, com o Leitor de página desligado no CorrerIA
export const precisaDeNavegador = cls => html`<p class="tip-when ${cls}">${ic('external-link', 'ic ic-s')}<span>Uma página só aparece num navegador. Para ler, ligue o Leitor de página no CorrerIA, em Mais › Configurações › Integrações.</span></p>`;
export function promosBlock() {
  const P = S.promos;
  if (P === undefined && !MISSING.has('promos')) loadPromos();
  if (!P && promosOn() && MISSING.has('promos')) return html`<section class="card promo-group" id="promocoes">${moreHeader('percent', 'Assinaturas em promoção')}${missingCard('promos')}</section>`;
  if (!P || !P.ligado) return '';
  const itemList = P.promocoes || [], servs = P.servicos || [];
  const without = servs.filter(x => !['ok', 'pendente'].includes(x.status)), readItems = servs.filter(x => x.status === 'ok').length;
  if (P.parceiros && !['ok', 'pendente'].includes(P.parceiros)) without.push({ nome: 'Promoções de parceiros', status: P.parceiros });
  const when = P.atualizado ? new Date(P.atualizado) : null;
  const time = when ? when.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }) : '';
  const st = P.conferindo ? 'Conferindo as páginas oficiais…' : !when ? 'Ainda não conferidas.'
    : `${plural(readItems, 'assinatura conferida', 'assinaturas conferidas')} ${iso(when) === iso(today()) ? 'hoje, às ' + time : 'em ' + fDataC(when)}.`;
  const ap = (P.aparelhos || []).length ? ` Nos seus aparelhos: ${joinAnd(P.aparelhos)}.` : '';
  // Um cartão
  let h = doMerge(html`${moreHeader('percent', 'Assinaturas em promoção', itemList.length ? String(itemList.length) : '')}
    ${itemList.length ? itemList.map(promoRow) : html`<p class="empty-text promo-empty">${P.conferindo && !when ? 'Conferindo as páginas oficiais…' : 'Nenhuma agora.'}</p>`}
    ${P.conferindo && P.progresso ? chunks([progConf(P.progresso), ap ? html`<p class="tip-when promo-st">${ic('home', 'ic ic-s')}<span>${ap.trim()}</span></p>` : ''])
      : html`<p class="tip-when promo-st">${ic(P.conferindo ? 'refresh' : 'clock', 'ic ic-s')}<span>${st + ap}</span></p>`}`);
  // O recolhido antes do botão, e a lista dele numa grade (duas colunas a partir de 1000 px)
  h = doMerge(h, collapsed('promo-sem', 'Sem como conferir', without.length, html`<div class="promo-no-list">${without.map(x => html`<p class="promo-no-l">${x.url ? html`<a href="${x.url}" target="_blank" rel="noopener">${x.nome}</a>` : x.nome} <small>${ST_PROMO[x.status] || ''}</small></p>`)}</div>`, 'alert'));
  h = doMerge(h, P.navegador ? precisaDeNavegador('promo-nav') : '');
  h = doMerge(h, html`<div class="tip-btns promo-btns"><button class="btn out" data-a="promo-conferir" ?disabled=${P.conferindo}>${ic('refresh')}${P.conferindo ? 'Conferindo…' : 'Conferir agora'}</button></div>`);
  return html`<section class="card promo-group" id="promocoes">${h}</section>`;
}
export function promosDemo() {
  const h = today(), d = n => iso(new Date(h.getTime() + n * 86400000));
  const S1 = { id: 'cine_lua', nome: 'Cine Lua', url: 'https://example.com/cine-lua' }, S2 = { id: 'nuvem_jogos', nome: 'Nuvem Jogos', url: 'https://example.com/nuvem-jogos' };
  return { ligado: true, conferindo: false, atualizado: new Date(h.getTime() - 2 * 3600000).toISOString(), inventaria: true, aparelhos: ['TV LG', 'PlayStation', 'celular'],
    promocoes: [Object.assign({ id: 'promo:cine_lua:1', servico: S1.id, plano: 'Padrão', preco: 9.9, meses: 3, normal: 29.9, ate: d(20), quem: 'novos assinantes', visto: d(0) }, S1),
      Object.assign({ id: 'promo:nuvem_jogos:1', servico: S2.id, plano: 'Mensal', preco: 19.9, meses: 0, normal: 39.9, ate: '', quem: '', visto: d(-12), paga: 39.9 }, S2),
      { id: 'promo:som_mais:p:1', servico: 'som_mais', nome: 'Som Mais', url: 'https://example.com/loja-exemplo', plano: 'Individual', preco: 4.9, meses: 3, normal: 21.9,
        ate: '', quem: '', onde: 'Loja Exemplo', parceiro: true, visto: d(-2) }],
    parceiros: 'ok',
    servicos: [Object.assign({ tipo: 'video', status: 'ok', promocoes: 1 }, S1), Object.assign({ tipo: 'jogos', status: 'ok', promocoes: 1 }, S2),
      { id: 'som_mais', nome: 'Som Mais', tipo: 'musica', url: 'https://example.com/som-mais', status: 'ok', promocoes: 0 },
      { id: 'tela_azul', nome: 'Tela Azul', tipo: 'video', url: 'https://example.com/tela-azul', status: 'sem_precos', promocoes: 0 }],
    fora: ['Console Online'] };
}
