/* As assinaturas em promoção. */
import { FALTA, faltaCartao } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { iaOn, maisCab, maisTela } from "../components/search.js";
import { FOLHA } from "../components/sheet.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S } from "../core/state.js";
import { brl, brlFora, diasEntre, fDataC, hoje, iso, pData, plural } from "../helpers/format.js";
import { emTexto, html, juntar, pedacos } from "../shared/lit.js";
import { recolhido } from "./bank-form.js";
import { conferirNumero } from "./home.js";
import { juntarE, naoConferiu, progConf } from "./saving-tips.js";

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
let promosPedido = null, promosTimer = null;
export function carregarPromos(forcar) {
  if (promosPedido && !forcar) return promosPedido;
  const antes = S.promos;
  promosPedido = (forcar ? api.promosConferir() : api.promocoes()).then(r => {
    if (!forcar && S.promos !== antes) return;  // mudou enquanto esperava (os testes trocam): a resposta atrasada não volta
    S.promos = r;
    clearTimeout(promosTimer);
    if (r && r.conferindo) promosTimer = setTimeout(() => carregarPromos(), 3000);
    if (!FOLHA && (S.ui.tab === 'inicio' || maisTela() === 'beneficios')) render(); else conferirNumero();
  }).catch(e => naoConferiu('promos', e, forcar, carregarPromos)).finally(() => { promosPedido = null; });
  return promosPedido;
}
export const promoNova = (x, h = hoje()) => !!x.visto && diasEntre(pData(x.visto), h) < 7;
export const mesesTxt = m => m ? `por ${m} ${m === 1 ? 'mês' : 'meses'}` : '';
function linhaPromo(x) {
  // O plano de vários meses com o desconto escrito na página («no plano de 12 meses · R$ 200,00 · 44% a menos»)
  const per = x.periodo ? [`no plano de ${x.meses} meses`, x.total ? brlFora(x.total) : '', x.pct ? `${x.pct}% a menos` : ''] : [mesesTxt(x.meses)];
  const sub = [x.plano, ...per, x.quem, x.ate ? 'até ' + fDataC(pData(x.ate)) : '', x.paga ? `você paga ${brl(x.paga)}` : '',
    x.onde ? 'em ' + x.onde : x.busca ? 'pela busca da IA' : ''].filter(Boolean).join(' · ');  // Não conferida na página (o site só mostra no navegador); A de um parceiro diz onde
  return html`<div class="ben-row promo-row"><a class="ben-t" href="${x.url}" target="_blank" rel="noopener"><b>${x.nome}${promoNova(x) ? html`<i class="promo-nova">nova</i>` : ''}</b><span>${sub}</span></a>
    <div class="ben-v"><b>${brlFora(x.preco)}</b><small>${x.normal ? 'de ' + emTexto(brlFora(x.normal)) : 'por mês'}</small></div></div>`;
}
// O site que só se monta num navegador, com o Leitor de página desligado no CorrerIA
export const precisaDeNavegador = cls => html`<p class="dica-quando ${cls}">${ic('external-link', 'ic ic-s')}<span>Uma página só aparece num navegador. Para ler, ligue o Leitor de página no CorrerIA, em Mais › Configurações › Integrações.</span></p>`;
export function blocoPromos() {
  const P = S.promos;
  if (P === undefined && !FALTA.has('promos')) carregarPromos();
  if (!P && promosOn() && FALTA.has('promos')) return html`<section class="card promo-grupo" id="promocoes">${maisCab('percent', 'Assinaturas em promoção')}${faltaCartao('promos')}</section>`;
  if (!P || !P.ligado) return '';
  const lista = P.promocoes || [], servs = P.servicos || [];
  const sem = servs.filter(x => !['ok', 'pendente'].includes(x.status)), lidas = servs.filter(x => x.status === 'ok').length;
  if (P.parceiros && !['ok', 'pendente'].includes(P.parceiros)) sem.push({ nome: 'Promoções de parceiros', status: P.parceiros });
  const quando = P.atualizado ? new Date(P.atualizado) : null;
  const hora = quando ? quando.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }) : '';
  const st = P.conferindo ? 'Conferindo as páginas oficiais…' : !quando ? 'Ainda não conferidas.'
    : `${plural(lidas, 'assinatura conferida', 'assinaturas conferidas')} ${iso(quando) === iso(hoje()) ? 'hoje, às ' + hora : 'em ' + fDataC(quando)}.`;
  const ap = (P.aparelhos || []).length ? ` Nos seus aparelhos: ${juntarE(P.aparelhos)}.` : '';
  // Um cartão
  let h = juntar(html`${maisCab('percent', 'Assinaturas em promoção', lista.length ? String(lista.length) : '')}
    ${lista.length ? lista.map(linhaPromo) : html`<p class="vazio promo-vazio">${P.conferindo && !quando ? 'Conferindo as páginas oficiais…' : 'Nenhuma agora.'}</p>`}
    ${P.conferindo && P.progresso ? pedacos([progConf(P.progresso), ap ? html`<p class="dica-quando promo-st">${ic('home', 'ic ic-s')}<span>${ap.trim()}</span></p>` : ''])
      : html`<p class="dica-quando promo-st">${ic(P.conferindo ? 'refresh' : 'clock', 'ic ic-s')}<span>${st + ap}</span></p>`}`);
  // O recolhido antes do botão, e a lista dele numa grade (duas colunas a partir de 1000 px)
  h = juntar(h, recolhido('promo-sem', 'Sem como conferir', sem.length, html`<div class="promo-sem-lista">${sem.map(x => html`<p class="promo-sem-l">${x.url ? html`<a href="${x.url}" target="_blank" rel="noopener">${x.nome}</a>` : x.nome} <small>${ST_PROMO[x.status] || ''}</small></p>`)}</div>`, 'alert'));
  h = juntar(h, P.navegador ? precisaDeNavegador('promo-nav') : '');
  h = juntar(h, html`<div class="dica-btns promo-btns"><button class="btn out" data-a="promo-conferir" ?disabled=${P.conferindo}>${ic('refresh')}${P.conferindo ? 'Conferindo…' : 'Conferir agora'}</button></div>`);
  return html`<section class="card promo-grupo" id="promocoes">${h}</section>`;
}
export function promosDemo() {
  const h = hoje(), d = n => iso(new Date(h.getTime() + n * 86400000));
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
