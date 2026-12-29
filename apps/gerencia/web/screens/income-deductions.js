/* Os descontos do recebimento. */
import { naoDeu } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { escolherArquivo, imagemJPG, lerArquivo, semAcento } from "../components/photos.js";
import { pintarFolha } from "../components/sheet.js";
import { $ } from "../core/constants.js";
import { api } from "../core/save.js";
import { S, SALARIO } from "../core/state.js";
import { NA_FONTE, ativaEm, catDe, corCat, descontosDe, liquidoDe, materializar, mesesFixo, recMat, regraDesc, repeticao, somaPartes, totalDescontos, valorDesc, ymDe } from "../helpers/cash-math.js";
import { NF2, brl, junta, uid } from "../helpers/format.js";
import { desenhar, html, juntar, live, renderInto, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { LF, repeteFixo, round2 } from "./entry-form-parts.js";

/* --------- formulário: créditos e descontos do recebimento */
const DESC_RAPIDOS = [
  ['INSS', 'pct', 'c-impostos'], ['Imposto de renda', 'pct', 'c-impostos'], ['Taxa administrativa', 'pct', 'c-impostos'], ['Outro imposto', 'pct', 'c-impostos'],
];
// despesas ligadas a este recebimento (no formulário): as já cadastradas e as que a IA achou no recibo
function ligadosDoForm(f) {
  const out = [];
  if (f.recorrencia) {
    const ym = f.competencia || ymDe(f.data);
    for (const r of S.d.recorrencias) {
      if (r.tipo === 'receita' || r.vinculo !== f.recorrencia || !ativaEm(r, ym)) continue;
      const m = recMat().get(r.id + '|' + ym);
      if (m && m.pulado) continue;
      out.push({ descricao: r.descricao, valor: +(m ? m.valor : r.valor) || 0, existe: true });
    }
  }
  (f.ligadosNovos || []).forEach((n, i) => { if (!out.some(o => semAcento(o.descricao) === semAcento(n.descricao))) out.push(Object.assign({ i }, n)); else if (n.sel) { const o = out.find(o2 => semAcento(o2.descricao) === semAcento(n.descricao)); o.valor = n.valor; o.atualiza = true; } });
  return out;
}
const NFP4 = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 4 });
const lfComo = f => ({ id: 'lf', tipo: 'receita', valor: f.valor, descontos: f.descontos });
function resumoDescHTML(f) {
  const l = lfComo(f), lig = ligadosDoForm(f).filter(o => o.existe || o.sel).reduce((s2, o) => s2 + o.valor, 0);
  const desc = round2(totalDescontos(l) + lig), liq = round2((+f.valor || 0) - desc);
  let h = juntar(html`<div><span>Bruto</span><b>${brl(+f.valor || 0)}</b></div><div><span>Descontos</span><b class="sai">− ${brl(desc)}</b></div>
    <div class="liq"><span>Líquido</span><b>${brl(liq)}</b><small>cai na conta</small></div>`);
  if (f.recibo && f.recibo.liquido) {
    const ok = Math.abs(liq - f.recibo.liquido) < 0.05;
    h = juntar(h, html`<p class="desc-conf ${ok ? 'ok' : 'erro'}">${ic(ok ? 'check' : 'alert', 'ic-s')}${ok ? `Confere com o líquido do recibo: ${brl(f.recibo.liquido)}.` : `O recibo diz líquido de ${brl(f.recibo.liquido)}; aqui deu ${brl(liq)}. Confira os valores.`}</p>`);
  }
  return h;
}
// Um campo que fecha pelo título, logo depois da Descrição; vazio, começa fechado (data-fechado), com «· Nenhum» ao lado; com descontos, fechado diz
// quais e quanto (o #lf-desc-val, que o atualizarDescontosVivo acompanha)
function descValTxt(f) {
  const lig = ligadosDoForm(f).filter(o => o.existe || o.sel);
  const nomes = [...f.descontos.map(x => (x.descricao || '').trim() || 'Desconto'), ...lig.map(o => o.descricao)];
  if (!nomes.length) return 'Nenhum';
  const desc = round2(totalDescontos(lfComo(f)) + lig.reduce((s2, o) => s2 + o.valor, 0));
  return `${nomes.join(', ')} · − ${brl(desc)}`;
}
export function secaoDescontos(f) {
  if (f.tipo !== 'receita' || f.repete === 'parcelado' || f.ajuste) return '';
  // Os de antes, em outra, continuam à vista
  if (f.categoria !== SALARIO && !f.descontos.length) return '';
  const lig = ligadosDoForm(f), vazio = !f.descontos.length && !lig.length;
  const l = lfComo(f);
  let h = juntar(html`<div class="desc-cab"><div class="sub-lbl">${ic('receipt', 'ic-s')}Impostos</div>
    <button class="btn peq out" data-a="lf-ler-recibo" ?disabled=${f.lendoRecibo}>${f.lendoRecibo ? html`<span class="giro mini"></span>Lendo…` : html`${ic('ia', 'ic-s')}Ler recibo com IA`}</button></div>`);
  h = juntar(h, f.descontos.map((x, i) => html`<div class="desc-ed2">
    <input class="inp" data-lfd="descricao" data-i="${i}" .value=${valorVivo(x.descricao)} placeholder="Ex.: INSS" aria-label="Nome do imposto" autocomplete="off">
    ${x.modo === 'fixo' // um desconto em reais (de dados antigos): fica em reais
      ? html`<div class="pref"><span>R$</span><input data-lfd="valor" data-i="${i}" inputmode="numeric" .value=${valorVivo(x.valor ? NF2.format(x.valor) : '')} placeholder="0,00" aria-label="Valor do desconto"></div>`
      : html`<div class="pref"><input data-lfd="valor" data-i="${i}" inputmode="decimal" .value=${valorVivo(x.valor ? NFP4.format(x.valor) : '')} placeholder="0" aria-label="Porcentagem do bruto"><span>%</span></div>`}
    <button class="icbtn" data-a="lf-desc-rm" data-v="${i}" tabindex="-1" aria-label="Tirar imposto">${ic('x')}</button>
    <b class="desc-v" id="lfd-v-${i}" .textContent=${live(`− ${brl(valorDesc(l, x))}`)}></b></div>`));
  h = juntar(h, html`<div class="chips desc-rapidos">${DESC_RAPIDOS.map(([n], k) => [n, k]).filter(([n]) => n === 'Outro imposto' || !f.descontos.some(x => semAcento(x.descricao) === semAcento(n))).map(([n, k]) =>
    html`<button class="chip add" data-a="lf-desc-add" data-v="${k}">${ic('plus', 'ic-s')}${n}</button>`)}</div>`);
  h = juntar(h, html`<div class="ajuda">Porcentagem do bruto, lançada em Impostos e taxas.</div>`);
  h = juntar(h, html`<div class="sub-lbl">${ic('repeat', 'ic-s')}Outros descontos ligados</div>`);
  if (lig.length) {
    h = juntar(h, lig.map(o => html`<div class="lig-l">${o.existe ? ic('repeat', 'ic-s') : html`<label class="lig-mk"><input type="checkbox" data-lfn="${o.i}" .checked=${live(!!o.sel)} aria-label="Criar ${o.descricao}"><span class="mk" aria-hidden="true">${ic('check')}</span></label>`}
      <span>${o.descricao}${o.existe ? (o.atualiza ? ' · valor do recibo neste mês' : '') : f.recorrencia || repeteFixo(f) ? ' · nova despesa fixa ligada' : ' · despesa no mesmo dia'}</span><b>− ${brl(o.valor)}</b></div>`));
  }
  h = juntar(h, html`<div class="ajuda">${f.recorrencia || repeteFixo(f)
    ? 'Outros descontos (plano de saúde…): na despesa, em "Descontado de", escolha este recebimento.'
    : 'Para ligar outros descontos, o recebimento precisa ser fixo (Repetir: Todo mês).'}</div>`);
  h = juntar(h, (!vazio) ? html`<div class="desc-res" id="lf-desc-res" ${renderInto(resumoDescHTML(f))}></div>` : '');
  return html`<div class="campo dobra-c desc-sec" data-dobra="lf-descontos" ?data-fechado=${vazio}>
    <div class="lbl">${ic('percent', 'ic-s campo-ic')}Descontos na fonte<span class="fl-val" id="lf-desc-val" .textContent=${live(`· ${descValTxt(f)}`)}></span></div>
    <div class="desc-box">${h}</div></div>`;
}

