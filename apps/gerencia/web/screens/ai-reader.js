/* Ler com IA: escolher o arquivo, mandar e receber. */
import { naoDeu } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { bancoPorNome, escolherArquivo, imagemJPG, lerArquivo, semAcento } from "../components/photos.js";
import { linhaChave } from "../components/search.js";
import { FOLHA, abrirFolha, pintarFolha } from "../components/sheet.js";
import { IAS, comecarFala, ouvidoHTML, pararFala, setIAS, telaFala, vozPronta } from "../components/voice.js";
import { $, DEMO } from "../core/constants.js";
import { api, recusar } from "../core/save.js";
import { S, SALARIO } from "../core/state.js";
import { addYm, baixaVinculados, categoriaAprendida, chaveDescricao, contaDe, contas, ehAporte, ehRec, faturasDe, juntarCompra, lancamentosEntre, liquidoDe, materializar, somaMeses, temDescontos, temPartes, ymDe } from "../helpers/cash-math.js";
import { brl, diasEntre, fDataC, hoje, pData } from "../helpers/format.js";
import { bancoDe, chipPessoa, pessoas, valorHoje } from "../helpers/investments-math.js";
import { bankNames } from "../helpers/known-banks.js";
import { emTexto, html, live, pedacos, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { revisaoIA, revisarItemHTML } from "./ai-review.js";
import { ABERTOS } from "./bank-form.js";

export function abrirIA(modo, inicio, opts) {
  ABERTOS.delete('ia-fora');  // cada conferência começa com os pagamentos desconsiderados fechados
  // a IA separa sozinha lançamentos (gastos, recebimentos, a pagar e a receber) e investimentos: não se escolhe antes.
  // Atualizar saldos (opts.saldos): uma listinha com o saldo de agora de cada investimento; o aporte é a diferença.
  setIAS({ dica: modo === 'invest' ? 'invest' : 'caixa', etapa: inicio === 'voz' ? 'voz' : 'entrada', rec: inicio === 'voz' ? 'starting' : 'off', arquivo: null, texto: '', itens: [], invs: [], erro: '', conta: '', cartao: false,
    situacao: 'auto', futuras: true, ouvido: '', saldos: !!(opts && opts.saldos), pessoa: (opts && opts.pessoa) || '',
    // aberto do Novo investimento: só investimentos (nada vai para o caixa)
    soInvest: !!(opts && opts.soInvest),
    // veio de Colar mensagem ou de Imagem: a janela mostra só aquilo (sem misturar as outras opções)
    so: inicio === 'texto' || inicio === 'arquivo' ? inicio : inicio === 'camera' || inicio === 'colado' ? 'arquivo' : '' });
  if (!S.ia && !DEMO) api.iaStatus().then(s => { S.ia = s; if (IAS && FOLHA) pintarFolha(); }).catch(() => {});
  abrirFolha(montarIA, () => { pararFala(); setIAS(null); }, !!(opts && opts.sobre));
  if (inicio === 'voz') comecarFala();
  if (inicio === 'arquivo') escolherArquivo('image/*,application/pdf').then(iaPegarArquivo);
  if (inicio === 'texto') setTimeout(() => { const t = $('#ia-txt'); if (t) t.focus(); }, 80);
}
// O arquivo que o banco deixa baixar, sem IA (o servidor lê: bank_statement.py). As linhas caem na conferência do Ler com IA
export function abrirExtrato(sobre) {
  ABERTOS.delete('ia-fora');
  ABERTOS.delete('ia-rep');
  setIAS({ extrato: true, dica: 'caixa', etapa: 'entrada', rec: 'off', arquivo: null, texto: '', itens: [], invs: [], erro: '', conta: '', cartao: false,
    situacao: 'auto', futuras: true, ouvido: '', saldos: false, pessoa: '', soInvest: false, so: '' });
  abrirFolha(montarIA, () => { setIAS(null); }, sobre);
}
const entradaExtrato = () => ({
  titulo: 'Trazer o extrato', icone: 'sheet',
  corpo: html`<p class="da-intro curta">No site do banco, abra o extrato ou a fatura e baixe em OFX. Se não houver OFX, baixe em CSV.</p>
    ${IAS.erro ? html`<div class="msg-erro">${IAS.erro}</div>` : ''}`,
  pe: html`<button class="btn pri" data-a="ext-arq">${ic('upload')}Escolher o arquivo</button>`,
});
export async function extratoPegar(file) {
  const s = IAS;
  if (!file || !s) return;
  Object.assign(s, { etapa: 'lendo', erro: '' });
  pintarFolha();
  try {
    if (file.size > 3 * 1024 * 1024) throw new Error('O arquivo é grande demais. Baixe um período menor.');
    const r = await api.extrato({ b64: await lerArquivo(file), nome: file.name || '' });
    if (IAS === s) iaResultado(r);
  } catch (e) {
    if (IAS === s) { Object.assign(s, { etapa: 'entrada', erro: naoDeu('Não consegui ler o arquivo.', e) }); pintarFolha(); }
  }
}
export function montarIA() {
  const s = IAS;
  if (s.extrato && s.etapa === 'entrada') return entradaExtrato();
  if (s.extrato && s.etapa === 'lendo') return { titulo: 'Trazer o extrato', icone: 'sheet', corpo: html`<div class="ia-lendo"><span class="giro"></span><p>Lendo o arquivo…</p></div>` };
  if (s.etapa === 'voz') return telaFala();
  if (s.etapa === 'transcrevendo') return { titulo: 'Falar', falar: true, corpo: html`<div class="ia-lendo"><span class="giro"></span><p>Transcrevendo o que você disse…</p></div>` };
  if (s.etapa === 'revisao' && s.ouvido) { const r = revisaoIA(); r.corpo = pedacos([ouvidoHTML(s), r.corpo]); return r; }
  if (s.etapa === 'lendo') return { titulo: 'Lendo com IA', corpo: html`<div class="ia-lendo"><span class="giro"></span><p>Lendo ${s.arquivo ? (s.arquivo.pdf ? 'o PDF' : 'a imagem') : 'o texto'} com a IA do Home Assistant…<br>Pode levar até um minuto.</p></div>` };
  if (s.etapa === 'item') return revisarItemHTML();
  if (s.etapa === 'revisao') return revisaoIA();
  const aviso = S.ia && S.ia.pronta === false ? html`<div class="aviso-fixo alerta">${ic('alert', 'ic-s')}<span>${S.ia.motivo || 'A IA não está pronta.'} Veja em Mais › Configurações › Integrações.</span></div>` : '';
  const arq = s.arquivo;
  if (s.saldos) return entradaSaldos(aviso);
  // aberto do Novo investimento (ou do Invest): os textos falam de investimentos; a IA continua separando sozinha
  const inv = s.dica === 'invest';
  const prevArq = arq ? html`<div class="ia-arq">${prevArquivo(arq)}</div>` : '';
  const pe = html`<button class="btn pri" data-a="ia-ler" ?disabled=${live(!arq && !s.texto.trim())}>${ic('ia', 'ic-s')}Ler com IA</button>`;
  const erro = s.erro ? html`<div class="msg-erro">${s.erro}</div>` : '';
  if (s.so === 'texto') return {
    titulo: 'Colar mensagem',
    corpo: html`${aviso}${prevArq}<div class="campo"><label for="ia-txt">Mensagem</label>
        <textarea id="ia-txt" class="inp" data-ias="texto" rows="8" placeholder="${inv ? 'Ex.: “Apliquei 2 mil num CDB do Banco Sol a 110% do CDI, vence em março de 2028” ou o e-mail da corretora' : 'Ex.: “gastei 45 no mercado”, “recebi 300 do João”, “boleto do IPVA vence dia 10”'}" .value=${valorVivo(s.texto)}></textarea>
      </div>${erro}`,
    pe };
  if (s.so === 'arquivo') return {
    titulo: inv ? 'Escolher fotos' : 'Escolher fotos ou PDF',
    corpo: html`${aviso}${prevArq || html`<div class="ia-arq"><button class="btn larga" data-a="ia-arq">${ic('image')}${inv ? 'Escolher o print do banco, a foto ou o PDF' : 'Escolher a fatura, o print ou a foto'}</button>${botaoCam()}</div>`}
      <p class="ajuda colar">Dá também para colar a imagem aqui.</p>${erro}${campoSenhaPdf()}`,
    pe };
  return {
    titulo: inv ? 'Ler investimento com IA' : 'Ler com IA',
    corpo: html`${aviso}${campoArq(!arq && vozPronta() ? 'Fotos, PDF ou fala' : 'Fotos ou PDF', arq, html`${arq ? prevArquivo(arq)
        : html`<button class="btn larga" data-a="ia-arq">${ic('image')}${inv ? 'Print do banco, extrato ou PDF' : 'Fatura, print, foto ou PDF'}</button>${botaoCam()}`}
        ${!arq && vozPronta() ? html`<button class="btn larga em-baixo" data-a="ia-falar">${ic('mic')}Falar</button>` : ''}`)}
      <div class="campo"><label for="ia-txt">Ou cole o texto</label>
        <textarea id="ia-txt" class="inp" data-ias="texto" rows="6" placeholder="${inv ? 'Ex.: “Apliquei 2 mil num CDB do Banco Sol a 110% do CDI, vence em março de 2028”, e-mail da corretora, nota de aplicação ou extrato'
          : 'Ex.: mensagens do WhatsApp (“gastei 45 no mercado”, “recebi 300 do João”, “boleto do IPVA vence dia 10”, “apliquei 2 mil no CDB do Banco Sol”), fatura, extrato ou e-mail do banco'}" .value=${valorVivo(s.texto)}></textarea></div>
      ${s.erro ? html`<div class="msg-erro">${s.erro}</div>` : ''}${campoSenhaPdf()}`,
    pe: html`<button class="btn pri" data-a="ia-ler" ?disabled=${live(!arq && !s.texto.trim())}>${ic('ia', 'ic-s')}Ler com IA</button>`,
  };
}
export function prevArquivo(arq, tirar = 'ia-arq-rm') {
  const n = (arq.paginas || []).length;
  return html`<div class="ia-prev">${arq.pdf ? html`<span class="ia-pdf">${ic('file')}</span>` : html`<img src="${arq.dataUrl}" alt="" width="44" height="44" decoding="async">`}
    <span><b>${arq.nome}</b><small>${arq.pdf ? 'PDF' : n > 1 ? `${n} páginas` : 'Imagem'}</small></span><button class="icbtn" data-a="${tirar}" aria-label="Tirar arquivo">${ic('x')}</button></div>`;
}
const botaoCam = () => html`<button class="btn larga em-baixo" data-a="ia-cam">${ic('scan')}Digitalizar com IA</button>`;
// As fotos e o PDF do Ler com IA num campo que fecha pelo título; fechado, o nome do arquivo escolhido
export const campoArq = (titulo, arq, corpo) => html`<div class="campo"><div class="lbl">${titulo}${arq ? html`<span class="fl-val">· ${arq.nome}</span>` : ''}</div><div class="ia-arq">${corpo}</div></div>`;
const donosSaldos = () => [['', 'Vários'], ['meu', 'Meus'], ...pessoas().map(p => [p, p])];
function entradaSaldos(aviso) {
  const s = IAS, arq = s.arquivo;
  return {
    titulo: s.pessoa && s.pessoa !== 'meu' ? `Atualizar investimentos de ${emTexto(s.pessoa)}` : 'Atualizar investimentos',
    corpo: html`${aviso}<p class="da-intro curta">O valor de agora de cada investimento. O aporte é a diferença para o valor de hoje.</p>
      <div class="campo"><div class="lbl">De quem são</div><div class="chips" style="margin:0">${donosSaldos().map(([k, n]) =>
        k && k !== 'meu' ? chipPessoa(n, s.pessoa === k, { 'data-a': 'ias-pessoa', 'data-v': k }) : html`<button class="chip${s.pessoa === k ? ' on' : ''}" data-a="ias-pessoa" data-v="${k}">${ic(k === 'varios' ? 'users' : 'user', 'ic-s')}${n}</button>`)}</div></div>
      ${campoArq('Fotos ou PDF', arq, arq ? prevArquivo(arq) : html`<button class="btn larga" data-a="ia-arq">${ic('image')}Escolher fotos ou PDF</button>${botaoCam()}`)}
      <div class="campo"><label for="ia-txt">Ou cole a lista</label>
        <textarea id="ia-txt" class="inp" data-ias="texto" rows="6" placeholder="Ex.:&#10;Banco Lua, valor atualizado, R$ 500&#10;Cofrinho, valor atualizado, R$ 600" .value=${valorVivo(s.texto)}></textarea>
      </div>
      ${s.erro ? html`<div class="msg-erro">${s.erro}</div>` : ''}`,
    pe: html`<button class="btn pri" data-a="ia-ler" ?disabled=${live(!arq && !s.texto.trim())}>${ic('ia', 'ic-s')}Ler os saldos</button>`,
  };
}
// o dono que a IA leu ("carla") como está nos investimentos ("Carla"); "" é da própria pessoa
export function donoDe(n) {
  const k = semAcento(n);
  if (!k || ['meu', 'minha', 'eu'].includes(k)) return '';
  return pessoas().find(p => semAcento(p) === k) || String(n).trim().replace(/^./, c => c.toUpperCase());
}
// quando a IA não achou o investimento, tenta pelo banco ou pelo nome, entre os do dono escolhido (só se houver um)
export function acharInvSaldo(it, pessoa) {
  const doDono = i => !pessoa || (pessoa === 'meu' ? i.titular !== 'terceiros' : i.titular === 'terceiros' && i.terceiro === pessoa);
  const n = semAcento(it.banco || it.nome);
  if (!n) return '';
  const cands = S.d.investimentos.filter(doDono).filter(i => { const b = semAcento(bancoDe(i.banco)?.nome); return (b && (b === n || b.includes(n) || n.includes(b))) || semAcento(i.nome).includes(n); });
  return cands.length === 1 ? cands[0].id : '';
}
// a imagem (em JPG) ou o PDF escolhido, colado ou arrastado, pronto para a IA; null se não serve
export async function arquivoIA(file) {
  if (!file) return null;
  const pdf = file.type === 'application/pdf' || /\.pdf$/i.test(file.name);
  if (!pdf && !/^image\//.test(file.type)) { toast('Envie uma imagem ou um PDF.'); return null; }
  if (file.size > 15 * 1024 * 1024) { toast('O arquivo passa de 15 MB, o máximo para a IA ler.'); return null; }
  try {
    const dataUrl = pdf ? await lerArquivo(file) : await imagemJPG(file);
    return { nome: file.name || (pdf ? 'arquivo.pdf' : 'imagem.jpg'), pdf, dataUrl, foto: null };
  } catch (e) { toast(e.message); return null; }
}
export async function iaPegarArquivo(file) {
  const a = await arquivoIA(file);
  if (!a || !IAS) return;
  IAS.arquivo = a;
  IAS.erro = ''; IAS.pedeSenha = false; IAS.senha = '';
  pintarFolha();
}
// as fotos tiradas na hora (Digitalizar com IA) já vão para a leitura, como no ResolvIA
export function iaUsarFotos(fotos) {
  if (!IAS || !fotos.length) return;
  IAS.arquivo = { nome: fotos.length > 1 ? 'Fotos da câmera' : 'Foto da câmera', pdf: false, dataUrl: fotos[0], paginas: fotos, foto: null };
  IAS.erro = '';
  iaLer();
}

export async function iaLer() {
  const s = IAS;
  s.erro = ''; s.etapa = 'lendo'; pintarFolha();
  try {
    const corpo = { modo: 'auto', dica: s.dica, texto: s.texto };
    if (s.saldos) Object.assign(corpo, { saldos: true, pessoa: s.pessoa || '' });
    else if (s.soInvest) corpo.so_invest = true;
    if (s.ouvido && !s.arquivo) corpo.fala = true;
    if (s.arquivo && (s.arquivo.paginas || []).length > 1) corpo.anexos = s.arquivo.paginas.map(b64 => ({ b64 }));
    else if (s.arquivo) corpo.anexo = { b64: s.arquivo.dataUrl };
    if (s.arquivo && s.arquivo.pdf && s.pedeSenha && (s.senha || '').trim()) Object.assign(corpo, { senha: s.senha.trim(), guardar_senha: s.guardarSenha !== false, nome_arquivo: s.arquivo.nome });
    const r = await api.iaLer(corpo);
    if (s.pedeSenha && corpo.senha && corpo.guardar_senha) S.senhas = undefined;  // a senha nova entrou na lista
    if (!IAS) return;
    iaResultado(r);
  } catch (e) {
    if (!IAS) return;
    // PDF com senha: a folha pede a senha (e oferece guardar para as próximas faturas)
    if (e.codigo === 'senha_pdf') { s.pedeSenha = true; s.etapa = 'entrada'; s.erro = e.message; pintarFolha(); setTimeout(() => { const i = $('#ia-senha'); if (i) i.focus(); }, 60); return; }
    s.etapa = 'entrada'; s.erro = naoDeu('Não consegui ler.', e); pintarFolha();
  }
}
// o que a IA leu vai para a conferência (também a fatura que chegou por e-mail e já foi lida no servidor)
export function iaResultado(r) {
  const s = IAS;
  const lanc = s.saldos || s.soInvest ? [] : r.lancamentos || [], invs = r.investimentos || [];
  for (const it of invs) {
    it.dono = donoDe(it.dono);
    if (s.saldos) it.aporte = 0;
    if (!it.existente && (s.saldos || s.soInvest)) it.existente = acharInvSaldo(it, s.pessoa || it.dono);
  }
  if (!lanc.length && !invs.length) { s.etapa = 'entrada'; s.erro = s.saldos ? 'A IA não encontrou nenhum saldo. Tente outro print ou cole a lista.' : s.soInvest ? 'A IA não encontrou investimento. Tente outra imagem ou cole o texto.' : 'A IA não encontrou gasto, recebimento, conta nem investimento. Tente outra imagem ou cole o texto.'; pintarFolha(); return; }
  s.itens = lanc.map((it, k) => Object.assign({ marcado: true, _k: k }, it)); // _k: a linha na leitura (a fatura que fica para conferir)
  s.invs = invs.map((it, k) => Object.assign({ marcado: true, _k: k }, it));
  s.vistos = iaVistos();
  if (s.itens.length) prepararRevisaoCaixa();
  s.etapa = 'revisao';
  pintarFolha();
}
// o campo da senha do PDF, quando o PDF tem senha e nenhuma cadastrada abriu
function campoSenhaPdf() {
  const s = IAS;
  if (!s.pedeSenha || !s.arquivo || !s.arquivo.pdf) return '';
  return html`<div class="campo ia-senha"><label for="ia-senha">Senha do PDF</label>
      <input id="ia-senha" class="inp" data-ias="senha" .value=${valorVivo(s.senha || '')} autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="Ex.: os primeiros dígitos do CPF">
      ${linhaChave('ias-guardar', s.guardarSenha !== false, 'Guardar para as próximas faturas', 'As próximas faturas com essa senha abrem sozinhas.', 'ias-guardar')}</div>`;
}
// a conta de um banco: no cartão, a que tem cartão (se houver); senão a primeira pessoa: de quem é o celular do aviso; a conta dela primeiro (igual
// ao _conta_do_banco do email_bills.py)
export const contaDoBanco = (b, cartao, pessoa) => { let cs = contas().filter(c => c.banco === b.id);
  if (pessoa) { const eh = c => semAcento(c.pessoa).split(' ')[0] === semAcento(pessoa).split(' ')[0]; cs = [...cs.filter(eh), ...cs.filter(c => !eh(c))]; }
  return (cartao && cs.find(c => c.cartao)) || cs[0] || null; };
// o nome do banco que a IA viu, como na lista dos bancos comuns ("Banco Bradesco S.A." -> "Bradesco")
function nomeBancoVisto(nome) {
  const n = semAcento(nome);
  return bankNames().find(x => n.includes(semAcento(x))) || String(nome || '').replace(/\s+/g, ' ').trim().slice(0, 30);
}
// o crédito na fatura que é o pagamento dela (não é recebimento): Pagamento online, pagamento recebido, pagto, débito
// automático; a IA marca (pagamento_fatura) ou o nome diz, num recebimento no cartão ou numa fatura de cartão (igual ao calc.py)
export const RE_PAG_FATURA = /^(pagamento|pagto|pgto)\b|debito automatico|pagamento (recebido|online|da fatura|de fatura|efetuado)/;
const cartaoMaioria = l => l.filter(x => x && x.cartao).length > l.length / 2;
export const ehPagamentoFatura = (x, cartao) => x.pagamento_fatura === true || (x.tipo === 'receita' && (!!x.cartao || cartao) && RE_PAG_FATURA.test(semAcento(x.descricao)));
export function semPagamentosFatura(lanc) {
  const l = (lanc || []).filter(x => x && typeof x === 'object'), m = cartaoMaioria(l);
  return l.filter(x => !ehPagamentoFatura(x, m));
}
// a linha lida é igual a um destes lançamentos (o mesmo valor, até 2 dias de diferença e o mesmo começo do nome), ou ao fixo do mês já pago. A mesma
// parcela da mesma compra, até 20 dias e uns centavos (a primeira vem com os que sobram; igual ao parece_lancado do email_bills.py); e o id do banco
// (id_banco, do extrato): igual, é o mesmo; diferente, com o mesmo desenho, é outro
const desenhoId = id => id.replace(/[0-9a-f]/gi, '0');
const mesmoId = (l, it) => !!it.id_banco && l.id_banco === it.id_banco;
const outroId = (l, it) => !!it.id_banco && !!l.id_banco && !mesmoId(l, it) && desenhoId(l.id_banco) === desenhoId(it.id_banco);
export const mesmoNome = (a, b) => semAcento(a).slice(0, 4) === semAcento(b).slice(0, 4);
const diasDaLinha = (l, it) => Math.abs(diasEntre(pData(l.data) || hoje(), pData(it.data) || hoje()));
function mesmoLancamento(l, it, ate) {
  if (l.tipo !== it.tipo) return false;
  const falta = Math.abs((+l.valor || 0) - it.valor);
  if (mesmoId(l, it)) return falta < 0.01 || diasDaLinha(l, it) <= 5;
  const vez = !!it.parcelas_total && l.parcela === `${it.parcela_atual}/${it.parcelas_total}`;
  return falta < (vez ? 0.105 : 0.01) && mesmoNome(l.descricao, it.descricao) && !outroId(l, it) && diasDaLinha(l, it) <= (vez ? 20 : ate);
}
export const pareceLancado = (ls, it) => ls.some(l => mesmoLancamento(l, it, 2));
/* No extrato, cada linha procura o lançamento dela aqui, e cada lançamento explica uma linha só (duas compras iguais no mesmo dia são
   duas). O que já está pago, ou é compra no cartão, é «já lançado» (dup; ja: o nome daqui). O que estava a pagar ou a receber (o fixo do
   mês, a conta de água) leva a baixa (estava), em vez de entrar de novo; o aporte não: quem confirma escolhe o investimento.
   Na ordem: o id do banco; o nome e o valor, no dia e até 2 dias; só o valor, com outro nome (o banco escreve «PAG BOLETO NET», a casa,
   «Internet»), até 3 dias, ou até 10 no fixo e no que está a pagar; e o fixo que muda de valor (a luz), pelo nome. conta: a do
   extrato, quando o arquivo diz o banco */
const NOME_COMUM = /^(conta|boleto|fatura|mensal|pagamento|parcela|cartao)$/;
const nomeDentro = (nome, linha) => { const n = chaveDescricao(linha); return chaveDescricao(nome).split(' ').some(p => p.length > 3 && !NOME_COMUM.test(p) && n.includes(p)); };
function acharNoApp(itens, noCartao, conta) {
  if (!itens.length) return;
  const yms = itens.map(i => ymDe(i.data)).sort(), usados = new Set(), espera = l => !l.pago && !l.cartao;
  const ls = juntarCompra(S.d.lancamentos.filter(l => !l.pulado)).concat(lancamentosEntre(addYm(yms[0], -1), addYm(yms[yms.length - 1], 1)).filter(o => o.virtual));
  const serve = (l, it) => l.tipo === it.tipo && !!l.cartao === noCartao && !(conta && l.conta && l.conta !== conta) && !outroId(l, it);
  const quase = (l, it) => !(+l.valor > 0) || (it.valor > l.valor * 0.6 && it.valor < l.valor * 1.7);
  const regras = [
    (l, it) => mesmoId(l, it) && mesmoLancamento(l, it, 5),
    (l, it) => mesmoLancamento(l, it, 0),
    (l, it) => mesmoLancamento(l, it, 2),
    (l, it) => l.tipo === it.tipo && Math.abs(liquidoDe(l) - it.valor) < 0.01 && serve(l, it) && diasDaLinha(l, it) <= (l.recorrencia || espera(l) ? 10 : 3),
    (l, it) => !!l.recorrencia && l.tipo === 'despesa' && espera(l) && quase(l, it) && serve(l, it) && nomeDentro(l.descricao, it.descricao) && diasDaLinha(l, it) <= 10,
  ];
  for (const regra of regras) for (const it of itens) {
    if (it.dup || it.estava) continue;
    const l = ls.filter(x => !usados.has(x) && regra(x, it)).sort((x, y) => diasDaLinha(x, it) - diasDaLinha(y, it))[0];
    if (!l) continue;
    usados.add(l);
    if (!espera(l) || ehAporte(l) || it.situacao === 'pendente') Object.assign(it, { dup: true, marcado: false, ja: l.descricao });
    else Object.assign(it, { estava: l, categoria: l.categoria || it.categoria, conta: l.conta || it.conta });
  }
}
const contaDaLinha = (d, l) => d.lancamentos.find(y => y.id === l.id || (l.recorrencia && y.recorrencia === l.recorrencia && y.competencia === l.competencia));
// a baixa: fica pago no dia e no valor do banco (com descontos ou partes, o valor dele já é o que caiu). false: a conta saiu nesse meio tempo
export function darBaixa(d, it) {
  if (it.estava._partes) {  // A compra separada por categoria: todas as partes, cada uma com o valor e a categoria dela
    const ps = it.estava._partes.map(p => d.lancamentos.find(y => y.id === p.id)).filter(Boolean);
    for (const x of ps) Object.assign(x, { pago: true, data: it.data, conta: it.conta || '' }, it.id_banco ? { id_banco: it.id_banco } : {});
    return ps.length > 0;
  }
  const l = it.estava, mud = Object.assign({ pago: true, data: it.data, categoria: it.categoria, conta: it.conta || '' }, temDescontos(l) || temPartes(l) ? {} : { valor: it.valor },
    it.id_banco ? { id_banco: it.id_banco } : {});
  let x = contaDaLinha(d, l);
  if (x) Object.assign(x, mud);
  else if (l.virtual) d.lancamentos.push(x = materializar(l, mud));
  else return false;
  baixaVinculados(d, x);
  return true;
}
export function abrirEstava(k) {
  const it = IAS && IAS.itens[k], l = it && it.estava;
  if (!l) return;
  const op = (v, icone, t, sub) => html`<button class="op" data-a="ia-estava-usar" data-i="${k}" data-v="${v}"><div class="op-ic">${ic(icone)}</div><div class="op-t"><b>${t}</b><span>${sub}</span></div>${!v === !!it.separado ? ic('check', 'chev') : ''}</button>`;
  abrirFolha(() => ({
    titulo: ehRec(l) ? 'Estava a receber' : 'Estava a pagar', icone: 'clock',
    corpo: html`<p class="da-intro junta">${it.descricao} · ${brl(it.valor)}</p><div class="ia-fixos">
      ${op('1', 'check', `É ${emTexto(l.descricao)}, de ${fDataC(pData(l.data))}`, ehRec(l) ? 'Fica como recebido.' : 'Fica como pago.')}
      ${op('', 'plus', 'Lançar separado', 'Vira outro lançamento.')}</div>`,
  }), null, true);
}
// na fatura, a parcela 3/10 vem com o dia da compra, dois meses antes: a data dela é a da vez. O fim é a compra mais nova das outras
// linhas (igual ao datas_das_parcelas do email_bills.py)
function datasDasParcelas(itens) {
  const fim = pData(itens.filter(i => !(i.parcela_atual > 1)).map(i => i.data).sort().pop());
  if (fim) for (const it of itens) {
    if (!(it.parcela_atual > 1) || diasEntre(pData(it.data), fim) <= 31) continue;
    const vez = somaMeses(it.data, it.parcela_atual - 1);
    if (diasEntre(fim, pData(vez)) <= 31) it.data = vez;
  }
}
// no extrato da conta, o pagamento da fatura do cartão: com o cartão no app, as compras já contam. Pelo nome (a fatura do celular não
// é essa) ou pelo total de uma fatura daqui
const RE_PAGOU_FATURA = /^(pag\w*|pgto) (da |de )?fatura$|\b(pag\w*|pgto|gastos|deb\w*)\b.*\bcartao (de )?cred|\bfatura\b.*\bcartao\b/;
function pagouFatura(it, faturas) {
  return it.tipo === 'despesa' && contas().some(c => c.cartao) && (RE_PAGOU_FATURA.test(semAcento(it.descricao))
    || faturas.some(f => Math.abs(f.total - it.valor) < 0.01 && Math.abs(diasEntre(pData(f.dc), pData(it.data))) <= 10));
}
const fixoLancado = (ls, it) => !!it.fixo && ls.some(l => l.recorrencia === it.fixo && l.competencia === it.fixoMes && !l.pulado && l.pago && Math.abs((+l.valor || 0) - it.valor) < 0.01);
/* A mesma leitura (a fatura do e-mail, a foto da Conversa) conferida em dois aparelhos. O que o outro lançou depois que a conferência abriu aqui
   (vistos: o que havia nessa hora) não entra de novo: a linha fica desmarcada, e a pessoa confere; se era tudo, está feito. */
export const iaVistos = () => ({ lanc: new Set(S.d.lancamentos.map(l => l.id)), inv: new Map(S.d.investimentos.map(i => [i.id, valorHoje(i)])) });
export function conferirRepetidos(d, s, ml, mi) {
  if (!s.vistos) return;
  const novos = juntarCompra(d.lancamentos.filter(l => !s.vistos.lanc.has(l.id)));
  const lancou = it => pareceLancado(novos, it) || fixoLancado(d.lancamentos, it) || (it.estava && !it.separado && !!(contaDaLinha(d, it.estava) || {}).pago);
  const aplicou = it => {
    const ex = it.existente && d.investimentos.find(i => i.id === it.existente);
    if (ex) return it.aporte > 0 && !(it.valor > 0) && Math.abs(valorHoje(ex) - s.vistos.inv.get(ex.id) - it.aporte) < 0.01;  // o saldo lido não soma: pode gravar de novo
    return d.investimentos.some(i => !s.vistos.inv.has(i.id) && semAcento(i.nome) === semAcento(it.nome) && Math.abs((+i.valor || 0) - it.valor) < 0.01);
  };
  const rep = [...ml.filter(it => !it.dup && lancou(it)), ...mi.filter(it => !it.dup && aplicou(it))];
  if (!rep.length) return;
  for (const it of rep) Object.assign(it, { dup: true, marcado: false });
  if (rep.length < ml.length + mi.length) recusar();
  recusar('Já foi salvo em outro aparelho.', true);
}
export function prepararRevisaoCaixa() {
  const s = IAS;
  datasDasParcelas(s.itens);
  const cartao = s.itens.filter(i => i.cartao).length > s.itens.length / 2;
  const nomeBanco = (s.itens.find(i => i.banco) || {}).banco;
  const b = bancoPorNome(nomeBanco);
  const cs = contas();
  // a IA viu um banco que não está cadastrado (a fatura de um banco que ainda não está em Bancos): fica sem conta, com
  // o botão para cadastrar ali mesmo, em vez de cair noutro banco
  s.bancoNovo = nomeBanco && !b ? nomeBancoVisto(nomeBanco) : '';
  s.cartaoMaioria = cartao;
  const conta = b ? contaDoBanco(b, cartao, s.extrato && s.itens[0].pessoa) : s.bancoNovo ? null : (cartao ? cs.find(c => c.cartao) : null) || cs[0];
  s.conta = conta?.id || '';
  s.cartao = cartao && !!conta?.cartao;
  const yms = s.itens.map(i => ymDe(i.data)).sort(), daConta = !!s.extrato && !cartao;
  const faturas = daConta ? faturasDe(lancamentosEntre(addYm(yms[0], -1), addYm(yms[yms.length - 1], 1))) : [];
  const daqui = juntarCompra(S.d.lancamentos);
  for (const it of s.itens) {
    // cada linha com a sua conta: a do banco que a IA viu nela (no cartão, se ela viu compra no cartão e a conta tem
    // cartão); um banco que não está cadastrado, sem conta; sem banco, a de todos
    const bi = bancoPorNome(it.banco);
    const ci = bi && contaDoBanco(bi, it.cartao, it.pessoa);
    it.conta = (ci || (it.banco && !bi ? null : conta))?.id || '';
    // A receita no cartão é o estorno (desconta da fatura); o pagamento da própria fatura, não
    it.noCartao = !ehPagamentoFatura(it, cartao) && !!contaDe(it.conta)?.cartao && (ci ? it.cartao === true : s.cartao && it.cartao !== false);
    if (!it.categoria || it.categoria === 'c-outros-receb' || it.categoria === 'c-outros-gastos') it.categoria = categoriaAprendida(it.tipo, it.descricao) || it.categoria;
    if (!it.categoria) it.categoria = it.tipo === 'receita' ? 'c-outros-receb' : 'c-outros-gastos';
    // O Salário (fixo, sempre lá) não é a sobra de um recebimento que a IA não soube dizer
    if (!S.d.categorias.some(c => c.id === it.categoria)) it.categoria = S.d.categorias.find(c => c.tipo === it.tipo && c.id !== SALARIO)?.id || '';
    it.dup = !s.extrato && pareceLancado(daqui, it);
    if (it.dup) it.marcado = false;
    // o pagamento da própria fatura (a IA marca, ou o nome diz: Pagamento online, pagamento recebido...): fica desmarcado, no fim
    it.desconsiderado = ehPagamentoFatura(it, cartao) || (daConta && pagouFatura(it, faturas));
    if (it.desconsiderado) it.marcado = false;
  }
  if (s.extrato) acharNoApp(s.itens.filter(i => !i.desconsiderado), cartao, b ? s.conta : '');
  // a fatura de um remetente ligado a um fixo (Sempre é um fixo): a primeira despesa vai para o fixo do mês, na
  // conta e na categoria dele; já lançada e paga com o mesmo valor, parece já lançada
  const r = s.fixoEmail && S.d.recorrencias.find(x => x.id === s.fixoEmail), alvo = r && s.itens.find(i => i.tipo === 'despesa');
  if (alvo) {
    Object.assign(alvo, { fixo: r.id, fixoNome: r.descricao, fixoMes: ymDe(alvo.data) });
    alvo.dup = fixoLancado(S.d.lancamentos, alvo);
    if (r.categoria && S.d.categorias.some(c => c.id === r.categoria)) alvo.categoria = r.categoria;
    if (r.conta && contaDe(r.conta)) { alvo.conta = r.conta; alvo.noCartao = !!r.cartao && !!contaDe(r.conta).cartao; }
    alvo.marcado = !alvo.dup;
  }
}
