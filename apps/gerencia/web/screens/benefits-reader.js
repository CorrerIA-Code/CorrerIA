/* Ler benefícios com IA. */
import { abrirCamera } from "../components/camera.js";
import { ic } from "../components/date-field.js";
import { escolherArquivo, semAcento } from "../components/photos.js";
import { iaOn } from "../components/search.js";
import { FOLHA, abrirFolha, fecharFolha, pintarFolha } from "../components/sheet.js";
import { $, DEMO } from "../core/constants.js";
import { api, persistir } from "../core/save.js";
import { S } from "../core/state.js";
import { contas, porTempo } from "../helpers/cash-math.js";
import { brlFora, hoje, iso, numDinheiro, plural, uid } from "../helpers/format.js";
import { emTexto, html, live, pedacos, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { arquivoIA, campoArq, prevArquivo } from "./ai-reader.js";
import { FB, brlCurtoFora } from "./bank-form.js";
import { loteChegou } from "./benefit-cards.js";
import { ADICIONADO, FBEN, botaoOutro, depoisDoOutro, escolhaOrigem } from "./benefit-form.js";
import { noCartoes, origemBeneficio, progressoMeta, qtdBen, renovaTxt } from "./benefits.js";
import { FMETA } from "./goals.js";

/* --------- Ler benefícios com IA: um print, uma foto, um PDF, o texto ou o endereço da página oficial do plano ou do
   cartão (benefit_reading.py no servidor). A IA lista; da página e do texto, só fica o que está escrito lá. A pessoa confere
   e cadastra os escolhidos (depois dá para mudar cada um no formulário). */
export let BLER = null;
// origem: já com De onde vêm escolhido (o Identificar benefícios de uma conta, em Editar banco, abre por cima dele) foco 'metas': aberto das
// Oportunidades; a leitura é a mesma (acha os dois), só o título muda troca: o Identificar benefícios (de uma conta ou de um fixo) troca os que ela
// tinha pelos que achou agora so: aberto pelos quadrinhos de uma janela (o Novo benefício, as milhas, a Nova oportunidade), só aquilo: texto (Colar
// mensagem) ou arquivo (as fotos ou o PDF); o que se cadastra fecha também a janela de baixo
export function abrirLerBeneficios(origem = '', sobre = false, foco = '', troca = false, so = '') {
  BLER = { etapa: 'entrada', origem, texto: '', arquivo: null, itens: [], metas: [], erro: '', foco, troca, so, form: !!so };
  if (!S.ia && !DEMO) api.iaStatus().then(s => { S.ia = s; if (BLER && FOLHA) pintarFolha(); }).catch(() => {});
  abrirFolha(montarLerBeneficios, () => { BLER = null; }, sobre);
  if (so === 'texto') setTimeout(() => { const t = $('#bler-txt'); if (t) t.focus(); }, 80);
}
// Os quadrinhos do Novo benefício, das milhas e da Nova oportunidade: a leitura abre por cima da janela, só com o que foi escolhido (como a Nova
// despesa), com a origem que a janela já tem; colado ou arrastado (arquivo), já com ele
export function benDe(ini, modo, arquivo) {
  const foco = modo === 'ben' ? '' : modo, form = modo === 'metas' ? FMETA : FBEN;
  const origem = modo === 'milhas' ? '' : (form && form.origem) || '';
  // No Editar benefício, a leitura preenche o benefício aberto em vez de cadastrar outro
  const edita = modo === 'ben' && form && form.id ? form : null;
  const abrir = so => { abrirLerBeneficios(origem, true, foco, false, so); if (edita && BLER) BLER.edita = edita; };
  if (arquivo) { abrir('arquivo'); blerPegarArquivo(arquivo); return; }
  if (ini === 'arquivo') { escolherArquivo('image/*,application/pdf').then(f => { if (!f || !FOLHA) return; abrir('arquivo'); blerPegarArquivo(f); }); return; }
  if (ini === 'camera') { abrirCamera(fotos => { abrir('arquivo'); blerFotos(fotos); }); return; }
  abrir('texto');
}
// Identificar benefícios de uma conta (em Editar banco) ou de um fixo, como uma assinatura (no fixo): a IA lê o print, o PDF ou a página do cartão
// ou do plano, já com ele em De onde vêm; com quantos ele já tem. Só com a IA ligada. A categoria Assinaturas (a c-assinaturas, ou uma com esse
// nome) é o que diz que o fixo é uma assinatura
export const ehAssinatura = cat => cat === 'c-assinaturas' || semAcento((S.d.categorias.find(c => c.id === cat) || {}).nome) === 'assinaturas';
export function botaoBen(origem, identificar = true) {
  if (!iaOn()) return '';
  const n = (S.d.beneficios || []).filter(b => b.origem === origem).length;
  // Os cadastrados abrem ali mesmo, por cima (Ver os N benefícios)
  return pedacos([identificar ? html`<button type="button" class="btn out larga bc-ben" data-a="ben-identificar" data-v="${origem}">${ic('ia', 'ic-s')}Identificar benefícios</button>` : '', n ? html`<button type="button" class="btn out larga bc-ben-n" data-a="ben-ver" data-v="${origem}">${ic('gift', 'ic-s')}${n === 1 ? 'Ver o benefício' : `Ver os ${n} benefícios`}</button>` : '']);
}
// em Editar banco, só nas contas já salvas
export const botaoBenConta = c => c.id && contas().some(k => k.id === c.id) ? botaoBen('conta:' + c.id) : '';
const subBen = x => [x.tipo === 'vantagem' ? 'Vantagem' : `${qtdBen(x, +x.total || 0)} ${porTempo(renovaTxt(x))}`.trim(), x.obs || ''].filter(Boolean).join(' · ');
export function montarLerBeneficios() {
  const s = BLER, arq = s.arquivo;
  // Sem print, texto nem página, só a conta ou o fixo de De onde vêm: a IA usa o que sabe dele (o banco e o nível)
  const soOrigem = !arq && !s.texto.trim() && !!s.origem && s.foco !== 'milhas';
  if (s.etapa === 'lendo') return { titulo: 'Lendo com IA', corpo: html`<div class="ia-lendo"><span class="giro"></span><p>${soOrigem ? `Procurando os benefícios de ${emTexto(origemBeneficio({ origem: s.origem }).nome)}` : `Lendo ${arq ? (arq.pdf ? 'o PDF' : 'a imagem') : /^\S+\.\S+$/.test(s.texto.trim()) ? 'a página' : 'o texto'}`} com a IA do Home Assistant…<br>Pode levar até um minuto.</p></div>` };
  if (s.etapa === 'revisao') {
    const n = s.itens.filter(x => x.on).length + s.metas.filter(x => x.on).length + (s.proximo && s.proximo.on ? 1 : 0), de = s.origem ? origemBeneficio({ origem: s.origem }).nome : '';
    const item = (acao, k, x, nome, sub) => html`<button type="button" class="bler-it${x.on ? ' on' : ''}" role="checkbox" aria-checked="${x.on}" data-a="${acao}" data-v="${k}">
          <span class="bler-ck" aria-hidden="true">${x.on ? ic('check', 'ic-s') : ''}</span><span class="bler-t"><b>${nome}</b><span>${sub}</span>${x.descricao ? html`<small class="ben-desc">${x.descricao}</small>` : ''}${x.ja && !(s.troca && s.origem) ? html`<em>já cadastrado</em>` : ''}</span></button>`;
    return {
      titulo: s.itens.length ? 'Benefícios encontrados' : s.metas.length ? 'Oportunidades encontradas' : 'Próximo nível encontrado',
      corpo: html`<p class="da-intro junta">${s.memoria ? `Do que a IA achou na internet${de ? ` sobre ${emTexto(de)}` : ''}: confira no app ou no site antes de cadastrar. ` : de ? `De ${emTexto(de)}. ` : ''}Desmarque o que não quiser.${s.troca && velhosBen(s.origem) ? ` Ficam no lugar ${velhosBen(s.origem) === 1 ? 'do de agora' : `dos ${velhosBen(s.origem)} de agora`}.` : ''}</p>
        ${s.proximo ? html`${s.itens.length || s.metas.length ? html`<div class="lbl bler-sec">Próximo nível da conta</div>` : ''}<div class="bler-lista">${item('bler-prox', 0, s.proximo, 'Nível ' + s.proximo.nivel, 'Pede ' + brlCurtoFora(+s.proximo.valor || 0) + ' investidos')}</div>${s.itens.length ? html`<div class="lbl bler-sec">Benefícios</div>` : ''}` : ''}
        ${s.itens.length ? html`<div class="bler-lista">${s.itens.map((x, k) => item('bler-marca', k, x, x.nome, subBen(x) + deLido(x)))}</div>` : ''}
        ${s.metas.length ? html`${s.itens.length ? html`<div class="lbl bler-sec">Oportunidades</div>` : ''}<div class="bler-lista">${s.metas.map((x, k) => item('bler-meta', k, x, x.ganha, subMetaLida(x) + deLido(x)))}</div>` : ''}`,
      // O outro também no que a IA leu, menos no que veio do Novo benefício (fecha os dois) e no achado da busca (um só); com ele, o Voltar (volta
      // para o que foi lido) fica só com a seta, à esquerda, para os dois do mesmo tamanho caberem
      pe: s.form || s.achado
        ? html`<button class="btn" data-a="bler-voltar">${ic('back')}Voltar</button><button class="btn pri" data-a="bler-salvar" ?disabled=${!n}>${ic('plus')}Adicionar${n ? ' ' + n : ''}</button>`
        : html`<button class="btn so-ic" data-a="bler-voltar" aria-label="Voltar" title="Voltar">${ic('back')}</button>${botaoOutro('bler-outro', undefined, !n)}<button class="btn pri" data-a="bler-salvar" ?disabled=${!n}>${ic('plus')}Adicionar${n ? ' ' + n : ''}</button>`,
    };
  }
  const aviso = S.ia && S.ia.pronta === false ? html`<div class="aviso-fixo alerta">${ic('alert', 'ic-s')}<span>${S.ia.motivo || 'A IA não está pronta.'} Veja em Mais › Configurações › Integrações.</span></div>` : '';
  const mil = s.foco === 'milhas';  // As milhas (aberto do formulário delas): o print da conta ou a página do programa
  const ph = mil ? 'Ex.: https://… (a página do programa: níveis, como trocar)' : 'Ex.: https://… (a página dos benefícios do cartão ou do plano)';
  const erro = s.erro ? html`<div class="msg-erro">${s.erro}</div>` : '';
  const botoesArq = html`<button class="btn larga" data-a="bler-arq">${ic('image')}Escolher fotos ou PDF</button><button class="btn larga em-baixo" data-a="bler-cam">${ic('scan')}Digitalizar com IA</button>`;
  const pe = html`<button class="btn pri" data-a="bler-ler" ?disabled=${live(!!(!arq && !s.texto.trim() && !(soOrigem && !s.so)))}>${ic('ia', 'ic-s')}Ler com IA</button>`;
  // Aberto pelos quadrinhos de uma janela, só aquilo (como a Nova despesa); a origem vem da janela
  if (s.so === 'texto') return { titulo: 'Colar mensagem', pe,
    corpo: html`${aviso}${arq ? html`<div class="ia-arq">${prevArquivo(arq, 'bler-arq-rm')}</div>` : ''}<div class="campo"><label for="bler-txt">Mensagem ou endereço da página</label>
        <textarea id="bler-txt" class="inp" data-bler="texto" rows="8" placeholder="${ph}" .value=${valorVivo(s.texto)}></textarea></div>${erro}` };
  if (s.so === 'arquivo') return { titulo: 'Escolher fotos ou PDF', pe,
    corpo: html`${aviso}<div class="ia-arq">${arq ? prevArquivo(arq, 'bler-arq-rm') : botoesArq}</div>
      <p class="ajuda colar">Dá também para colar a imagem aqui.</p>${erro}` };
  return {
    titulo: mil ? 'Ler milhas com IA' : s.foco === 'metas' ? 'Ler oportunidades com IA' : 'Ler benefícios com IA',
    corpo: html`${aviso}${mil ? '' : escolhaOrigem(s, 'bler', 'De onde vêm')}
      ${campoArq('Fotos ou PDF', arq, arq ? prevArquivo(arq, 'bler-arq-rm') : botoesArq)}
      <div class="campo"><label for="bler-txt">Ou cole o texto ou o endereço da página</label>
        <textarea id="bler-txt" class="inp" data-bler="texto" rows="4" placeholder="${ph}" .value=${valorVivo(s.texto)}></textarea></div>
      ${erro}`,
    pe,
  };
}
export async function blerPegarArquivo(file) {
  const a = await arquivoIA(file);
  if (!a || !BLER) return;
  BLER.arquivo = a; BLER.erro = '';
  pintarFolha();
}
export function blerFotos(fotos) {
  if (!BLER || !fotos.length) return;
  BLER.arquivo = { nome: fotos.length > 1 ? 'Fotos da câmera' : 'Foto da câmera', pdf: false, dataUrl: fotos[0], paginas: fotos, foto: null };
  blerLer();
}
export async function blerLer() {
  const s = BLER;
  if (!s || (!s.arquivo && !s.texto.trim() && !(s.origem && s.foco !== 'milhas'))) return;
  s.erro = ''; s.etapa = 'lendo'; pintarFolha();
  try {
    const corpo = { origem: s.origem, texto: s.texto.trim() };
    if (s.arquivo && (s.arquivo.paginas || []).length > 1) corpo.anexos = s.arquivo.paginas.map(b64 => ({ b64 }));
    else if (s.arquivo) corpo.anexo = { b64: s.arquivo.dataUrl };
    if (s.foco === 'milhas') {  // as milhas lidas vão para o formulário, para conferir e salvar
      const f = FBEN;
      const r = await api.milhasLer(Object.assign(corpo, { programa: (f && f.nome) || '', nivel: (f && f.nivel) || '' }));
      if (BLER !== s || FBEN !== f) return;
      const novo = aplicarMilhas(f, r);
      fecharFolha(false, true);
      toast(novo.length ? 'Lido: ' + novo.join(', ') + '. Confira e salve.' : 'Nada novo nessa leitura.');
      return;
    }
    const r = await api.beneficiosLer(corpo);
    if (BLER !== s) return;
    if (s.edita) {  // O Editar benefício, embaixo, fica com o que a IA leu (o do mesmo nome, ou o primeiro)
      const f = s.edita, x = lidoDoBen(r.beneficios || [], f.nome);
      if (FBEN !== f) return;
      if (!x) { s.etapa = 'entrada'; s.erro = 'A IA não achou um benefício nessa leitura.'; pintarFolha(); return; }
      const novo = aplicarBen(f, x), de = semAcento(x.nome) === semAcento(f.nome) ? '' : ` de ${x.nome}`;
      fecharFolha(false, true);
      toast(novo.length ? `Lido${de}: ${novo.join(', ')}. Confira e salve.` : 'Nada novo nessa leitura.');
      return;
    }
    blerResposta(s, r);
  } catch (e) {
    if (BLER !== s) return;
    s.etapa = 'entrada'; s.erro = e.message;
  }
  pintarFolha();
}
// o que a IA leu vai para a conferência (também o que o Procurar de todos achou)
export function blerResposta(s, r) {
    s.memoria = !!r.memoria;
    // o próximo nível da conta e quanto pede (vai para Editar banco); já igual, vem desmarcado
    const kc = String(s.origem).startsWith('conta:') && contas().find(k => k.id === String(s.origem).slice(6));
    s.proximo = r.proximo && kc ? Object.assign({}, r.proximo, { on: !(kc.meta_nivel === r.proximo.nivel && +kc.meta_valor === +r.proximo.valor) }) : null;
    if (s.proximo && !s.proximo.on) s.proximo.ja = true;
    // o que já está cadastrado (mesmo nome, mesma origem) vem desmarcado; Com De onde vêm, o que achou fica no lugar do que ela já tinha (os de
    // antes saem), então vem tudo marcado
    const troca = !!(s.troca && s.origem);
    // Sem De onde vêm, cada um vem com a origem que a IA (ou o nome) achou
    const deOnde = x => s.origem || x.origem || '';
    s.itens = (r.beneficios || []).map(x => {
      const ja = S.d.beneficios.some(b => semAcento(b.nome) === semAcento(x.nome) && (b.origem || '') === deOnde(x));
      return Object.assign({}, x, { ja, on: troca || !ja });
    });
    // as oportunidades (o que ganha a mais cumprindo uma condição): a mesma condição já cadastrada vem desmarcada
    // um plano que não custa mais que o de agora não é oportunidade (a IA às vezes traz os mais baratos da página)
    s.metas = (r.oportunidades || []).filter(x => !(x.tipo === 'plano' && deOnde(x).startsWith('fixo:') && progressoMeta(Object.assign({}, x, { origem: deOnde(x) })).ja)).map(x => {
      const ja = S.d.metas.some(m => m.tipo === x.tipo && +m.valor === +x.valor && (m.origem || '') === deOnde(x));
      return Object.assign({}, x, { ja, on: troca || !ja });
    });
    s.etapa = 'revisao';
}
// No Editar benefício, o lido do mesmo nome (ou um nome dentro do outro); senão o primeiro
function lidoDoBen(itens, nome) {
  const n = semAcento(nome), mesmo = x => semAcento(x.nome) === n, dentro = x => { const m = semAcento(x.nome); return !!n && !!m && (m.includes(n) || n.includes(m)); };
  return itens.find(mesmo) || itens.find(dentro) || itens[0] || null;
}
// o que a IA leu entra no benefício aberto: o tipo, o total, a moeda e o renova quando ela achou o número (uma vantagem lida
// não apaga o total de antes); a condição, o que é, o site e de onde vem só onde estavam vazios. Um saldo que não renova
// conta o que resta a partir de hoje (o valor lido é o de agora). Devolve o que mudou, em palavras
function aplicarBen(f, x) {
  const novo = [], vazio = k => !String(f[k] || '').trim();
  if (x.tipo !== 'vantagem' && +x.total > 0) {
    if (f.tipo !== x.tipo) { f.tipo = x.tipo; novo.push('tipo'); }
    if (numDinheiro(f.total) !== +x.total) { f.total = +x.total; novo.push(x.tipo === 'saldo' ? 'valor' : 'quantos'); }
    if (x.tipo === 'saldo' && x.moeda && (f.moeda || 'BRL') !== x.moeda) { f.moeda = x.moeda; novo.push('moeda'); }
    if (x.renova && f.renova !== x.renova) { f.renova = x.renova; novo.push('renova'); }
    if (f.tipo === 'saldo' && f.renova === 'nunca' && novo.includes('valor') && f.desde !== iso(hoje())) { f.desde = iso(hoje()); novo.push('desde hoje'); }
  }
  if (x.obs && vazio('obs')) { f.obs = String(x.obs).slice(0, 80); novo.push('observação'); }
  if (x.descricao && vazio('descricao')) { f.descricao = String(x.descricao).slice(0, 200); novo.push('o que é'); }
  if (/^https:\/\/\S+$/.test(x.url || '') && vazio('url')) { f.url = String(x.url).slice(0, 300); novo.push('site'); }
  if (x.origem && vazio('origem')) { f.origem = x.origem; novo.push('de onde vem'); }
  return novo;
}
// o que a IA leu das milhas entra no formulário (o print traz saldo, nível, qualificáveis e o que vence; a página traz o
// próximo nível, as vantagens, a tabela de resgate e como trocar); devolve o que mudou, em palavras
function aplicarMilhas(f, r) {
  const novo = [];
  if (r.programa && !String(f.nome || '').trim()) f.nome = r.programa;
  if (+r.saldo > 0) { f.saldo = Math.round(+r.saldo); novo.push('saldo'); }
  if (r.nivel) { f.nivel = r.nivel; novo.push('nível'); }
  if (r.proximo && r.proximo.nivel) { f.prox_nivel = r.proximo.nivel; f.prox_pede = Math.round(+r.proximo.pede || 0); f.prox_unidade = r.proximo.unidade === 'trechos' ? 'trechos' : 'milhas'; novo.push('próximo nível'); }
  if (+r.qualificaveis > 0) { f.prox_tem = Math.round(+r.qualificaveis); if (!novo.includes('próximo nível')) novo.push('qualificáveis'); }
  if ((r.vencem || []).length) {
    const l = r.vencem.toSorted((a, c) => String(a.data).localeCompare(String(c.data)));
    f.venc_qtd = l[0].qtd; f.venc_data = l[0].data; f.vencem_mais = l.slice(1); novo.push('o que vence');
  }
  if ((r.vantagens || []).length) { f.vantagens = r.vantagens; novo.push(plural(r.vantagens.length, 'vantagem', 'vantagens')); }
  if ((r.resgates || []).length) { f.resgates = r.resgates; novo.push(plural(r.resgates.length, 'troca', 'trocas')); }
  if ((r.como || []).length) { f.como = r.como; novo.push('como trocar'); }
  if (r.url && !f.url) f.url = r.url;
  return novo;
}
// De onde vem o que foi lido sem De onde vêm ("· de Banco Azul · Ana"); com a origem escolhida, nada (está no alto)
function deLido(x) {
  if (BLER && BLER.origem || !x.origem) return '';
  const o = origemBeneficio({ origem: x.origem });
  return ' · de ' + (o.ativa ? o.nome : x.de || o.nome);
}
// a oportunidade lida, em palavras: Investindo R$ 50 mil; Gastando R$ 3 mil por mês; Plano 2 TB por R$ 34,99 por mês
function subMetaLida(x) {
  const por = x.periodo === 'ano' ? ' por ano' : ' por mês';
  if (x.tipo === 'investido') return 'Investindo ' + brlCurtoFora(+x.valor || 0);
  if (x.tipo === 'gasto') return 'Gastando ' + brlCurtoFora(+x.valor || 0) + por + ' ' + noCartoes(x.cartoes);
  return (x.plano ? 'Plano ' + x.plano + ' por ' : 'Outro plano por ') + brlFora(+x.valor || 0) + por;
}
// Os benefícios e as oportunidades que uma conta ou um fixo já tem (as milhas ficam: são um programa à parte); o Identificar benefícios troca todos
// pelos que achou agora
const velhosBen = origem => origem ? (S.d.beneficios || []).filter(b => b.origem === origem && b.tipo !== 'milhas').length + (S.d.metas || []).filter(m => m.origem === origem).length : 0;
export function salvarLerBeneficios(eOutro) {
  const s = BLER, hj = iso(hoje()), troca = !!(s.troca && s.origem), outro = !!eOutro && !s.form && !s.achado;
  // um benefício com o mesmo nome continua com os usos e o desde de antes
  const antes = troca ? new Map((S.d.beneficios || []).filter(b => b.origem === s.origem && b.tipo !== 'milhas').map(b => [semAcento(b.nome), b])) : new Map();
  const novos = s.itens.filter(x => x.on).map(x => {
    const v = antes.get(semAcento(x.nome));
    const b = { id: v ? v.id : 'bn-' + uid(), nome: String(x.nome).slice(0, 60), origem: s.origem || x.origem || '', tipo: x.tipo, renova: x.tipo === 'vantagem' ? 'nunca' : x.renova, desde: (v && v.desde) || hj, usos: v && Array.isArray(v.usos) ? v.usos : [] };
    if (x.tipo !== 'vantagem') b.total = +x.total || 0;
    if (x.tipo === 'saldo') b.moeda = x.moeda === 'USD' ? 'USD' : 'BRL';
    if (x.obs) b.obs = String(x.obs).slice(0, 80);
    if (x.descricao) b.descricao = String(x.descricao).slice(0, 200);  // O que é e o site
    if (/^https:\/\/\S+$/.test(x.url || '')) b.url = String(x.url).slice(0, 300);
    if (v && v.garantia_meses) b.garantia_meses = v.garantia_meses;  // O tempo que a pessoa escolheu fica
    return b;
  });
  const metas = s.metas.filter(x => x.on).map(x => {
    const m = { id: 'mt-' + uid(), tipo: x.tipo, origem: s.origem || x.origem || '', valor: +x.valor || 0, ganha: String(x.ganha).slice(0, 60) };
    if (x.tipo !== 'investido') m.periodo = x.periodo === 'ano' ? 'ano' : 'mes';
    if (x.tipo === 'plano' && x.plano) m.plano = String(x.plano).slice(0, 40);
    if (x.trecho) m.trecho = String(x.trecho).slice(0, 160);
    return m;
  });
  const prox = s.proximo && s.proximo.on && String(s.origem).startsWith('conta:') ? { id: String(s.origem).slice(6), nivel: String(s.proximo.nivel).slice(0, 30), valor: +s.proximo.valor || 0 } : null;
  if (!novos.length && !metas.length && !prox) return;
  const nb = novos.length, nm = metas.length, sairam = troca && (nb || nm) ? velhosBen(s.origem) : 0;
  let ok = !nm ? (nb === 1 ? 'Benefício cadastrado' : `${nb} benefícios cadastrados`) : !nb ? (nm === 1 ? 'Oportunidade cadastrada' : `${nm} oportunidades cadastradas`)
    : `${plural(nb, 'benefício', 'benefícios')} e ${plural(nm, 'oportunidade', 'oportunidades')} cadastrados`;
  if (sairam) ok += `, no lugar ${sairam === 1 ? 'do de antes' : `dos ${sairam} de antes`}`;
  if (prox) ok = nb || nm ? `${ok}; próximo nível: ${prox.nivel}` : `Próximo nível: ${prox.nivel}`;
  const nivelNa = c => { if (c) { c.meta_nivel = prox.nivel; c.meta_valor = prox.valor; } };
  persistir(d => {
    // Com De onde vêm (e algo a cadastrar), os de antes daquela conta ou daquele fixo saem
    if (troca && (nb || nm)) {
      d.beneficios = d.beneficios.filter(b => !(b.origem === s.origem && b.tipo !== 'milhas'));
      d.metas = d.metas.filter(m => m.origem !== s.origem);
    }
    d.beneficios.push(...novos); d.metas.push(...metas);
    if (prox) for (const b of d.bancos) nivelNa((b.contas || []).find(c => c.id === prox.id));
  }, outro ? ADICIONADO : ok).then(r => {
    if (!r) return;
    if (prox && FB && FB.contas) nivelNa(FB.contas.find(c => c.id === prox.id));  // Editar banco, aberto embaixo, já com ele
    if (outro && BLER === s) {
      // a leitura de novo, limpa, com o mesmo De onde vêm e o mesmo foco (benefícios, oportunidades ou milhas)
      BLER = { etapa: 'entrada', origem: s.origem, texto: '', arquivo: null, itens: [], metas: [], erro: '', foco: s.foco, troca: false, so: s.so, form: false };
      return depoisDoOutro('#bler-txt');
    }
    if (s.achado) api.beneficiosAchadoTirar(s.achado).then(loteChegou).catch(() => {});  // Conferido, sai da lista
    fecharFolha(false, !s.form);  // Lido pelos quadrinhos do Novo benefício (ou da Nova oportunidade): fecha os dois
  });
}
