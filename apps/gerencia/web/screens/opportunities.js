/* As oportunidades de investimento. */
import { FALTA, faltaCartao } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { bancoPorNome, semAcento } from "../components/photos.js";
import { dobrarRot, iaOn, linhaChave, maisCab, maisLead, maisTela, rotuloCampo, tituloLinha } from "../components/search.js";
import { FOLHA } from "../components/sheet.js";
import { render } from "../core/render.js";
import { api } from "../core/save.js";
import { S } from "../core/state.js";
import { diasTxt, maiuscula, numeroOutro } from "../helpers/cash-math.js";
import { NF0, brl, diasEntre, fData, hoje, iso, pData, plural, store } from "../helpers/format.js";
import { isSpecial, taxBands, taxRate } from "../helpers/investment-tax.js";
import { taxaAnual } from "../helpers/investments-math.js";
import { site } from "../shared/ai-usage.js";
import { classes, emTexto, html, intercalar, juntar, live, pedacos, valorVivo } from "../shared/lit.js";
import { brlCurto, metaNivel } from "./bank-form.js";
import { escolhaDias } from "./entry-form-parts.js";
import { oportOn, precisaDeNavegador } from "./promotions.js";
import { naoConferiu, progConf } from "./saving-tips.js";
import { quemRecebe, semAviso, subOpcoes } from "./settings.js";

/* --------- Oportunidades de investimento: as taxas do Tesouro Direto e as ofertas das páginas escolhidas (lidas pela IA
   no servidor), comparadas com o alvo de cada família e com os seus investimentos. A conta é a mesma do calc.py
   (equivalente, passa_alvo e comparar_meus); o aviso no celular fica em Mais › Configurações › Opções. */
