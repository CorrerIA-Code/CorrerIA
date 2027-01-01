/* Ler com IA: escolher o arquivo, mandar e receber. */
import { failedMsg } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { bankByName, chooseFile, jpgImage, readFile, noAccent } from "../components/photos.js";
import { keyRow } from "../components/search.js";
import { TOP_SHEET, openSheet, renderSheet } from "../components/sheet.js";
import { AIS, startSpeech, heardHTML, stopSpeech, setAIS, speechScreen, readyVoice } from "../components/voice.js";
import { $, DEMO } from "../core/constants.js";
import { api, refuse } from "../core/save.js";
import { S, SALARY } from "../core/state.js";
import { addYm, writeOffLinked, learnedCategory, descriptionKey, accountOf, accounts, isContribution, isRec, statementOf, statementsOf, mergePurchase, entriesBetween, netOf, materialize, sumMonths, hasDiscounts, hasParts, ymFrom } from "../helpers/cash-math.js";
import { brl, daysBetween, fDataC, today, pData } from "../helpers/format.js";
import { bankOf, personChip, peopleList, todayValue } from "../helpers/investments-math.js";
import { bankNames } from "../helpers/known-banks.js";
import { inRequests } from "../shared/request-size.js";
import { asText, html, live, chunks, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { aiReview, reviseItemHTML } from "./ai-review.js";
import { OPEN_ITEMS } from "./bank-form.js";
import { startQuantities } from "./investment-quantity.js";
import { NAME } from "../shared/text-sizes.js";

export function openIA(mode, start, opts) {
  OPEN_ITEMS.delete('ia-fora');  // cada conferência começa com os pagamentos desconsiderados fechados
  startQuantities();
  // a IA separa sozinha lançamentos (gastos, recebimentos, a pagar e a receber) e investimentos: não se escolhe antes.
  // Atualizar saldos (opts.saldos): uma listinha com o saldo de agora de cada investimento; o aporte é a diferença.
  setAIS({ dica: mode === 'invest' ? 'invest' : 'caixa', etapa: start === 'voz' ? 'voz' : 'entrada', rec: start === 'voz' ? 'starting' : 'off', arquivo: null, texto: '', itens: [], invs: [], erro: '', conta: '', cartao: false,
    situacao: 'auto', futuras: true, ouvido: '', saldos: !!(opts && opts.saldos), pessoa: (opts && opts.pessoa) || '',
    // aberto do Novo investimento: só investimentos (nada vai para o caixa)
    soInvest: !!(opts && opts.soInvest),
    // veio de Colar mensagem ou de Imagem: a janela mostra só aquilo (sem misturar as outras opções)
    so: start === 'texto' || start === 'arquivo' ? start : start === 'camera' || start === 'colado' ? 'arquivo' : '' });
  if (!S.ia && !DEMO) api.iaStatus().then(s => { S.ia = s; if (AIS && TOP_SHEET) renderSheet(); }).catch(() => {});
  openSheet(buildAI, () => { stopSpeech(); setAIS(null); }, !!(opts && opts.sobre));
  if (start === 'voz') startSpeech();
  if (start === 'arquivo') chooseFile('image/*,application/pdf').then(aiPickFile);
  if (start === 'texto') setTimeout(() => { const t = $('#ia-txt'); if (t) t.focus(); }, 80);
}
// O arquivo que o banco deixa baixar, sem IA (o servidor lê: bank_statement.py). As linhas caem na conferência do Ler com IA
export function openBankStatement(about) {
  OPEN_ITEMS.delete('ia-fora');
  OPEN_ITEMS.delete('ia-rep');
  setAIS({ extrato: true, dica: 'caixa', etapa: 'entrada', rec: 'off', arquivo: null, texto: '', itens: [], invs: [], erro: '', conta: '', cartao: false,
    situacao: 'auto', futuras: true, ouvido: '', saldos: false, pessoa: '', soInvest: false, so: '' });
  openSheet(buildAI, () => { setAIS(null); }, about);
}
const statementInflow = () => ({
  titulo: 'Trazer o extrato', icone: 'sheet',
  corpo: html`<p class="da-intro short">No site do banco, abra o extrato ou a fatura e baixe em OFX. Se não houver OFX, baixe em CSV.</p>
    ${AIS.erro ? html`<div class="msg-error">${AIS.erro}</div>` : ''}`,
  pe: html`<button class="btn pri" data-a="ext-arq">${ic('upload')}Escolher o arquivo</button>`,
});
export async function grabBankStatement(file) {
  const s = AIS;
  if (!file || !s) return;
  Object.assign(s, { etapa: 'lendo', erro: '' });
  renderSheet();
  try {
    if (file.size > 3 * 1024 * 1024) throw new Error('O arquivo é grande demais. Baixe um período menor.');
    const r = await api.extrato({ b64: await readFile(file), nome: file.name || '' });
    if (AIS === s) aiResult(r);
  } catch (e) {
    if (AIS === s) { Object.assign(s, { etapa: 'entrada', erro: failedMsg('Não consegui ler o arquivo.', e) }); renderSheet(); }
  }
}
export function buildAI() {
  const s = AIS;
  if (s.extrato && s.etapa === 'entrada') return statementInflow();
  if (s.extrato && s.etapa === 'lendo') return { titulo: 'Trazer o extrato', icone: 'sheet', corpo: html`<div class="ai-reading"><span class="turnover"></span><p>Lendo o arquivo…</p></div>` };
  if (s.etapa === 'voz') return speechScreen();
  if (s.etapa === 'transcrevendo') return { titulo: 'Falar', falar: true, corpo: html`<div class="ai-reading"><span class="turnover"></span><p>Transcrevendo o que você disse…</p></div>` };
  if (s.etapa === 'revisao' && s.ouvido) { const r = aiReview(); r.corpo = chunks([heardHTML(s), r.corpo]); return r; }
  if (s.etapa === 'lendo') return { titulo: 'Lendo com IA', corpo: html`<div class="ai-reading"><span class="turnover"></span><p>Lendo ${s.arquivo ? (s.arquivo.pdf ? 'o PDF' : 'a imagem') : 'o texto'} com a IA do Home Assistant…<br>Pode levar até um minuto.</p></div>` };
  if (s.etapa === 'item') return reviseItemHTML();
  if (s.etapa === 'revisao') return aiReview();
  const notice = S.ia && S.ia.pronta === false ? html`<div class="notice-fixed warning">${ic('alert', 'ic-s')}<span>${S.ia.motivo || 'A IA não está pronta.'} Veja em Mais › Configurações › Integrações.</span></div>` : '';
  const file = s.arquivo;
  if (s.saldos) return balanceInflow(notice);
  // aberto do Novo investimento (ou do Invest): os textos falam de investimentos; a IA continua separando sozinha
  const inv = s.dica === 'invest';
  const prevFile = file ? html`<div class="ai-file">${previousFile(file)}</div>` : '';
  const foot = html`<button class="btn pri" data-a="ia-ler" ?disabled=${live(!file && !s.texto.trim())}>${ic('ia', 'ic-s')}Ler com IA</button>`;
  const error = s.erro ? html`<div class="msg-error">${s.erro}</div>` : '';
  if (s.so === 'texto') return {
    titulo: 'Colar mensagem',
    corpo: html`${notice}${prevFile}<div class="form-field"><label for="ia-txt">Mensagem</label>
        <textarea id="ia-txt" class="inp" data-ias="texto" rows="8" placeholder="${inv ? 'Ex.: “Apliquei 2 mil num CDB do Banco Sol a 110% do CDI, vence em março de 2028” ou o e-mail da corretora' : 'Ex.: “gastei 45 no mercado”, “recebi 300 do João”, “boleto do IPVA vence dia 10”'}" .value=${valorVivo(s.texto)}></textarea>
      </div>${error}`,
    pe: foot };
  if (s.so === 'arquivo') return {
    titulo: inv ? 'Escolher fotos' : 'Escolher fotos ou PDF',
    corpo: html`${notice}${prevFile || html`<div class="ai-file"><button class="btn is-wide" data-a="ia-arq">${ic('image')}${inv ? 'Escolher o print do banco, a foto ou o PDF' : 'Escolher a fatura, o print ou a foto'}</button>${camButton()}</div>`}
      <p class="help-text paste">Dá também para colar a imagem aqui.</p>${error}${pdfPasswordField()}`,
    pe: foot };
  return {
    titulo: inv ? 'Ler investimento com IA' : 'Ler com IA',
    corpo: html`${notice}${fileField(!file && readyVoice() ? 'Fotos, PDF ou fala' : 'Fotos ou PDF', file, html`${file ? previousFile(file)
        : html`<button class="btn is-wide" data-a="ia-arq">${ic('image')}${inv ? 'Print do banco, extrato ou PDF' : 'Fatura, print, foto ou PDF'}</button>${camButton()}`}
        ${!file && readyVoice() ? html`<button class="btn is-wide at-bottom" data-a="ia-falar">${ic('mic')}Falar</button>` : ''}`)}
      <div class="form-field"><label for="ia-txt">Ou cole o texto</label>
        <textarea id="ia-txt" class="inp" data-ias="texto" rows="6" placeholder="${inv ? 'Ex.: “Apliquei 2 mil num CDB do Banco Sol a 110% do CDI, vence em março de 2028”, e-mail da corretora, nota de aplicação ou extrato'
          : 'Ex.: mensagens do WhatsApp (“gastei 45 no mercado”, “recebi 300 do João”, “boleto do IPVA vence dia 10”, “apliquei 2 mil no CDB do Banco Sol”), fatura, extrato ou e-mail do banco'}" .value=${valorVivo(s.texto)}></textarea></div>
      ${s.erro ? html`<div class="msg-error">${s.erro}</div>` : ''}${pdfPasswordField()}`,
    pe: html`<button class="btn pri" data-a="ia-ler" ?disabled=${live(!file && !s.texto.trim())}>${ic('ia', 'ic-s')}Ler com IA</button>`,
  };
}
export function previousFile(file, remove = 'ia-arq-rm') {
  const n = (file.paginas || []).length;
  return html`<div class="ai-prev">${file.pdf ? html`<span class="ai-pdf">${ic('file')}</span>` : html`<img src="${file.dataUrl}" alt="" width="44" height="44" decoding="async">`}
    <span><b>${file.nome}</b><small>${file.pdf ? 'PDF' : n > 1 ? `${n} páginas` : 'Imagem'}</small></span><button class="icbtn" data-a="${remove}" aria-label="Tirar arquivo">${ic('x')}</button></div>`;
}
const camButton = () => html`<button class="btn is-wide at-bottom" data-a="ia-cam">${ic('scan')}Digitalizar com IA</button>`;
// As fotos e o PDF do Ler com IA num campo que fecha pelo título; fechado, o nome do arquivo escolhido
export const fileField = (title, file, body) => html`<div class="form-field"><div class="lbl">${title}${file ? html`<span class="fl-val">· ${file.nome}</span>` : ''}</div><div class="ai-file">${body}</div></div>`;
const balanceOwners = () => [['', 'Vários'], ['meu', 'Meus'], ...peopleList().map(p => [p, p])];
function balanceInflow(notice) {
  const s = AIS, file = s.arquivo;
  return {
    titulo: s.pessoa && s.pessoa !== 'meu' ? `Atualizar investimentos de ${asText(s.pessoa)}` : 'Atualizar investimentos',
    corpo: html`${notice}<p class="da-intro short">O valor de agora de cada investimento. O aporte é a diferença para o valor de hoje.</p>
      <div class="form-field"><div class="lbl">De quem são</div><div class="chips" style="margin:0">${balanceOwners().map(([k, n]) =>
        k && k !== 'meu' ? personChip(n, s.pessoa === k, { 'data-a': 'ias-pessoa', 'data-v': k }) : html`<button class="chip${s.pessoa === k ? ' on' : ''}" data-a="ias-pessoa" data-v="${k}">${ic(k === 'varios' ? 'users' : 'user', 'ic-s')}${n}</button>`)}</div></div>
      ${fileField('Fotos ou PDF', file, file ? previousFile(file) : html`<button class="btn is-wide" data-a="ia-arq">${ic('image')}Escolher fotos ou PDF</button>${camButton()}`)}
      <div class="form-field"><label for="ia-txt">Ou cole a lista</label>
        <textarea id="ia-txt" class="inp" data-ias="texto" rows="6" placeholder="Ex.:&#10;Banco Lua, valor atualizado, R$ 500&#10;Cofrinho, valor atualizado, R$ 600" .value=${valorVivo(s.texto)}></textarea>
      </div>
      ${s.erro ? html`<div class="msg-error">${s.erro}</div>` : ''}`,
    pe: html`<button class="btn pri" data-a="ia-ler" ?disabled=${live(!file && !s.texto.trim())}>${ic('ia', 'ic-s')}Ler os saldos</button>`,
  };
}
// o dono que a IA leu ("carla") como está nos investimentos ("Carla"); "" é da própria pessoa
export function ownerOf(n) {
  const k = noAccent(n);
  if (!k || ['meu', 'minha', 'eu'].includes(k)) return '';
  return peopleList().find(p => noAccent(p) === k) || String(n).trim().replace(/^./, c => c.toUpperCase());
}
// quando a IA não achou o investimento, tenta pelo banco ou pelo nome, entre os do dono escolhido (só se houver um)
export function findInvBalance(it, person) {
  const ofOwner = i => !person || (person === 'meu' ? i.titular !== 'terceiros' : i.titular === 'terceiros' && i.terceiro === person);
  const n = noAccent(it.banco || it.nome);
  if (!n) return '';
  const cands = S.d.investimentos.filter(ofOwner).filter(i => { const b = noAccent(bankOf(i.banco)?.nome); return (b && (b === n || b.includes(n) || n.includes(b))) || noAccent(i.nome).includes(n); });
  return cands.length === 1 ? cands[0].id : '';
}
// a imagem (em JPG) ou o PDF escolhido, colado ou arrastado, pronto para a IA; null se não serve
export async function fileAI(file) {
  if (!file) return null;
  const pdf = file.type === 'application/pdf' || /\.pdf$/i.test(file.name);
  if (!pdf && !/^image\//.test(file.type)) { toast('Envie uma imagem ou um PDF.'); return null; }
  if (file.size > 15 * 1024 * 1024) { toast('O arquivo passa de 15 MB, o máximo para a IA ler.'); return null; }
  try {
    const dataUrl = pdf ? await readFile(file) : await jpgImage(file);
    return { nome: file.name || (pdf ? 'arquivo.pdf' : 'imagem.jpg'), pdf, dataUrl, foto: null };
  } catch (e) { toast(e.message); return null; }
}
export async function aiPickFile(file) {
  const a = await fileAI(file);
  if (!a || !AIS) return;
  AIS.arquivo = a;
  AIS.erro = ''; AIS.pedeSenha = false; AIS.senha = '';
  renderSheet();
}
// as fotos tiradas na hora (Digitalizar com IA) já vão para a leitura, como no ResolvIA
export function aiUsePhotos(photos) {
  if (!AIS || !photos.length) return;
  AIS.arquivo = { nome: photos.length > 1 ? 'Fotos da câmera' : 'Foto da câmera', pdf: false, dataUrl: photos[0], paginas: photos, foto: null };
  AIS.erro = '';
  aiRead();
}

export async function aiRead() {
  const s = AIS;
  s.erro = ''; s.etapa = 'lendo'; renderSheet();
  try {
    const body = { modo: 'auto', dica: s.dica, texto: s.texto };
    if (s.saldos) Object.assign(body, { saldos: true, pessoa: s.pessoa || '' });
    else if (s.soInvest) body.so_invest = true;
    if (s.ouvido && !s.arquivo) body.fala = true;
    if (s.arquivo && (s.arquivo.paginas || []).length > 1) body.anexos = s.arquivo.paginas.map(b64 => ({ b64 }));
    else if (s.arquivo) body.anexo = { b64: s.arquivo.dataUrl };
    if (s.arquivo && s.arquivo.pdf && s.pedeSenha && (s.senha || '').trim()) Object.assign(body, { senha: s.senha.trim(), guardar_senha: s.guardarSenha !== false, nome_arquivo: s.arquivo.nome });
    // muitas páginas não cabem num pedido só: vão alguns de cada vez, e o que a IA leu se junta
    const r = {};
    for (const pages of inRequests(body.anexos || [body.anexo].filter(Boolean))) {
      const part = await api.aiRead(body.anexos ? { ...body, anexos: pages } : body);
      for (const [k, v] of Object.entries(part)) r[k] = Array.isArray(v) ? [...(r[k] || []), ...v] : v || r[k];
      if (AIS !== s) return;  // Fechou esta leitura (e talvez já abriu outra): o que chega tarde não cai na janela de agora
    }
    if (s.pedeSenha && body.senha && body.guardar_senha) S.senhas = undefined;  // a senha nova entrou na lista
    aiResult(r);
  } catch (e) {
    if (AIS !== s) return;
    // PDF com senha: a folha pede a senha (e oferece guardar para as próximas faturas)
    if (e.codigo === 'senha_pdf') { s.pedeSenha = true; s.etapa = 'entrada'; s.erro = e.message; renderSheet(); setTimeout(() => { const i = $('#ai-password'); if (i) i.focus(); }, 60); return; }
    s.etapa = 'entrada'; s.erro = failedMsg('Não consegui ler.', e); renderSheet();
  }
}
// o que a IA leu vai para a conferência (também a fatura que chegou por e-mail e já foi lida no servidor)
export function aiResult(r) {
  const s = AIS;
  const entry = s.saldos || s.soInvest ? [] : r.lancamentos || [], invs = r.investimentos || [];
  for (const it of invs) {
    it.dono = ownerOf(it.dono);
    if (s.saldos) it.aporte = 0;
    if (!it.existente && (s.saldos || s.soInvest)) it.existente = findInvBalance(it, s.pessoa || it.dono);
  }
  if (!entry.length && !invs.length) { s.etapa = 'entrada'; s.erro = s.saldos ? 'A IA não encontrou nenhum saldo. Tente outro print ou cole a lista.' : s.soInvest ? 'A IA não encontrou investimento. Tente outra imagem ou cole o texto.' : 'A IA não encontrou gasto, recebimento, conta nem investimento. Tente outra imagem ou cole o texto.'; renderSheet(); return; }
  s.faltou = r.faltou || '';
  s.itens = entry.map((it, k) => Object.assign({ marcado: true, _k: k }, it)); // _k: a linha na leitura (a fatura que fica para conferir)
  s.invs = invs.map((it, k) => Object.assign({ marcado: true, _k: k }, it));
  s.vistos = aiSeen();
  if (s.itens.length) prepareCashReview();
  s.etapa = 'revisao';
  renderSheet();
}
// o campo da senha do PDF, quando o PDF tem senha e nenhuma cadastrada abriu
function pdfPasswordField() {
  const s = AIS;
  if (!s.pedeSenha || !s.arquivo || !s.arquivo.pdf) return '';
  return html`<div class="form-field ai-password"><label for="ai-password">Senha do PDF</label>
      <input id="ai-password" class="inp" data-ias="senha" .value=${valorVivo(s.senha || '')} autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="Ex.: os primeiros dígitos do CPF">
      ${keyRow('ias-guardar', s.guardarSenha !== false, 'Guardar para as próximas faturas', 'As próximas faturas com essa senha abrem sozinhas.', 'ias-guardar')}</div>`;
}
// a conta de um banco: no cartão, a que tem cartão (se houver); senão a primeira pessoa: de quem é o celular do aviso; a conta dela primeiro (igual
// ao _bankAccount do email_bills.py)
export const accountOfBank = (b, card, person) => { let cs = accounts().filter(c => c.banco === b.id);
  if (person) { const eh = c => noAccent(c.pessoa).split(' ')[0] === noAccent(person).split(' ')[0]; cs = [...cs.filter(eh), ...cs.filter(c => !eh(c))]; }
  return (card && cs.find(c => c.cartao)) || cs[0] || null; };
// o nome do banco que a IA viu, como na lista dos bancos comuns ("Banco Bradesco S.A." -> "Bradesco")
function seenBankName(name) {
  const n = noAccent(name);
  return bankNames().find(x => n.includes(noAccent(x))) || String(name || '').replace(/\s+/g, ' ').trim().slice(0, NAME);
}
// o crédito na fatura que é o pagamento dela (não é recebimento): Pagamento online, pagamento recebido, pagto, débito
// automático; a IA marca (pagamento_fatura) ou o nome diz, num recebimento no cartão ou numa fatura de cartão (igual ao calc.py)
export const RE_STATEMENT_PAY = /^(pagamento|pagto|pgto)\b|debito automatico|pagamento (recebido|online|da fatura|de fatura|efetuado)/;
const majorityCard = l => l.filter(x => x && x.cartao).length > l.length / 2;
export const isStatementPayment = (x, card) => x.pagamento_fatura === true || (x.tipo === 'receita' && (!!x.cartao || card) && RE_STATEMENT_PAY.test(noAccent(x.descricao)));
export function withoutStatementPayments(entry) {
  const l = (entry || []).filter(x => x && typeof x === 'object'), m = majorityCard(l);
  return l.filter(x => !isStatementPayment(x, m));
}
// a linha lida é igual a um destes lançamentos (o mesmo valor, até 2 dias de diferença e o mesmo começo do nome), ou ao fixo do mês já pago. A mesma
// parcela da mesma compra, até 20 dias e uns centavos (a primeira vem com os que sobram; igual ao parece_lancado do email_bills.py); e o id do banco
// (id_banco, do extrato): igual, é o mesmo; diferente, com o mesmo desenho, é outro
const drawingId = id => id.replace(/[0-9a-f]/gi, '0');
const sameId = (l, it) => !!it.id_banco && l.id_banco === it.id_banco;
const otherId = (l, it) => !!it.id_banco && !!l.id_banco && !sameId(l, it) && drawingId(l.id_banco) === drawingId(it.id_banco);
export const sameName = (a, b) => noAccent(a).slice(0, 4) === noAccent(b).slice(0, 4);
const rowDays = (l, it) => Math.abs(daysBetween(pData(l.data) || today(), pData(it.data) || today()));
function sameEntry(l, it, until) {
  if (l.tipo !== it.tipo) return false;
  const missing = Math.abs((+l.valor || 0) - it.valor);
  if (sameId(l, it)) return missing < 0.01 || rowDays(l, it) <= 5;
  const occasion = !!it.parcelas_total && l.parcela === `${it.parcela_atual}/${it.parcelas_total}`;
  return missing < (occasion ? 0.105 : 0.01) && sameName(l.descricao, it.descricao) && !otherId(l, it) && rowDays(l, it) <= (occasion ? 20 : until);
}
export const looksEntered = (ls, it) => ls.some(l => sameEntry(l, it, 2));
/* No extrato, cada linha procura o lançamento dela aqui, e cada lançamento explica uma linha só (duas compras iguais no mesmo dia são
   duas). O que já está pago, ou é compra no cartão, é «já lançado» (dup; ja: o nome daqui). O que estava a pagar ou a receber (o fixo do
   mês, a conta de água) leva a baixa (estava), em vez de entrar de novo; o aporte não: quem confirma escolhe o investimento.
   Na ordem: o id do banco; o nome e o valor, no dia e até 2 dias; só o valor, com outro nome (o banco escreve «PAG BOLETO NET», a casa,
   «Internet»), até 3 dias, ou até 10 no fixo e no que está a pagar; e o fixo que muda de valor (a luz), pelo nome. conta: a do
   extrato, quando o arquivo diz o banco */
const COMMON_NAME = /^(conta|boleto|fatura|mensal|pagamento|parcela|cartao)$/;
const innerName = (name, row) => { const n = descriptionKey(row); return descriptionKey(name).split(' ').some(p => p.length > 3 && !COMMON_NAME.test(p) && n.includes(p)); };
function findInApp(items, onCard, account) {
  if (!items.length) return;
  const yms = items.map(i => ymFrom(i.data)).sort(), usedItems = new Set(), waits = l => !l.pago && !l.cartao;
  const ls = mergePurchase(S.d.lancamentos.filter(l => !l.pulado)).concat(entriesBetween(addYm(yms[0], -1), addYm(yms[yms.length - 1], 1)).filter(o => o.virtual));
  const serve = (l, it) => l.tipo === it.tipo && !!l.cartao === onCard && !(account && l.conta && l.conta !== account) && !otherId(l, it);
  const almost = (l, it) => !(+l.valor > 0) || (it.valor > l.valor * 0.6 && it.valor < l.valor * 1.7);
  const ruleList = [
    (l, it) => sameId(l, it) && sameEntry(l, it, 5),
    (l, it) => sameEntry(l, it, 0),
    (l, it) => sameEntry(l, it, 2),
    (l, it) => l.tipo === it.tipo && Math.abs(netOf(l) - it.valor) < 0.01 && serve(l, it) && rowDays(l, it) <= (l.recorrencia || waits(l) ? 10 : 3),
    (l, it) => !!l.recorrencia && l.tipo === 'despesa' && waits(l) && almost(l, it) && serve(l, it) && innerName(l.descricao, it.descricao) && rowDays(l, it) <= 10,
  ];
  for (const ruleDef of ruleList) for (const it of items) {
    if (it.dup || it.estava) continue;
    const l = ls.filter(x => !usedItems.has(x) && ruleDef(x, it)).sort((x, y) => rowDays(x, it) - rowDays(y, it))[0];
    if (!l) continue;
    usedItems.add(l);
    if (!waits(l) || isContribution(l) || it.situacao === 'pendente') Object.assign(it, { dup: true, marcado: false, ja: l.descricao });
    else Object.assign(it, { estava: l, categoria: l.categoria || it.categoria, conta: l.conta || it.conta });
  }
}
const rowAccount = (d, l) => d.lancamentos.find(y => y.id === l.id || (l.recorrencia && y.recorrencia === l.recorrencia && y.competencia === l.competencia));
// a baixa: fica pago no dia e no valor do banco (com descontos ou partes, o valor dele já é o que caiu). false: a conta saiu nesse meio tempo
export function markPaidOff(d, it) {
  if (it.estava._partes) {  // A compra separada por categoria: todas as partes, cada uma com o valor e a categoria dela
    const ps = it.estava._partes.map(p => d.lancamentos.find(y => y.id === p.id)).filter(Boolean);
    for (const x of ps) Object.assign(x, { pago: true, data: it.data, conta: it.conta || '' }, it.id_banco ? { id_banco: it.id_banco } : {});
    return ps.length > 0;
  }
  const l = it.estava, mud = Object.assign({ pago: true, data: it.data, categoria: it.categoria, conta: it.conta || '' }, hasDiscounts(l) || hasParts(l) ? {} : { valor: it.valor },
    it.id_banco ? { id_banco: it.id_banco } : {});
  let x = rowAccount(d, l);
  if (x) Object.assign(x, mud);
  else if (l.virtual) d.lancamentos.push(x = materialize(l, mud));
  else return false;
  writeOffLinked(d, x);
  return true;
}
export function openWasThere(k) {
  const it = AIS && AIS.itens[k], l = it && it.estava;
  if (!l) return;
  const op = (v, iconName, t, sub) => html`<button class="op" data-a="ia-estava-usar" data-i="${k}" data-v="${v}"><div class="op-ic">${ic(iconName)}</div><div class="op-t"><b>${t}</b><span>${sub}</span></div>${!v === !!it.separado ? ic('check', 'chev') : ''}</button>`;
  openSheet(() => ({
    titulo: isRec(l) ? 'Estava a receber' : 'Estava a pagar', icone: 'clock',
    corpo: html`<p class="da-intro joined">${it.descricao} · ${brl(it.valor)}</p><div class="ai-fixed-list">
      ${op('1', 'check', `É ${asText(l.descricao)}, de ${fDataC(pData(l.data))}`, isRec(l) ? 'Fica como recebido.' : 'Fica como pago.')}
      ${op('', 'plus', 'Lançar separado', 'Vira outro lançamento.')}</div>`,
  }), null, true);
}
// na fatura, a parcela 3/10 vem com o dia da compra, dois meses antes: a data dela é a da vez. O fim é a compra mais nova das outras
// linhas; com o cartão (c), o dia em que ele fecha diz se a data da compra é de uma fatura antes desta (igual ao installment_dates do email_bills.py)
export function installmentDates(items, c) {
  const end = pData(items.filter(i => !(i.parcela_atual > 1)).map(i => i.data).sort().pop());
  if (end) for (const it of items) {
    if (!(it.parcela_atual > 1) || daysBetween(pData(it.data), end) <= 31 && !(c && statementOf(c, pData(it.data)) < statementOf(c, end))) continue;
    const occasion = sumMonths(it.data, it.parcela_atual - 1);
    if (daysBetween(end, pData(occasion)) <= 31) it.data = occasion;
  }
}
// no extrato da conta, o pagamento da fatura do cartão: com o cartão no app, as compras já contam. Pelo nome (a fatura do celular não
// é essa) ou pelo total de uma fatura daqui
const RE_PAID_STATEMENT = /^(pag\w*|pgto) (da |de )?fatura$|\b(pag\w*|pgto|gastos|deb\w*)\b.*\bcartao (de )?cred|\bfatura\b.*\bcartao\b/;
function paidStatement(it, statements) {
  return it.tipo === 'despesa' && accounts().some(c => c.cartao) && (RE_PAID_STATEMENT.test(noAccent(it.descricao))
    || statements.some(f => Math.abs(f.total - it.valor) < 0.01 && Math.abs(daysBetween(pData(f.dc), pData(it.data))) <= 10));
}
const postedRecurring = (ls, it) => !!it.fixo && ls.some(l => l.recorrencia === it.fixo && l.competencia === it.fixoMes && !l.pulado && l.pago && Math.abs((+l.valor || 0) - it.valor) < 0.01);
/* A mesma leitura (a fatura do e-mail, a foto da Conversa) conferida em dois aparelhos. O que o outro lançou depois que a conferência abriu aqui
   (vistos: o que havia nessa hora) não entra de novo: a linha fica desmarcada, e a pessoa confere; se era tudo, está feito. */
export const aiSeen = () => ({ lanc: new Set(S.d.lancamentos.map(l => l.id)), inv: new Map(S.d.investimentos.map(i => [i.id, todayValue(i)])) });
export function checkRepeated(d, s, ml, mi) {
  if (!s.vistos) return;
  const newOnes = mergePurchase(d.lancamentos.filter(l => !s.vistos.lanc.has(l.id)));
  const didPost = it => looksEntered(newOnes, it) || postedRecurring(d.lancamentos, it) || (it.estava && !it.separado && !!(rowAccount(d, it.estava) || {}).pago);
  const didApply = it => {
    const ex = it.existente && d.investimentos.find(i => i.id === it.existente);
    if (ex) return it.aporte > 0 && !(it.valor > 0) && Math.abs(todayValue(ex) - s.vistos.inv.get(ex.id) - it.aporte) < 0.01;  // o saldo lido não soma: pode gravar de novo
    return d.investimentos.some(i => !s.vistos.inv.has(i.id) && noAccent(i.nome) === noAccent(it.nome) && Math.abs((+i.valor || 0) - it.valor) < 0.01);
  };
  const rep = [...ml.filter(it => !it.dup && didPost(it)), ...mi.filter(it => !it.dup && didApply(it))];
  if (!rep.length) return;
  for (const it of rep) Object.assign(it, { dup: true, marcado: false });
  if (rep.length < ml.length + mi.length) refuse();
  refuse('Já foi salvo em outro aparelho.', true);
}
export function prepareCashReview() {
  const s = AIS;
  const card = s.itens.filter(i => i.cartao).length > s.itens.length / 2;
  const bankName = (s.itens.find(i => i.banco) || {}).banco;
  const b = bankByName(bankName);
  const cs = accounts();
  // a IA viu um banco que não está cadastrado (a fatura de um banco que ainda não está em Bancos): fica sem conta, com
  // o botão para cadastrar ali mesmo, em vez de cair noutro banco
  s.bancoNovo = bankName && !b ? seenBankName(bankName) : '';
  s.cartaoMaioria = card;
  const account = b ? accountOfBank(b, card, s.extrato && s.itens[0].pessoa) : s.bancoNovo ? null : (card ? cs.find(c => c.cartao) : null) || cs[0];
  s.conta = account?.id || '';
  s.cartao = card && !!account?.cartao;
  installmentDates(s.itens, s.cartao ? account : null);
  const yms = s.itens.map(i => ymFrom(i.data)).sort(), ofAccount = !!s.extrato && !card;
  const statements = ofAccount ? statementsOf(entriesBetween(addYm(yms[0], -1), addYm(yms[yms.length - 1], 1))) : [];
  const fromHere = mergePurchase(S.d.lancamentos);
  for (const it of s.itens) {
    // cada linha com a sua conta: a do banco que a IA viu nela (no cartão, se ela viu compra no cartão e a conta tem
    // cartão); um banco que não está cadastrado, sem conta; sem banco, a de todos
    const bi = bankByName(it.banco);
    const ci = bi && accountOfBank(bi, it.cartao, it.pessoa);
    it.conta = (ci || (it.banco && !bi ? null : account))?.id || '';
    // A receita no cartão é o estorno (desconta da fatura); o pagamento da própria fatura, não
    it.noCartao = !isStatementPayment(it, card) && !!accountOf(it.conta)?.cartao && (ci ? it.cartao === true : s.cartao && it.cartao !== false);
    if (!it.categoria || it.categoria === 'c-outros-receb' || it.categoria === 'c-outros-gastos') it.categoria = learnedCategory(it.tipo, it.descricao) || it.categoria;
    if (!it.categoria) it.categoria = it.tipo === 'receita' ? 'c-outros-receb' : 'c-outros-gastos';
    // O Salário (fixo, sempre lá) não é a sobra de um recebimento que a IA não soube dizer
    if (!S.d.categorias.some(c => c.id === it.categoria)) it.categoria = S.d.categorias.find(c => c.tipo === it.tipo && c.id !== SALARY)?.id || '';
    it.dup = !s.extrato && looksEntered(fromHere, it);
    if (it.dup) it.marcado = false;
    // o pagamento da própria fatura (a IA marca, ou o nome diz: Pagamento online, pagamento recebido...): fica desmarcado, no fim
    it.desconsiderado = isStatementPayment(it, card) || (ofAccount && paidStatement(it, statements));
    if (it.desconsiderado) it.marcado = false;
  }
  if (s.extrato) findInApp(s.itens.filter(i => !i.desconsiderado), card, b ? s.conta : '');
  // a fatura de um remetente ligado a um fixo (Sempre é um fixo): a primeira despesa vai para o fixo do mês, na
  // conta e na categoria dele; já lançada e paga com o mesmo valor, parece já lançada
  const r = s.fixoEmail && S.d.recorrencias.find(x => x.id === s.fixoEmail), target = r && s.itens.find(i => i.tipo === 'despesa');
  if (target) {
    Object.assign(target, { fixo: r.id, fixoNome: r.descricao, fixoMes: ymFrom(target.data) });
    target.dup = postedRecurring(S.d.lancamentos, target);
    if (r.categoria && S.d.categorias.some(c => c.id === r.categoria)) target.categoria = r.categoria;
    if (r.conta && accountOf(r.conta)) { target.conta = r.conta; target.noCartao = !!r.cartao && !!accountOf(r.conta).cartao; }
    target.marcado = !target.dup;
  }
}
