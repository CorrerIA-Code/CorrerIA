/* As metas de gasto. */
import { FALTA } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { maisCab, maisLead } from "../components/search.js";
import { abrirFolha, fecharFolha, pintarFolha } from "../components/sheet.js";
import { SEG_IC } from "../core/constants.js";
import { persistir } from "../core/save.js";
import { S, limparVistos } from "../core/state.js";
import { cadaTxt, contaDe, contas, maiuscula, porTempo, repeticao } from "../helpers/cash-math.js";
import { NF0, NF2, brl, brlFora, clone, corOk, diasEntre, fDataC, hoje, numDinheiro, pData, uid } from "../helpers/format.js";
import { classes, html, live, nothing, pedacos, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { MSG_SEM_META, blocoLote, linhaMeta } from "./benefit-cards.js";
import { ADICIONADO, botaoOutro, depoisDoOutro, lixeiraPe, selectFixos } from "./benefit-form.js";
import { cartoesDaConta, cartoesMeta, cicloBeneficio, ehMilhas, listaCartoes, mesesMeta, metasConta, metasMilhas, milhasDe, noCartoes, nomeMilhas, origemBeneficio, progressoMeta, qtdBen } from "./benefits.js";
import { btOutro, cadaForm, naUnidade, outroForm, tilesIA } from "./entry-form-parts.js";
import { aviso } from "./home.js";
import { blocoPromos, carregarPromos, mesesTxt, promoNova, promosOn } from "./promotions.js";

export function cardMetas() {
  const L = S.d.metas.concat(metasConta(), metasMilhas()).map(m => ({ m, p: progressoMeta(m) }));
  const ordem = x => x.p.ja ? 2 : x.p.sem ? 1 : 0;
  L.sort((a, b) => ordem(a) - ordem(b) || b.p.pct - a.p.pct || a.p.falta - b.p.falta);
  const promos = promosOn() ? blocoPromos() : '';
  const metas = L.length ? pedacos(L.map(x => linhaMeta(x.m))) : html`<p class="vazio">Nenhuma oportunidade. Toque em Adicionar.</p>`;
  // Sem o Nova oportunidade; o Adicionar do alto escolhe: o Vários de uma vez, como nos outros dois cartões, com o Para conferir das oportunidades
  // que a IA achou
  return html`${promos}<section class="card" id="metas">${maisCab('trend', 'Para ganhar mais', L.length ? String(L.length) : '')}${maisLead('O que falta para ganhar mais: investindo, gastando ou mudando de plano.')}
    ${metas}${blocoLote('metas')}</section>`;
}
// o formulário: o que ganha, como (investindo, gastando, outro plano), de onde vem (a conta e os cartões dela, ou o fixo) e o valor
export let FMETA = null;
export function textoProgMeta(f) {
  const v = Math.round((numDinheiro(f.valor) || 0) * 100) / 100;
  if (!(v > 0) || !f.origem) return '';
  const p = progressoMeta(Object.assign({}, f, periodoForm(f), { valor: v }));
  if (p.sem) return MSG_SEM_META[p.sem] + '.';
  if (f.tipo === 'plano') return `Você paga ${brl(p.tem)} por mês. ${p.ja ? 'Já paga isso.' : `São ${brl(p.falta)} a mais.`}`;
  return `${f.tipo === 'gasto' ? 'Sua média ' + noCartoes(f.cartoes) : 'Você tem aqui'}: ${brl(p.tem, 0)}${f.tipo === 'gasto' ? ' por mês' : ''}. ${p.ja ? 'Já dá.' : `Faltam ${brl(p.falta, 0)}.`}`;
}
const metaNova = () => ({ id: null, tipo: 'investido', origem: '', valor: '', periodo: 'mes', cada: '3', cadaUn: 'meses', ganha: '', plano: '' });
// O período do valor, da janela para o guardado: por mês, por ano ou, no Outro, de quantos meses (R$ 5.000 a cada 3 meses)
const periodoForm = f => { const r = f.periodo === 'meses' ? repeticao(cadaForm(f)) : { freq: f.periodo === 'ano' ? 'anual' : '' }; return r.cada ? { periodo: 'meses', cada: r.cada } : { periodo: r.freq === 'anual' ? 'ano' : 'mes' }; };
export function abrirMeta(id) {
  const m = id && S.d.metas.find(x => x.id === id);
  FMETA = Object.assign(metaNova(), m ? clone(m) : {});
  if (FMETA.periodo === 'meses') Object.assign(FMETA, mesesMeta(FMETA) > 1 ? naUnidade(FMETA.cada, ['meses', 'anos']) : { periodo: 'mes', cada: '3' });
  // A nova começa no Nenhum; uma de gasto de antes, sem a lista, no crédito
  if (!Array.isArray(FMETA.cartoes)) FMETA.cartoes = m ? listaCartoes(m) : [];
  FMETA.erro = '';
  abrirFolha(() => {
    const f = FMETA, conta = f.origem.startsWith('conta:') ? contaDe(f.origem.slice(6)) : null;
    const seg = (k, opts, fim = '') => html`<div class="seg mini" role="radiogroup">${opts.map(([v, t]) => html`<button type="button" class="${f[k] === v ? 'on' : ''}" role="radio" aria-checked="${f[k] === v}" data-a="fmeta-seg" data-k="${k}" data-v="${v}">${ic(SEG_IC[v] || 'chev', 'ic-s')}${t}</button>`)}${fim}</div>`;
    const outro = f.periodo === 'meses', nCada = cadaForm(f);
    const rot = { investido: 'Investimento pedido', gasto: 'Gasto pedido', plano: 'Preço do plano' }[f.tipo];
    return {
      titulo: f.id ? 'Editar oportunidade' : 'Nova oportunidade',
      corpo: html`<div class="campo"><label for="fmeta-ganha">O que ganha</label><input id="fmeta-ganha" class="inp" ${classes({ erro: f.erro === 'ganha' })} data-fmeta="ganha" aria-required="true" .value=${valorVivo(f.ganha)} autocomplete="off"></div>
        ${f.id ? '' : tilesIA('metas')}
        <div class="campo"><div class="lbl">Como</div>${seg('tipo', [['investido', 'Investindo'], ['gasto', 'Gastando'], ['plano', 'Outro plano']])}</div>
        ${f.tipo === 'plano' ? html`<div class="campo"><div class="lbl" id="fmeta-origem-l">Qual assinatura<span class="fl-val">· ${f.origem ? origemBeneficio({ origem: f.origem }).nome : 'Nenhuma'}</span></div>${selectFixos(f.origem, 'fmeta-origem', 'Qual assinatura')}</div>`
          : html`<div class="campo"><div class="lbl" id="fmeta-origem-l">Qual conta</div>${chipsContas(f.origem, 'fmeta-origem')}</div>`}
        ${f.tipo !== 'plano' && conta && cartoesDaConta(conta).length ? html`<div class="campo"><div class="lbl" id="fmeta-cartoes-l">Quais cartões</div>${chipsCartoes(f, conta)}</div>` : ''}
        ${f.tipo === 'plano' ? html`<div class="campo"><label for="fmeta-plano">Plano</label><input id="fmeta-plano" class="inp" data-fmeta="plano" .value=${valorVivo(f.plano || '')} placeholder="Ex.: 2 TB" autocomplete="off"></div>` : ''}
        <div class="campo"><label for="fmeta-valor">${rot}</label>
          <div class="pref" ${classes({ erro: f.erro === 'valor' })}><span>R$</span><input id="fmeta-valor" inputmode="decimal" data-fmeta="valor" aria-required="true" .value=${valorVivo(typeof f.valor === 'number' ? NF2.format(f.valor).replace(/,00$/, '') : String(f.valor ?? ''))} placeholder="${f.tipo === 'investido' ? '50.000' : f.tipo === 'gasto' ? '3.000' : '120'}"></div>
          ${f.tipo === 'investido' ? '' : pedacos([seg('periodo', [['mes', 'Por mês'], ['ano', 'Por ano']],
            btOutro(outro, { role: 'radio', 'aria-checked': outro, 'data-a': 'fmeta-seg', 'data-k': 'periodo', 'data-v': 'meses' }, nCada && maiuscula(porTempo(cadaTxt(nCada))))), outro ? outroForm(f, 'fmeta', 'fmeta-seg', ['meses', 'anos'], { erro: f.erro === 'cada' }) : ''])}
          <div class="ajuda" id="fmeta-st" aria-live="polite" .textContent=${live(textoProgMeta(f))}></div></div>`,
      pe: html`${f.id ? lixeiraPe('fmeta-excluir') : botaoOutro('fmeta-salvar')}<button class="btn pri" data-a="fmeta-salvar">${f.id ? html`${ic('check')}Salvar` : html`${ic('plus')}Adicionar`}</button>`,
    };
  });
}
// a conta ou o fixo escolhido; numa conta, os cartões ficam só os que ela tem (nenhum deles: o Nenhum)
export function origemMeta(v) {
  const f = FMETA; f.origem = v || '';
  if (f.tipo === 'plano' || !f.origem.startsWith('conta:')) return;
  const c = contaDe(f.origem.slice(6));
  if (c) f.cartoes = cartoesMeta(f, c);
}
// Quais cartões (Investindo e Gastando; 1.137.0): o Nenhum, marcado de início, e o débito e o crédito que a conta tem; o Nenhum
// tira os outros, e sem nenhum cartão volta o Nenhum
export function chipsCartoes(f, c, acao = 'fmeta-cartao') {
  const tem = cartoesDaConta(c), q = cartoesMeta(f, c);
  const bt = (v, nome, on, icone) => html`<button type="button" class="chip${on ? ' on' : ''}" role="checkbox" aria-checked="${on}" data-a="${acao}" data-v="${v}">${ic(icone, 'ic-s')}${nome}</button>`;
  return html`<div class="chips" role="group" style="margin:0">${bt('nenhum', 'Nenhum', !q.length, 'x')}${tem.map(x => bt(x, x === 'debito' ? 'Débito' : 'Crédito' + (c.cartao_nivel ? ' ' + c.cartao_nivel : ''), q.includes(x), 'card'))}</div>`;
}
export function salvarMeta(eOutro) {
  const f = FMETA, ganha = String(f.ganha || '').trim().slice(0, 60), valor = Math.round((numDinheiro(f.valor) || 0) * 100) / 100;
  if (!ganha) { f.erro = 'ganha'; pintarFolha(); toast('Diga o que ganha.'); return; }
  if (!(valor > 0)) { f.erro = 'valor'; pintarFolha(); toast('Diga o valor.'); return; }
  if (f.tipo !== 'investido' && f.periodo === 'meses' && !cadaForm(f)) { f.erro = 'cada'; pintarFolha(); return; }
  if (!f.origem) { toast(f.tipo === 'plano' ? 'Escolha a assinatura.' : 'Escolha a conta.'); return; }
  const c = f.tipo !== 'plano' ? contaDe(f.origem.slice(6)) : null, q = c ? cartoesMeta(f, c) : [];
  const m = { id: f.id || 'mt-' + uid(), tipo: f.tipo, origem: f.origem, valor, ganha };
  if (f.tipo === 'gasto' || q.length) m.cartoes = q;
  if (f.tipo !== 'investido') Object.assign(m, periodoForm(f));
  if (f.tipo === 'plano' && String(f.plano || '').trim()) m.plano = String(f.plano).trim().slice(0, 40);
  if (f.trecho) m.trecho = f.trecho;
  const outro = !f.id && !!eOutro;
  persistir(d => { const k = d.metas.findIndex(x => x.id === m.id); if (k >= 0) d.metas[k] = m; else d.metas.push(m); }, f.id ? 'Oportunidade salva' : outro ? ADICIONADO : 'Oportunidade cadastrada')
    .then(ok => {
      if (!ok) return;
      if (!outro) { fecharFolha(false, true); return; }
      // A próxima com o mesmo Como, a mesma conta (ou assinatura), os cartões e o período
      FMETA = Object.assign(metaNova(), { tipo: f.tipo, origem: f.origem, periodo: f.periodo, cada: f.cada, cadaUn: f.cadaUn, cartoes: (f.cartoes || []).slice(), erro: '' });
      depoisDoOutro('#fmeta-ganha');
    });
}
// os avisos do Início: o que sobrou para usar e vence em até 30 dias, e o que vai parar porque o pagamento acabou. A promoção, as milhas e o
// benefício para usar não têm o que resolver aqui: somam no número do Agora até a pessoa abrir os Benefícios (o verAvisos guarda em avisos_vistos,
// que vale em todos os aparelhos) e de novo quando mudam. A chave de cada um diz qual é e até quando (ou o preço, no id da promoção)
export function avisosBeneficios(h) {
  const av = [], hj = h, usar = [], param = [], vistos = new Set(S.d.ajustes.avisos_vistos), porVer = l => l.filter(x => !vistos.has(x.k)).length;
  for (const b of S.d.beneficios) {
    if (ehMilhas(b)) continue;
    const c = cicloBeneficio(b, hj), o = origemBeneficio(b);
    if (!o.ativa && b.origem) param.push(`${b.nome}: ${o.tipo === 'fixo' ? 'o fixo ' + o.nome + ' acabou' : 'a conta saiu de Bancos'}`);
    else if (c.restante > 0 && !c.vencido && c.ate && diasEntre(hj, pData(c.ate)) <= 30) usar.push({ k: `usar:${b.id}:${c.ate}`, t: `${b.nome} (${qtdBen(b, c.restante)}) até ${fDataC(pData(c.ate))}` });
  }
  const linha = (n, icone, tom, titulo, itens, chaves = []) => Object.assign(aviso(n, { 'data-a': 'mais-tela', 'data-v': 'beneficios' }, tom, icone, titulo, itens.join(', ')), { chaves });
  // milhas que vencem em até 60 dias
  const vencem = S.d.beneficios.filter(ehMilhas).map(b => ({ b, v: milhasDe(b, hj).vence })).filter(x => x.v && diasEntre(hj, pData(x.v.data)) <= 60)
    .map(({ b, v }) => ({ k: `milhas:${b.id}:${v.data}`, t: `${nomeMilhas(b)}: ${NF0.format(v.qtd)} em ${fDataC(pData(v.data))}` }));
  // assinaturas em promoção que apareceram nos últimos 7 dias
  if (promosOn() && S.promos === undefined && !FALTA.has('promos')) carregarPromos();
  const novas = promosOn() && S.promos && S.promos.ligado ? (S.promos.promocoes || []).filter(x => promoNova(x, hj)) : [];
  if (novas.length) {
    const n = new Set(novas.map(x => x.nome)).size, k = x => String(x.id || `promo:${x.nome}:${x.preco}`);
    av.push(linha(new Set(novas.filter(x => !vistos.has(k(x))).map(x => x.nome)).size, 'percent', '', n === 1 ? 'Assinatura em promoção' : `${n} assinaturas em promoção`,
      novas.slice(0, 5).map(x => `${x.nome}: ${brlFora(x.preco)} por mês${x.meses ? ' ' + mesesTxt(x.meses) : ''}`), novas.map(k)));
  }
  const datas = (l, ...r) => { if (l.length) av.push(linha(porVer(l), ...r, l.map(x => x.t), l.map(x => x.k))); };
  datas(vencem, 'plane', 'terc', vencem.length === 1 ? 'Milhas que vencem' : `Milhas que vencem em ${vencem.length} programas`);
  datas(usar, 'gift', 'terc', usar.length === 1 ? 'Benefício para usar' : `${usar.length} benefícios para usar`);
  if (param.length) av.push(linha(param.length, 'alert', 'alerta', param.length === 1 ? 'Benefício que vai parar' : `${param.length} benefícios que vão parar`, param));
  return av;
}
// abriu os Benefícios: o que estava nos Avisos fica visto. Grava calado; a mesma chave só vai de novo depois de um minuto (sem
// conexão, ela tenta outra vez num desenho seguinte)
const VENDO = new Map();
export function verAvisos() {
  const vistos = new Set(S.d.ajustes.avisos_vistos), agora = Date.now();
  const novas = avisosBeneficios(hoje()).flatMap(x => x.chaves).filter(k => !vistos.has(k) && !(agora - VENDO.get(k) < 60000));
  if (!novas.length) return;
  novas.forEach(k => VENDO.set(k, agora));
  persistir(d => { d.ajustes.avisos_vistos = limparVistos([...(d.ajustes.avisos_vistos || []), ...novas]); }, '', null, true);
}
// de onde vem: os fixos de despesa e as contas e cartões dos bancos (a origem que saiu continua na lista): a conta em botões, só Banco · Pessoa, com
// a cor do banco; o fixo numa caixa de seleção (com o Procurar a partir de 8). so: quais contas; nenhum: o Nenhum na frente (o Cartão que acumula
// das milhas)
export const nomeContaBen = k => k.bancoNome + (k.pessoa ? ' · ' + k.pessoa : '');
export function chipsContas(atual, acao, so = null, nenhum = false) {
  const ks = contas().filter(k => !so || 'conta:' + k.id === atual || so(k));
  const bt = (v, t, cor) => html`<button type="button" class="chip${v === (atual || '') ? ' on' : ''}" role="radio" aria-checked="${v === (atual || '')}" data-a="${acao}" data-v="${v}" style=${cor ? `--c:${cor}` : nothing}>${cor ? html`<span class="bol"></span>` : ic('x', 'ic-s')}${t}</button>`;
  const saiu = String(atual || '').startsWith('conta:') && !contaDe(atual.slice(6)) ? bt(atual, origemBeneficio({ origem: atual }).nome, '#B5B9C2') : '';  // a conta que saiu continua
  if (!ks.length && !nenhum && !saiu) return html`<p class="ajuda" style="margin:0">Cadastre a conta em Mais › Bancos.</p>`;
  return html`<div class="chips origem-ch" role="radiogroup" style="margin:0">${nenhum ? bt('', 'Nenhum') : ''}${ks.map(k => bt('conta:' + k.id, nomeContaBen(k), corOk(k.cor) || '#B5B9C2'))}${saiu}</div>`;
}
