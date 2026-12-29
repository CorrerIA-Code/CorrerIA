/* Caixa › Fluxo: o período, os acertos, o cofre e as contas do ano. */
import { naoDeu } from "../api/server.js";
import { addDias, campoData, ic } from "../components/date-field.js";
import { semAcento } from "../components/photos.js";
import { chave, rotIc, tituloLinha } from "../components/search.js";
import { FOLHA, abrirFolha, fecharFolha, pintarFolha } from "../components/sheet.js";
import { $, CORES_BANCO } from "../core/constants.js";
import { render } from "../core/render.js";
import { api, persistir, recusar } from "../core/save.js";
import { S, salvarUI } from "../core/state.js";
import { addYm, aportesFixos, ativaEm, cadaTxt, compHoje, compYm, contaDe, corCat, dataFixo, diaExtenso, diaPago, ehAporte, ehEntrada, ehRec, feitos, fimComp, lancamentosEntre, liquidoDe, materializar, memo, mesesFixo, nomeMes, ocorrencia, recMat, recPorId, saldoCaixa, saldoPrevisto, semNegativo, sinal, totalDescontos, valorSaida, ymHoje } from "../helpers/cash-math.js";
import { MESES, NF2, brl, corOk, hoje, iso, junta, pData, sobrou, uid } from "../helpers/format.js";
import { bancoDe, valorHoje } from "../helpers/investments-math.js";
import { classes, desenhar, emTexto, html, juntar, keyed, nothing, pedacos, svg, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { recolhido } from "./bank-form.js";
import { lixeiraPe } from "./benefit-form.js";
import { mensalRec } from "./benefits.js";
import { filtrosHtml } from "./cash.js";
import { marcasG, margemG, pctG, saltoG, tomSinal, um1 } from "./charts.js";
import { invsDoAporte, round2 } from "./entry-form-parts.js";
import { CACHE, niceStep } from "./investments-charts.js";

/* --------- fluxo de caixa */
// Período escolhido: "atrás" conta o mês atual (12 atrás = os últimos 12 meses, com este); "à frente" vem depois dele.
// Sem nenhum mês atrás, o mês atual é o primeiro dos "à frente" (12 à frente = este e os 11 seguintes), como antes.
const PER_MAX = 60;
function mesesFluxo() {
  const p = S.ui.cxPeriodo;
  if (p === 'passado') return [12, 0];
  if (p === 'futuro') return [0, 12];
  if (p === 'outro') {
    const a = Math.max(0, Math.min(PER_MAX, Math.round(+S.ui.cxAtras || 0))), f = Math.max(0, Math.min(PER_MAX, Math.round(+S.ui.cxFrente || 0)));
    if (a + f >= 2) return [a, f];
  }
  return [6, 6];
}
function periodoFluxo() {
  const [at, fr] = mesesFluxo(), a = compHoje();
  return at ? [addYm(a, -(at - 1)), addYm(a, fr)] : [a, addYm(a, fr - 1)];
}
const rotPeriodo = (a, f) => a && f ? `${a} + ${f} meses` : a ? `${a} meses atrás` : `${f} meses à frente`;
export function abrirPeriodo() {
  const [a0, f0] = S.ui.cxPeriodo === 'outro' ? mesesFluxo() : [24, 0];
  const pre = [[24, 0], [0, 24], [36, 0], [0, 36], [12, 12], [24, 12]];
  abrirFolha(() => ({
    titulo: 'Período do fluxo',
    // Um campo Meses só, com os dois e a ajuda
    corpo: html`<div class="campo"><div class="lbl">Atalhos</div><div class="chips c2" style="margin:0">${pre.map(([a, f]) => html`<button class="chip${S.ui.cxPeriodo === 'outro' && a === a0 && f === f0 ? ' on' : ''}" data-a="cx-per-pre" data-v="${a},${f}">${ic('calendar', 'ic-s')}${rotPeriodo(a, f)}</button>`)}</div></div>
      <div class="campo per-meses" data-junta><div class="lbl">Meses</div><div class="duo">
        <div class="pref"><input id="per-atras" class="inp" inputmode="numeric" maxlength="3" autocomplete="off" .value=${valorVivo(a0)} aria-label="Meses para trás"><span>para trás</span></div>
        <div class="pref"><input id="per-frente" class="inp" inputmode="numeric" maxlength="3" autocomplete="off" .value=${valorVivo(f0)} aria-label="Meses à frente"><span>à frente</span></div></div>
        <div class="ajuda">Para trás conta o mês atual. Até ${PER_MAX} de cada lado.</div></div>`,
    pe: html`<button class="btn pri larga" data-a="cx-per-ok">${ic('fluxo')}Ver no fluxo</button>`,
  }));
}
export function aplicarPeriodo(a, f) {
  a = Math.round(+a); f = Math.round(+f);
  if (!Number.isFinite(a) || !Number.isFinite(f) || a < 0 || f < 0) return toast('Use números de 0 a ' + PER_MAX + '.');
  if (a > PER_MAX || f > PER_MAX) return toast(`Até ${PER_MAX} meses de cada lado.`);
  if (a + f < 2) return toast('Escolha pelo menos 2 meses.');
  Object.assign(S.ui, { cxPeriodo: 'outro', cxAtras: a, cxFrente: f });
  salvarUI(); fecharFolha(); render();
}
// Gastos do dia a dia: o que não é fixo nem parcela (mercado, restaurante, combustível...)
const ehVariavel = l => !ehEntrada(l) && !l.ajuste && !l.recorrencia && !l.grupo && !l.desconto;
function variaveisDoMes(ym) { return Math.max(0, lancamentosEntre(ym, ym).filter(ehVariavel).reduce((s, l) => s + valorSaida(l), 0)); }
export function mediaVariaveis() { const a = compHoje(); return memo('mv', () => [1, 2, 3].reduce((s, k) => s + variaveisDoMes(addYm(a, -k)), 0) / 3); }
export function serieFluxo() {
  const [ini, fim] = periodoFluxo();
  const meses = [];
  for (let ym = ini; ym <= fim; ym = addYm(ym, 1)) meses.push(ym);
  const atual = compHoje(), estimar = S.d.ajustes.prever_dia !== false, media = mediaVariaveis();
  let acum = 0;
  return meses.map(ym => {
    let ent = 0, sai = 0, apo = 0;
    for (const l of lancamentosEntre(ym, ym)) { if (l.ajuste) continue; if (ehEntrada(l)) ent += +l.valor || 0; else if (ehAporte(l)) apo += +l.valor || 0; else sai += valorSaida(l); }
    [ent, sai] = semNegativo(ent, sai);
    const est = estimar && ym >= atual ? Math.max(0, media - variaveisDoMes(ym)) : 0;
    acum += est;
    const saldo = ym < atual ? saldoCaixa(fimComp(ym)) : saldoPrevisto(ym) - acum;
    return { ym, ent, sai, apo, est, net: ent - sai - apo - est, prev: ym > atual, atual: ym === atual, saldo };
  });
}
// os períodos do fluxo (o Caixa › Fluxo e os Gráficos): [o nome do escolhido, os botões] seg (os Gráficos): os botões do De quem (o .seg, o ícone ao
// lado do nome), dois por linha no celular
export function periodosFluxo(seg = false) {
  const u = S.ui, outroOn = u.cxPeriodo === 'outro';
  const per = [['passado', 'Último ano'], ['meio', 'Meio a meio'], ['futuro', 'Próximo ano'], ['outro', outroOn ? rotPeriodo(...mesesFluxo()) : 'Outro']];
  const bt = ([k, n]) => html`<button class="${seg ? '' : 'chip'}${u.cxPeriodo === k ? (seg ? 'on' : ' on') : ''}" data-a="cx-periodo" data-v="${k}" aria-label=${k === 'outro' ? 'Outro período' : nothing}>${ic(k === 'outro' ? 'edit' : 'calendar', 'ic-s')}${n}</button>`;
  return [(per.find(p => p[0] === u.cxPeriodo) || per[1])[1], seg ? html`<div class="seg g-per">${per.map(bt)}</div>` : html`<div class="chips c4">${per.map(bt)}</div>`];
}
export function caixaFluxo() {
  const serie = serieFluxo();
  CACHE.fluxo = serie;
  const [perNome, chipsPer] = periodosFluxo();
  // Os períodos no Filtros (o filtrosHtml, no cartão do alto, como o do Lançamentos); fechado, o período escolhido: cada gráfico numa seção que
  // fecha (como no Investimentos); A linha do Abrir tudo antes do Filtros, como nos Gráficos
  let page = juntar(html`<div class="dobrar-linha cx-dobrar"><button type="button" class="dobrar-tudo" data-cabecas=".card.cx-sec > .rot" data-escopo="#app" hidden></button></div>`);
  page = juntar(page, html`<div class="card alto-lista per-card">${filtrosHtml('fluxo', perNome, chipsPer)}</div>`);
  page = juntar(page, cxSec('fluxo-mensal', 'chart', 'Fluxo de caixa mensal', corpoFluxo(serie, true)));
  const cm = caixaDoMes();
  page = juntar(page, cxSec('saldo-caixa', 'wallet', 'Saldo em caixa', corpoSaldo(serie, cm), tomSinal(cm.sinal)));
  page = juntar(page, cardAcerto(), cardCofrinhos());
  const ano = contasDoAno();
  page = juntar(page, ano ? cxSec('contas-ano', 'calendar-days', 'Contas do ano', corpoContasAno(ano), ano.inv && ano.guarda >= ano.mes ? 'bom' : '') : '');
  page = juntar(page, cxSec('tabela-mes', 'table', 'Tabela por mês', html`<div class="tabela-rola"><table class="tabela"><thead><tr><th>Mês</th><th class="n">Entrou</th><th class="n">Saiu</th><th class="n">Sobrou</th><th class="n">Saldo</th></tr></thead><tbody>
  ${serie.map(m => html`<tr><td>${nomeMes(m.ym, true)}${m.prev ? ' *' : ''}</td><td class="n">${brl(m.ent, 0)}</td><td class="n">${brl(m.sai, 0)}</td><td class="n">${brl(m.net, 0)}</td><td class="n">${brl(m.saldo, 0)}</td></tr>`)}
  </tbody></table></div><p class="nota">* previsto</p>`, '', true));
  return page;
}
/* Com o Dividir gastos ligado, a despesa guarda com quem se divide (racha) e o Acerto diz quem deve a quem. As contas são as do who_owes.py: racha_de,
   parte, abertos, acertos */
export const dividirOn = () => S.d.ajustes.dividir === true;
export const semDesde = x => { const { desde, ...r } = x; return r; };
export function rachaDe(l) {
  if ('racha' in l && !l.virtual) return l.racha || null;
  const x = l.recorrencia && recPorId().get(l.recorrencia)?.racha;
  return x && String(l.competencia || l.data || '').slice(0, 7) >= (x.desde || '') ? x : null;
}
// em centavos inteiros: o centavo que sobra na metade fica com quem pagou
export function parteRacha(valor, x) {
  const total = Math.floor((+valor || 0) * 100 + 0.5);
  if (x.quanto === 'tudo') return total / 100;
  if (x.quanto === 'valor') return Math.min(total, Math.floor(Math.max(0, +x.valor || 0) * 100 + 0.5)) / 100;
  return Math.floor(total / 2) / 100;
}
const quemPagou = (l, x) => String(x.pagou || contaDe(l.conta)?.pessoa || '').trim();
function acertos() {
  const hj = iso(hoje()), ls = S.d.lancamentos.filter(l => !l.pulado), f = feitos(), pares = new Map();
  for (const r of S.d.recorrencias) {  // o fixo no cartão não é lançado mês a mês
    let ym = r.cartao && r.racha && /^\d{4}-\d{2}$/.test(r.racha.desde || '') ? r.racha.desde : '9999-99';
    for (; ym <= addYm(hj.slice(0, 7), 1); ym = addYm(ym, 1)) if (ativaEm(r, ym) && !f.has(r.id + '|' + ym)) ls.push(ocorrencia(r, ym));
  }
  for (const l of ls.sort((a, b) => String(a.data).localeCompare(String(b.data)))) {
    const x = rachaDe(l), data = String(l.data || '').slice(0, 10);
    if (!x || x.ok || l.tipo === 'receita' || l.aporte || l.ajuste || !(l.pago || l.cartao) || !pData(data) || data > hj) continue;
    const pagou = quemPagou(l, x), com = String(x.com || '').trim(), a = semAcento(pagou), b = semAcento(com), v = parteRacha(l.valor, x);
    if (!a || !b || a === b || v <= 0) continue;
    const k = [a, b].sort().join('|'), p = pares.get(k) || { k, nomes: {}, saldo: 0, itens: [] };
    pares.set(k, p);
    p.nomes[a] = pagou; p.nomes[b] = com;
    const s = k === a + '|' + b ? v : -v;  // positivo: a segunda pessoa do par deve à primeira
    p.saldo = round2(p.saldo + s);
    p.itens.push({ id: l.id, data, nome: l.descricao || '', pagou, total: round2(l.valor), parte: s, l, x });
  }
  return [...pares.values()].map(p => {
    const sinal = p.saldo < 0 ? -1 : 1, [a, b] = p.k.split('|'), [recebe, deve] = sinal > 0 ? [a, b] : [b, a];
    return { k: p.k, deve: p.nomes[deve], recebe: p.nomes[recebe], valor: Math.abs(p.saldo), itens: p.itens.map(i => Object.assign(i, { parte: round2(i.parte * sinal) })).reverse() };
  }).sort((a, b) => b.valor - a.valor || semAcento(a.deve).localeCompare(semAcento(b.deve)) || semAcento(a.recebe).localeCompare(semAcento(b.recebe)));
}
function cardAcerto() {
  const ps = dividirOn() ? acertos() : [];
  if (!ps.length) return '';
  const linha = i => html`<button class="banco-row" data-a="lanc" data-id="${i.id}"><span class="ini" style="--c:${corCat(i.l)}">${(i.nome || '?').slice(0, 1).toUpperCase()}</span>
    <div class="op-t"><b>${i.nome}</b><span>${junta([diaExtenso(i.data), `${emTexto(i.pagou)} pagou ${brl(i.total)}`])}</span></div>
    <span class="op-n">${i.parte < 0 ? '− ' : ''}${brl(Math.abs(i.parte))}</span></button>`;
  return cxSec('acerto', 'users', 'Acerto', pedacos(ps.map((p, n) => html`<div class="acerto-par"><p class="acerto-diz">${p.valor ? html`${p.deve} deve <b>${brl(p.valor)}</b> a ${p.recebe}` : `${emTexto(p.deve)} e ${emTexto(p.recebe)} estão quites`}</p>
      ${p.itens.slice(0, 6).map(linha)}${recolhido('acerto-outros-' + n, 'Outros gastos', Math.max(0, p.itens.length - 6), () => pedacos(p.itens.slice(6).map(linha)), 'receipt')}
      <div class="btns ano-btns">${p.valor ? html`<button class="btn out" data-a="acerto-pix" data-v="${p.k}">${ic('scan')}Cobrar pelo Pix</button>` : ''}
        <button class="btn out" data-a="acerto-ok" data-v="${p.k}">${ic('check')}Acertado</button></div></div>`)));
}
// Acertado: os gastos desse par saem da conta; o mês de um fixo no cartão, que não estava lançado, passa a estar
export function acertar(k) {
  const p = acertos().find(x => x.k === k), hj = iso(hoje());
  if (!p) return;
  persistir(d => {
    for (const i of p.itens) {
      const racha = Object.assign(semDesde(i.x), { ok: hj }), l = d.lancamentos.find(x => x.id === i.id);
      if (l) l.racha = racha;
      else if (i.l.virtual && !d.lancamentos.some(x => x.recorrencia === i.l.recorrencia && x.competencia === i.l.competencia)) d.lancamentos.push(materializar(i.l, { racha }));
    }
  }, 'Acertado', true);
}
/* Cobrar pelo Pix: a chave de quem recebe (guardada nos ajustes, nunca vai para a IA) e o QR Code com o valor, feito pelo servidor */
export let PIX = null;
export function abrirPix(k) {
  const p = acertos().find(x => x.k === k);
  if (!p || !p.valor) return;
  PIX = { deve: p.deve, recebe: p.recebe, valor: p.valor, chave: S.d.ajustes.pix?.[p.recebe] || '', cod: null, erro: '', lendo: false };
  abrirFolha(() => ({ titulo: 'Cobrar pelo Pix', icone: 'scan', corpo: html`<p class="acerto-diz">${PIX.deve} deve <b>${brl(PIX.valor)}</b> a ${PIX.recebe}</p>
      <div class="campo"><label for="pix-chave">${ic('lock', 'ic-s')}Chave Pix de ${PIX.recebe}</label><input class="inp" ${classes({ erro: PIX.erro })} id="pix-chave" data-pix="chave" .value=${valorVivo(PIX.chave)} placeholder="CPF, celular, e-mail ou chave aleatória" autocomplete="off" autocapitalize="none" spellcheck="false">
        ${PIX.erro ? html`<div class="msg-erro">${PIX.erro}</div>` : PIX.cod ? html`<div class="ajuda">Chave do tipo ${PIX.cod.tipo}. No app do banco, confira o nome de quem recebe antes de pagar.</div>` : ''}</div>
      ${PIX.cod ? html`<svg class="pix-qr" width="${Math.floor(300 / PIX.cod.lado) * PIX.cod.lado}" viewBox="0 0 ${+PIX.cod.lado} ${+PIX.cod.lado}" role="img" aria-label="QR Code do Pix" shape-rendering="crispEdges"><path d="${PIX.cod.desenho}"/></svg>
        <div class="ajuda pix-diz">Quando o dinheiro cair, toque em Acertado.</div>` : ''}`,
    pe: PIX.cod ? html`<button class="btn pri larga" data-a="cod-copiar" data-v="${PIX.cod.codigo}">${ic('copy')}Copiar código</button>`
      : html`<button class="btn pri larga" data-a="pix-gerar" ?disabled=${PIX.lendo}>${ic('scan')}${PIX.lendo ? 'Gerando…' : 'Mostrar o QR Code'}</button>` }));
  if (PIX.chave) gerarPix();
}
export function gerarPix() {
  const x = PIX;
  if (!x || x.lendo) return;
  if (!x.chave.trim()) { x.erro = 'Escreva a chave Pix de quem recebe.'; pintarFolha(); return; }
  Object.assign(x, { lendo: true, erro: '' });
  pintarFolha();
  api.pix({ chave: x.chave, nome: x.recebe, valor: x.valor }).then(r => {
    Object.assign(x, { cod: r, chave: r.chave });
    if (S.d.ajustes.pix?.[x.recebe] !== r.chave) persistir(d => { d.ajustes.pix = Object.assign({}, d.ajustes.pix, { [x.recebe]: r.chave }); }, null, false, true);
  }).catch(e => { x.erro = naoDeu('Não consegui gerar o código.', e); }).then(() => { x.lendo = false; if (FOLHA && PIX === x) pintarFolha(); });
}
/* O cofrinho de cada criança. A mesada dos pontos do CronologIA cai aqui quando o placar fecha; o que ela gasta sai. Não entra no Caixa nem no
   patrimônio: o dinheiro de verdade continua com a casa. As contas do piggy_bank.py: saldo, resumo */
const saldoCofre = c => c.mov.reduce((s, m) => s + Math.round((+m.valor || 0) * 100), 0) / 100;
const faltaCofre = c => c.quer ? Math.max(0, round2(c.quer.valor - saldoCofre(c))) : 0;
const querCofre = c => !c.quer ? '' : faltaCofre(c) ? `Faltam ${brl(faltaCofre(c))} para ${c.quer.nome}` : `Já dá para ${c.quer.nome}`;
const barraCofre = c => c.quer ? html`<span class="ben-barra" aria-hidden="true"><i style="width:${Math.max(0, Math.min(100, Math.round(saldoCofre(c) / c.quer.valor * 100)))}%"></i></span>` : '';
export function cardCofrinhos() {
  return !S.d.cofrinhos.length ? '' : cxSec('cofrinhos', 'gift', 'Cofrinhos', pedacos(S.d.cofrinhos.map(c => html`<button class="banco-row cofre-row" data-a="cofre" data-id="${c.id}"><span class="ini" style="--c:${corPessoaCofre(c)}">${c.nome.slice(0, 1).toUpperCase()}</span>
      <div class="op-t"><b>${c.nome}</b>${c.quer ? html`<span>${querCofre(c)}</span>${barraCofre(c)}` : ''}</div><span class="op-n">${brl(saldoCofre(c))}</span></button>`)));
}
const corPessoaCofre = c => CORES_BANCO[S.d.cofrinhos.indexOf(c) % CORES_BANCO.length];
export let COFRE = null;
export const acharCofre = () => S.d.cofrinhos.find(x => x.id === (COFRE && COFRE.id));
export function abrirCofre(id) {
  COFRE = { id, todos: false };
  if (!acharCofre()) return;
  abrirFolha(() => {
    const c = acharCofre();
    if (!c) return { titulo: 'Cofrinho', icone: 'gift', corpo: html`<p class="conf-txt">Esse cofrinho foi apagado em outro aparelho.</p>`, pe: '' };
    const linha = m => html`<button class="banco-row" data-a="cofre-mov" data-id="${m.id}"><span class="ini" style="--c:${m.valor < 0 ? '#FF8A65' : '#8BD45F'}">${ic(m.valor < 0 ? 'minus' : 'plus', 'ic-s')}</span>
      <div class="op-t"><b>${m.nome}</b><span>${diaExtenso(m.data)}</span></div><span class="op-n">${m.valor < 0 ? '− ' : ''}${brl(Math.abs(m.valor))}</span></button>`;
    const ms = c.mov.map((m, k) => [m, k]).sort((a, b) => b[0].data.localeCompare(a[0].data) || b[1] - a[1]).map(x => x[0]);
    return {
      titulo: `Cofrinho de ${emTexto(c.nome)}`, icone: 'gift',
      corpo: html`<p class="acerto-diz cofre-tem"><b>${brl(saldoCofre(c))}</b></p>${c.quer ? html`<p class="acerto-diz">${querCofre(c)}</p>${barraCofre(c)}` : ''}
        <div class="cofre-btns"><button class="btn out" data-a="cofre-novo" data-v="mais">${ic('plus')}Pôr dinheiro</button><button class="btn out" data-a="cofre-quer">${ic('target')}O que quer comprar</button></div>
        ${ms.length ? html`<div class="cofre-movs">${ms.slice(0, 8).map(linha)}${recolhido('cofre-antes', 'Mais antigos', Math.max(0, ms.length - 8), () => pedacos(ms.slice(8).map(linha)), 'clock')}</div>` : ''}`,
      pe: html`${lixeiraPe('cofre-apagar')}<button class="btn pri" data-a="cofre-novo" data-v="menos">${ic('minus')}Gastou</button>`,
    };
  });
}
// o que entra ou sai (id: o que já está lá)
export let FCOF = null;
export function abrirMovCofre(sinal, id) {
  const c = acharCofre(), m = id && c && c.mov.find(x => x.id === id);
  if (!c || id && !m) return;
  FCOF = { id: id || '', sinal: m ? (m.valor < 0 ? -1 : 1) : sinal, valor: m ? Math.abs(m.valor) : 0, nome: m ? m.nome : '', data: m ? m.data : iso(hoje()), erros: {} };
  abrirFolha(() => {
    const f = FCOF, sai = f.sinal < 0;
    return {
      titulo: sai ? 'Gastou' : 'Pôr dinheiro', icone: sai ? 'minus' : 'plus',
      corpo: html`<div class="campo"><label for="cof-valor">Quanto</label><div class="pref grande" ${classes({ erro: f.erros.valor })}><span>R$</span><input id="cof-valor" data-cof="valor" inputmode="numeric" .value=${valorVivo(f.valor ? NF2.format(f.valor) : '')} placeholder="0,00"></div>${f.erros.valor ? html`<div class="msg-erro">${f.erros.valor}</div>` : ''}</div>
        <div class="campo"><label for="cof-nome">${sai ? 'Com o quê' : 'De onde veio'}</label><input id="cof-nome" class="inp" data-cof="nome" maxlength="60" .value=${valorVivo(f.nome)} placeholder="${sai ? 'Ex.: figurinhas' : 'Ex.: presente da avó'}" autocomplete="off"></div>
        ${campoData('cof-data', 'Data', f.data, { 'data-cof': 'data' }, { tipo: 'passado', max: iso(hoje()) })}`,
      pe: html`${f.id ? lixeiraPe('cofre-mov-apagar') : ''}<button class="btn pri" data-a="cofre-mov-ok">${ic('check')}Salvar</button>`,
    };
  }, null, true);
}
export function salvarMovCofre() {
  const f = FCOF, id = COFRE.id;
  if (!(f.valor > 0)) { f.erros.valor = 'Diga o valor.'; pintarFolha(); return; }
  persistir(d => {
    const c = d.cofrinhos.find(x => x.id === id);
    if (!c) recusar('Esse cofrinho foi apagado em outro aparelho.');
    const v = { data: f.data, nome: f.nome.trim() || (f.sinal < 0 ? 'Gastou' : 'Entrou'), valor: round2(f.valor * f.sinal) }, m = f.id && c.mov.find(x => x.id === f.id);
    if (m) Object.assign(m, v); else c.mov.push(Object.assign({ id: 'cm-' + uid() }, v));
  }, f.sinal < 0 ? 'Saiu do cofrinho' : 'Entrou no cofrinho', true).then(ok => { if (ok) fecharFolha(false, true); });
}
export function abrirQuerCofre() {
  const c = acharCofre();
  if (!c) return;
  FCOF = { nome: c.quer?.nome || '', valor: c.quer?.valor || 0, tinha: !!c.quer, erros: {} };
  abrirFolha(() => ({
    titulo: 'O que quer comprar', icone: 'target',
    corpo: html`<div class="campo"><label for="cof-nome">Nome</label><input id="cof-nome" class="inp" ${classes({ erro: FCOF.erros.nome })} data-cof="nome" maxlength="60" .value=${valorVivo(FCOF.nome)} placeholder="Ex.: patins" autocomplete="off">${FCOF.erros.nome ? html`<div class="msg-erro">${FCOF.erros.nome}</div>` : ''}</div>
      <div class="campo"><label for="cof-valor">Quanto custa</label><div class="pref" ${classes({ erro: FCOF.erros.valor })}><span>R$</span><input id="cof-valor" data-cof="valor" inputmode="numeric" .value=${valorVivo(FCOF.valor ? NF2.format(FCOF.valor) : '')} placeholder="0,00"></div>${FCOF.erros.valor ? html`<div class="msg-erro">${FCOF.erros.valor}</div>` : ''}</div>`,
    pe: html`${FCOF.tinha ? lixeiraPe('cofre-quer-tirar') : ''}<button class="btn pri" data-a="cofre-quer-ok">${ic('check')}Salvar</button>`,
  }), null, true);
}
export function salvarQuerCofre(tirar) {
  const f = FCOF, id = COFRE.id, nome = f.nome.trim();
  if (!tirar) {
    if (!nome) f.erros.nome = 'Diga o que é.';
    if (!(f.valor > 0)) f.erros.valor = 'Diga quanto custa.';
    if (Object.keys(f.erros).length) { pintarFolha(); return; }
  }
  persistir(d => { const c = d.cofrinhos.find(x => x.id === id); if (c) { if (tirar) delete c.quer; else c.quer = { nome, valor: round2(f.valor) }; } }, tirar ? 'Tirado do cofrinho' : 'Salvo', tirar)
    .then(ok => { if (ok) fecharFolha(false, true); });
}
/* Quanto separar por mês para o que não vence todo mês. As contas são as do yearly_bills.py: proxima, entradas, resumo */
function proximaConta(r) {
  let ym = ymHoje() < (r.inicio || '') ? r.inicio : ymHoje();
  for (let k = 0; k <= Math.max(12, mesesFixo(r)); k++, ym = addYm(ym, 1)) {
    if (!ativaEm(r, ym)) continue;
    const l = recMat().get(r.id + '|' + ym);
    if (l && (l.pago || l.pulado)) continue;
    return { r, id: l ? l.id : `v:${r.id}:${ym}`, data: l ? String(l.data).slice(0, 10) : dataFixo(r, ym), valor: liquidoDe(l || r), n: mesesFixo(r), entra: ehRec(r) };
  }
  return null;
}
export const deVezEmQuando = rec => S.d.recorrencias.filter(r => ehRec(r) === rec && mesesFixo(r) > 1 && !r.aporte && !r.vinculo).map(proximaConta).filter(x => x && x.valor > 0);
const porDataConta = (a, b) => a.data.localeCompare(b.data) || b.entra - a.entra || a.r.descricao.localeCompare(b.r.descricao);
const entradasDoAno = () => deVezEmQuando(true).sort(porDataConta);  // o 13º e o que mais entra uma vez por ano
const invDoAno = () => invsDoAporte().find(i => i.id === S.d.ajustes.ano_inv) || null;
export function contasDoAno() {
  const contas = deVezEmQuando(false);
  if (!contas.length) return null;
  const marcadas = S.d.ajustes.ano_conta || [], ents = entradasDoAno().filter(x => marcadas.includes(x.r.id));
  const itens = contas.concat(ents).sort(porDataConta), porMes = l => l.reduce((s, x) => s + x.valor / x.n, 0);
  const mes = round2(Math.max(0, porMes(contas) - porMes(ents))), inv = invDoAno(), guardado = inv ? round2(valorHoje(inv)) : 0;
  const guarda = inv ? round2(aportesFixos().filter(r => r.investimento === inv.id).reduce((s, r) => s + mensalRec(r), 0)) : 0;
  if (inv) {
    let tem = guardado;
    for (const x of itens) {
      if (x.entra) { tem += x.valor; continue; }
      x.falta = round2(Math.max(0, x.valor - tem));
      tem = Math.max(0, tem - x.valor);
    }
  }
  return { mes, ano: round2(porMes(contas) * 12), entra: round2(porMes(ents) * 12), inv, guardado, guarda, faltaMes: Math.ceil(round2(Math.max(0, mes - guarda))), itens };
}
function corpoContasAno(c) {
  const linha = x => html`<button class="banco-row" data-a="lanc" data-id="${x.id}"><span class="ini" style="--c:${corCat(x.r)}">${(x.r.descricao || '?').slice(0, 1).toUpperCase()}</span>
    <div class="op-t"><b>${x.r.descricao}</b><span>${junta([diaExtenso(x.data), x.n !== 12 && cadaTxt(x.n), c.inv && !x.entra && (x.falta ? `faltam ${brl(x.falta, 0)}` : 'já guardado')])}</span></div>
    <span class="op-n ${x.entra ? 'ent' : 'sai'}">${x.entra ? '+ ' : ''}${brl(x.valor, 0)}</span></button>`;
  const diz = !c.mes ? ['bom', 'O que entra uma vez por ano já cobre essas contas.']
    : c.inv && !c.faltaMes ? ['bom', `Os seus aportes já guardam ${brl(c.guarda, 0)} por mês.`]
    : c.guarda ? ['', `Os seus aportes guardam ${brl(c.guarda, 0)} por mês. Faltam ${brl(c.faltaMes, 0)}.`] : null;
  return html`${diz ? html`<p class="g-txt ${diz[0]}">${diz[1]}</p>` : ''}
    <div class="stat-duo"><div><span>Guarde por mês</span><b>${brl(c.mes, 0)}</b><small>${brl(c.ano, 0)} por ano${c.entra ? `, menos ${brl(c.entra, 0)} que entram` : ''}</small></div>
      ${c.inv ? html`<div><span>Já guardado</span><b>${brl(c.guardado, 0)}</b><small>${c.inv.nome}</small></div>` : ''}</div>
    ${c.itens.slice(0, 6).map(linha)}${recolhido('ano-outras', 'Outras', c.itens.length - 6 > 0 ? c.itens.length - 6 : 0, () => pedacos(c.itens.slice(6).map(linha)), 'calendar-days')}
    <div class="btns ano-btns">${c.inv && c.faltaMes ? html`<button class="btn out" data-a="ano-guardar">${ic('wallet')}Guardar ${brl(c.faltaMes, 0)} todo mês</button>` : ''}
      <button class="btn out" data-a="ano-ajustar">${ic('sliders')}${c.inv ? 'Ajustar' : 'Escolher onde guardar'}</button></div>`;
}
// Ajustar: em qual investimento o dinheiro fica e o que entra uma vez por ano (o 13º) que ajuda; vale na hora, como a Ordem dos cartões
export function abrirContasAno() {
  abrirFolha(() => {
    const lista = invsDoAporte(), inv = invDoAno(), ents = entradasDoAno(), marcadas = S.d.ajustes.ano_conta || [];
    const bt = (id, cor, nome) => html`<button class="chip${(inv ? inv.id : '') === id ? ' on' : ''}" data-a="ano-inv" data-v="${id}" style=${cor ? `--c:${cor}` : nothing}>${cor ? html`<span class="bol"></span>` : ic('x', 'ic-s')}${nome}</button>`;
    return { titulo: 'Contas do ano', icone: 'calendar-days', corpo: html`<div class="campo"><div class="lbl">${ic('wallet', 'ic-s')}Onde o dinheiro fica guardado</div>
        ${lista.length ? html`<div class="chips" style="margin:0">${bt('', '', 'Em nenhum')}${lista.map(i => bt(i.id, corOk(bancoDe(i.banco)?.cor) || 'var(--c0)', i.nome))}</div>`
          : html`<p class="ajuda" style="margin:0">Cadastre em Invest onde o dinheiro vai ficar, como a poupança.</p>`}</div>
      <div class="campo"><div class="lbl">${ic('trend', 'ic-s')}O que ajuda a pagar</div>
        ${ents.length ? ents.map(x => html`<div class="linha-sw ano-ent"><div>${tituloLinha('calendar', x.r.descricao)}<span>${brl(x.valor, 0)} em ${diaExtenso(x.data)}</span></div>${chave(x.r.id, marcadas.includes(x.r.id), 'Contar com ' + x.r.descricao, 'ano-conta')}</div>`)
          : html`<p class="ajuda" style="margin:0">Para contar com o 13º, cadastre um recebimento com o Repetir em Todo ano.</p>`}</div>` };
  });
}
// a média do que sobrou começa no primeiro mês com algum lançamento (num período longo, os meses antes do app não puxam a média para baixo)
export function passadoFluxo(serie) {
  const ini = serie.findIndex(m => !m.prev && (m.ent || m.sai || m.apo));
  return ini < 0 ? [] : serie.filter((m, k) => !m.prev && k >= ini);
}
// O Fluxo de caixa mensal e o Saldo em caixa, os mesmos no Caixa › Fluxo e nos Gráficos (lá, sem a chave do dia a dia)
export function corpoFluxo(serie, comChave) {
  const passado = passadoFluxo(serie), futuro = serie.filter(m => m.prev);
  const soma = (l, k) => l.reduce((s, m) => s + m[k], 0), [nome, valor] = sobrou(passado.length ? soma(passado, 'net') / passado.length : 0), frente = soma(futuro, 'net');
  return html`<div class="graf-card">
    <div class="stat-duo">${passado.length ? html`<div><span>${nome} por mês, em média</span><b>${valor}</b><small>${nomeMes(passado[0].ym, true)} a ${nomeMes(passado[passado.length - 1].ym, true)}</small></div>` : ''}
      ${futuro.length ? html`<div><span>Deve ${sobrou(frente)[0] === 'Faltou' ? 'faltar' : 'sobrar'} à frente</span><b>${sobrou(frente)[1]}</b><small>${S.d.ajustes.prever_dia !== false ? 'fixos, parcelas, faturas e dia a dia' : 'fixos, parcelas e faturas já lançados'}</small></div>` : ''}</div>
    <div class="chart" id="ch-fluxo" role="img" aria-label="Entradas e saídas por mês"></div>
    <div class="leg"><span><i class="sw-q" style="--kc:var(--entra)"></i>Entradas</span><span><i class="sw-q" style="--kc:var(--sai)"></i>Saídas</span>
      ${serie.some(m => m.apo > 0) ? html`<span><i class="sw-q" style="--kc:var(--apo)"></i>Aportes</span>` : ''}
      ${S.d.ajustes.prever_dia !== false ? html`<span><i class="sw-q est"></i>Dia a dia (média)</span>` : ''}<span><i class="pt-q"></i>Sobrou</span><span><i class="sw-q prev"></i>Previsto</span></div>
    ${comChave ? html`<div class="sep sep-fluxo"></div>
    <div class="linha-sw sw-fluxo"><div>${tituloLinha('fluxo', 'Prever o dia a dia')}<span>Média dos gastos que não são fixos nem parcelas: ${brl(mediaVariaveis(), 0)} por mês.</span></div>
      ${chave('prever_dia', S.d.ajustes.prever_dia !== false, 'Prever o dia a dia')}</div>` : ''}</div>
    <p class="nota">Compras no cartão entram no mês em que a fatura vence.</p>`;
}
// Com a frase do sinal (o caixaDoMes) no alto
export function corpoSaldo(serie, cm) {
  return html`<div class="graf-card"><p class="g-txt ${cm.sinal}">${cm.texto}</p>
    <div class="stat-duo"><div><span>Hoje</span><b>${brl(saldoCaixa(), 0)}</b></div>
      <div><span>Em ${nomeMes(serie[serie.length - 1].ym, true)}</span><b>${brl(serie[serie.length - 1].saldo, 0)}</b></div></div>
    <div class="chart" id="ch-saldo" role="img" aria-label="Saldo em caixa no fim de cada mês"></div>
    <div class="leg"><span><i class="k" style="--kc:var(--accent)"></i>Fechado</span><span><i class="k tr" style="--kc:var(--accent)"></i>Previsto</span></div></div>`;
}
// Uma seção do Caixa (um cartão que fecha pelo título; o aparelho lembra), com o gráfico dentro; Nos Gráficos, o id começa por g- (o aparelho lembra
// as fechadas de cada tela) e a classe g-sec
export const cxSec = (id, icone, titulo, corpo, tom = '', fechado = false, pre = 'cx-') => html`<section class="card cx-sec${pre === 'g-' ? ' g-sec' : ''}" id="${pre}${id}" ?data-fechado=${fechado}><div class="rot">${rotIc(icone, tom)}<span class="rot-t">${titulo}</span></div>${corpo}</section>`;

const SPOKEN_MONTHS = 24;  // quantos meses o leitor de tela lê de um gráfico
export function desenharFluxo() {
  const el = $('#ch-fluxo');
  const serie = CACHE.fluxo;
  if (!el || !serie) return;
  const W = Math.max(200, el.clientWidth), H = 230, pr = 6, pt = 10, pb = 24;
  const max = Math.max(1, ...serie.map(m => Math.max(m.ent, m.sai + m.apo + m.est)));
  const step = niceStep(max / 2), top = Math.ceil(max / step) * step, marcas = marcasG(-top, top, step), pl = margemG(marcas);
  const zero = pt + (H - pt - pb) / 2;
  const Y = v => zero - v / top * ((H - pt - pb) / 2);
  const banda = (W - pl - pr) / serie.length, bw = Math.min(22, banda * 0.62);
  // muitos meses: menos nomes embaixo (o ano no lugar de janeiro) e pontos menores (e de um em um número que cabe no ano, para o ano cair sempre no
  // mesmo mês)
  const longo = serie.length > 12, cabem = serie.length / Math.max(1, Math.floor((W - pl - pr) / 30)), rp = Math.max(1.6, Math.min(4, banda * 0.3));
  const passoN = serie.length <= 7 ? 1 : longo ? [2, 3, 4, 6, 12, 24].find(n => n >= cabem) || 60 : Math.max(2, Math.ceil(cabem));
  let g = '';
  for (const [v, t] of marcas) {
    const y = Y(v).toFixed(1);
    g = juntar(g, svg`<line class="grid${v === 0 ? ' zero' : ''}" x1="${pl}" x2="${W - pr}" y1="${y}" y2="${y}"/><text x="${pl - 6}" y="${(+y + 4).toFixed(1)}" text-anchor="end">${t}</text>`);
  }
  const r = Math.min(4, bw / 2);
  serie.forEach((m, i) => {
    const x = pl + i * banda + (banda - bw) / 2, cls = m.prev ? ' prev' : '';
    if (m.ent > 0) { const h = zero - Y(m.ent); g = juntar(g, svg`<path class="b-ent${cls}" d="M${x},${zero - 1}v${-(h - r - 1)}q0,-${r} ${r},-${r}h${bw - 2 * r}q${r},0 ${r},${r}v${h - r - 1}z"/>`); }
    // barra de baixo empilhada: saídas, aportes e dia a dia (o último segmento tem a ponta arredondada)
    const segs = [[m.sai, 'b-sai' + cls], [m.apo, 'b-apo' + cls], [m.est, 'b-est']].filter(sg => sg[0] > 0);
    let acc = 0;
    segs.forEach(([v, c], k) => {
      const y0 = Y(-acc) + (k ? 2 : 1), h = Y(-(acc + v)) - y0;
      acc += v;
      if (h <= 0.5) return;
      if (k === segs.length - 1 && h > r + 1) g = juntar(g, svg`<path class="${c}" d="M${x},${y0}v${h - r}q0,${r} ${r},${r}h${bw - 2 * r}q${r},0 ${r},-${r}v${-(h - r)}z"/>`);
      else g = juntar(g, svg`<rect class="${c}" x="${x}" y="${y0}" width="${bw}" height="${h}"/>`);
    });
    const cx = pl + i * banda + banda / 2;
    g = juntar(g, svg`<circle class="pt-net" cx="${cx.toFixed(1)}" cy="${Y(m.net).toFixed(1)}" r="${rp.toFixed(1)}"/>`);
    const di = i - serie.findIndex(x => x.atual);
    const nomeia = serie.findIndex(x => x.atual) >= 0 ? di % passoN === 0 : i % passoN === 0;
    g = juntar(g, nomeia ? svg`<text x="${cx.toFixed(1)}" y="${H - 6}" text-anchor="middle" class=${m.atual ? 'hoje-t' : nothing}>${longo && m.ym.slice(5) === '01' && !m.atual ? m.ym.slice(0, 4) : MESES[+m.ym.slice(5) - 1]}</text>` : '');
  });
  const lidos = serie.slice(-SPOKEN_MONTHS);  // num período longo, os últimos: os outros estão na Tabela por mês
  el.setAttribute('aria-label', `Entradas e saídas por mês: ${lidos.map(m => `${nomeMes(m.ym, true)}${m.prev ? ' (previsto)' : ''}, entrou ${brl(m.ent, 0)}, saiu ${brl(m.sai + m.est, 0)}, sobrou ${brl(m.net, 0)}`).join('; ')}`);
  g = juntar(g, svg`<rect id="fx-hl" class="hl-banda" x="0" y="${pt}" width="${banda.toFixed(1)}" height="${H - pt - pb}" style="display:none"/>`);
  desenhar(keyed({}, html`<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${g}</svg><div class="tip" style="display:none"></div>`), el);  // de novo a cada vez: a dica fecha
  const chart = $('svg', el), tip = $('.tip', el), hl = $('#fx-hl', el);
  const mostrar = ev => {
    const rc = chart.getBoundingClientRect();
    const i = Math.max(0, Math.min(serie.length - 1, Math.floor(((ev.clientX - rc.left) * (W / (rc.width || W)) - pl) / banda)));
    const m = serie[i];
    hl.setAttribute('x', (pl + i * banda).toFixed(1)); hl.style.display = '';
    tip.textContent = '';
    const cab = document.createElement('div'); cab.className = 't-d'; cab.textContent = nomeMes(m.ym) + (m.prev ? ' · previsto' : m.atual ? ' · até agora e previsto' : '');
    tip.appendChild(cab);
    const linhas = [[m.ent, 'Entradas', 'var(--entra)'], [m.sai, m.est ? 'Saídas lançadas' : 'Saídas', 'var(--sai)']];
    if (m.apo) linhas.push([m.apo, 'Aportes', 'var(--apo)']);
    if (m.est) linhas.push([m.est, 'Dia a dia (média)', 'var(--muted)']);
    linhas.push([m.net, 'Sobrou', 'var(--text)']);
    for (const [v, n, c] of linhas) {
      const row = document.createElement('div'); row.className = 't-r';
      const k = document.createElement('i'); k.className = 'k'; k.style.setProperty('--kc', c);
      const b = document.createElement('b'); b.textContent = brl(v, 0);
      const sp = document.createElement('span'); sp.textContent = n;
      row.append(k, b, sp); tip.appendChild(row);
    }
    tip.style.display = '';
    const cx = pl + i * banda + banda / 2, tw = tip.offsetWidth;
    tip.style.left = Math.min(Math.max(0, cx > W / 2 ? cx - tw - 10 : cx + 10), W - tw) + 'px';
  };
  el.onpointerdown = mostrar; el.onpointermove = mostrar;
  el.onpointerleave = () => { tip.style.display = 'none'; hl.style.display = 'none'; };
}

// O sinal do Saldo em caixa, o caixa_do_mes do graficos.py. O saldo de cada dia, de hoje ao fim do mês do caixa, pelo que está lançado e pelos fixos
// (o que venceu e não foi pago conta hoje): o primeiro dia negativo é ruim; senão, o mês fecha positivo. fim: o saldo no último dia, o mesmo do
// saldoPrevisto
export function caixaDoMes(h = hoje()) {
  const hj = iso(h), ym = compYm(hj), fim = fimComp(ym), mov = new Map(), somar = (dia, v) => mov.set(dia, (mov.get(dia) || 0) + v);
  for (const l of S.d.lancamentos) {
    if (l.pulado || !l.pago) continue;
    const dc = diaPago(l);
    if (dc > hj && dc <= fim) somar(dc, sinal(l) * (+l.valor || 0) - totalDescontos(l));
  }
  for (const l of lancamentosEntre(addYm(ym, -2), ym)) if (!l.pago) somar(l.dc < hj ? hj : l.dc, sinal(l) * (+l.valor || 0));
  let s = saldoCaixa(hj), neg = null;
  for (let d = h; iso(d) <= fim; d = addDias(d, 1)) {
    s += mov.get(iso(d)) || 0;
    if (!neg && round2(s) < -0.004) neg = iso(d);
  }
  return { mes: ym, fim: round2(s), negativo_em: neg, sinal: neg ? 'ruim' : 'bom',
    texto: neg ? `O caixa fica negativo em ${neg.slice(8, 10)}/${neg.slice(5, 7)}` : 'O caixa fecha o mês positivo' };
}
// Quanto o patrimônio subiu ou caiu em 12 meses, pelo histórico (o variacao_patrimonio do graficos.py): o último ponto contra o último de
// um ano antes; com menos de um ano, contra o primeiro (de outro mês). Subiu é bom, caiu é ruim. A frase da Evolução do patrimônio, a mesma
// nos Gráficos e na Evolução do Investimentos: a do variacaoPatrimonio, pelo De quem (Todos, Meus ou Terceiros); com um banco ou uma pessoa
// no Filtros, nenhuma (o histórico é só do De quem)
export function fraseVariacao(g) {
  const u = S.ui, v = g.length && !u.banco && !(u.filtro === 'terc' && u.pessoa)
    ? variacaoPatrimonio(u.filtro === 'meus' ? 'meu' : u.filtro === 'terc' ? 'terceiros' : 'total') : null;
  return v ? { html: html`<p class="g-txt${v.sinal === 'neutro' ? '' : ' ' + v.sinal}">${v.texto}</p>`, tom: tomSinal(v.sinal) } : { html: '', tom: '' };
}
function variacaoPatrimonio(campo = 'meu') {
  const pts = (S.d.historico || []).filter(p => p && typeof p.d === 'string' && /^\d{4}-\d{2}-\d{2}/.test(p.d))
    .map(p => [p.d.slice(0, 10), +(campo in p ? p[campo] : campo === 'meu' ? p.total : 0) || 0]).sort((a, b) => a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0);
  if (pts.length < 2) return null;
  const [fimD, fimV] = pts[pts.length - 1], alvo = (+fimD.slice(0, 4) - 1) + fimD.slice(4);
  const [baseD, baseV] = pts.slice().reverse().find(p => p[0] <= alvo) || pts[0];
  const meses = (+fimD.slice(0, 4) - +baseD.slice(0, 4)) * 12 + +fimD.slice(5, 7) - +baseD.slice(5, 7);
  if (meses < 1 || baseV <= 0) return null;
  const p = um1((fimV - baseV) / baseV * 100), quando = `em ${meses} ${meses === 1 ? 'mês' : 'meses'}`;
  return { pct: p, meses, sinal: p > 0 ? 'bom' : p < 0 ? 'ruim' : 'neutro', texto: p > 0 ? `Subiu ${pctG(p)} ${quando}` : p < 0 ? `Caiu ${pctG(-p)} ${quando}` : `Ficou igual ${quando}` };
}

export function desenharSaldo() {
  const el = $('#ch-saldo');
  const serie = CACHE.fluxo;
  if (!el || !serie) return;
  const W = Math.max(200, el.clientWidth), H = 190, pr = 10, pt = 12, pb = 24;
  const vals = serie.map(m => m.saldo);
  let lo = Math.min(0, ...vals), hi = Math.max(...vals, 1);
  const step = niceStep((hi - lo) / 4 || 1);
  lo = Math.floor(lo / step) * step; hi = Math.ceil(hi / step) * step;
  const marcas = marcasG(lo, hi, step), pl = margemG(marcas);
  const X = i => pl + (i + 0.5) * (W - pl - pr) / serie.length;
  const Y = v => pt + (1 - (v - lo) / ((hi - lo) || 1)) * (H - pt - pb);
  let g = '';
  for (const [v, t] of marcas) {
    const y = Y(v).toFixed(1);
    g = juntar(g, svg`<line class="grid${Math.abs(v) < 1e-9 ? ' zero' : ''}" x1="${pl}" x2="${W - pr}" y1="${y}" y2="${y}"/><text x="${pl - 6}" y="${(+y + 4).toFixed(1)}" text-anchor="end">${t}</text>`);
  }
  const ia = serie.findIndex(m => m.atual);
  const corte = ia >= 0 ? ia : serie.filter(m => !m.prev).length - 1;
  const path = (a, b) => serie.slice(a, b + 1).map((m, k) => `${k ? 'L' : 'M'}${X(a + k).toFixed(1)},${Y(m.saldo).toFixed(1)}`).join('');
  g = juntar(g, (corte >= 0) ? svg`<path class="l-hist" d="${path(0, corte)}"/>` : '');
  g = juntar(g, (corte < serie.length - 1) ? svg`<path class="l-proj" d="${path(Math.max(0, corte), serie.length - 1)}"/>` : '');
  const sm = saltoG(MESES, (W - pl - pr) / serie.length), fim = ia >= 0 ? ia : serie.length - 1;  // os meses que cabem, a partir do de agora
  serie.forEach((m, i) => {
    g = juntar(g, ((i - fim) % sm === 0) ? svg`<text x="${X(i).toFixed(1)}" y="${H - 6}" text-anchor="middle" class=${m.atual ? 'hoje-t' : nothing}>${MESES[+m.ym.slice(5) - 1]}</text>` : '');
  });
  g = juntar(g, (corte >= 0) ? svg`<circle class="pt" cx="${X(corte).toFixed(1)}" cy="${Y(serie[corte].saldo).toFixed(1)}" r="4.5" fill="var(--accent)"/>` : '');
  g = juntar(g, svg`<circle class="pt" cx="${X(serie.length - 1).toFixed(1)}" cy="${Y(serie[serie.length - 1].saldo).toFixed(1)}" r="4.5" fill="var(--accent)"/>`);
  el.setAttribute('aria-label', `Saldo em caixa no fim de cada mês: ${serie.slice(-SPOKEN_MONTHS).map(m => `${nomeMes(m.ym, true)}${m.prev ? ' (previsto)' : ''}, ${brl(m.saldo, 0)}`).join('; ')}`);
  g = juntar(g, svg`<g id="sd-x" style="display:none"><line class="cross" y1="${pt}" y2="${H - pb}"/><circle class="pt" r="4.5" fill="var(--accent)"/></g>`);
  desenhar(keyed({}, html`<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${g}</svg><div class="tip" style="display:none"></div>`), el);  // de novo a cada vez: a dica fecha
  const chart = $('svg', el), tip = $('.tip', el), cr = $('#sd-x', el);
  const mostrar = ev => {
    const rc = chart.getBoundingClientRect();
    const i = Math.max(0, Math.min(serie.length - 1, Math.round(((ev.clientX - rc.left) * (W / (rc.width || W)) - pl) / ((W - pl - pr) / serie.length) - 0.5)));
    const m = serie[i], x = X(i);
    cr.style.display = ''; $('line', cr).setAttribute('x1', x); $('line', cr).setAttribute('x2', x);
    $('circle', cr).setAttribute('cx', x); $('circle', cr).setAttribute('cy', Y(m.saldo));
    tip.textContent = '';
    const cab = document.createElement('div'); cab.className = 't-d'; cab.textContent = `Fim de ${nomeMes(m.ym)}${m.prev || m.atual ? ' · previsto' : ''}`;
    const row = document.createElement('div'); row.className = 't-r';
    const b = document.createElement('b'); b.textContent = brl(m.saldo, 0);
    const sp = document.createElement('span'); sp.textContent = 'em caixa';
    row.append(b, sp); tip.append(cab, row);
    tip.style.display = '';
    const tw = tip.offsetWidth;
    tip.style.left = Math.min(Math.max(0, x > W / 2 ? x - tw - 10 : x + 10), W - tw) + 'px';
  };
  el.onpointerdown = mostrar; el.onpointermove = mostrar;
  el.onpointerleave = () => { tip.style.display = 'none'; cr.style.display = 'none'; };
}