const GRUPO_IDX = { cdi_pct: 'pos', cdi_mais: 'pos', selic_mais: 'pos', poupanca: 'pos', pre: 'pre', ipca_mais: 'ipca' };
const ALVO_GRUPO = { pos: 'op_cdi', pre: 'op_pre', ipca: 'op_ipca' };
const GRUPOS_OP = [['pos', 'Pós-fixado'], ['pre', 'Prefixado'], ['ipca', 'IPCA+']];
export const r2 = v => Math.round(v * 100) / 100;
// o rendimento como o de um CDB, na unidade da família (pos: % do CDI; pre: % ao ano; ipca: IPCA + %); com outro imposto (LCI, LCA): a
// taxa que um CDB precisaria ter para render o mesmo depois do IR do prazo até o vencimento (sem vencimento, o do prazo mais longo)
function equivalente(x, I = S.d.indices, h = hoje()) {
  const grupo = GRUPO_IDX[x.indexador];
  if (!grupo) return null;
  let bruta = taxaAnual(x, I);
  const v = pData(x.vencimento), dias = v ? diasEntre(h, v) : 9999, tax = taxBands(x, iso(h));
  if (tax) bruta = bruta * (1 - taxRate(tax, dias)) / (1 - taxRate(taxBands({}, iso(h)), dias));
  const cdi = (+I.cdi || 0) / 100, ipca = (+I.ipca || 0) / 100;
  const valor = grupo === 'pos' ? (cdi > 0 ? bruta / cdi * 100 : 0) : grupo === 'pre' ? bruta * 100 : ((1 + bruta) / (1 + ipca) - 1) * 100;
  return { grupo, valor: r2(valor) };
}
const alvoDe = (grupo, aj = S.d.ajustes) => { const v = aj[ALVO_GRUPO[grupo]]; return typeof v === 'number' ? v : null; };
// vale o aviso? 'alvo': chega ao alvo da família; sem alvo, 'meus': rende mais que o melhor dos seus da família; '': não
function passaAlvo(x, aj = S.d.ajustes, I = S.d.indices, h = hoje(), invs = S.d.investimentos) {
  const eq = equivalente(x, I, h);
  if (!eq) return '';
  const alvo = alvoDe(eq.grupo, aj);
  if (alvo != null) return eq.valor >= alvo - 1e-9 ? 'alvo' : '';
  const m = compararMeus(x, invs, I, h);
  return m && eq.valor > m.melhor.valor + 1e-9 ? 'meus' : '';
}
// perto dos seus investimentos da mesma família (os seus, não os de terceiros): {n, abaixo, melhor: {nome, valor}} ou null
function compararMeus(x, invs = S.d.investimentos, I = S.d.indices, h = hoje()) {
  const eq = equivalente(x, I, h);
  if (!eq) return null;
  const meus = [];
  for (const i of invs || []) {
    if (i.titular === 'terceiros' || !((+i.valor || 0) > 0)) continue;
    const e = equivalente(i, I, h);
    if (e && e.grupo === eq.grupo) meus.push([e.valor, i.nome || '']);
  }
  if (!meus.length) return null;
  const melhor = meus.reduce((a, m) => m[0] > a[0] ? m : a);
  return { n: meus.length, abaixo: meus.filter(m => m[0] < eq.valor - 1e-9).length, melhor: { nome: melhor[1], valor: melhor[0] } };
}
// a taxa anual (decimal) de um valor na unidade da família, e quanto valor rende em 1 ano sem o IR de um CDB de 1 ano
// (anual_do_grupo e rende_um_ano no calc.py)
const anualGrupo = (grupo, v, I = S.d.indices) => { const cdi = (+I.cdi || 0) / 100, ipca = (+I.ipca || 0) / 100; return grupo === 'pos' ? v / 100 * cdi : grupo === 'pre' ? v / 100 : (1 + ipca) * (1 + v / 100) - 1; };
const rendeUmAno = (grupo, v, valor, I = S.d.indices) => r2((+valor || 0) * anualGrupo(grupo, v, I) * (1 - taxRate(taxBands({}), 365)));
// como o banco escreve (taxa_txt e valor_txt no rate_opportunities.py)
// casas = 0: inteiro quando dá, senão uma casa (113,9% do CDI)
export const numOp = (v, casas = 2) => casas === 0 ? (Math.abs(v - Math.round(v)) < 0.05 ? String(Math.round(v)) : v.toFixed(1).replace('.', ',')) : v.toFixed(casas).replace('.', ',');
function taxaOp(x) {
  const t = +x.taxa || 0;
  return { selic_mais: t > 0.004 ? `Selic + ${numOp(t)}%` : 'Selic', pre: `${numOp(t)}% ao ano`, ipca_mais: `IPCA + ${numOp(t)}%`,
    cdi_pct: `${numOp(t, 0)}% do CDI`, cdi_mais: `CDI + ${numOp(t)}%` }[x.indexador] || '';
}
const valorOp = (grupo, v) => ({ pos: `${numOp(v, 0)}% do CDI`, pre: `${numOp(v)}% ao ano`, ipca: `IPCA + ${numOp(v)}%` }[grupo] || '');
export let oportPedido = null, oportTimer = null, OP_TODAS = false;
export function setOP_TODAS(v) { return (OP_TODAS = v); }
export function carregarOport(forcar) {
  if (oportPedido && forcar === undefined) return oportPedido;
  oportPedido = (forcar === undefined ? api.oportunidades() : api.oportConferir(forcar)).then(r => {
    S.oport = r;
    clearTimeout(oportTimer);
    if (r.conferindo) oportTimer = setTimeout(() => carregarOport(), 2500);
    if (!FOLHA && maisTela() === 'invest') render();
  }).catch(e => naoConferiu('oport', e, forcar, carregarOport))
    .finally(() => { oportPedido = null; });
  return oportPedido;
}
// O que a busca na internet achou, em palavras (ok: quantas de cada banco, na linha)
const ST_BUSCA = { sem_ofertas: 'Nenhuma oferta achada.', nao_confere: 'As taxas achadas não bateram com as páginas.',
  sem_busca: 'A IA Para pesquisar na internet não busca na web: escolha outra em Configurações › Integrações.', erro_ia: 'A IA não respondeu.', sem_ia: 'Sem IA no Home Assistant.' };
