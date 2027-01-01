/* Ler benefícios com IA. */
import { openCamera } from "../components/camera.js";
import { ic } from "../components/date-field.js";
import { chooseFile, noAccent } from "../components/photos.js";
import { iaOn } from "../components/search.js";
import { TOP_SHEET, openSheet, closeSheet, renderSheet } from "../components/sheet.js";
import { $, DEMO } from "../core/constants.js";
import { api, persist } from "../core/save.js";
import { S } from "../core/state.js";
import { accountOf, accounts, byDuration } from "../helpers/cash-math.js";
import { fData, outsideBrl, pData, today, iso, moneyNum, plural, uid } from "../helpers/format.js";
import { asText, html, live, chunks, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { fileAI, fileField, previousFile } from "./ai-reader.js";
import { FB, outsideShortBrl } from "./bank-form.js";
import { batchArrived } from "./benefit-cards.js";
import { ADDED, FBEN, otherButton, afterTheOther, sourceChoice } from "./benefit-form.js";
import { onCards, benefitSource, goalCards, goalProgress, qtyBen, renewalTxt } from "./benefits.js";
import { FMETA } from "./goals.js";
import { NAME, TEXT } from "../shared/text-sizes.js";

/* --------- Ler benefícios com IA: um print, uma foto, um PDF, o texto ou o endereço da página oficial do plano ou do
   cartão (benefit_reading.py no servidor). A IA lista; da página e do texto, só fica o que está escrito lá. A pessoa confere
   e cadastra os escolhidos (depois dá para mudar cada um no formulário). */
export let BLER = null;
// origem: já com De onde vêm escolhido (o Identificar benefícios de uma conta, em Editar banco, abre por cima dele) foco 'metas': aberto das
// Oportunidades; a leitura é a mesma (acha os dois), só o título muda troca: o Identificar benefícios (de uma conta ou de um fixo) troca os que ela
// tinha pelos que achou agora so: aberto pelos quadrinhos de uma janela (o Novo benefício, as milhas, a Nova oportunidade), só aquilo: texto (Colar
// mensagem) ou arquivo (as fotos ou o PDF); o que se cadastra fecha também a janela de baixo
export function openReadBenefits(origin = '', about = false, focus = '', swap = false, so = '') {
  BLER = { etapa: 'entrada', origem: origin, texto: '', arquivo: null, itens: [], metas: [], erro: '', foco: focus, troca: swap, so, form: !!so };
  if (!S.ia && !DEMO) api.iaStatus().then(s => { S.ia = s; if (BLER && TOP_SHEET) renderSheet(); }).catch(() => {});
  openSheet(buildReadBenefits, () => { BLER = null; }, about);
  if (so === 'texto') setTimeout(() => { const t = $('#bler-txt'); if (t) t.focus(); }, 80);
}
// Os quadrinhos do Novo benefício, das milhas e da Nova oportunidade: a leitura abre por cima da janela, só com o que foi escolhido (como a Nova
// despesa), com a origem que a janela já tem; colado ou arrastado (arquivo), já com ele
export function benOf(ini, mode, file) {
  const focus = mode === 'ben' ? '' : mode, form = mode === 'metas' ? FMETA : FBEN;
  const origin = mode === 'milhas' ? '' : (form && form.origem) || '';
  // No Editar benefício, a leitura preenche o benefício aberto em vez de cadastrar outro
  const edits = mode === 'ben' && form && form.id ? form : null;
  const open = so => { openReadBenefits(origin, true, focus, false, so); if (edits && BLER) BLER.edita = edits; };
  if (file) { open('arquivo'); blerPickFile(file); return; }
  if (ini === 'arquivo') { chooseFile('image/*,application/pdf').then(f => { if (!f || !TOP_SHEET) return; open('arquivo'); blerPickFile(f); }); return; }
  if (ini === 'camera') { openCamera(photos => { open('arquivo'); blerPhotos(photos); }); return; }
  open('texto');
}
// Identificar benefícios de uma conta (em Editar banco) ou de um fixo, como uma assinatura (no fixo): a IA lê o print, o PDF ou a página do cartão
// ou do plano, já com ele em De onde vêm; com quantos ele já tem. Só com a IA ligada. A categoria Assinaturas (a c-assinaturas, ou uma com esse
// nome) é o que diz que o fixo é uma assinatura
export const isSubscription = cat => cat === 'c-assinaturas' || noAccent((S.d.categorias.find(c => c.id === cat) || {}).nome) === 'assinaturas';
export function assetButton(origin, identify = true) {
  if (!iaOn()) return '';
  const n = (S.d.beneficios || []).filter(b => b.origem === origin).length;
  // Os cadastrados abrem ali mesmo, por cima (Ver os N benefícios)
  return chunks([identify ? html`<button type="button" class="btn out is-wide bank-account-ben" data-a="ben-identificar" data-v="${origin}">${ic('ia', 'ic-s')}Identificar benefícios</button>` : '', n ? html`<button type="button" class="btn out is-wide bank-account-ben-n" data-a="ben-ver" data-v="${origin}">${ic('gift', 'ic-s')}${n === 1 ? 'Ver o benefício' : `Ver os ${n} benefícios`}</button>` : '']);
}
// em Editar banco, só nas contas já salvas
export const assetAccountButton = c => c.id && accounts().some(k => k.id === c.id) ? assetButton('conta:' + c.id) : '';
function readCards(x, origin) {
  if (!Array.isArray(x.cartoes) || !x.cartoes.length) return [];
  const c = String(origin || '').startsWith('conta:') ? accountOf(origin.slice(6)) : null;
  return c ? goalCards(x, c) : x.cartoes.filter(k => k === 'debito' || k === 'credito');
}
function subBen(x) {
  const origin = (BLER && BLER.origem) || x.origem || '';
  const c = origin.startsWith('conta:') ? accountOf(origin.slice(6)) : null;
  const cardTxt = readCards(x, origin).map(k => k === 'debito' ? 'Débito' : 'Crédito' + (c && c.cartao_nivel ? ' ' + c.cartao_nivel : '')).join(' e ');
  const valTxt = /^\d{4}-\d{2}-\d{2}$/.test(x.validade || '') ? `vale até ${fData(pData(x.validade))}` : '';
  return [x.tipo === 'vantagem' ? 'Vantagem' : `${qtyBen(x, +x.total || 0)} ${byDuration(renewalTxt(x))}`.trim(), cardTxt, valTxt, x.obs || ''].filter(Boolean).join(' · ');
}
export function buildReadBenefits() {
  const s = BLER, file = s.arquivo;
  // Sem print, texto nem página, só a conta ou o fixo de De onde vêm: a IA usa o que sabe dele (o banco e o nível)
  const sourceOnly = !file && !s.texto.trim() && !!s.origem && s.foco !== 'milhas';
  if (s.etapa === 'lendo') return { titulo: 'Lendo com IA', corpo: html`<div class="ai-reading"><span class="turnover"></span><p>${sourceOnly ? `Procurando os benefícios de ${asText(benefitSource({ origem: s.origem }).nome)}` : `Lendo ${file ? (file.pdf ? 'o PDF' : 'a imagem') : /^\S+\.\S+$/.test(s.texto.trim()) ? 'a página' : 'o texto'}`} com a IA do Home Assistant…<br>Pode levar até um minuto.</p></div>` };
  if (s.etapa === 'revisao') {
    const n = s.itens.filter(x => x.on).length + s.metas.filter(x => x.on).length + (s.proximo && s.proximo.on ? 1 : 0), src = s.origem ? benefitSource({ origem: s.origem }).nome : '';
    const item = (action, k, x, name, sub) => html`<button type="button" class="bler-it${x.on ? ' on' : ''}" role="checkbox" aria-checked="${x.on}" data-a="${action}" data-v="${k}">
          <span class="bler-ck" aria-hidden="true">${x.on ? ic('check', 'ic-s') : ''}</span><span class="bler-t"><b>${name}</b><span>${sub}</span>${x.descricao ? html`<small class="benefit-desc">${x.descricao}</small>` : ''}${x.ja && !(s.troca && s.origem) ? html`<em>já cadastrado</em>` : ''}</span></button>`;
    return {
      titulo: s.itens.length ? 'Benefícios encontrados' : s.metas.length ? 'Oportunidades encontradas' : 'Próximo nível encontrado',
      corpo: html`<p class="da-intro joined">${s.memoria ? `Do que a IA achou na internet${src ? ` sobre ${asText(src)}` : ''}: confira no app ou no site antes de cadastrar. ` : src ? `De ${asText(src)}. ` : ''}Desmarque o que não quiser.${s.troca && staleBen(s.origem) ? ` Ficam no lugar ${staleBen(s.origem) === 1 ? 'do de agora' : `dos ${staleBen(s.origem)} de agora`}.` : ''}</p>
        ${s.proximo ? html`${s.itens.length || s.metas.length ? html`<div class="lbl bler-sec">Próximo nível da conta</div>` : ''}<div class="bler-list">${item('bler-prox', 0, s.proximo, 'Nível ' + s.proximo.nivel, 'Pede ' + outsideShortBrl(+s.proximo.valor || 0) + ' investidos')}</div>${s.itens.length ? html`<div class="lbl bler-sec">Benefícios</div>` : ''}` : ''}
        ${s.itens.length ? html`<div class="bler-list">${s.itens.map((x, k) => item('bler-marca', k, x, x.nome, subBen(x) + fromRead(x)))}</div>` : ''}
        ${s.metas.length ? html`${s.itens.length ? html`<div class="lbl bler-sec">Oportunidades</div>` : ''}<div class="bler-list">${s.metas.map((x, k) => item('bler-meta', k, x, x.ganha, subGoalRead(x) + fromRead(x)))}</div>` : ''}`,
      // O outro também no que a IA leu, menos no que veio do Novo benefício (fecha os dois) e no achado da busca (um só); com ele, o Voltar (volta
      // para o que foi lido) fica só com a seta, à esquerda, para os dois do mesmo tamanho caberem
      pe: s.form || s.achado
        ? html`<button class="btn" data-a="bler-voltar">${ic('back')}Voltar</button><button class="btn pri" data-a="bler-salvar" ?disabled=${!n}>${ic('plus')}Adicionar${n ? ' ' + n : ''}</button>`
        : html`<button class="btn only-ic" data-a="bler-voltar" aria-label="Voltar" title="Voltar">${ic('back')}</button>${otherButton('bler-outro', undefined, !n)}<button class="btn pri" data-a="bler-salvar" ?disabled=${!n}>${ic('plus')}Adicionar${n ? ' ' + n : ''}</button>`,
    };
  }
  const notice = S.ia && S.ia.pronta === false ? html`<div class="notice-fixed warning">${ic('alert', 'ic-s')}<span>${S.ia.motivo || 'A IA não está pronta.'} Veja em Mais › Configurações › Integrações.</span></div>` : '';
  const thousand = s.foco === 'milhas';  // As milhas (aberto do formulário delas): o print da conta ou a página do programa
  const ph = thousand ? 'Ex.: https://… (a página do programa: níveis, como trocar)' : 'Ex.: https://… (a página dos benefícios do cartão ou do plano)';
  const error = s.erro ? html`<div class="msg-error">${s.erro}</div>` : '';
  const fileButtons = html`<button class="btn is-wide" data-a="bler-arq">${ic('image')}Escolher fotos ou PDF</button><button class="btn is-wide at-bottom" data-a="bler-cam">${ic('scan')}Digitalizar com IA</button>`;
  const foot = html`<button class="btn pri" data-a="bler-ler" ?disabled=${live(!!(!file && !s.texto.trim() && !(sourceOnly && !s.so)))}>${ic('ia', 'ic-s')}Ler com IA</button>`;
  // Aberto pelos quadrinhos de uma janela, só aquilo (como a Nova despesa); a origem vem da janela
  if (s.so === 'texto') return { titulo: 'Colar mensagem', pe: foot,
    corpo: html`${notice}${file ? html`<div class="ai-file">${previousFile(file, 'bler-arq-rm')}</div>` : ''}<div class="form-field"><label for="bler-txt">Mensagem ou endereço da página</label>
        <textarea id="bler-txt" class="inp" data-bler="texto" rows="8" placeholder="${ph}" .value=${valorVivo(s.texto)}></textarea></div>${error}` };
  if (s.so === 'arquivo') return { titulo: 'Escolher fotos ou PDF', pe: foot,
    corpo: html`${notice}<div class="ai-file">${file ? previousFile(file, 'bler-arq-rm') : fileButtons}</div>
      <p class="help-text paste">Dá também para colar a imagem aqui.</p>${error}` };
  return {
    titulo: thousand ? 'Ler milhas com IA' : s.foco === 'metas' ? 'Ler oportunidades com IA' : 'Ler benefícios com IA',
    corpo: html`${notice}${thousand ? '' : sourceChoice(s, 'bler', 'De onde vêm')}
      ${fileField('Fotos ou PDF', file, file ? previousFile(file, 'bler-arq-rm') : fileButtons)}
      <div class="form-field"><label for="bler-txt">Ou cole o texto ou o endereço da página</label>
        <textarea id="bler-txt" class="inp" data-bler="texto" rows="4" placeholder="${ph}" .value=${valorVivo(s.texto)}></textarea></div>
      ${error}`,
    pe: foot,
  };
}
export async function blerPickFile(file) {
  const a = await fileAI(file);
  if (!a || !BLER) return;
  BLER.arquivo = a; BLER.erro = '';
  renderSheet();
}
export function blerPhotos(photos) {
  if (!BLER || !photos.length) return;
  BLER.arquivo = { nome: photos.length > 1 ? 'Fotos da câmera' : 'Foto da câmera', pdf: false, dataUrl: photos[0], paginas: photos, foto: null };
  blerRead();
}
export async function blerRead() {
  const s = BLER;
  if (!s || (!s.arquivo && !s.texto.trim() && !(s.origem && s.foco !== 'milhas'))) return;
  s.erro = ''; s.etapa = 'lendo'; renderSheet();
  try {
    const body = { origem: s.origem, texto: s.texto.trim() };
    if (s.arquivo && (s.arquivo.paginas || []).length > 1) body.anexos = s.arquivo.paginas.map(b64 => ({ b64 }));
    else if (s.arquivo) body.anexo = { b64: s.arquivo.dataUrl };
    if (s.foco === 'milhas') {  // as milhas lidas vão para o formulário, para conferir e salvar
      const f = FBEN;
      const r = await api.readMiles(Object.assign(body, { programa: (f && f.nome) || '', nivel: (f && f.nivel) || '' }));
      if (BLER !== s || FBEN !== f) return;
      const newItem = applyMiles(f, r);
      closeSheet(false, true);
      toast(newItem.length ? 'Lido: ' + newItem.join(', ') + '. Confira e salve.' : 'Nada novo nessa leitura.');
      return;
    }
    const r = await api.benefitsRead(body);
    if (BLER !== s) return;
    if (s.edita) {  // O Editar benefício, embaixo, fica com o que a IA leu (o do mesmo nome, ou o primeiro)
      const f = s.edita, x = benefitRead(r.beneficios || [], f.nome);
      if (FBEN !== f) return;
      if (!x) { s.etapa = 'entrada'; s.erro = 'A IA não achou um benefício nessa leitura.'; renderSheet(); return; }
      const newItem = applyAsset(f, x), src = noAccent(x.nome) === noAccent(f.nome) ? '' : ` de ${x.nome}`;
      closeSheet(false, true);
      toast(newItem.length ? `Lido${src}: ${newItem.join(', ')}. Confira e salve.` : 'Nada novo nessa leitura.');
      return;
    }
    blerResponse(s, r);
  } catch (e) {
    if (BLER !== s) return;
    s.etapa = 'entrada'; s.erro = e.message;
  }
  renderSheet();
}
// o que a IA leu vai para a conferência (também o que o Procurar de todos achou)
export function blerResponse(s, r) {
    s.memoria = !!r.memoria;
    // o próximo nível da conta e quanto pede (vai para Editar banco); já igual, vem desmarcado
    const kc = String(s.origem).startsWith('conta:') && accounts().find(k => k.id === String(s.origem).slice(6));
    s.proximo = r.proximo && kc ? Object.assign({}, r.proximo, { on: !(kc.meta_nivel === r.proximo.nivel && +kc.meta_valor === +r.proximo.valor) }) : null;
    if (s.proximo && !s.proximo.on) s.proximo.ja = true;
    // o que já está cadastrado (mesmo nome, mesma origem) vem desmarcado; Com De onde vêm, o que achou fica no lugar do que ela já tinha (os de
    // antes saem), então vem tudo marcado
    const swap = !!(s.troca && s.origem);
    // Sem De onde vêm, cada um vem com a origem que a IA (ou o nome) achou
    const fromWhere = x => s.origem || x.origem || '';
    s.itens = (r.beneficios || []).map(x => {
      const already = S.d.beneficios.some(b => noAccent(b.nome) === noAccent(x.nome) && (b.origem || '') === fromWhere(x));
      return Object.assign({}, x, { ja: already, on: swap || !already });
    });
    // as oportunidades (o que ganha a mais cumprindo uma condição): a mesma condição já cadastrada vem desmarcada
    // um plano que não custa mais que o de agora não é oportunidade (a IA às vezes traz os mais baratos da página)
    s.metas = (r.oportunidades || []).filter(x => !(x.tipo === 'plano' && fromWhere(x).startsWith('fixo:') && goalProgress(Object.assign({}, x, { origem: fromWhere(x) })).ja)).map(x => {
      const already = S.d.metas.some(m => m.tipo === x.tipo && +m.valor === +x.valor && (m.origem || '') === fromWhere(x));
      return Object.assign({}, x, { ja: already, on: swap || !already });
    });
    s.etapa = 'revisao';
}
// No Editar benefício, o lido do mesmo nome (ou um nome dentro do outro); senão o primeiro
function benefitRead(items, name) {
  const n = noAccent(name), same = x => noAccent(x.nome) === n, inside = x => { const m = noAccent(x.nome); return !!n && !!m && (m.includes(n) || n.includes(m)); };
  return items.find(same) || items.find(inside) || items[0] || null;
}
// o que a IA leu entra no benefício aberto: o tipo, o total, a moeda e o renova quando ela achou o número (uma vantagem lida
// não apaga o total de antes); a condição, o que é, o site e de onde vem só onde estavam vazios. Um saldo que não renova
// conta o que resta a partir de hoje (o valor lido é o de agora). Devolve o que mudou, em palavras
function applyAsset(f, x) {
  const newItem = [], empty = k => !String(f[k] || '').trim();
  if (x.tipo !== 'vantagem' && +x.total > 0) {
    if (f.tipo !== x.tipo) { f.tipo = x.tipo; newItem.push('tipo'); }
    if (moneyNum(f.total) !== +x.total) { f.total = +x.total; newItem.push(x.tipo === 'saldo' ? 'valor' : 'quantos'); }
    if (x.tipo === 'saldo' && x.moeda && (f.moeda || 'BRL') !== x.moeda) { f.moeda = x.moeda; newItem.push('moeda'); }
    if (x.renova && f.renova !== x.renova) { f.renova = x.renova; newItem.push('renova'); }
    if (f.tipo === 'saldo' && f.renova === 'nunca' && newItem.includes('valor') && f.desde !== iso(today())) { f.desde = iso(today()); newItem.push('desde hoje'); }
  }
  if (x.obs && empty('obs')) { f.obs = String(x.obs).slice(0, TEXT); newItem.push('observação'); }
  if (/^\d{4}-\d{2}-\d{2}$/.test(x.validade || '') && empty('validade')) { f.validade = x.validade; newItem.push('vale até'); }
  if (x.descricao && empty('descricao')) { f.descricao = String(x.descricao).slice(0, TEXT); newItem.push('o que é'); }
  if (/^https:\/\/\S+$/.test(x.url || '') && empty('url')) { f.url = String(x.url).slice(0, 300); newItem.push('site'); }
  if (x.origem && empty('origem')) { f.origem = x.origem; newItem.push('de onde vem'); }
  const rc = readCards(x, f.origem);
  if (rc.length && !(Array.isArray(f.cartoes) && f.cartoes.length) && String(f.origem || '').startsWith('conta:')) { f.cartoes = rc; newItem.push('cartões'); }
  return newItem;
}
// o que a IA leu das milhas entra no formulário (o print traz saldo, nível, qualificáveis e o que vence; a página traz o
// próximo nível, as vantagens, a tabela de resgate e como trocar); devolve o que mudou, em palavras
function applyMiles(f, r) {
  const newItem = [];
  if (r.programa && !String(f.nome || '').trim()) f.nome = r.programa;
  if (+r.saldo > 0) { f.saldo = Math.round(+r.saldo); newItem.push('saldo'); }
  if (r.nivel) { f.nivel = r.nivel; newItem.push('nível'); }
  if (r.proximo && r.proximo.nivel) { f.prox_nivel = r.proximo.nivel; f.prox_pede = Math.round(+r.proximo.pede || 0); f.prox_unidade = r.proximo.unidade === 'trechos' ? 'trechos' : 'milhas'; newItem.push('próximo nível'); }
  if (+r.qualificaveis > 0) { f.prox_tem = Math.round(+r.qualificaveis); if (!newItem.includes('próximo nível')) newItem.push('qualificáveis'); }
  if ((r.vencem || []).length) {
    const l = r.vencem.toSorted((a, c) => String(a.data).localeCompare(String(c.data)));
    f.venc_qtd = l[0].qtd; f.venc_data = l[0].data; f.vencem_mais = l.slice(1); newItem.push('o que vence');
  }
  if ((r.vantagens || []).length) { f.vantagens = r.vantagens; newItem.push(plural(r.vantagens.length, 'vantagem', 'vantagens')); }
  if ((r.resgates || []).length) { f.resgates = r.resgates; newItem.push(plural(r.resgates.length, 'troca', 'trocas')); }
  if ((r.como || []).length) { f.como = r.como; newItem.push('como trocar'); }
  if (r.url && !f.url) f.url = r.url;
  return newItem;
}
// De onde vem o que foi lido sem De onde vêm ("· de Banco Azul · Ana"); com a origem escolhida, nada (está no alto)
function fromRead(x) {
  if (BLER && BLER.origem || !x.origem) return '';
  const o = benefitSource({ origem: x.origem });
  return ' · de ' + (o.ativa ? o.nome : x.de || o.nome);
}
// a oportunidade lida, em palavras: Investindo R$ 50 mil; Gastando R$ 3 mil por mês; Plano 2 TB por R$ 34,99 por mês
function subGoalRead(x) {
  const by = x.periodo === 'ano' ? ' por ano' : ' por mês';
  if (x.tipo === 'investido') return 'Investindo ' + outsideShortBrl(+x.valor || 0);
  if (x.tipo === 'gasto') return 'Gastando ' + outsideShortBrl(+x.valor || 0) + by + ' ' + onCards(x.cartoes);
  return (x.plano ? 'Plano ' + x.plano + ' por ' : 'Outro plano por ') + outsideBrl(+x.valor || 0) + by;
}
// Os benefícios e as oportunidades que uma conta ou um fixo já tem (as milhas ficam: são um programa à parte); o Identificar benefícios troca todos
// pelos que achou agora
const staleBen = origin => origin ? (S.d.beneficios || []).filter(b => b.origem === origin && b.tipo !== 'milhas').length + (S.d.metas || []).filter(m => m.origem === origin).length : 0;
export function saveAndReadBenefits(isOther) {
  const s = BLER, hj = iso(today()), swap = !!(s.troca && s.origem), other = !!isOther && !s.form && !s.achado;
  // um benefício com o mesmo nome continua com os usos e o desde de antes
  const before = swap ? new Map((S.d.beneficios || []).filter(b => b.origem === s.origem && b.tipo !== 'milhas').map(b => [noAccent(b.nome), b])) : new Map();
  const newOnes = s.itens.filter(x => x.on).map(x => {
    const v = before.get(noAccent(x.nome));
    const b = { id: v ? v.id : 'bn-' + uid(), nome: String(x.nome).slice(0, NAME), origem: s.origem || x.origem || '', tipo: x.tipo, renova: x.tipo === 'vantagem' ? 'nunca' : x.renova, desde: (v && v.desde) || hj, usos: v && Array.isArray(v.usos) ? v.usos : [] };
    if (x.tipo !== 'vantagem') b.total = +x.total || 0;
    if (x.tipo === 'saldo') b.moeda = x.moeda === 'USD' ? 'USD' : 'BRL';
    if (/^\d{4}-\d{2}-\d{2}$/.test(x.validade || '')) b.validade = x.validade;
    if (x.obs) b.obs = String(x.obs).slice(0, TEXT);
    if (x.descricao) b.descricao = String(x.descricao).slice(0, TEXT);  // O que é e o site
    if (/^https:\/\/\S+$/.test(x.url || '')) b.url = String(x.url).slice(0, 300);
    const qc = String(b.origem).startsWith('conta:') ? readCards(x, b.origem) : [];
    if (qc.length) b.cartoes = qc;
    if (v && v.garantia_meses) b.garantia_meses = v.garantia_meses;  // O tempo que a pessoa escolheu fica
    return b;
  });
  const goals = s.metas.filter(x => x.on).map(x => {
    const m = { id: 'mt-' + uid(), tipo: x.tipo, origem: s.origem || x.origem || '', valor: +x.valor || 0, ganha: String(x.ganha).slice(0, NAME) };
    if (x.tipo !== 'investido') m.periodo = x.periodo === 'ano' ? 'ano' : 'mes';
    if (x.tipo === 'plano' && x.plano) m.plano = String(x.plano).slice(0, NAME);
    if (x.trecho) m.trecho = String(x.trecho).slice(0, 160);
    return m;
  });
  const nxt = s.proximo && s.proximo.on && String(s.origem).startsWith('conta:') ? { id: String(s.origem).slice(6), nivel: String(s.proximo.nivel).slice(0, NAME), valor: +s.proximo.valor || 0 } : null;
  if (!newOnes.length && !goals.length && !nxt) return;
  const nb = newOnes.length, nm = goals.length, theyLeft = swap && (nb || nm) ? staleBen(s.origem) : 0;
  let ok = !nm ? (nb === 1 ? 'Benefício cadastrado' : `${nb} benefícios cadastrados`) : !nb ? (nm === 1 ? 'Oportunidade cadastrada' : `${nm} oportunidades cadastradas`)
    : `${plural(nb, 'benefício', 'benefícios')} e ${plural(nm, 'oportunidade', 'oportunidades')} cadastrados`;
  if (theyLeft) ok += `, no lugar ${theyLeft === 1 ? 'do de antes' : `dos ${theyLeft} de antes`}`;
  if (nxt) ok = nb || nm ? `${ok}; próximo nível: ${nxt.nivel}` : `Próximo nível: ${nxt.nivel}`;
  const levelIn = c => { if (c) { c.meta_nivel = nxt.nivel; c.meta_valor = nxt.valor; } };
  persist(d => {
    // Com De onde vêm (e algo a cadastrar), os de antes daquela conta ou daquele fixo saem
    if (swap && (nb || nm)) {
      d.beneficios = d.beneficios.filter(b => !(b.origem === s.origem && b.tipo !== 'milhas'));
      d.metas = d.metas.filter(m => m.origem !== s.origem);
    }
    d.beneficios.push(...newOnes); d.metas.push(...goals);
    if (nxt) for (const b of d.bancos) levelIn((b.contas || []).find(c => c.id === nxt.id));
  }, other ? ADDED : ok).then(r => {
    if (!r) return;
    if (nxt && FB && FB.contas) levelIn(FB.contas.find(c => c.id === nxt.id));  // Editar banco, aberto embaixo, já com ele
    if (other && BLER === s) {
      // a leitura de novo, limpa, com o mesmo De onde vêm e o mesmo foco (benefícios, oportunidades ou milhas)
      BLER = { etapa: 'entrada', origem: s.origem, texto: '', arquivo: null, itens: [], metas: [], erro: '', foco: s.foco, troca: false, so: s.so, form: false };
      return afterTheOther('#bler-txt');
    }
    if (s.achado) api.benefitsRemoveFind(s.achado).then(batchArrived).catch(() => {});  // Conferido, sai da lista
    closeSheet(false, !s.form);  // Lido pelos quadrinhos do Novo benefício (ou da Nova oportunidade): fecha os dois
  });
}
