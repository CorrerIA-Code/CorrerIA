/* O salário por hora. */
import { campoData, ic } from "../components/date-field.js";
import { linhaChave, maisCab, maisLead, rotIc, rotuloCampo } from "../components/search.js";
import { FOLHA, PILHA, abrirFolha, fecharFolha, pintarFolha } from "../components/sheet.js";
import { $ } from "../core/constants.js";
import { render } from "../core/render.js";
import { persistir } from "../core/save.js";
import { S, limparFolgas } from "../core/state.js";
import { DIAS_SEMANA, MESES_LONGOS, addYm, ativaEm, dataFixo, dataNoMes, diaMes, diaUtil, maiuscula, materializar, nomeMes, ocorrencia, recebimentosFixos, somaDia, ymDe, ymHoje } from "../helpers/cash-math.js";
import { MESES, NF2, brl, hoje, iso, junta, pData, parseNum, plural, uid } from "../helpers/format.js";
import { classes, html, juntar, live, pedacos, renderInto, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { ADICIONADO, botaoOutro, depoisDoOutro, lixeiraPe } from "./benefit-form.js";
import { btOutro, cadaForm, naUnidade, outroForm, round2 } from "./entry-form-parts.js";
import { aviso } from "./home.js";
import { quemRecebe, subOpcoes } from "./settings.js";

/* ------------------------------------------------------------------ Salário por hora */
// As mesmas contas do hourly_salary.py (estado, aplicar), que o servidor também faz ao gravar. As horas de um mês viram o salário do mês seguinte (as de
// dezembro, o que entra em 10/1); no mês de agora, a previsão é a média por dia útil já passado vezes os dias úteis do mês (sábado, domingo e
// feriados fora); sem horas, a estimativa. O salário fica com o valor das horas enquanto não é recebido (horaTravada, como a conta de luz).
const HORAS_EST = 160, HORAS_MAX = 744, HORAS_OBS_RE = /(?:^| · )?Horas: .*$/;
function horasDe(v) {
  if (v == null || typeof v === 'boolean') return null;
  let n;
  if (typeof v === 'number') n = v;
  else {
    const t = String(v).trim().toLowerCase().replace(/\s/g, ''), m = /^(\d{1,3})(?:h|:)(\d{1,2})?(?:min|m)?$/.exec(t);
    if (m) { const mi = +(m[2] || 0); if (mi >= 60) return null; n = +m[1] + mi / 60; } else n = parseNum(t);
  }
  if (!Number.isFinite(n)) return null;
  n = round2(n);
  return n > 0 && n <= HORAS_MAX ? n : null;
}
// «7,5», «172» (uma casa, sem o «,0»): o mesmo do fmt_h do hourly_salary.py
export const fmtH = h => { const t = (Math.floor(round2(h) * 10 + 0.5) / 10).toFixed(1).replace('.', ','); return t.endsWith(',0') ? t.slice(0, -2) : t; };
// As horas de uma linha como foram lançadas («9,25»: 7:30 às 17:30 com 45 min de pausa); o mesmo do fmt_lance do hourly_salary.py
export const horasTxt = h => String(round2(h)).replace('.', ',');
export const nomeMesH = ym => MESES_LONGOS[+ym.slice(5, 7) - 1];
const diasUteisTxt = n => `${n} ${n === 1 ? 'dia útil' : 'dias úteis'}`;
export function horasCfg(d = S.d) {
  const a = d.ajustes, e = a.hora_mes;
  return { ligado: a.hora_on === true, fixo: String(a.hora_fixo || ''), valor: +a.hora_valor || 0, estimativa: e == null || e === '' || !Number.isFinite(+e) ? HORAS_EST : +e };
}
const listaHoras = (d = S.d) => (d.horas || []).filter(x => x && typeof x === 'object');
export function horasDoMes(ym, d = S.d) { let s = 0; for (const x of listaHoras(d)) if (String(x.data || '').slice(0, 7) === ym) s += +x.horas || 0; return round2(s); }
function uteisAte(a, m, ate) { let n = 0; for (let dia = 1; dia <= ate; dia++) if (diaUtil(iso(new Date(a, m - 1, dia)))) n++; return n; }
function fixoHoras(d, c) { return d.recorrencias.find(r => r.id === c.fixo && r.tipo === 'receita') || null; }
function entraHoras(d, r, ym) {
  const x = d.lancamentos.find(l => l.recorrencia === r.id && l.competencia === ym && !l.pulado);
  return x && pData(x.data) ? String(x.data).slice(0, 10) : dataFixo(r, ym);
}
export function estadoHoras(d = S.d, h = hoje()) {
  const c = horasCfg(d), r = fixoHoras(d, c), ym = iso(h).slice(0, 7), a = h.getFullYear(), m = h.getMonth() + 1;
  const total = uteisAte(a, m, new Date(a, m, 0).getDate()), feitas = horasDoMes(ym, d);
  const hojeTem = listaHoras(d).some(x => String(x.data || '') === iso(h));
  const passados = uteisAte(a, m, h.getDate() - 1) + (diaUtil(iso(h)) && hojeTem ? 1 : 0);
  let media = 0, previsao, fonte = 'estimativa';
  if (feitas > 0 && passados > 0) { media = round2(feitas / passados); previsao = round2(Math.max(feitas, feitas / passados * total)); fonte = 'media'; }
  else previsao = round2(Math.max(feitas, c.estimativa));
  const ant = addYm(ym, -1), hAnt = horasDoMes(ant, d), para = addYm(ym, 1);
  return Object.assign({}, c, { mes: ym, horas: feitas, uteis: passados, uteis_mes: total, media, previsao, fonte,
    fixo_nome: r ? String(r.descricao || '') : '', pronto: !!(c.ligado && r && c.valor > 0), para, entra: r ? entraHoras(d, r, para) : '',
    atual: round2(feitas * c.valor), projetado: round2(previsao * c.valor), anterior: { mes: ant, horas: hAnt, valor: round2(hAnt * c.valor) } });
}
function obsPrevisaoHoras(e) {
  const m = nomeMesH(e.mes);
  if (e.fonte === 'media') return `Horas: ${m}, ${fmtH(e.horas)} h em ${diasUteisTxt(e.uteis)} (${fmtH(e.media)} h por dia) · previsão de ${fmtH(e.previsao)} h em ${diasUteisTxt(e.uteis_mes)}`;
  if (e.horas > 0) return `Horas: ${m}, ${fmtH(e.horas)} h até agora · previsão de ${fmtH(e.previsao)} h pela estimativa`;
  return `Horas: ${m}, previsão de ${fmtH(e.previsao)} h pela estimativa`;
}
const obsFinalHoras = (ym, h) => `Horas: ${nomeMesH(ym)}, ${fmtH(h)} h`;
// põe as horas no salário: o deste mês (as do mês passado) e o do mês seguinte (a previsão), enquanto não forem recebidos;
// e o valor padrão do fixo, a estimativa vezes a hora (os meses mais à frente). true se mudou.
export function aplicarHoras(d, h = hoje()) {
  const e = estadoHoras(d, h);
  if (!e.pronto) return false;
  const r = fixoHoras(d, e), alvos = [];
  if (e.anterior.horas > 0) alvos.push([e.mes, e.anterior.horas, obsFinalHoras(e.anterior.mes, e.anterior.horas)]);
  alvos.push([e.para, e.previsao, obsPrevisaoHoras(e)]);
  let mudou = false;
  for (const [ym, hh, obs] of alvos) {
    if (!ativaEm(r, ym)) continue;
    let x = d.lancamentos.find(l => l.recorrencia === r.id && l.competencia === ym);
    if (x && (x.pago || x.pulado)) continue;
    if (!x) { x = materializar(ocorrencia(r, ym)); d.lancamentos.push(x); mudou = true; }
    const valor = round2(hh * e.valor), resto = String(x.obs || '').replace(HORAS_OBS_RE, '').replace(/^[ ·]+|[ ·]+$/g, '');
    const novoObs = (resto ? resto + ' · ' : '') + obs;
    if (x.valor !== valor || x.obs !== novoObs) { x.valor = valor; x.obs = novoObs; mudou = true; }
  }
  const padrao = round2(e.estimativa * e.valor);
  if (padrao > 0 && (+r.valor || 0) !== padrao) { r.valor = padrao; mudou = true; }
  return mudou;
}
// o mês ainda não recebido do fixo do salário por hora: o valor vem das horas (como a conta de luz, luzTravada)
// (deste mês em diante: um mês passado ainda não recebido fica livre)
export function horaTravada(f) {
  const c = horasCfg();
  return c.ligado && !!c.fixo && !!f.id && f.tipo === 'receita' && f.recorrencia === c.fixo && !f.pago && (f.competencia || ymDe(f.data)) >= ymHoje();
}
export function ajudaHora(f) {
  const mh = addYm(f.competencia || ymDe(f.data), -1), e = estadoHoras();
  const de = mh <= e.mes ? `Vem das horas de ${nomeMesH(mh)} e muda sozinho.` : `Pela estimativa de ${fmtH(e.estimativa)} h.`;
  return `${de} Para pôr o valor que entrou, marque como recebido.`;
}
// o salário deste mês do fixo, com as horas do mês passado (o cardFixos mostra ele no lugar do valor padrão)
export const horasDoFixo = rid => horasCfg().ligado && rid === horasCfg().fixo ? S.d.lancamentos.find(l => l.recorrencia === rid && l.competencia === ymHoje() && !l.pulado && /(?:^| · )Horas: /.test(l.obs || '')) : null;

// Os dias úteis sem nenhuma hora lançada, a mesma conta do dias_sem_horas do hourly_salary.py, com o de hoje depois do Horário do aviso das horas
function horaDeAvisar(a, agora) {
  if (a.hora_aviso !== true || !(a.hora_aviso_dias || [1, 2, 3, 4, 5]).includes(agora.getDay())) return false;
  const [h, m] = String(a.hora_aviso_hora || '18:00').split(':').map(Number);
  return agora.getHours() * 60 + agora.getMinutes() >= h * 60 + m;
}
export function diasSemHoras(agora = new Date()) {
  const d = S.d, c = horasCfg(d), r = fixoHoras(d, c), ls = listaHoras(d).filter(x => x.data), com = new Set(ls.map(x => String(x.data).slice(0, 10)));
  if (!(c.ligado && r && c.valor > 0 && com.size)) return [];
  const hj = iso(agora), ym = hj.slice(0, 7), x = d.lancamentos.find(l => l.recorrencia === r.id && l.competencia === ym);
  // os do mês passado também, enquanto o salário deles (o deste mês) não foi recebido nem pulado
  const aberto = ativaEm(r, ym) && !(x && (x.pago || x.pulado)), ate = horaDeAvisar(d.ajustes, agora) ? somaDia(hj, 1) : hj;
  // acima de 24 h numa linha é o total da semana ou do mês: ele cobre os outros dias
  const totais = new Set(ls.filter(l => +l.horas > 24).map(l => String(l.data).slice(0, 7))), fora = new Set([...com, ...(d.ajustes.hora_folgas || [])]), primeiro = [...com].sort()[0], out = [];
  for (let s = `${aberto ? addYm(ym, -1) : ym}-01`; s < ate; s = somaDia(s, 1)) if (s > primeiro && !fora.has(s) && !totais.has(s.slice(0, 7)) && diaUtil(s)) out.push(s);
  return out;
}
const diaCurtoH = s => `${DIAS_SEMANA[pData(s).getDay()]}., ${diaMes(s)}`;
const diaLongoH = s => { const dt = pData(s); return `${maiuscula(DIAS_SEMANA[dt.getDay()])}, ${dt.getDate()} de ${MESES[dt.getMonth()]}`; };
export function avisosHoras() {
  const l = diasSemHoras(), n = l.length;
  return n ? [aviso(n, { 'data-a': 'horas-dias' }, 'alerta', 'clock', plural(n, 'dia sem horas', 'dias sem horas'), junta([...l.slice(0, 5).map(diaCurtoH), n > 5 ? `mais ${n - 5}` : '']))] : [];
}
// a janela do aviso: um dia por linha. Lançar abre o Lançar horas naquele dia, por cima; Não trabalhei tira o dia da conta (a
// folga, em hora_folgas), sem mudar a previsão nem o salário. Sem mais nenhum dia, a janela fecha
export function montarDiasSemHoras() {
  const l = diasSemHoras(), bt = (a, s, i, t) => html`<button class="btn out" data-a="${a}" data-v="${s}" aria-label="${t}: ${diaCurtoH(s)}">${ic(i)}${t}</button>`;
  return { titulo: 'Dias sem horas', icone: 'clock',
    corpo: pedacos(l.map(s => html`<div class="hd-dia"><b>${diaLongoH(s)}</b><div class="btns-2">${bt('horas-nova', s, 'plus', 'Lançar')}${bt('horas-folga', s, 'coffee', 'Não trabalhei')}</div></div>`)) || html`<p class="nota">Nenhum dia sem horas.</p>`,
    pe: l.length > 1 ? html`<button class="btn out larga" data-a="horas-folga">${ic('coffee')}Não trabalhei nos ${l.length} dias</button>` : '' };
}
export const tirarFolgas = (d, dias) => { d.ajustes.hora_folgas = limparFolgas(d.ajustes.hora_folgas).filter(s => !dias.includes(s)); };
export function naoTrabalhei(dias) {
  if (!dias.length) return;
  persistir(d => { d.ajustes.hora_folgas = limparFolgas([...(d.ajustes.hora_folgas || []), ...dias]); },
    dias.length === 1 ? `Não trabalhei em ${diaMes(dias[0])}` : `Não trabalhei em ${dias.length} dias`, d => tirarFolgas(d, dias))
    .then(ok => { if (ok && FOLHA && FOLHA.montar === montarDiasSemHoras && !diasSemHoras().length) fecharFolha(); });
}

// o cartão do Agora: a previsão do mês, quanto dá no salário, o que já foi lançado e os botões
export function cardHoras() {
  const e = estadoHoras();
  if (!e.pronto) return '';
  const nm = nomeMesH(e.mes), falta = Math.max(0, round2(e.previsao - e.horas)), w = e.previsao > 0 ? Math.min(100, e.horas / e.previsao * 100) : 0;
  return html`<div class="card hr-card" id="horas"><div class="rot">${rotIc('clock')}<span class="rot-t">Horas de ${nm}</span><b class="hr-rv">${fmtH(e.previsao)} h</b></div>
    <div class="hr-hero"><span class="hr-k">${e.fonte === 'media' ? 'Previsão do mês' : 'Pela estimativa'}</span><b class="hr-v">${fmtH(e.previsao)} h</b>
      <span class="hr-q"><b>${brl(e.projetado, 0)}</b> no salário de ${nm}, que entra em ${diaMes(e.entra)}</span></div>
    <div class="fim-trilho hr-trilho" aria-hidden="true"><i class="ja" style="width:${w.toFixed(2)}%"></i></div>
    <div class="hr-bk"><span>${fmtH(e.horas)} h lançadas</span>${falta ? html`<span>faltam ${fmtH(falta)} h</span>` : ''}</div>
    <div class="cx-resumo hr-nums"><div><span>Lançadas</span><b>${fmtH(e.horas)} h</b><small>${brl(e.atual, 0)}</small></div>
      <div><span>Por dia útil</span><b>${e.media ? fmtH(e.media) + ' h' : '–'}</b><small>${e.uteis} de ${e.uteis_mes} dias</small></div>
      <div><span>Estimativa</span><b>${fmtH(e.estimativa)} h</b><small>${brl(round2(e.estimativa * e.valor), 0)}</small></div></div>
    <div class="btns-2 hr-bts"><button class="btn nova" data-a="horas-nova">${ic('plus')}Lançar horas</button><button class="btn out" data-a="horas-ver">${ic('list-checks')}Ver horas</button></div></div>`;
}

// Lançar horas: as horas, o dia (até hoje) e a observação; embaixo, como o mês fica com elas
export let HF = null;
export function abrirHoras(id, ym, sobre) {
  const x = id ? listaHoras().find(y => y.id === id) : null;
  if (id && !x) { toast('Essa linha de horas não existe mais.'); return; }
  const hj = iso(hoje()), data = x ? x.data : pData(ym) ? ym : ym && ym < hj.slice(0, 7) ? dataNoMes(ym, 31) : hj;  // Ou o dia
  const pausa = x && x.pausa != null ? +x.pausa : 60, outro = !PAUSAS.some(([v]) => v === pausa);
  HF = { id: x ? x.id : null, horas: x ? horasTxt(x.horas) : '', data, obs: x ? x.obs || '' : '', erro: '',
    ini: x && x.ini || '', fim: x && x.fim || '', pausa, outro, ...naUnidade(outro ? pausa : 45, ['minutos', 'horas']) };
  abrirFolha(montarHoras, () => { HF = null; }, sobre);
}
/* Com o Início e o Fim, as Horas saem do horário menos a pausa (o Fim antes do Início passa da meia-noite). «7:30», «7h30», «0730» e «7» valem. */
const PAUSAS = [[0, 'Sem pausa', 'x'], [30, '30 min', 'coffee'], [60, '1 h', 'coffee'], [90, '1h30', 'coffee']];
export const pausaTxt = n => n < 60 ? `${n} min` : `${Math.floor(n / 60)}${n % 60 ? 'h' + String(n % 60).padStart(2, '0') : ' h'}`;
// A pausa em minutos: a pronta ou a do Outro (f.outro); com o número fora da faixa, null, e as horas não mudam
export const pausaDe = f => f.outro ? cadaForm(f) || null : +f.pausa || 0;
export function minDe(v) {
  const m = /^(\d{1,2})(?:[:h]?(\d{2}))?h?$/.exec(String(v || '').trim().toLowerCase().replace(/\s/g, ''));
  if (!m) return null;
  const h = +m[1], mi = +(m[2] || 0);
  return h < 24 && mi < 60 ? h * 60 + mi : null;
}
export const hhmm = n => `${String(Math.floor(n / 60)).padStart(2, '0')}:${String(n % 60).padStart(2, '0')}`;
function horasDoHorario(f) {
  const a = minDe(f.ini), b = minDe(f.fim), p = pausaDe(f);
  if (a == null || b == null || p == null) return null;
  const d = (b > a ? b - a : b - a + 1440) - p;
  return d > 0 ? round2(d / 60) : null;
}
// o Horas segue o horário, sem desenhar a folha de novo (o cursor fica no campo)
export function seguirHorario() {
  const n = horasDoHorario(HF);
  if (n == null) return;
  HF.horas = horasTxt(n);
  const el = $('#hf-horas');
  if (el && document.activeElement !== el) el.value = HF.horas;
}
export function previaHoras() {
  const f = HF, n = horasDe(f.horas), ym = ymDe(f.data);
  if (!n || !pData(f.data)) return '';
  const d2 = Object.assign({}, S.d, { horas: listaHoras().filter(y => y.id !== f.id).concat([{ id: '_', data: f.data, horas: n }]) }), c = horasCfg();
  if (ym === ymHoje()) {
    const e = estadoHoras(d2);
    return html`Com estas ${horasTxt(n)} h, ${nomeMesH(ym)} fica com <b>${fmtH(e.horas)} h em ${diasUteisTxt(e.uteis)}</b>${e.media ? `, ${fmtH(e.media)} h por dia` : ''}. Previsão de ${fmtH(e.previsao)} h, ${brl(e.projetado, 0)} no salário de ${nomeMesH(ym)}.`;
  }
  const t = horasDoMes(ym, d2);
  return html`Com estas ${horasTxt(n)} h, ${nomeMesH(ym)} fica com <b>${fmtH(t)} h</b>, ${brl(round2(t * c.valor), 0)} no salário de ${nomeMesH(ym)}.`;
}
function montarHoras() {
  const f = HF, p = previaHoras();
  const corpo = html`<div class="campo"><label for="hf-horas">Horas</label><div class="pref grande hr-pref" ${classes({ erro: f.erro })}><input id="hf-horas" data-hf="horas" aria-required="true" inputmode="decimal" autocomplete="off" placeholder="8" .value=${valorVivo(f.horas)}><span>h</span></div>
      ${f.erro ? html`<div class="msg-erro">${f.erro}</div>` : html`<div class="ajuda">Como 8, 7,5 ou 7:30.</div>`}</div>
    <div class="campo hf-horario" data-valor="horario"><div class="lbl">Horário</div><div class="duo">
      <div class="pref"><span>Início</span><input id="hf-ini" data-hf="ini" inputmode="numeric" autocomplete="off" maxlength="5" placeholder="07:30" .value=${valorVivo(f.ini)} aria-label="Início"></div>
      <div class="pref"><span>Fim</span><input id="hf-fim" data-hf="fim" inputmode="numeric" autocomplete="off" maxlength="5" placeholder="17:30" .value=${valorVivo(f.fim)} aria-label="Fim"></div></div>
      <div class="sub-lbl">${ic('coffee', 'ic-s')}Pausa</div>
      <div class="seg mini hf-pausa" role="radiogroup" aria-label="Pausa">${PAUSAS.map(([v, t, i]) => { const on = !f.outro && +f.pausa === v; return html`<button type="button" class="${on ? 'on' : ''}" role="radio" aria-checked="${on}" data-a="hf-pausa" data-v="${v}">${ic(i, 'ic-s')}${t}</button>`; })}
        ${btOutro(f.outro, { role: 'radio', 'aria-checked': !!f.outro, 'data-a': 'hf-pausa', 'data-v': 'outro' }, cadaForm(f) && pausaTxt(cadaForm(f)))}</div>
      ${f.outro ? outroForm(f, 'hf', 'hf-pausa', ['minutos', 'horas'], { antes: '', erro: f.erroCada }) : ''}
      <div class="ajuda">Com o início e o fim, as horas saem sozinhas.</div></div>
    ${campoData('hf-data', 'Dia', f.data, { 'data-hf': 'data' }, { tipo: 'passado', max: iso(hoje()) })}
    <div class="campo"><label for="hf-obs">Observação</label><textarea id="hf-obs" class="inp grow" rows="1" data-hf="obs" maxlength="200" placeholder="Ex.: projeto, cliente" .value=${valorVivo(f.obs)}></textarea></div>
    <p class="comp-ex hr-prev" id="hf-prev" ?hidden=${live(!p)}>${ic('clock', 'ic-s')}<span ${renderInto(p)}></span></p>`;
  return { titulo: f.id ? 'Editar horas' : 'Lançar horas', icone: 'clock', corpo,
    pe: html`${f.id ? lixeiraPe('horas-apagar') : botaoOutro('horas-salvar')}<button class="btn pri larga" data-a="horas-salvar">${ic(f.id ? 'check' : 'plus')}${f.id ? 'Salvar' : 'Adicionar'}</button>` };
}
export function salvarHoras(eOutro) {
  const f = HF, n = horasDe(f.horas), outro = !f.id && !!eOutro;
  if (n == null) { f.erro = 'Coloque as horas, como 8, 7,5 ou 7:30.'; pintarFolha(); return; }
  if (!pData(f.data) || f.data > iso(hoje())) { f.erro = 'Escolha um dia até hoje.'; pintarFolha(); return; }
  const obs = String(f.obs || '').replace(/\s+/g, ' ').trim().slice(0, 200), id = f.id;
  // O horário fica junto, para a próxima edição (só quando as horas são as dele)
  const a = minDe(f.ini), b = minDe(f.fim), hor = a != null && b != null && horasDoHorario(f) === n ? { ini: hhmm(a), fim: hhmm(b), pausa: pausaDe(f) } : {};
  if (a != null && b != null && pausaDe(f) == null) { f.erroCada = true; pintarFolha(); return; }
  persistir(d => {
    d.horas = listaHoras(d);
    const o = Object.assign({ id: id || uid(), data: f.data, horas: n }, hor, obs ? { obs } : {}), i = id ? d.horas.findIndex(y => y.id === id) : -1;
    if (i >= 0) d.horas[i] = o; else d.horas.push(o);
  }, id ? 'Horas salvas' : outro ? ADICIONADO : `${horasTxt(n)} h lançadas`, true).then(ok => {
    if (!ok) return;
    // Por cima dos Dias sem horas, volta para eles; lançado o último, os dois fecham
    if (!outro) { const de = PILHA[PILHA.length - 1]; fecharFolha(false, !(de && de.montar === montarDiasSemHoras && !diasSemHoras().length)); return; }
    HF = { id: null, horas: '', data: f.data, obs: f.obs, erro: '', ini: '', fim: '', pausa: f.pausa, outro: f.outro, cada: f.cada, cadaUn: f.cadaUn };  // As próximas no mesmo dia e com a mesma observação
    depoisDoOutro('#hf-horas');
  });
}
export function apagarHoras() {
  const id = HF && HF.id;
  if (!id) return;
  persistir(d => { d.horas = listaHoras(d).filter(y => y.id !== id); }, 'Horas apagadas', true).then(ok => { if (ok) fecharFolha(false, true); });
}

// Ver horas: as linhas de um mês, com o total, a média por dia útil e o salário
export let HV = null;
export function abrirVerHoras() { HV = { ym: ymHoje() }; abrirFolha(montarVerHoras, () => { HV = null; }); }
export function montarVerHoras() {
  const ym = HV.ym, atual = ym === ymHoje(), c = horasCfg(), tot = horasDoMes(ym), [a, m] = ym.split('-').map(Number);
  const e = atual ? estadoHoras() : null, uteis = uteisAte(a, m, new Date(a, m, 0).getDate());
  const r = fixoHoras(S.d, c), entra = r ? entraHoras(S.d, r, addYm(ym, 1)) : '';
  const linhas = listaHoras().filter(x => String(x.data).slice(0, 7) === ym).sort((x, y) => String(y.data).localeCompare(String(x.data)));
  // Os dias marcados com Não trabalhei, no meio das horas, com o Desfazer (o dia com horas mostra as horas)
  const folgas = (S.d.ajustes.hora_folgas || []).filter(s => s.slice(0, 7) === ym && !linhas.some(x => x.data === s)).map(s => ({ data: s, folga: true }));
  const nums = atual
    ? html`<div><span>Lançadas</span><b>${fmtH(tot)} h</b><small>${brl(e.atual, 0)}</small></div><div><span>Por dia útil</span><b>${e.media ? fmtH(e.media) + ' h' : '–'}</b><small>${e.uteis} de ${e.uteis_mes} dias</small></div>
      <div><span>Previsão</span><b>${fmtH(e.previsao)} h</b><small>${brl(e.projetado, 0)}</small></div>`
    : html`<div><span>Lançadas</span><b>${fmtH(tot)} h</b><small>${linhas.length} ${linhas.length === 1 ? 'linha' : 'linhas'}</small></div><div><span>Por dia útil</span><b>${tot ? fmtH(round2(tot / uteis)) + ' h' : '–'}</b><small>${uteis} dias úteis</small></div>
      <div><span>No salário</span><b>${brl(round2(tot * c.valor), 0)}</b>${entra ? html`<small>entra em ${diaMes(entra)}</small>` : ''}</div>`;
  const corpo = html`<div class="mes-nav hv-nav"><button class="icbtn" data-a="hv-mes" data-v="-1" aria-label="Mês anterior">${ic('chevL')}</button>
      <div class="mes-nome">${ic('calendar', 'ic-s')}${maiuscula(nomeMes(ym))}</div>
      <button class="icbtn" data-a="hv-mes" data-v="1" aria-label="Próximo mês" ?disabled=${atual}>${ic('chev')}</button></div>
    <div class="cx-resumo hr-nums">${nums}</div>
    ${linhas.length ? '' : html`<p class="nota">Nenhuma hora lançada em ${nomeMesH(ym)}.</p>`}
    ${linhas.length || folgas.length ? html`<div class="hv-lista">${[...linhas, ...folgas].sort((x, y) => String(y.data).localeCompare(String(x.data))).map(x => x.folga
      ? html`<div class="op"><span class="op-ic neutro">${ic('coffee')}</span><span class="op-t"><b>${diaLongoH(x.data)}</b><span>Não trabalhei</span></span><button class="btn peq" data-a="horas-folga-tirar" data-v="${x.data}" aria-label="Desfazer: ${diaCurtoH(x.data)}">${ic('undo-2', 'ic-s')}Desfazer</button></div>`
      : html`<button class="op" data-a="horas-editar" data-id="${x.id}"><span class="op-ic ok">${ic('clock')}</span>
      <span class="op-t"><b>${diaLongoH(x.data)}</b>${x.obs ? html`<span>${x.obs}</span>` : ''}</span><span class="op-n ent">${horasTxt(x.horas)} h</span>${ic('chev', 'chev')}</button>`)}</div>` : ''}`;
  return { titulo: `Horas de ${nomeMesH(ym)}`, icone: 'clock', corpo,
    pe: html`<button class="btn nova larga" data-a="horas-nova" data-v="${ym}">${ic('plus')}Lançar horas</button>` };
}

// Configurações › Integrações › Salário por hora, logo depois da Conta de luz e do mesmo jeito: a chave, o fixo (o salário), o valor da hora e a
// estimativa
export function cardSalarioHora() {
  const c = horasCfg(), recs = recebimentosFixos();
  let corpo = juntar(linhaChave('hora_on', c.ligado, 'Atualizar o fixo pelas horas', 'O salário de cada mês fica com o valor das horas até ser recebido.'));
  if (c.ligado) {
    const v = c.fixo;
    const fixo = recs.length ? html`<div class="campo">${rotuloCampo('repeat', 'Fixo (o salário)', 'hr-fixo')}<select class="inp" id="hr-fixo" data-hora="fixo">
        <option value="" .selected=${live(!recs.some(r => r.id === v))}>Escolha</option>${recs.map(r => html`<option value="${r.id}" .selected=${live(r.id === v)}>${r.descricao || 'Recebimento'} · todo dia ${+r.dia || 1}</option>`)}</select></div>`
      : html`<p class="nota">Cadastre o salário como um recebimento fixo, em Mais › Fixos, para escolher aqui.</p>`;
    corpo = juntar(corpo, subOpcoes(html`${fixo}<div class="hr-2"><div class="campo">${rotuloCampo('wallet', 'Valor da hora', 'hr-valor')}<div class="pref"><span>R$</span><input id="hr-valor" data-hora="valor" inputmode="decimal" autocomplete="off" placeholder="0,00" .value=${valorVivo(c.valor ? NF2.format(c.valor) : '')}></div></div>
        <div class="campo">${rotuloCampo('calendar', 'Estimativa', 'hr-mes')}<div class="pref"><input id="hr-mes" data-hora="mes" inputmode="decimal" autocomplete="off" placeholder="${HORAS_EST}" .value=${valorVivo(fmtH(c.estimativa))} aria-label="Estimativa de horas do mês"><span>h</span></div></div></div>`));
    // As horas do mês, a previsão e o Recebido? ficam no Agora e no Caixa: o Avisar no celular, como o das oportunidades: o Horário, os Dias, Quem
    // recebe e o Testar
    const aviso = S.d.ajustes.hora_aviso === true;
    corpo = juntar(corpo, linhaChave('hora_aviso', aviso, 'Avisar no celular', 'Lembra de lançar as horas nos dias e no horário escolhidos.'));
    corpo = juntar(corpo, aviso ? subOpcoes(avisoHoras()) : '');
  }
  return html`<section class="card" id="salario-hora">${maisCab('clock', 'Salário por hora')}
    ${maisLead('As horas que você lança viram o valor de um recebimento fixo.')}
    ${corpo}</section>`;
}
const DIAS_NOME = ['Domingo', 'Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado'];
function avisoHoras() {
  const a = S.d.ajustes, hora = a.hora_aviso_hora || '18:00', dias = new Set(a.hora_aviso_dias || [1, 2, 3, 4, 5]);
  // o horário numa caixa de seleção do app (de meia em meia hora), como o das oportunidades
  const horas = Array.from({ length: 48 }, (_, k) => `${String(k >> 1).padStart(2, '0')}:${k % 2 ? '30' : '00'}`);
  if (!horas.includes(hora)) horas.push(hora), horas.sort();
  // os dias como os da CronologIA: a letra no celular; no computador, as 3 letras, quando cabem (o cartão tem meia largura e
  // «Domingo» não cabe em um sétimo dele); fica pelo menos um
  return html`<div class="campo"><label for="hr-aviso-hora">${ic('clock', 'ic-s')}Horário</label><select id="hr-aviso-hora" class="inp" data-hora-aviso-hora>${horas.map(x => html`<option value="${x}" .selected=${live(x === hora)}>${x}</option>`)}</select></div>
    <div class="campo"><div class="lbl" id="hr-aviso-dias">${ic('calendar', 'ic-s')}Dias</div><div class="wdp-row" role="group" aria-labelledby="hr-aviso-dias">${DIAS_NOME.map((n, i) =>
      html`<button type="button" class="wdp${dias.has(i) ? ' on' : ''}" data-a="hora-aviso-dia" data-v="${i}" aria-pressed="${dias.has(i)}" aria-label="${n}"><span class="wdp-l" aria-hidden="true">${'DSTQQSS'[i]}</span><span class="wdp-n">${n.slice(0, 3)}</span></button>`)}</div></div>
    ${quemRecebe('hora_aviso_para', true, 'horas')}`;
}
export function salvarCampoHora(el) {
  const k = el.dataset.hora;
  if (k === 'fixo') { const v = el.value; persistir(d => { d.ajustes.hora_fixo = v; }, v ? 'Fixo do salário escolhido' : 'Sem fixo'); return; }
  const txt = String(el.value || '').trim(), n = txt ? parseNum(txt.replace(/^R\$\s*/i, '')) : 0;
  const [lim, chave, msg] = k === 'valor' ? [100000, 'hora_valor', 'Valor da hora salvo'] : [HORAS_MAX, 'hora_mes', 'Estimativa salva'];
  if (!Number.isFinite(n) || n < 0 || n > lim) { toast(k === 'valor' ? 'Use um valor de R$ 0 a R$ 100.000.' : `Use de 0 a ${HORAS_MAX} horas.`); render(); return; }
  if (round2(n) === round2(S.d.ajustes[chave] ?? (k === 'mes' ? HORAS_EST : 0))) return;
  persistir(d => { d.ajustes[chave] = round2(n); }, msg);
}
