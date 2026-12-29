/* A janela de um benefício. */
import { campoData, ic } from "../components/date-field.js";
import { alternarCampo } from "../components/fields.js";
import { semAcento } from "../components/photos.js";
import { iaOn } from "../components/search.js";
import { FOLHA, abrirFolha, fecharFolha, pintarFolha } from "../components/sheet.js";
import { $, SEG_IC } from "../core/constants.js";
import { api, persistir } from "../core/save.js";
import { JAN, avisarFora, idsDasListas, nomeDoNovo } from "../core/start.js";
import { S } from "../core/state.js";
import { contaDe, maiuscula, numeroOutro } from "../helpers/cash-math.js";
import { NF0, clone, fData, hoje, iso, numDinheiro, pData, uid } from "../helpers/format.js";
import { attrs, classes, emTexto, html, live, pedacos, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { pessoasContas } from "./bank-form.js";
import { BLER } from "./benefits-reader.js";
import { MOEDA_BEN, caixaBen, cartoesDaConta, cartoesMeta, cicloBeneficio, ehMilhas, linhaBeneficio, linhaMilhas, milhasDe, nomeMilhas, origemBeneficio, passoBeneficio, qtdBen, renovaTxt } from "./benefits.js";
import { fixosAtivos } from "./cash-categories.js";
import { btOutro, cadaForm, faixaOutro, naUnidade, numOutro, outroForm, tilesIA } from "./entry-form-parts.js";
import { FMETA, chipsCartoes, chipsContas, nomeContaBen } from "./goals.js";
import { dominioUrl } from "./opportunities.js";

// os fixos de gasto (sem os aportes) que valem de agora em diante, e o escolhido mesmo que tenha acabado
export function fixosBen(atual) {
  const o = fixosAtivos().filter(r => r.tipo !== 'receita' && !r.aporte).map(r => ['fixo:' + r.id, r.descricao]);
  if (atual && atual.startsWith('fixo:') && !o.some(([v]) => v === atual)) o.push([atual, origemBeneficio({ origem: atual }).nome]);
  return o.sort((a, b) => a[1].localeCompare(b[1], 'pt-BR'));
}
export function selectFixos(atual, acao, nome) {
  const o = fixosBen(atual);
  if (!o.length) return html`<p class="ajuda" style="margin:0">Sem fixos de gasto. Cadastre em Mais › Fixos.</p>`;
  return html`<select class="inp" id="${acao}" data-origem-sel="${acao}" aria-label="${nome}"><option value="">Escolha</option>${o.map(([v, t]) => html`<option value="${v}" .selected=${live(v === atual)}>${t}</option>`)}</select>`;
}
// De onde vem: primeiro Nenhum, Conta ou Fixo, e embaixo a escolha (o modo fica na janela enquanto nada foi escolhido)
const modoOrigem = f => f.origemModo != null ? f.origemModo : String(f.origem || '').startsWith('conta:') ? 'conta' : String(f.origem || '').startsWith('fixo:') ? 'fixo' : '';
export function escolhaOrigem(f, qual, titulo) {
  const m = modoOrigem(f), acao = qual + '-origem';
  const val = nomeOrigem(f.origem) || 'Nenhum';
  return html`<div class="campo"><div class="lbl" id="${acao}-l">${titulo}<span class="fl-val">· ${val}</span></div>
    <div class="seg mini" role="radiogroup">${[['', 'Nenhum', 'x'], ['conta', 'Conta', 'bank'], ['fixo', 'Fixo', 'repeat']].map(([v, t, i]) =>
      html`<button type="button" class="${m === v ? 'on' : ''}" role="radio" aria-checked="${m === v}" data-a="origem-modo" data-f="${qual}" data-v="${v}">${ic(i, 'ic-s')}${t}</button>`)}</div>
    ${m === 'conta' ? html`<div class="origem-esc">${chipsContas(f.origem, acao)}</div>` : m === 'fixo' ? html`<div class="origem-esc">${selectFixos(f.origem, acao, titulo)}</div>` : ''}</div>`;
}
export const nomeOrigem = v => { const k = String(v || '').startsWith('conta:') && contaDe(v.slice(6)); return k ? nomeContaBen(k) : v ? origemBeneficio({ origem: v }).nome : ''; };
export const formOrigem = q => q === 'fben' ? FBEN : q === 'bler' ? BLER : q === 'fmeta' ? FMETA : null;
// O Apagar de uma janela fica no pé, só a lixeira, à esquerda do Salvar (o nome no aria-label e no title), como nos outros apps
export const lixeiraPe = acao => html`<button class="btn perigo so-ic" data-a="${acao}" aria-label="Apagar" title="Apagar">${ic('trash')}</button>`;
// No pé de toda janela que cria (o lançamento, o investimento, a categoria, o banco, a oportunidade, o benefício e as horas), com contorno, à
// esquerda do Adicionar verde e do mesmo tamanho. Não aparece ao editar, no Duplicar nem no banco que se cadastra por cima do Conferir lançamentos
// (volta para ele). Também na janela do CorrerIA (depoisDoOutro)
export const ADICIONADO = 'Adicionado. Pode adicionar o próximo.';
export const botaoOutro = (acao, nome = 'Adicionar e abrir outro', disabled = false) => html`<button class="btn outro" data-a="${acao}" data-mais="1" ?disabled=${disabled}>${ic('plus')}${nome}</button>`;
// depois do Adicionar e abrir outro, a janela já com o próximo (limpa, com o que se repete): desenhada de novo, sem entrada
// nova no histórico, com o cursor no primeiro campo. Na janela do CorrerIA (JANELA), a página em volta fica sabendo de cada
// um (adicionado, com o nome) e a janela continua aberta; fechar depois só deles avisa fechou (o salvo é do Adicionar verde)
export function depoisDoOutro(foco) {
  if (JAN.aberta) {
    const nome = nomeDoNovo();
    avisarFora(Object.assign({ novo: 'adicionado', tipo: JAN.tipo }, nome ? { nome } : {}));
    JAN.salvou = false;
    JAN.ids = idsDasListas();
  }
  pintarFolha();
  const el = foco && $(foco);
  if (el) el.focus();
}
// o formulário: nome, de onde vem, tipo, quanto, renova, desde, vale até e os usos do período
export let FBEN = null;
const SUG_BEN = ['Sala VIP', 'Créditos de uso', 'Seguro viagem', 'Garantia estendida', 'Cashback', 'Frete grátis', 'Streaming', 'Milhas'];
// Milhas no formulário: os campos do próximo nível e do próximo lote que vence ficam soltos (prox_*, venc_*) enquanto edita
const SUG_MILHAS = ['AAdvantage', 'ConnectMiles', 'Esfera', 'LATAM Pass', 'Livelo', 'Smiles', 'TAP Miles&Go', 'TudoAzul'];
export function soltarMilhas(f) {
  const p = f.proximo || {}, lotes = (f.vencem || []).toSorted((a, c) => String(a.data).localeCompare(String(c.data)));
  return Object.assign(f, { prox_nivel: p.nivel || '', prox_pede: p.pede || '', prox_tem: p.tem || '', prox_unidade: p.unidade === 'trechos' ? 'trechos' : 'milhas',
    venc_qtd: lotes[0] ? lotes[0].qtd : '', venc_data: lotes[0] ? lotes[0].data : '', vencem_mais: lotes.slice(1), saldo_antes: f.saldo });
}
export const numInt = v => Math.round(numDinheiro(v) || 0);
function corpoMilhas(f, seg, depoisDoNome) {
  const m = milhasDe({ saldo: numInt(f.saldo), saldo_em: numInt(f.saldo) !== numInt(f.saldo_antes) ? iso(hoje()) : f.saldo_em, usos: f.usos, resgates: f.resgates,
    proximo: { nivel: f.prox_nivel, pede: numInt(f.prox_pede), tem: numInt(f.prox_tem), unidade: f.prox_unidade } });
  const p = m.proximo, mil = v => String(v ?? '') === '' ? '' : NF0.format(numInt(v));
  const inp = (id, k, val, ph, extra = null) => html`<input id="${id}" class="inp" inputmode="numeric" data-milhar data-fben="${k}" .value=${valorVivo(mil(val))} placeholder="${ph}" ${attrs(extra)}>`;
  const resg = (f.usos || []).filter(u => { const d = pData(u.data), de = pData(f.saldo_em); return d && (!de || d >= de); });
  // Fechada, a lista diz quantos tem (dizia «Nenhum»)
  const lista = (rot, itens) => itens.length ? html`<div class="campo"><div class="lbl">${rot}<span class="fl-val">· ${itens.length}</span></div><ul class="mil-lista">${itens}</ul></div>` : '';
  return html`<div class="campo"><label for="fben-nome">Nome</label><textarea id="fben-nome" rows="1" class="inp grow" ${classes({ erro: f.erro === 'nome' })} data-fben="nome" aria-required="true" placeholder="Nome do programa" data-sug="dl-mil" autocomplete="off" .value=${valorVivo(f.nome)}></textarea>
      <datalist id="dl-mil">${SUG_MILHAS.map(x => html`<option value="${x}">`)}</datalist></div>
    ${depoisDoNome}
    <div class="campo"><label for="fben-pessoa">De quem</label><input id="fben-pessoa" class="inp" data-fben="pessoa" .value=${valorVivo(f.pessoa || '')} placeholder="Ex.: Ana" data-sug="dl-mil-p" autocomplete="off">
      <datalist id="dl-mil-p">${pessoasContas().map(x => html`<option value="${x}">`)}</datalist></div>
    <div class="campo" data-junta><div class="lbl">Saldo e nível</div><div class="duo"><div><label for="fben-saldo">Saldo</label><div class="pref" ${classes({ erro: f.erro === 'saldo' })}>${inp('fben-saldo', 'saldo', f.saldo, '12.300')}<span>milhas</span></div></div>
      <div><label for="fben-nivel">Nível</label><input id="fben-nivel" class="inp" data-fben="nivel" .value=${valorVivo(f.nivel || '')} placeholder="Ex.: Prata" autocomplete="off"></div></div>
      ${resg.length ? html`<div class="ajuda">Hoje: ${NF0.format(m.saldo)} milhas, com os resgates.</div>` : ''}</div>
    <div class="campo" data-junta><div class="lbl">Próximo nível</div><div class="duo"><div><label for="fben-prox">Nível</label><input id="fben-prox" class="inp" data-fben="prox_nivel" .value=${valorVivo(f.prox_nivel || '')} placeholder="Ex.: Ouro" autocomplete="off"></div>
      <div><div class="lbl">O que se junta</div>${seg('prox_unidade', [['milhas', 'Milhas'], ['trechos', 'Trechos']])}</div></div>
      <div class="duo"><div><label for="fben-pede">Pede</label>${inp('fben-pede', 'prox_pede', f.prox_pede, '25.000', { 'data-rot': 'pede' })}</div><div><label for="fben-tem">Você tem</label>${inp('fben-tem', 'prox_tem', f.prox_tem, '3.200', { 'data-rot': 'tem' })}</div></div>
      ${p ? html`<div class="ajuda" id="fmil-st">${p.ja ? 'Já dá para o ' + emTexto(p.nivel) + '.' : `Faltam ${emTexto(NF0.format(p.falta))} ${p.unidade} qualificáveis para o ${emTexto(p.nivel)}.`}</div>` : ''}</div>
    <div class="campo"><label for="fben-venc">Milhas que vencem</label>${inp('fben-venc', 'venc_qtd', f.venc_qtd, '2.000')}</div>
    ${campoData('fben-venc-data', 'Vencem em', f.venc_data || '', { 'data-fben': 'venc_data' }, { tipo: 'longe', opcional: true })}
    ${(f.vencem_mais || []).length ? html`<div class="chips mil-lotes">${f.vencem_mais.map((v, k) => html`<button type="button" class="chip" data-a="fmil-lote-rm" data-v="${k}" aria-label="Tirar ${NF0.format(v.qtd)} em ${fData(pData(v.data))}">${NF0.format(v.qtd)} em ${fData(pData(v.data))}${ic('x', 'ic-s')}</button>`)}</div>` : ''}
    <div class="campo"><div class="lbl">Cartão que acumula</div>${chipsContas(f.origem, 'fben-origem', k => !!k.cartao, true)}</div>
    <div class="campo"><label for="fben-url">Página do programa</label><input id="fben-url" class="inp" type="url" inputmode="url" data-fben="url" .value=${valorVivo(f.url || '')} placeholder="https://…" autocomplete="off"></div>
    ${lista('Do seu nível', (f.vantagens || []).map(v => html`<li>${v.nome}</li>`))}
    ${lista('Para trocar', (f.resgates || []).toSorted((a, c) => a.milhas - c.milhas).map(r => html`<li class="${r.milhas <= m.saldo ? 'da' : ''}"><span>${r.nome}</span><b>${NF0.format(r.milhas)}</b>
      <small>${r.milhas <= m.saldo ? 'já dá' : 'faltam ' + emTexto(NF0.format(r.milhas - m.saldo))}</small></li>`))}
    ${lista('Como trocar', (f.como || []).map(t => html`<li>${t}</li>`))}
    <div class="campo"><label for="fben-obs">Observação</label><textarea id="fben-obs" class="inp grow" rows="1" data-fben="obs" placeholder="Ex.: 2 pontos por dólar no cartão" autocomplete="off" .value=${valorVivo(f.obs || '')}></textarea></div>
    ${resg.length ? html`<div class="campo"><div class="lbl">Resgates depois do saldo<span class="fl-val">· ${resg.length}</span></div>${resg.map(u => html`<div class="ben-uso"><span>${fData(pData(u.data))}</span><b>${NF0.format(+u.qtd || 0)}</b><button class="icbtn" data-a="fben-uso-rm" data-v="${u.id}" aria-label="Tirar este resgate">${ic('x', 'ic-s')}</button></div>`)}</div>` : ''}`;
}
// O Renova na janela: o guardado de tantos em tantos dias ou meses abre com o Outro marcado; renovaForm volta ao guardado
function soltarRenova(f) {
  const [un, n] = passoBeneficio(f);
  return Object.assign(f, n && f.renova === un ? { renova: 'outro', ...naUnidade(n, [un]) } : { renova: n ? f.renova : 'nunca', cada: '6', cadaUn: 'meses' });
}
function renovaForm(f) {
  if (f.renova !== 'outro') return { renova: f.renova };
  const n = cadaForm(f);
  if (f.cadaUn === 'meses' && (n === 1 || n === 12)) return { renova: n === 1 ? 'mes' : 'ano' };
  return n ? { renova: f.cadaUn, cada: n } : { renova: 'nunca' };
}
// sobre: aberto por cima de outra janela (a lista dos benefícios de uma conta, em Editar banco), volta para ela
// um benefício novo (ini: o que já vem escolhido)
function beneficioNovo(ini) {
  const f = Object.assign({ id: null, nome: '', origem: '', tipo: 'contagem', total: '', moeda: 'BRL', renova: 'ano', desde: iso(hoje()), validade: '', obs: '', usos: [] }, ini || {});
  return Object.assign(ehMilhas(f) ? soltarMilhas(f) : f.cada ? f : soltarRenova(f), { era: '', erro: '' }, f.gar ? {} : soltarGarantia({}));
}
export function abrirBeneficio(id, sobre = false, ini = null) {
  const b = id && S.d.beneficios.find(x => x.id === id);
  // O Novo benefício dos Benefícios de Cartões já vem com Conta em De onde vem (e o cartão, quando há um só)
  FBEN = b ? clone(b) : beneficioNovo(ini);
  if (b) {
    FBEN.era = b.tipo;  // O tipo de antes (um programa de milhas já salvo não troca de tipo)
    if (ehMilhas(FBEN)) soltarMilhas(FBEN); else soltarGarantia(soltarRenova(FBEN));
    FBEN.erro = '';
  }
  abrirFolha(() => {
    const f = FBEN, conta = f.tipo !== 'vantagem', c = f.id && !ehMilhas(f) ? cicloBeneficio({ ...f, ...renovaForm(f) }) : null;
    const seg = (k, opts, fim = '') => html`<div class="seg mini" role="radiogroup">${opts.map(([v, t]) => html`<button type="button" class="${f[k] === v ? 'on' : ''}" role="radio" aria-checked="${f[k] === v}" data-a="fben-seg" data-k="${k}" data-v="${v}">${ic(SEG_IC[v] || 'chev', 'ic-s')}${t}</button>`)}${fim}</div>`;
    const outro = f.renova === 'outro';
    const tipos = html`<div class="campo"><div class="lbl">Tipo</div>${seg('tipo', [['contagem', 'Quantidade'], ['saldo', 'Saldo'], ['vantagem', 'Vantagem'], ['milhas', 'Milhas']])}</div>`;
    // A leitura com IA no alto (ao criar e nas milhas, onde ela atualiza o saldo), o Explicar com IA embaixo; e o mesmo título para todo tipo, com o
    // Nome e o Tipo nos mesmos lugares: no Editar benefício também, de todo tipo; o que a IA lê vai para o formulário, para conferir e salvar (como
    // nas milhas: aplicarBen). Logo depois do Nome, que passou a ser o primeiro de toda janela
    const titulo = f.id ? 'Editar benefício' : 'Novo benefício', ia = tilesIA(ehMilhas(f) ? 'milhas' : 'ben');
    if (ehMilhas(f)) {
      return { titulo,
        // O Tipo some só num programa de milhas já salvo; um benefício que virou Milhas na janela pode voltar
        corpo: corpoMilhas(f, seg, pedacos([ia, f.era === 'milhas' ? '' : tipos])),
        pe: html`${f.id ? lixeiraPe('fben-excluir') : botaoOutro('fben-salvar')}<button class="btn pri" data-a="fben-salvar">${f.id ? html`${ic('check')}Salvar` : html`${ic('plus')}Adicionar`}</button>` };
    }
    const amount = html`<div class="pref" ${classes({ erro: f.erro === 'total' })}>${f.tipo === 'saldo' ? html`<span>${MOEDA_BEN[f.moeda] || 'R$'}</span>` : ''}<input id="fben-total" inputmode="decimal" data-fben="total" .value=${valorVivo(String(f.total ?? '').replace('.', ','))} placeholder="${f.tipo === 'saldo' ? '100' : '6'}"></div>`;
    const usos = (f.usos || []).filter(u => { const d = pData(u.data); return c && d && d >= pData(c.inicio) && (!c.fim || d < pData(c.fim)); });
    return {
      titulo,
      corpo: html`<div class="campo"><label for="fben-nome">Nome</label><textarea id="fben-nome" rows="1" class="inp grow" ${classes({ erro: f.erro === 'nome' })} data-fben="nome" aria-required="true" placeholder="Ex.: Sala VIP" data-sug="dl-ben" autocomplete="off" .value=${valorVivo(f.nome)}></textarea>
          <datalist id="dl-ben">${SUG_BEN.map(x => html`<option value="${x}">`)}</datalist></div>
        ${ia}
        ${tipos}
        ${escolhaOrigem(f, 'fben', 'De onde vem')}
        ${campoCartoesBen(f)}
        ${campoGarantia(f, seg)}
        ${conta ? html`<div class="campo"><label for="fben-total">${f.tipo === 'saldo' ? 'Valor' : 'Quantos'}</label>${f.tipo === 'saldo' ? html`<div class="duo">
            ${amount}
            ${seg('moeda', [['BRL', 'Reais'], ['USD', 'Dólares']])}</div>` : amount}</div>
          <div class="campo"><div class="lbl">Renova</div>${seg('renova', [['mes', 'Todo mês'], ['ano', 'Todo ano'], ['nunca', 'Não renova']],
            btOutro(outro, { role: 'radio', 'aria-checked': outro, 'data-a': 'fben-seg', 'data-k': 'renova', 'data-v': 'outro' }, maiuscula(renovaTxt(renovaForm(f)))))}
            ${outro ? outroForm(f, 'fben', 'fben-seg', ['dias', 'meses'], { erro: f.erro === 'cada' }) : ''}</div>` : ''}
        ${campoData('fben-desde', conta && f.renova !== 'nunca' ? 'Renova a partir de' : 'Desde', f.desde || '', { 'data-fben': 'desde' }, { tipo: 'livre' })}
        ${campoData('fben-validade', 'Vale até', f.validade || '', { 'data-fben': 'validade' }, { tipo: 'longe', opcional: true })}
        <div class="campo"><label for="fben-obs">Observação</label><textarea id="fben-obs" class="inp grow" rows="1" data-fben="obs" placeholder="Ex.: com 1 acompanhante" autocomplete="off" .value=${valorVivo(f.obs || '')}></textarea></div>
        ${campoSobreBen(f)}
        ${f.id && conta ? html`<div class="campo ben-usos" ?data-sem-dobra=${!usos.length}><div class="lbl">Usos deste período<span class="fl-val fl-fixo">· ${qtdBen(f, c.usado)} de ${qtdBen(f, +f.total || 0)}</span></div>${usos.length ? caixaBen(pedacos(usos.map(u => html`<div class="ben-uso"><span>${fData(pData(u.data))}</span><b>${qtdBen(f, +u.qtd || 0)}</b><button class="icbtn" data-a="fben-uso-rm" data-v="${u.id}" tabindex="-1" aria-label="Tirar este uso">${ic('x', 'ic-s')}</button></div>`))) : ''}</div>` : ''}${/* Sem usos, só o título com o «· 0 de N», sem a frase e sem fechar */ ''}
        ${botaoExplicar(f)}`,
      pe: html`${f.id ? lixeiraPe('fben-excluir') : botaoOutro('fben-salvar')}<button class="btn pri" data-a="fben-salvar">${f.id ? html`${ic('check')}Salvar` : html`${ic('plus')}Adicionar`}</button>`,
    };
  }, null, sobre);
}
// Os benefícios de uma conta (ou de um fixo), por cima de Editar banco: tocar abre para editar; o Usei vale ali
export function abrirVerBeneficios(origem) {
  abrirFolha(() => {
    const l = S.d.beneficios.filter(b => b.origem === origem);
    return {
      titulo: `Benefícios de ${emTexto(origemBeneficio({ origem }).nome)}`, icone: 'gift', lista: true,
      corpo: l.length ? html`<div class="ben-lista ben-ver">${l.map(b => ehMilhas(b) ? linhaMilhas(b) : linhaBeneficio(b))}</div>` : html`<p class="nota" style="margin:0">Nenhum benefício. Toque em Identificar.</p>`,
      pe: html`<button class="btn" data-a="ben-identificar" data-v="${origem}">${ic('ia', 'ic-s')}Identificar</button>`,  // Sem o Voltar no pé
    };
  }, null, true);
}
// O que é o benefício (para que serve) e o site oficial; Explicar com IA (botaoExplicar) preenche os dois
function campoSobreBen(f) {
  const site = /^https:\/\/\S+$/.test(String(f.url || '').trim()) ? String(f.url).trim() : '';
  return html`<div class="campo"><label for="fben-desc">O que é</label><textarea id="fben-desc" class="inp grow" rows="2" data-fben="descricao" placeholder="Para que serve, como usar" autocomplete="off" .value=${valorVivo(f.descricao || '')}></textarea></div>
    <div class="campo"><label for="fben-site">Site</label><input id="fben-site" class="inp" data-fben="url" type="url" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" .value=${valorVivo(f.url || '')} placeholder="https://…">
      ${site ? html`<a class="link ben-site" href="${site}" target="_blank" rel="noopener">${ic('external-link', 'ic-s')}Abrir ${dominioUrl(site)}</a>` : ''}</div>`;
}
// O Explicar com IA no fim da janela: escolhida a conta, embaixo, os cartões dela (Quais cartões, o mesmo da oportunidade): o benefício pode ser de
// um cartão (a sala VIP do crédito)
export const contaBen = f => String(f.origem || '').startsWith('conta:') ? contaDe(f.origem.slice(6)) : null;
function campoCartoesBen(f) {
  const c = contaBen(f);
  return c && cartoesDaConta(c).length ? html`<div class="campo"><div class="lbl" id="fben-cartoes-l">Quais cartões</div>${chipsCartoes(f, c, 'fben-cartao')}</div>` : '';
}
// A garantia que o cartão dá a mais: num benefício «Garantia estendida» de uma conta com cartão de crédito, até quanto tempo ele soma à do
// fabricante. O InventarIA lê (cartoes_garantia do integracao.json). Igual ao garantia_meses do calc.py
const GARANTIA_RE = /\b(?:estend|extend|extens|prolong|ampli|dobr)\w*\W+(?:\w+\W+){0,2}garantias?\b|\bgarantias?\W+(?:\w+\W+){0,2}(?:estend|extend|extens|prolong|ampli|dobr|adiciona|a mais\b)/;
const GARANTIA_PRONTAS = [['6', '6 meses'], ['12', '1 ano'], ['24', '2 anos']];
export const mesesTempo = n => n % 12 === 0 ? (n === 12 ? '1 ano' : `${n / 12} anos`) : n === 1 ? '1 mês' : `${n} meses`;
export const garantiaMeses = b => ehMilhas(b) || !GARANTIA_RE.test(semAcento(b.nome)) ? 0 : +b.garantia_meses >= 1 && +b.garantia_meses <= 120 ? Math.round(+b.garantia_meses) : 12;
export const comGarantia = b => { const c = garantiaMeses(b) ? contaBen(b) : null; return !!(c && c.cartao); };
function soltarGarantia(f) {
  const n = +f.garantia_meses || 12, pronta = GARANTIA_PRONTAS.some(([v]) => +v === n);
  return Object.assign(f, { gar: pronta ? String(n) : 'outro', garN: pronta ? '18' : String(n) });
}
const garantiaForm = f => f.gar === 'outro' ? numeroOutro(/^\d+$/.test(f.garN) ? +f.garN : 0, 'meses') : +f.gar || 12;
function campoGarantia(f, seg) {
  if (!comGarantia(f)) return '';
  const outro = f.gar === 'outro';
  return html`<div class="campo"><div class="lbl">Garantia a mais, até</div>${seg('gar', GARANTIA_PRONTAS, btOutro(outro, { role: 'radio', 'aria-checked': outro, 'data-a': 'fben-seg', 'data-k': 'gar', 'data-v': 'outro' }, mesesTempo(garantiaForm(f))))}
    ${outro ? numOutro(f.garN, { id: 'fben-garn', 'data-fben': 'garN', 'aria-label': 'Quantos meses' }, { antes: '', depois: f.garN === '1' ? 'mês' : 'meses', erro: f.erro === 'gar' ? faixaOutro('meses') : '' }) : ''}
    <div class="ajuda">O cartão dobra a garantia do fabricante, até esse tempo. O InventarIA soma na garantia do item.</div></div>`;
}
function botaoExplicar(f) {
  return iaOn() ? html`<button type="button" class="btn out larga ben-explicar" data-a="fben-explicar" ?disabled=${f.explicando}>${ic('ia', 'ic-s')}${f.explicando ? 'Perguntando à IA…' : f.descricao ? 'Explicar de novo com IA' : 'Explicar com IA'}</button>
      ${f.erroIA && !f.explicando ? html`<p class="ajuda msg-ia" role="alert">${f.erroIA}</p>` : ''}` : '';
}
// O que a IA escreveu abre o campo (fechado, só aparecia ao lado do título) e vem à vista; o que deu errado fica escrito embaixo do botão, e não só
// no aviso que some
function abrirCampoDe(sel) {
  const el = $(sel), c = el && el.closest('.dobra-c.shut'), t = c && c.querySelector(':scope > .lbl');
  if (t) alternarCampo(t);
  return el;
}
export async function explicarBeneficio() {
  const f = FBEN, nome = String((f && f.nome) || '').trim();
  if (!f || f.explicando) return;
  if (!nome) { f.erro = 'nome'; pintarFolha(); toast('Dê um nome ao benefício.'); return; }
  f.explicando = true; f.erroIA = ''; pintarFolha();
  let ok = false, comSite = false;
  try {
    const r = await api.beneficiosExplicar({ nome, origem: f.origem || '' });
    if (FBEN !== f) return;
    f.descricao = r.descricao || f.descricao;
    if (r.url) f.url = r.url;
    ok = true; comSite = !!r.url;
    toast(r.url ? 'Explicado, com o site. Confira e salve.' : 'Explicado. Confira e salve.');
  } catch (e) {
    if (FBEN === f) f.erroIA = e.message || 'A IA não respondeu. Tente de novo.';
  }
  if (FBEN !== f) return;
  f.explicando = false; pintarFolha();
  if (ok) {
    if (comSite) abrirCampoDe('#fben-site');
    const el = abrirCampoDe('#fben-desc');
    if (el) el.scrollIntoView({ block: 'nearest' });
  } else {
    const m = $('#folhas .msg-ia');
    if (m) m.scrollIntoView({ block: 'nearest' });
  }
}
// Milhas: o saldo mudou, a data dele vira hoje (os resgates de antes já estão no saldo novo)
function salvarMilhas(eOutro) {
  const f = FBEN, nome = String(f.nome || '').trim().slice(0, 40), saldo = numInt(f.saldo);
  if (!nome) { f.erro = 'nome'; pintarFolha(); toast('Diga o programa.'); return; }
  const b = { id: f.id || 'bn-' + uid(), tipo: 'milhas', nome, origem: f.origem || '', saldo, saldo_em: saldo !== numInt(f.saldo_antes) || !f.saldo_em ? iso(hoje()) : f.saldo_em, usos: (f.usos || []).slice(-200) };
  for (const k of ['pessoa', 'nivel', 'obs']) if (String(f[k] || '').trim()) b[k] = String(f[k]).trim().slice(0, k === 'obs' ? 80 : 40);
  const url = String(f.url || '').trim();
  if (/^https?:\/\/\S+$/i.test(url)) b.url = url.slice(0, 300);
  if (String(f.prox_nivel || '').trim() && numInt(f.prox_pede) > 0) b.proximo = { nivel: String(f.prox_nivel).trim().slice(0, 30), pede: numInt(f.prox_pede), tem: numInt(f.prox_tem), unidade: f.prox_unidade === 'trechos' ? 'trechos' : 'milhas' };
  const lotes = (numInt(f.venc_qtd) > 0 && f.venc_data ? [{ qtd: numInt(f.venc_qtd), data: f.venc_data }] : []).concat(f.vencem_mais || []);
  if (lotes.length) b.vencem = lotes.sort((a, c) => String(a.data).localeCompare(String(c.data))).slice(0, 6);
  for (const k of ['vantagens', 'resgates', 'como']) if ((f[k] || []).length) b[k] = f[k].slice(0, k === 'como' ? 5 : 15);
  gravarBeneficio(f, b, eOutro);
}
// grava o benefício (ou o programa de milhas); no Adicionar e abrir outro, o próximo com o mesmo tipo e o mesmo De onde vem (os cartões, a moeda e o
// Renova também)
function gravarBeneficio(f, b, eOutro) {
  const outro = !f.id && !!eOutro;
  persistir(d => { const k = d.beneficios.findIndex(x => x.id === b.id); if (k >= 0) d.beneficios[k] = b; else d.beneficios.push(b); }, f.id ? 'Benefício salvo' : outro ? ADICIONADO : 'Benefício cadastrado')
    .then(ok => {
      if (!ok) return;
      if (!outro) { fecharFolha(false, true); return; }
      FBEN = beneficioNovo(Object.assign({ tipo: f.tipo, origem: f.origem || '' }, f.origemModo != null ? { origemModo: f.origemModo } : {},
        Array.isArray(f.cartoes) ? { cartoes: f.cartoes.slice() } : {}, ehMilhas(f) ? {} : { moeda: f.moeda, renova: f.renova, cada: f.cada, cadaUn: f.cadaUn }));
      depoisDoOutro('#fben-nome');
    });
}
export function salvarBeneficio(eOutro) {
  if (ehMilhas(FBEN)) { salvarMilhas(eOutro); return; }
  const f = FBEN, nome = String(f.nome || '').trim().slice(0, 60), conta = f.tipo !== 'vantagem', total = Math.round((numDinheiro(f.total) || 0) * 100) / 100;
  if (!nome) { f.erro = 'nome'; pintarFolha(); toast('Dê um nome ao benefício.'); return; }
  if (conta && !(total > 0)) { f.erro = 'total'; pintarFolha(); toast(f.tipo === 'saldo' ? 'Diga o valor.' : 'Diga quantos.'); return; }
  if (conta && f.renova === 'outro' && !cadaForm(f)) { f.erro = 'cada'; pintarFolha(); return; }
  const b = { id: f.id || 'bn-' + uid(), nome, origem: f.origem || '', tipo: f.tipo, ...(conta ? renovaForm(f) : { renova: 'nunca' }), desde: f.desde || iso(hoje()), usos: (f.usos || []).slice(-200) };
  if (conta) b.total = total;
  if (f.tipo === 'saldo') b.moeda = f.moeda === 'USD' ? 'USD' : 'BRL';
  if (f.validade) b.validade = f.validade;
  if (String(f.obs || '').trim()) b.obs = String(f.obs).trim().slice(0, 80);
  if (String(f.descricao || '').trim()) b.descricao = String(f.descricao).trim().slice(0, 200);
  const site = String(f.url || '').trim();
  if (site && !/^https:\/\/\S+$/.test(site)) { f.erro = 'url'; pintarFolha(); toast('Use o endereço do site, começando com https://'); return; }
  if (site) b.url = site.slice(0, 300);
  const cb = contaBen(f), qc = cb ? cartoesMeta(f, cb) : [];
  if (qc.length) b.cartoes = qc;
  if (comGarantia(b)) {
    if (!garantiaForm(f)) { f.erro = 'gar'; pintarFolha(); return; }
    b.garantia_meses = garantiaForm(f);
  }
  gravarBeneficio(f, b, eOutro);
}
// Usei: a quantidade desconta 1 na hora; o saldo pergunta quanto
export function usarBeneficio(id) {
  const b = S.d.beneficios.find(x => x.id === id);
  if (!b) return;
  const mil = ehMilhas(b), resta = q => mil ? `${NF0.format(Math.max(0, milhasDe(b).saldo - q))} milhas` : qtdBen(b, Math.max(0, cicloBeneficio(b).restante - q));
  const lancar = qtd => persistir(d => { const x = d.beneficios.find(y => y.id === id); if (x) x.usos = (x.usos || []).concat([{ id: 'u-' + uid(), data: iso(hoje()), qtd }]).slice(-200); },
    `${mil ? nomeMilhas(b) : b.nome}: ${mil ? 'ficam' : 'restam'} ${resta(qtd)}`).then(ok => { if (ok && FOLHA) pintarFolha(); return ok; });  // a lista de uma conta, aberta
  if (mil) {  // Resgatei: quantas milhas
    FBEN = { usar: id, valor: '' };
    abrirFolha(() => ({ titulo: `Quantas milhas resgatou de ${emTexto(nomeMilhas(b))}?`, corpo: html`<div class="campo"><label for="fben-usou">Milhas</label><div class="pref"><input id="fben-usou" inputmode="numeric" data-milhar data-fben="valor" .value=${valorVivo(FBEN.valor)} placeholder="0"><span>milhas</span></div>
      <div class="ajuda">Tem ${NF0.format(milhasDe(b).saldo)}.</div></div>`,
      pe: html`<button class="btn pri" data-a="fben-usou">${ic('minus')}Descontar</button>` }));
    setTimeout(() => { const i = $('#fben-usou'); if (i) i.focus(); }, 60);
    FBEN.lancar = lancar;
    return;
  }
  if (b.tipo !== 'saldo') { lancar(1); return; }
  FBEN = { usar: id, valor: '' };
  abrirFolha(() => ({ titulo: `Quanto usou de ${emTexto(b.nome)}?`, corpo: html`<div class="campo"><label for="fben-usou">Valor</label><div class="pref"><span>${MOEDA_BEN[b.moeda] || 'R$'}</span><input id="fben-usou" inputmode="decimal" data-fben="valor" .value=${valorVivo(FBEN.valor)} placeholder="0"></div>
      <div class="ajuda">Restam ${qtdBen(b, cicloBeneficio(b).restante)}.</div></div>`,
    pe: html`<button class="btn pri" data-a="fben-usou">${ic('minus')}Descontar</button>` }));
  setTimeout(() => { const i = $('#fben-usou'); if (i) i.focus(); }, 60);
  FBEN.lancar = lancar;
}