const ST_PAGINA = { ok: '', sem_ofertas: 'nenhuma oferta', nao_confere: 'as taxas não bateram', sem_acesso: 'a página não abriu',
  erro_ia: 'a IA não respondeu', sem_ia: 'sem IA no Home Assistant', ia_desligada: 'IA desligada', pendente: 'falta ler' };
// as ofertas vêm dos bancos cadastrados: a página pronta do banco, achada pelo nome, ou a Página de ofertas dele
// (igual ao rate_opportunities.py: PAGINAS_BANCOS, pagina_pronta e paginas_dos_bancos)
const PAGINAS_BANCOS = [
  ['Mercado Pago', ['mercado pago', 'mercadopago'], 'https://www.mercadopago.com.br/cofrinhos'],
  ['Nubank', ['nubank', 'nu', 'nu pagamentos', 'nu bank'], 'https://nubank.com.br/nu/caixinhas'],
  ['PagBank', ['pagbank', 'pag bank', 'pagseguro', 'pag seguro'], 'https://pagbank.com.br/cdb'],
  ['Inter', ['inter'], 'https://inter.co/pra-voce/investimentos/meu-porquinho/'],
];
export const URL_OFERTAS = /^https?:\/\/[^\s/$.?#][^\s]*$/i;
export function paginaPronta(nome) {
  const n = semAcento(nome).replace(/[^a-z0-9]+/g, ' ').trim().replace(/^banco /, '');
  const x = PAGINAS_BANCOS.find(([, nomes]) => nomes.some(a => n === a || n.startsWith(a + ' ')));
  return x ? x[2] : '';
}
export function paginasDosBancos(d = S.d) {
  const paginas = [], sem = [], vistas = new Set();
  for (const b of d.bancos || []) {
    const nome = String(b.nome || '').trim();
    if (!nome) continue;
    const proprio = String(b.ofertas || '').trim(), url = URL_OFERTAS.test(proprio) && proprio.length <= 400 ? proprio : paginaPronta(nome);
    if (!url) sem.push({ id: b.id, nome });
    else if (!vistas.has(url) && paginas.length < 10) { vistas.add(url); paginas.push({ banco: nome, url }); }
  }
  return { paginas, sem };
}
export const dominioUrl = url => String(url || '').replace(/^https?:\/\/(www\.)?/i, '').split(/[/?#]/)[0];
function linhaOport(x) {
  const eq = equivalente(x), passa = passaAlvo(x), m = compararMeus(x);
  // A da busca na internet diz o banco e onde foi vista, com a data
  const sub = [x.origem === 'tesouro' ? 'Tesouro Direto' : x.origem === 'busca' ? `${x.banco} · vista em ${x.fonte}${x.data ? ', ' + fData(pData(x.data)) : ''}` : x.fonte, x.vencimento ? `vence ${fData(pData(x.vencimento))}` : '',
    x.origem !== 'tesouro' && x.liquidez === 'diaria' ? 'liquidez diária' : '', x.condicao || ''].filter(Boolean).join(' · ');
  const extra = isSpecial(x) ? `como CDB de ${eq.grupo === 'pos' ? numOp(eq.valor, 0) + '%' : valorOp(eq.grupo, eq.valor)}` : ['selic_mais', 'cdi_mais'].includes(x.indexador) ? valorOp('pos', eq.valor) : '';
  const meus = !m ? '' : m.abaixo === m.n ? (m.n === 1 ? 'Mais que o seu' : `Mais que os seus ${m.n}`) : !m.abaixo ? (m.n === 1 ? 'Menos que o seu' : 'Menos que os seus')
    : `Mais que ${m.abaixo} dos seus ${m.n}`;
  // quanto o valor da simulação rende em 1 ano aqui, perto do seu melhor; e a meta de nível no banco da oferta
  const valor = +S.d.ajustes.op_simular || 10000, ganho = rendeUmAno(eq.grupo, eq.valor, valor), dif = m ? ganho - rendeUmAno(eq.grupo, m.melhor.valor, valor) : 0;
  // o rendimento em destaque (o foco da linha), na largura toda; embaixo, a diferença para o seu melhor
  const ganhoH = html`<div class="op-ganho"><b>+${brl(ganho, 0)}</b><span>em 1 ano com ${brlCurto(valor)}</span>${m && Math.abs(dif) >= 1
    ? html`<span class="op-dif${dif > 0 ? ' mais' : ''}">${brl(Math.abs(dif), 0)} ${dif > 0 ? 'a mais' : 'a menos'} que o seu melhor</span>` : ''}</div>`;
  const b = x.origem === 'pagina' ? bancoPorNome(x.emissor) : x.origem === 'busca' ? bancoPorNome(x.banco) : null;
  const meta = b && (b.contas || []).map(c => metaNivel(c, b.id)).find(z => z && z.falta > 0);
  return html`<div class="op-row${passa ? ' passa' : ''}"><div class="op-t"><b>${x.nome}</b><span>${sub}</span>${meus && !m ? html`<span class="op-meus">${meus}</span>` : ''}</div>
    <div class="op-v"><b>${taxaOp(x)}</b>${extra ? html`<small>${extra}</small>` : ''}${passa ? html`<em class="op-tag">${ic('check', 'ic-s')}${passa === 'meus' ? 'Melhor que os seus' : 'No alvo'}</em>` : ''}</div>
    ${ganhoH}${meta ? html`<div class="op-nivel">${ic('trend', 'ic-s')}Faltam ${brlCurto(meta.falta)} para o ${meta.nome} no ${b.nome}</div>` : ''}</div>`;
}
function inputAlvo(grupo) {
  const k = ALVO_GRUPO[grupo], v = alvoDe(grupo), val = v == null ? '' : String(v).replace('.', ',');
  const inp = html`<input id="op-alvo-${k}" data-op-alvo="${k}" inputmode="decimal" .value=${valorVivo(val)} placeholder="—" aria-label="Alvo ${GRUPOS_OP.find(g => g[0] === grupo)[1]}">`;
  // o X tira o alvo, só com um alvo salvo
  const x = val ? html`<button type="button" class="op-alvo-x" tabindex="-1" data-a="op-alvo-limpar" data-k="${k}" aria-label="Tirar o alvo">${ic('x', 'ic-s')}</button>` : '';
  return html`<span class="op-alvo"><label class="op-alvo-t" for="op-alvo-${k}">Alvo</label><span class="pref mini">${grupo === 'ipca' ? html`<span>IPCA +</span>${inp}<span>%</span>` : html`${inp}<span>${grupo === 'pos' ? '% do CDI' : '% ao ano'}</span>`}${x}</span></span>`;
}
export function cardOportunidades() {
  if (!oportOn()) return '';  // Desligadas (Configurações › Opções › Oportunidades), somem do Invest e da busca
  const O = S.oport;
  if (O === undefined && !FALTA.has('oport')) carregarOport();
  const ops = O ? [...(O.titulos || []), ...(iaOn() ? O.ofertas || [] : [])] : [];
  let h = juntar(html`${maisCab('target', 'Oportunidades', '', dobrarRot('.op-grupo .op-grupo-h', '#oportunidades'))}
    ${maisLead(html`Taxas de hoje do ${site('https://www.tesourodireto.com.br/', 'Tesouro Direto')}${iaOn() ? ' e dos seus bancos' : ''}, perto do seu alvo e dos seus investimentos. Sem alvo, vale o que render mais que os seus.`)}`);
  if (!O && FALTA.has('oport')) return html`<section class="card" id="oportunidades">${h}${faltaCartao('oport')}</section>`;
  h = juntar(h, html`
    <label class="op-sim"><span>Simular com</span><span class="pref mini larga"><span>R$</span><input data-op-simular inputmode="decimal" .value=${valorVivo(NF0.format(+S.d.ajustes.op_simular || 10000))} aria-label="Valor da simulação, em reais"></span></label>`);
  let escondidas = 0;
  // os grupos fecham pelo título, e o Abrir tudo e o Fechar tudo no título do cartão (o aparelho lembra)
  const fechados = new Set(store.get('op-grupos', []));
  for (const [g, nome] of GRUPOS_OP) {
    const lista = ops.map(x => [x, equivalente(x)]).filter(([, e]) => e && e.grupo === g).sort((a, b) => b[1].valor - a[1].valor || a[0].nome.localeCompare(b[0].nome)).map(([x]) => x);
    const off = fechados.has(g), mostrar = off ? [] : OP_TODAS ? lista : lista.slice(0, 3);
    escondidas += off ? 0 : lista.length - mostrar.length;
    h = juntar(h, html`<div class="op-grupo${off ? ' fechado' : ''}" data-grupo="${g}"><div class="op-grupo-cab"><button type="button" class="op-grupo-h" tabindex="-1" data-a="op-grupo" data-v="${g}" aria-expanded="${!off}">${ic({ pos: 'percent', pre: 'calendar', ipca: 'trend' }[g], 'ic ic-s')}<b>${nome}</b><span>${plural(lista.length, 'oferta', 'ofertas')}</span></button>${inputAlvo(g)}</div>${mostrar.map(linhaOport)}</div>`);
  }
  h = juntar(h, (escondidas || OP_TODAS) ? html`<button class="link op-todas" data-a="op-todas">${ic('chev', 'ic-s')}${OP_TODAS ? 'Ver menos' : `Ver mais ${escondidas}`}</button>` : '');
  const T = (O && O.tesouro) || {}, quando = T.em ? new Date(T.em) : null;
  const stopped = O && !O.conferindo && T.parado;
  const st = !O ? 'Buscando as taxas do Tesouro Direto…' : stopped ? `Faz ${plural(T.parado, 'dia útil', 'dias úteis')} sem taxa nova do Tesouro Direto. As de agora são de ${fData(pData(T.dia))}: confira no site antes de investir.` : T.erro ? `${T.erro}${T.dia ? ` Taxas de ${fData(pData(T.dia))}.` : ''}`
    : O.conferindo && !quando ? 'Buscando as taxas do Tesouro Direto…' : !quando ? 'Ainda sem as taxas do Tesouro Direto.'
      : T.dia && T.dia !== iso(hoje()) ? `Tesouro Direto: taxas de ${fData(pData(T.dia))}.` : `Tesouro Direto: taxas de hoje, às ${quando.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}.`;
  // A bolinha verde com as taxas de hoje, cinza buscando ou com as de outro dia, e o alerta no erro
  const tdOk = !T.erro && quando && (!T.dia || T.dia === iso(hoje()));
  h = juntar(h, html`<p class="dica-quando td-st${T.erro || stopped ? ' erro' : tdOk ? ' ok' : ''}">${T.erro || stopped ? ic('alert', 'ic ic-s') : html`<span class="pt" aria-hidden="true"></span>`}<span>${st}</span></p>`);
  if (iaOn()) {
    // as ofertas dos bancos cadastrados (Mais › Bancos): quantas cada um tem; o banco sem página abre o formulário dele
    const { paginas, sem } = paginasDosBancos(), lidas = (O && O.paginas) || [];
    const st = p => { const l = lidas.find(x => x.url === p.url) || { status: 'pendente', ofertas: 0 };
      return l.status === 'ok' ? plural(l.ofertas, 'oferta', 'ofertas') : l.status === 'pendente' && O && O.conferindo ? 'lendo…' : ST_PAGINA[l.status] || ''; };
    h = juntar(h, paginas.length ? html`<p class="dica-quando op-bancos">${ic('bank', 'ic ic-s')}<span>Ofertas dos seus bancos: ${paginas.map(p => `${emTexto(p.banco)} (${emTexto(st(p))})`).join(', ')}.</span></p>` : '');
    // O banco sem página, ou com uma que não abre ou não mostra as taxas, vai para a busca na internet (pela IA Para pesquisar na internet); o nome
    // abre o banco
    const B = O && O.busca, nomeBanco = n => { const b = (S.d.bancos || []).find(x => String(x.nome || '').trim() === n);
      return b ? html`<button class="link-in" data-a="banco" data-id="${b.id}">${n}</button>` : n; };
    if (B && (B.bancos || []).length) {
      const por = x => B.status === 'ok' ? ` (${x.ofertas ? plural(x.ofertas, 'oferta', 'ofertas') : 'nenhuma oferta'})` : '';
      const geral = B.status === 'pendente' ? (O.conferindo ? ' Buscando…' : '') : ST_BUSCA[B.status] ? ' ' + ST_BUSCA[B.status] : '';
      h = juntar(h, html`<p class="dica-quando op-busca" ${classes({ erro: B.status === 'sem_busca' || B.status === 'erro_ia' })}>${ic('search', 'ic ic-s')}<span>Pela busca na internet: ${intercalar(B.bancos.map(x => pedacos([nomeBanco(x.banco), por(x)])), ', ')}.${geral}</span></p>`);
    } else h = juntar(h, sem.length ? html`<p class="dica-quando op-sem">${ic('bank', 'ic ic-s')}<span>Sem página de ofertas: ${intercalar(sem.map(b => html`<button class="link-in" data-a="banco" data-id="${b.id}">${b.nome}</button>`), ', ')}.</span></p>` : '');
    h = juntar(h, (!paginas.length && !sem.length) ? html`<p class="dica-quando op-bancos">${ic('bank', 'ic ic-s')}<span>As ofertas vêm dos seus bancos (Mais › Bancos).</span></p>` : '');
  }
  h = juntar(h, (O && O.navegador) ? precisaDeNavegador('op-nav') : '');
  h = juntar(h, (O && O.conferindo) ? progConf(O.progresso) : '');
  h = juntar(h, html`<button class="btn out" data-a="op-conferir" ?disabled=${O && O.conferindo}>${ic('refresh')}${O && O.conferindo ? 'Conferindo…' : 'Conferir agora'}</button>`);
  return html`<section class="card" id="oportunidades">${h}</section>`;
}
// o aviso no celular (como o aviso de prazos do ResolvIA): o horário, Testar ao lado e quem recebe
export function opcoesOport() {
  const a = S.d.ajustes, on = oportOn(), aviso = on && a.op_aviso === true;
  let h = juntar(html`${maisCab('target', 'Oportunidades')}
    ${maisLead(html`Avisa quando um investimento chega ao alvo ou, sem alvo, rende mais que os seus${iaOn() ? ', e as assinaturas em promoção' : ''}. Os alvos ficam em <button class="link-in" data-a="tab" data-v="mais" data-ancora="oportunidades">Mais › Índices e oportunidades</button>.`)}
    ${linhaChave('oportunidades', on, 'Buscar as oportunidades', `As taxas do Tesouro Direto${iaOn() ? ', as ofertas dos seus bancos e as assinaturas em promoção' : ''}, com o GerencIA aberto em Mais › Índices e oportunidades e no horário do aviso.`)}
    ${on ? linhaChave('op_aviso', aviso, 'Avisar no celular', aviso && (a.op_dias || 1) > 1 ? `As oportunidades que passam, a cada ${a.op_dias} dias, no horário.` : 'As oportunidades que passam, no horário.') : ''}`);
  if (aviso) {
    const quem = quemRecebe('op_para', false), P = S.avisoPessoas, eu = P && P.pessoas ? P.pessoas.find(p => p.eu) : null;
    const porque = !P || !P.pessoas ? '' : semAviso(eu);
    // o horário numa caixa de seleção do app (de meia em meia hora), sem o AM/PM do relógio do celular
    const hora = a.op_hora || '10:00', horas = Array.from({ length: 48 }, (_, k) => `${String(k >> 1).padStart(2, '0')}:${k % 2 ? '30' : '00'}`);
    if (!horas.includes(hora)) horas.push(hora), horas.sort();
    h = juntar(h, subOpcoes(html`<div class="op-hora-l campo"><div><label for="op-hora">${ic('clock', 'ic-s')}Horário</label><select id="op-hora" class="inp" data-op-hora>${horas.map(x => html`<option value="${x}" .selected=${live(x === hora)}>${x}</option>`)}</select></div>
      <div><label for="op-dias">${ic('repeat', 'ic-s')}A cada</label><span class="pref mini larga op-dias"><input id="op-dias" data-op-dias inputmode="numeric" .value=${valorVivo(a.op_dias || 1)} aria-label="Avisar a cada quantos dias"><span>${(a.op_dias || 1) > 1 ? 'dias' : 'dia'}</span></span></div></div>${quem}
      <button class="btn out op-testar" data-a="op-testar" ?disabled=${!(eu && eu.celular)}>${ic('send')}Testar no meu celular</button>${porque ? html`<p class="nota op-porque">${porque}</p>` : ''}`));
  }
  return html`<section class="card" id="op-oport">${h}</section>`;
}
// O Procurar sozinho dos benefícios, como o aviso das oportunidades: o Horário, o A cada, Quem recebe e o Testar
const BEN_DIAS = [[7, '7 dias'], [15, '15 dias'], [30, '30 dias']];
export function opcoesBen() {
  if (!iaOn()) return '';
  const a = S.d.ajustes, on = a.ben_auto === true, dias = numeroOutro(a.ben_dias, 'dias') || 30;
  let h = juntar(html`${maisCab('gift', 'Benefícios')}
    ${maisLead('A IA procura o que cada cartão, conta e fixo dá. O que for novo fica em Mais › Benefícios para conferir.')}
    ${linhaChave('ben_auto', on, 'Procurar sozinho', on ? `${maiuscula(diasTxt(dias))}, a IA procura benefícios novos e avisa quem você escolheu.` : 'De tempos em tempos, a IA procura benefícios novos e avisa no celular.')}`);
  if (on) {
    const hora = a.ben_hora || '10:00', horas = Array.from({ length: 48 }, (_, k) => `${String(k >> 1).padStart(2, '0')}:${k % 2 ? '30' : '00'}`);
    if (!horas.includes(hora)) horas.push(hora), horas.sort();
    h = juntar(h, subOpcoes(html`<div class="campo"><label for="ben-hora">${ic('clock', 'ic-s')}Horário</label><select id="ben-hora" class="inp" data-ben-hora>${horas.map(x => html`<option value="${x}" .selected=${live(x === hora)}>${x}</option>`)}</select></div>
      <div class="campo ben-dias">${rotuloCampo('repeat', 'A cada')}${escolhaDias('ben_dias', 'ben-dias', BEN_DIAS, dias, 'Procurar a cada')}</div>
      ${quemRecebe('ben_para', true, 'beneficios')}`));
  }
  return html`<section class="card" id="op-ben">${h}</section>`;
}
export const linhaChaveIdx = I => html`<div class="linha-sw idx-sw"><div>${tituloLinha('refresh', 'Atualizar sozinho')}<span>O CDI, a Selic, o IPCA e a TR ficam sempre em dia.</span></div>
  <button class="sw${I.auto ? ' on' : ''}" data-a="indices-auto" role="switch" aria-checked="${!!I.auto}" aria-label="Atualizar sozinho"></button></div>`;