export function atualizarDescontosVivo() {
  const f = LF, l = lfComo(f);
  if (f.partes.length) { f.valor = somaPartes(f.partes); const b = $('#lf-bruto'); if (b) b.textContent = NF2.format(f.valor); }
  f.descontos.forEach((x, i) => { const e = $('#lfd-v-' + i); if (e) e.textContent = '− ' + brl(valorDesc(l, x)); });
  const r = $('#lf-desc-res'); if (r) desenhar(resumoDescHTML(f), r);
  const v = $('#lf-desc-val'); if (v) v.textContent = '· ' + descValTxt(f);
}
export function addDesconto(k) {
  const [n, modo, cat] = DESC_RAPIDOS[k] || DESC_RAPIDOS[DESC_RAPIDOS.length - 1];
  LF.descontos.push({ id: 'd-' + uid(), descricao: n === 'Outro imposto' ? '' : n, modo, valor: 0, base: '', categoria: cat });
  LF.descAberto = true;
  pintarFolha();
}
export function trocarModoDesc(i, modo) {
  const x = LF.descontos[i];
  if (!x || x.modo === modo) return;
  const l = lfComo(LF), v = valorDesc(l, x);
  if (modo === 'pct') { const b = +LF.valor || 0; x.valor = b > 0 ? Math.round(v / b * 1e6) / 1e4 : 0; x.base = ''; }
  else x.valor = v;
  x.modo = modo;
  pintarFolha();
}
// imposto em % do bruto: um percentual redondo (1 casa) quando reproduz o valor; senão o percentual exato (até 4 casas)
function pctDoBruto(v, bruto) {
  if (!(bruto > 0) || !(v > 0)) return 0;
  const p1 = Math.round(v / bruto * 1000) / 10;
  if (p1 > 0 && Math.abs(round2(bruto * p1 / 100) - v) <= 0.011) return p1;
  return Math.round(v / bruto * 1e6) / 1e4;
}
function aplicarRecibo(h) {
  const bruto = round2(h.total_creditos || h.creditos.reduce((s, c) => s + (+c.valor || 0), 0));
  const descontos = h.debitos.filter(dv => dv.tipo === 'imposto')
    .map(dv => ({ id: 'd-' + uid(), descricao: dv.descricao, modo: 'pct', valor: pctDoBruto(dv.valor, bruto), base: '', categoria: 'c-impostos' }));
  const ligadosNovos = h.debitos.filter(dv => dv.tipo !== 'imposto')
    .map(dv => ({ descricao: dv.descricao, valor: round2(dv.valor), categoria: dv.tipo === 'saude' ? 'c-saude' : 'c-outros-gastos', sel: true }));
  Object.assign(LF, { partes: [], valor: bruto, descontos, ligadosNovos, descAberto: true, recibo: { liquido: h.liquido || 0 } });
  if (!LF.id && h.data) LF.data = h.data;
  if (!LF.descricao) LF.descricao = 'Salário';
  if (!LF.categoria) LF.categoria = 'c-salario';
}
export async function lerRecibo() {
  const file = await escolherArquivo('application/pdf,image/*');
  if (!file) return;
  const pdf = file.type === 'application/pdf' || /\.pdf$/i.test(file.name);
  if (!pdf && !/^image\//.test(file.type)) { toast('Envie o recibo em PDF ou imagem.'); return; }
  LF.lendoRecibo = true; pintarFolha();
  try {
    const b64 = pdf ? await lerArquivo(file) : await imagemJPG(file);
    const r = await api.iaLer({ modo: 'holerite', anexo: { b64 } });
    const h = r.holerite || {};
    if (!(h.total_creditos > 0) && !(h.creditos || []).length) { toast('A IA não achou o valor bruto nesse arquivo.'); return; }
    aplicarRecibo(h);
    toast('Recibo lido. Confira antes de salvar.');
  } catch (e) { toast(naoDeu('Não consegui ler o recibo.', e)); }
  finally { if (LF) { LF.lendoRecibo = false; pintarFolha(); } }
}
export function criarLigados(d, f, rid, rec) {
  const ym = rec.competencia || ymDe(rec.data);
  for (const n of (f.ligadosNovos || []).filter(x => x.sel && x.valor > 0)) {
    const r = d.recorrencias.find(x => x.tipo !== 'receita' && x.vinculo === rid && !x.fim && semAcento(x.descricao) === semAcento(n.descricao));
    if (r) {
      if (Math.abs((+r.valor || 0) - n.valor) < 0.005) continue;
      const m = d.lancamentos.find(l => l.recorrencia === r.id && l.competencia === ym);
      // o recibo traz o plano: se ele tinha sido apagado só deste mês, volta (senão o caixa não bate com o líquido)
      if (m) { m.valor = n.valor; if (m.pulado) { delete m.pulado; m.pago = !!rec.pago; } }
      else d.lancamentos.push(materializar(Object.assign({}, r, { valor: n.valor, data: rec.data, recorrencia: r.id, competencia: ym, pago: !!rec.pago, conta: rec.conta || r.conta, cartao: false })));
    } else {
      // Repete como o recebimento de que é descontada (o de todo ano, o de 3 em 3 meses)
      d.recorrencias.push(Object.assign({ id: 'r-' + uid(), tipo: 'despesa', descricao: n.descricao, valor: n.valor, categoria: n.categoria, conta: rec.conta || '', cartao: false,
        obs: '', dia: +String(rec.data).slice(8, 10) || 1, inicio: ym, fim: null, vinculo: rid }, repeticao(mesesFixo(d.recorrencias.find(x => x.id === rid) || {}))));
    }
  }
}
export function limparDescontos(f) {
  const partes = [], ids = new Set();
  const descontos = f.descontos.filter(x => +x.valor > 0).map(x => ({ id: x.id, descricao: (x.descricao || '').trim() || 'Desconto', modo: x.modo === 'pct' ? 'pct' : 'fixo',
    valor: x.modo === 'pct' ? Math.round(+x.valor * 1e4) / 1e4 : round2(x.valor), base: x.modo === 'pct' && ids.has(x.base) ? x.base : '', categoria: x.categoria || '' }));
  return { partes, descontos };
}
function linhaDesc(d) {
  const cat = catDe(d.categoria);
  return html`<div class="lanc sub" data-a="lanc" data-id="${d.id}" role="button" tabindex="0">
    <span class="ini" style="--c:${corCat(d)}">${(d.descricao || '?').slice(0, 1).toUpperCase()}</span>
    <span class="lanc-m"><span class="lanc-t"><b>${d.descricao}</b><span>${junta([cat?.nome || 'Sem categoria', regraDesc(d), d.pago ? NA_FONTE : 'na fonte'])}</span></span>
    <span class="lanc-d"><b class="sai">− ${brl(d.valor)}</b></span></span></div>`;
}
function linhaLigada(x) {
  const cat = catDe(x.categoria);
  return html`<div class="lanc sub" data-a="lanc" data-id="${x.id}" role="button" tabindex="0">
    <span class="ini" style="--c:${corCat(x)}">${(x.descricao || '?').slice(0, 1).toUpperCase()}</span>
    <span class="lanc-m"><span class="lanc-t"><b>${x.descricao}</b><span>${junta([cat?.nome || 'Sem categoria', x.recorrencia ? 'fixo' : '', x.pago ? 'já pago, descontado' : 'baixa junto'])}</span></span>
    <span class="lanc-d"><b class="sai">− ${brl(+x.valor || 0)}</b></span></span></div>`;
}
export function blocoDescontos(l, ligados = []) {
  const ds = descontosDe(l);
  const n = ds.length + ligados.length;
  if (!n) return '';
  const aberto = S.ui.descAberto === l.id;
  const soma = ds.reduce((s2, d) => s2 + d.valor, 0) + ligados.reduce((s2, x) => s2 + (+x.valor || 0), 0);
  return html`<button class="desc-tog${aberto ? ' on' : ''}" data-a="desc-abrir" data-v="${l.id}" aria-expanded="${aberto}">${ic('chev', 'ic-s')}<span>${n === 1 ? '1 desconto' : n + ' descontos'} · líquido ${brl(liquidoDe(l) - ligados.reduce((s2, x) => s2 + (+x.valor || 0), 0))}</span><b>− ${brl(soma)}</b></button>${
    aberto ? html`<div class="desc-itens">${ds.map(linhaDesc)}${ligados.map(linhaLigada)}</div>` : ''}`;
}
