/* A Conversa. */
import { FALTA, FORA_DO_AR, SEM_REDE, faltaJanela, faltou, naoDeu } from "../api/server.js";
import { abrirCamera } from "../components/camera.js";
import { ic } from "../components/date-field.js";
import { semAcento } from "../components/photos.js";
import { BUSCA, CONFIG_ABAS, MAIS_TELAS, iaOn, rotIc } from "../components/search.js";
import { FOLHA, abrirFolha, fecharFolha, pintarFolha } from "../components/sheet.js";
import { IAS, setIAS, vozPronta } from "../components/voice.js";
import { $, DEMO, noCelular } from "../core/constants.js";
import { irPara } from "../core/render.js";
import { api, persistir } from "../core/save.js";
import { S } from "../core/state.js";
import { acharLanc, addYm, catDe, ehAporte, ehRec, lancamentosEntre, saldoCaixa } from "../helpers/cash-math.js";
import { brl, clone, fData, fDataC, hoje, iso, pData, parseNum, store } from "../helpers/format.js";
import { rotuloTaxa, valorHoje } from "../helpers/investments-math.js";
import { emTexto, html, live, nothing, pedacos, trechos, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { GravadorSimulado } from "../shared/voice-demo.js";
import { Gravador, VOZ_MAX_S, VOZ_TAXA, erroMicrofone } from "../shared/voice-recorder.js";
import { arquivoIA, conferirRepetidos, donoDe, iaVistos, montarIA, prepararRevisaoCaixa } from "./ai-reader.js";
import { aplicarIACaixa, aplicarIAInvest } from "./ai-review.js";
import { invsDoAporte } from "./entry-form-parts.js";
import { bensOn } from "./house-goods.js";
import { abrirPagar, faturaPorChave, mutPagar, mutPagarFatura, pagarFatura } from "./pay.js";
import { finOn } from "./purchase-simulator.js";
import { reembOn } from "./refunds.js";
import { REL_ABAS } from "./report.js";

/* ------------------------------------------------------------------ Conversar com a IA (o balão ao lado do microfone) */
// A conversa fica guardada no app (as últimas mensagens). A IA vê os dados e o que está na tela aberta. Quando a pessoa pede
// para lançar, pagar ou atualizar um saldo, a IA propõe e o cartão da ação pede Confirmar; Editar abre a janela de sempre
// (a conferência da leitura por IA ou a de pagar) por cima da conversa, e volta para ela.
export let CH = null, CHG = null, chTimer = null;
export const chatPronto = () => iaOn() && (DEMO || !S.ia || S.ia.pronta !== false);
export const botaoChat = () => chatPronto() ? html`<button class="mic-top" data-a="chat" aria-label="Conversar com a IA" title="Conversar com a IA">${ic('chat')}<span class="top-lbl">Conversar</span></button>` : '';
// as primeiras de cada aba (as outras vêm de perguntasDoApp)
const CH_SUGESTOES = {
  caixa: ['Onde eu mais gastei este mês?', 'Quais contas ainda faltam pagar este mês?'],
  investimentos: ['Quanto rende a carteira por mês?', 'O que vence primeiro nos investimentos?', 'Qual investimento rende mais?'],
  mais: ['O que dá para fazer no GerencIA?'],
};
/* Perguntas prontas: as da aba até a pessoa editar (Editar perguntas, guardadas no aparelho em gerencia.perguntas);
   na conversa vazia ficam à vista, e o ✨ ao lado da caixa abre as mesmas a qualquer momento */
const PERG = 'gerencia.perguntas';
/* 6 perguntas à vista (as da aba primeiro) e, em Editar perguntas, mais 20 modelos (um toque põe); as dos bens da casa, das milhas e dos benefícios
   só quando o app tem. Só perguntas que valem em qualquer casa, sem valores, contas ou itens inventados */
function perguntasDoApp() {
  const d = S.d || {}, ben = d.beneficios || [], q = (t, ok = true) => (ok ? [t] : []);
  const milhas = ben.some(b => b && b.tipo === 'milhas'), outros = ben.some(b => b && b.tipo !== 'milhas');
  return [
    'Como estão minhas finanças este mês?', 'Quais contas vencem esta semana?', 'Onde eu mais gastei este mês?', 'Quanto sobrou este mês?',
    'Qual é o meu patrimônio hoje?', 'Quanto tenho em caixa hoje?', 'Tem alguma conta atrasada?',
    'Quanto está a fatura do cartão?', 'Quais são os meus gastos fixos?', 'Quanto gastei em cada categoria este mês?', 'Quanto eu recebi este mês?',
    'Quais compras parceladas ainda faltam?', 'Quanto rende a carteira por mês?', 'O que vence primeiro nos investimentos?', 'Qual investimento rende mais?',
    'Quanto tenho com liquidez diária?', ...q('Quanto valem os bens da casa?', bensOn()), ...q('Quantas milhas eu tenho?', milhas),
    ...q('Quais benefícios eu ainda não usei?', outros), 'Quanto posso gastar até o fim do mês?', 'Compara este mês com o anterior',
    'Qual categoria subiu mais?', 'Como faço para dividir um gasto?', 'Me dá três dicas para gastar menos', 'Quanto vou ter daqui a um ano?',
    'Quais contas ainda faltam pagar este mês?', 'Qual foi o maior gasto do mês?', 'Tem alguma assinatura que eu possa cortar?', 'Quanto guardo de outras pessoas?',
  ];
}
export const perguntasPadrao = () => [...new Set([...(CH_SUGESTOES[S.ui.tab] || []), ...perguntasDoApp()])].slice(0, 6);
const perguntasModelos = () => { const at = perguntasPadrao(); return perguntasDoApp().filter(t => !at.includes(t)).slice(0, 20); };
export function perguntasChat() {
  try {
    const v = JSON.parse(localStorage.getItem(PERG) || 'null');
    if (Array.isArray(v)) return v.filter(x => typeof x === 'string' && x.trim());
  } catch { /* sem o armazenamento do aparelho: as da aba */ }
  return perguntasPadrao();
}
export function guardarPerguntas(lista) {
  try { if (lista == null) localStorage.removeItem(PERG); else localStorage.setItem(PERG, JSON.stringify(lista)); } catch { /* modo privado */ }
}
// Em Editar perguntas, Perguntas prontas e Mais perguntas fecham num toque no título, com a seta no canto (o aparelho lembra, em
// gerencia.perguntas-fechadas); de início, as duas abertas. Um toque numa pergunta muda o texto dela.
function edFechadas() {
  const v = store.get('perguntas-fechadas', []);
  return new Set(Array.isArray(v) ? v : []);
}
export function edDobrar(k) {
  const f = edFechadas();
  if (f.has(k)) f.delete(k); else f.add(k);
  store.set('perguntas-fechadas', [...f]);
}
const edCab = (k, icone, titulo, fechada, cls = '') => html`<button type="button" class="ch-ed-h ch-ed-dobra${cls}" data-a="ch-ed-dobra" data-v="${k}" aria-expanded="${!fechada}">${ic(icone, 'ic-s')}<span>${titulo}</span><span class="ch-ed-seta" aria-hidden="true">${ic('chev', 'ic-s')}</span></button>`;
function blocoPerguntas() {
  const ed = CH.editando;
  const F = edFechadas();
  if (ed) return html`<div class="ch-ed">${edCab('prontas', 'edit', `Perguntas prontas (${ed.lista.length})`, F.has('prontas'))}
      ${F.has('prontas') ? '' : html`${ed.lista.map((q, i) => html`<div class="ch-ed-lin"><textarea class="ch-ed-txt" data-ch-ed="${i}" rows="${Math.min(4, Math.max(1, Math.ceil(q.length / 32)))}" maxlength="120" enterkeyhint="done" data-size="off" aria-label="Mudar “${q}”" .value=${valorVivo(q)}></textarea><button class="icbtn" data-a="ch-ed-tirar" data-v="${i}" aria-label="Tirar “${q}”" title="Tirar">${ic('x')}</button></div>`)}
      <div class="ch-ed-nova"><input id="ch-ed-txt" class="inp" data-ch="rascunho" maxlength="120" placeholder="Nova pergunta" aria-label="Nova pergunta" enterkeyhint="done" .value=${valorVivo(ed.rascunho || '')}>
        <button class="btn nova" data-a="ch-ed-add">${ic('plus')}Adicionar</button></div>`}
      ${((mais) => mais.length ? html`${edCab('mais', 'ia', `Mais perguntas (${mais.length})`, F.has('mais'), ' ch-ed-mais')}
        ${F.has('mais') ? '' : mais.map(q => html`<button class="ch-ed-lin ch-ed-modelo" data-a="ch-ed-por" data-v="${q}" aria-label="Pôr “${q}”"><span>${q}</span><span class="ch-ed-mais-ic">${ic('plus')}</span></button>`)}` : '')(
        perguntasModelos().filter(q => !ed.lista.includes(q)))}
      <div class="ch-ed-bts"><button class="btn" data-a="ch-ed-padrao">${ic('rotate-ccw')}Padrão</button><button class="btn pri" data-a="ch-ed-pronto">${ic('check')}Pronto</button></div></div>`;
  const lista = perguntasChat();
  return html`${lista.length ? html`<div class="ch-sug">${lista.map(t => html`<button class="chip" data-a="ch-sug" data-v="${t}">${ic('ia', 'ic-s')}${t}</button>`)}</div>` : ''}
    <button class="ch-ed-abrir" data-a="ch-ed-abrir">${ic('edit', 'ic-s')}Editar perguntas</button>`;
}
export function perguntaNova() {
  const ed = CH && CH.editando, t = ed && (ed.rascunho || '').trim();
  if (!t) return;
  ed.lista.push(t); ed.rascunho = ''; pintarFolha();
  const inp = $('#ch-ed-txt'); if (inp) inp.focus();
}
// Tirar foto, Escolher fotos e Escolher arquivo: até 6 fotos e PDFs, que vão junto com a próxima mensagem; vários de uma vez, os PDFs junto com as
// fotos, e o Adicionar mais traz outro do mesmo jeito
const CH_MAX_ARQ = 6;
export async function anexarChat(files) {
  if (!CH) return;
  for (const f of files) {
    if (CH.anexos.length >= CH_MAX_ARQ) { toast(`Até ${CH_MAX_ARQ} arquivos por mensagem.`); break; }
    const a = await arquivoIA(f);
    if (!a || !CH) continue;
    CH.anexos.push(a);
  }
  if (CH) { CH.erro = ''; pintarFolha(1e9); }
}
function fotosNoChat(fotos) {
  if (!CH) return;
  const cabem = CH_MAX_ARQ - CH.anexos.length, n0 = CH.anexos.length;
  if (fotos.length > cabem) toast(`Até ${CH_MAX_ARQ} arquivos por mensagem.`);
  fotos.slice(0, Math.max(0, cabem)).forEach((f, i) => CH.anexos.push({ nome: `Foto ${n0 + i + 1}.jpg`, pdf: false, dataUrl: f }));
  CH.erro = ''; pintarFolha(1e9);
}
export function anexoDe(fonte) {
  if (!CH) return;
  CH.menu = false; CH.fonte = fonte; pintarFolha();
  if (fonte === 'camera') abrirCamera(fotosNoChat);
  else escolherVarios(fonte === 'galeria' ? 'image/*' : 'image/*,application/pdf').then(anexarChat);
}
// O app do Home Assistant no Android perde o que se escolhe com multiple; lá, uma foto de cada vez
const haAndroid = () => /Home Assistant\//.test(navigator.userAgent) && /Android/.test(navigator.userAgent);
function escolherVarios(accept) {
  return new Promise(res => {
    const inp = document.createElement('input');
    inp.type = 'file'; inp.accept = accept; inp.multiple = !haAndroid(); inp.style.display = 'none';
    inp.onchange = () => { res([...(inp.files || [])]); inp.remove(); };
    document.body.appendChild(inp); inp.click();
  });
}
export function abrirChat() {
  if (CH) return;
  CH = { msgs: null, texto: '', enviando: false, erro: '', rec: 'off', anexos: [], fonte: '', menu: false, rapidas: false, editando: null };
  FALTA.delete('chat');
  abrirFolha(montarChat, () => { pararDitado(); CH = null; FALTA.delete('chat'); SEM_REDE.fazer.delete('chat'); });
  carregarChat();
}
// As mensagens de antes que não vieram: a frase na janela, com o Tentar de novo, e sozinha na volta da conexão
function carregarChat() {
  const s = CH;
  api.chat().then(r => { if (CH !== s || s.msgs) return; s.msgs = r.mensagens || []; pintarFolha(1e9); focarChat(); })
    .catch(e => { if (CH !== s || s.msgs) return; faltou('chat', e.semRede ? e : new Error(naoDeu('Não consegui abrir a conversa.', e).trim()), carregarChat); pintarFolha(); });
}
// no celular o teclado só abre quando a pessoa toca no campo (senão cobre a conversa)
function focarChat() { requestAnimationFrame(() => { const t = $('#ch-txt'); if (t && !matchMedia('(pointer: coarse)').matches) t.focus(); }); }
export function ajustarAlturaChat(t) { t.style.height = 'auto'; t.style.height = Math.min(t.scrollHeight, 132) + 'px'; }
// o que a IA escreve: **negrito**, listas com "- " e parágrafos; nada de HTML vindo dela
function fmtIA(t) {
  const bold = s => trechos(s, /\*\*(.+?)\*\*/g, m => html`<b>${m[1]}</b>`), blocks = [];
  let items = null;
  for (const l of String(t || '').split('\n')) {
    const m = /^\s*[-•*]\s+(.*)$/.exec(l);
    if (m) { if (!items) blocks.push(items = []); items.push(html`<li>${bold(m[1])}</li>`); continue; }
    items = null;
    if (l.trim()) blocks.push(html`<p>${bold(l)}</p>`);
  }
  return pedacos(blocks.map(b => Array.isArray(b) ? html`<ul>${b}</ul>` : b));
}
const CH_FEITO = { lancamentos: 'Lançado', investimentos: 'Atualizado', pagar: 'Pago' };
// feito: o cartão já confirmado não recalcula o antes → depois (o valor de hoje já mudou)
function linhasAcaoChat(g, lista, feito) {
  const li = (t, sub, v, cls) => html`<li><span>${t}${sub ? html`<small>${sub}</small>` : ''}</span><b class=${cls || nothing}>${v}</b></li>`;
  if (g === 'lancamentos') return pedacos(lista.map(it => li(emTexto(it.descricao) + (it.parcelas_total ? ` · ${it.parcela_atual}/${it.parcelas_total}` : ''),
    [it.data === iso(hoje()) ? 'hoje' : fData(pData(it.data)), catDe(it.categoria)?.nome, it.cartao ? (it.tipo === 'receita' ? 'estorno no cartão' : 'no cartão') : '', it.situacao === 'pendente' ? (it.tipo === 'receita' ? 'a receber' : 'a pagar') : ''].filter(Boolean).join(' · '),
    brl(it.valor), it.tipo === 'receita' ? 'ent' : 'sai')));
  if (g === 'investimentos') return pedacos(lista.map(it => {
    const ex = it.existente && S.d.investimentos.find(i => i.id === it.existente);
    if (ex && it.aporte > 0 && !(it.valor > 0)) return li(`Aplicar em ${emTexto(ex.nome)}`, feito ? '' : `${brl(valorHoje(ex))} → ${brl(valorHoje(ex) + it.aporte)}`, '+ ' + brl(it.aporte), 'ent');
    if (ex) return li(`Saldo de ${emTexto(ex.nome)}`, feito ? '' : `hoje ${brl(valorHoje(ex))}`, brl(it.valor));
    return li(`Novo: ${emTexto(it.nome)}`, [it.banco, rotuloTaxa(it)].filter(Boolean).join(' · '), brl(it.valor || it.aporte));
  }));
  return pedacos(lista.map(it => li(it.descricao, `vence ${fDataC(pData(it.vencimento))}${Math.abs(it.valor - it.valor_conta) > 0.005 ? ` · conta de ${brl(it.valor_conta)}` : ''}`, brl(it.valor), 'sai')));
}
function cartaoAcaoChat(m, g, i) {
  const chave = i == null ? g : `${g}.${i}`;
  const est = (m.estado || {})[chave];
  const lista = i == null ? m.acoes[g] : [m.acoes[g][i]];
  const titulo = g === 'pagar' ? (lista[0].tipo === 'fatura' ? 'Pagar fatura' : 'Pagar conta') : g === 'lancamentos' ? (lista.length > 1 ? `Lançar ${lista.length}` : 'Lançar') : 'Investimentos';
  const pe = est === 'feito' ? html`<p class="ch-feito">${ic('check', 'ic-s')}${CH_FEITO[g]}</p>` : est === 'dispensado' ? html`<p class="ch-feito off">Deixado de lado</p>`
    : html`<div class="ch-bts"><button class="btn" data-a="ch-editar" data-id="${m.id}" data-g="${chave}">${ic('edit')}Editar</button><button class="btn pri" data-a="ch-ok" data-id="${m.id}" data-g="${chave}">${ic('check')}Confirmar</button></div>`;
  return html`<div class="ch-acao${est ? ' ' + est : ''}" data-g="${chave}"><p class="ch-acao-t">${titulo}</p><ul class="ch-itens">${linhasAcaoChat(g, lista, est === 'feito')}</ul>${pe}</div>`;
}
function acoesChatHTML(m) {
  const a = m.acoes || {};
  return pedacos([a.lancamentos?.length ? cartaoAcaoChat(m, 'lancamentos') : '', a.investimentos?.length ? cartaoAcaoChat(m, 'investimentos') : '',
    ...(a.pagar || []).map((_, i) => cartaoAcaoChat(m, 'pagar', i))]);
}
// As telas que a resposta diz, cada uma com o Abrir (o open-path.js, igual em todos os apps, abre a tela, a aba e o cartão e mostra o lugar)
const mapaTelas = (nomes = []) => ({
  telas: Object.entries(MAIS_TELAS).filter(([k]) => (k !== 'financia' || finOn()) && (k !== 'reembolsos' || reembOn())), abas: CONFIG_ABAS, config: 'config',
  abre: (tela, aba) => {
    if (FOLHA) fecharFolha();
    if (aba) S.ui.maisAba = aba;
    if (tela === 'relatorio') S.ui.relAba = (REL_ABAS.find(([, n]) => n === nomes[2]) || REL_ABAS[0])[0];
    delete BUSCA.config; delete BUSCA['mais-' + tela];  // a busca de antes esconderia o lugar
    irPara('mais', null, tela);
  },
  raiz: () => document, fora: '#lado, #nav, #folhas, #toast, .abas-wrap.cfg', cor: 'var(--accent)' });
window.abreCaminho.mapa = mapaTelas;  // o teste abre cada caminho do manual
export const abrirCaminho = v => { const nomes = v.split('/').map(decodeURIComponent).filter(Boolean).slice(0, 8); window.abreCaminho.ir(nomes, mapaTelas(nomes)); };
const telasDaResposta = m => pedacos((m.caminhos || []).filter(c => window.abreCaminho.sabe(c, mapaTelas())).map(c => html`<div class="ch-tela">${rotIc('map-pin')}
    <span class="ch-tela-t"><b>${c[c.length - 1]}</b><small>${c.slice(0, -1).join(' › ')}</small></span><button class="btn out" data-a="ch-abrir" data-v="${c.map(encodeURIComponent).join('/')}">${ic('chev')}Abrir</button></div>`));
export function montarChat() {
  const s = CH, on = s.rec === 'on', ocupado = chatBusy(s);
  let corpo;
  if (!s.msgs) corpo = faltaJanela('chat') || html`<div class="ia-lendo"><span class="giro"></span><p>Abrindo a conversa…</p></div>`;
  else {
    const vazio = s.msgs.length ? '' : html`<div class="ch-vazio"><p>Pergunte sobre o que está na tela, peça para lançar, pagar ou atualizar um saldo, ou converse sobre outro assunto.</p>
      ${blocoPerguntas()}</div>`;
    const msgs = pedacos(s.msgs.map(m => m.papel === 'eu'
      ? html`<div class="ch-msg eu"><div class="ch-bolha">${(m.anexos || []).map(n => html`<span class="ch-anexo">${ic('file', 'ic-s')}${n}</span>`)}${m.fala ? ic('mic', 'ic-s') : ''}${trechos(m.texto, /\n/g, () => html`<br>`)}</div></div>`
      : html`<div class="ch-msg ia"><div class="ch-bolha">${fmtIA(m.texto)}</div>${acoesChatHTML(m)}${telasDaResposta(m)}</div>`));
    corpo = html`<div class="ch-lista">${vazio}${msgs}${s.enviando ? html`<div class="ch-msg ia"><div class="ch-bolha ch-pensando" aria-label="Pensando"><span></span><span></span><span></span></div></div>` : ''}</div>`;
  }
  const ph = on ? 'Ouvindo… toque no visto quando terminar' : s.rec === 'starting' ? 'Abrindo o microfone…' : s.rec === 'transcrevendo' ? 'Transcrevendo…' : 'Escreva para a IA';
  // o clipe (Tirar foto, Escolher fotos, Escolher arquivo) à esquerda; o ✨ das perguntas prontas com a conversa andando; o botão redondo da direita:
  // o microfone com a caixa vazia (ouvindo, o visto), o Enviar com texto ou arquivo; Ouvindo, o clipe dá lugar ao Cancelar (o microfone para e nada
  // é transcrito nem enviado)
  const rap = !ocupado && s.msgs && s.msgs.length && !s.anexos.length, aberto = rap && (s.rapidas || s.editando);
  const menu = s.menu && !ocupado ? html`<div class="ch-menu" role="menu">
      <button class="ch-op" role="menuitem" data-a="ch-camera">${ic('camera')}Tirar foto</button>
      <button class="ch-op" role="menuitem" data-a="ch-galeria">${ic('image')}Escolher fotos</button>
      <button class="ch-op" role="menuitem" data-a="ch-arquivo">${ic('file')}Escolher arquivo</button></div>` : '';
  const prev = s.anexos.length ? html`<div class="ch-prevs">${s.anexos.map((a, i) => html`<div class="ch-prev">${a.pdf ? html`<span class="ia-pdf">${ic('file')}</span>` : html`<img src="${a.dataUrl}" alt="" width="36" height="36" decoding="async">`}<span>${a.nome}</span><button class="icbtn" data-a="ch-anexo-rm" data-v="${i}" aria-label="Tirar ${a.nome}" tabindex="-1">${ic('x')}</button></div>`)}${s.anexos.length < CH_MAX_ARQ && !ocupado ? html`<button class="ch-mais" data-a="ch-mais">${ic('plus', 'ic-s')}<span>Adicionar mais</span></button>` : ''}</div>` : '';
  const pe = html`<div class="ch-pe">${aberto ? html`<div class="ch-rapidas">${blocoPerguntas()}</div>` : ''}${menu}${prev}${s.erro ? html`<div class="msg-erro">${s.erro}</div>` : ''}<div class="ch-campo">
        ${on ? html`<button class="icbtn ch-cancelar" data-a="ch-mic-cancelar" aria-label="Cancelar: não enviar o que falei" title="Cancelar">${ic('x')}<span class="cb-n">Cancelar</span></button>` : ''}
        ${ocupado ? '' : html`<button class="icbtn ch-clip${s.menu ? ' on' : ''}" data-a="ch-menu" aria-label="Anexar" title="Anexar" aria-expanded="${s.menu ? 'true' : 'false'}" ?disabled=${s.enviando}>${ic('clip')}<span class="cb-n">Anexar</span></button>`}
        <textarea id="ch-txt" data-ch="texto" rows="1" data-size="off" enterkeyhint="${noCelular() ? 'enter' : 'send'}" aria-label="Mensagem para a IA" placeholder="${ph}" ?disabled=${ocupado} .value=${valorVivo(s.texto)}></textarea>
        ${rap ? html`<button class="icbtn ch-qbt${aberto ? ' on' : ''}" data-a="ch-rapidas" aria-label="Perguntas prontas" title="Perguntas prontas" aria-expanded="${aberto ? 'true' : 'false'}">${ic('ia')}<span class="cb-n">Perguntas prontas</span></button>` : ''}
        ${botaoFalar2()}${botaoChat1()}</div></div>`;
  return {
    titulo: 'Conversa',
    cab: s.msgs && s.msgs.length ? html`<button class="icbtn" data-a="ch-nova" aria-label="Nova conversa" title="Nova conversa">${ic('edit')}</button>` : '',
    corpo, pe,
    depois: el => { const t = $('#ch-txt', el); if (t) ajustarAlturaChat(t); },
  };
}
// com um arquivo e a caixa vazia, o Falar ao lado do Enviar: o que se fala vai junto com os arquivos
export function botaoFalar2() {
  const s = CH;
  return s && vozPronta() && s.rec === 'off' && s.anexos.length && !s.texto.trim()
    ? html`<button class="icbtn ch-mic ch-falar2" data-a="ch-mic" aria-label="Falar: junto com os arquivos" title="Falar" ?disabled=${s.enviando}>${ic('mic')}<span class="cb-n">Falar</span></button>` : '';
}
const chatBusy = s => ['on', 'starting', 'transcrevendo'].includes(s.rec);
export const chatMainAction = () => vozPronta() && (chatBusy(CH) || (!CH.texto.trim() && !CH.anexos.length)) ? 'ch-mic' : 'ch-enviar';
function botaoChat1() {
  const s = CH, on = s.rec === 'on', ocupado = chatBusy(s);
  if (chatMainAction() === 'ch-mic')
    return html`<button class="icbtn ch-mic ch-pri${on ? ' on' : ''}" data-a="ch-mic" aria-label="${on ? 'Pronto: enviar o que falei' : 'Falar'}" ?disabled=${s.rec === 'transcrevendo' || s.enviando || s.rec === 'starting'}>${ic(on ? 'check' : 'mic')}<span class="cb-n">${on ? 'Pronto' : 'Falar'}</span></button>`;
  return html`<button class="icbtn ch-env ch-pri" data-a="ch-enviar" aria-label="Enviar" ?disabled=${live(!!(s.enviando || ocupado || !(s.texto.trim() || s.anexos.length)))}>${ic('send')}<span class="cb-n">Enviar</span></button>`;
}
// o texto da tela que a pessoa está vendo vai junto: "sobre o que está aqui" funciona
function textoTela() {
  const app = $('#app');
  return app ? app.innerText.replace(/[ \t]+/g, ' ').replace(/\n\s*\n+/g, '\n').trim().slice(0, 3000) : '';
}
/* A resposta que se perde no caminho (o celular bloqueou com a IA pensando, a rede trocou, o endereço de fora da casa cortou a espera): o servidor
   já fez o que foi pedido e guardou. A tela manda de novo, com o mesmo número, e ele faz uma vez só (o only_once.py). Se nem assim vier, o texto volta
   para o campo, e o Enviar leva o mesmo número */
const CHAT_ESPERAS = [600, 1800, 4000];
let chatPerdida = null;  // {oQue, pedido}: a mensagem que ficou sem resposta
async function chatMandar(corpo) {
  const oQue = JSON.stringify([corpo.texto, (corpo.anexos || []).map(a => [a.nome, a.b64.length])]);
  const pedido = chatPerdida && chatPerdida.oQue === oQue ? chatPerdida.pedido : Date.now().toString(36) + Math.random().toString(36).slice(2);
  for (let i = 0; ; i++) {
    try {
      const r = await api.chatEnviar({ ...corpo, pedido });
      chatPerdida = null;
      return r;
    } catch (e) {
      chatPerdida = e.semRede ? { oQue, pedido } : null;
      if (!e.semRede || e.curto === FORA_DO_AR.sessao[0] || i >= CHAT_ESPERAS.length) throw e;
      await new Promise(ok => setTimeout(ok, CHAT_ESPERAS[i]));
    }
  }
}
export async function enviarChat(texto, fala) {
  const s = CH;
  texto = String(texto || '').trim();
  const anexos = s ? s.anexos : [];
  if (!s || s.enviando || !(texto || anexos.length) || !(s.msgs || FALTA.has('chat'))) return;
  const antes = s.msgs, temp = { id: 'enviando', papel: 'eu', texto, fala: !!fala, anexos: anexos.map(a => a.nome) };
  Object.assign(s, { msgs: [...antes || [], temp], enviando: true, erro: '', texto: '', anexos: [], menu: false, rapidas: false, editando: null });
  pintarFolha(1e9);
  try {
    const corpo = { texto, tela: textoTela(), aba: S.ui.tab, fala: !!fala };
    if (anexos.length) corpo.anexos = anexos.map(a => ({ nome: a.nome, b64: a.dataUrl }));
    const r = await chatMandar(corpo);
    if (CH !== s) return;
    s.msgs = r.mensagens || [];
  } catch (e) {
    if (CH !== s) return;
    s.msgs = antes && s.msgs.filter(m => m !== temp);  // as de antes não tinham vindo: a frase continua ali
    s.texto = texto; // o que foi escrito (ou falado) volta para o campo, para mandar de novo
    if (anexos.length) s.anexos = anexos;
    s.erro = e.message || 'Não consegui falar com a IA.';
  }
  s.enviando = false;
  pintarFolha(1e9);
}
export async function comecarDitado() {
  if (!CH || CHG || CH.rec !== 'off') return;
  Object.assign(CH, { rec: 'starting', erro: '' });
  pintarFolha();
  const s = CH;
  let g = DEMO && !(navigator.mediaDevices && navigator.mediaDevices.getUserMedia) ? new GravadorSimulado() : new Gravador();
  CHG = g;
  try { await g.start(); }
  catch (err) {
    g.cancel(); CHG = null;
    if (!DEMO) { if (CH === s) { s.rec = 'off'; s.erro = erroMicrofone(err); pintarFolha(); } return; }
    g = new GravadorSimulado(); CHG = g; await g.start(); // na prévia, sem microfone: segue simulado
  }
  if (CH !== s || CHG !== g) { g.cancel(); if (CHG === g) CHG = null; return; }
  s.rec = 'on'; pintarFolha();
  clearInterval(chTimer);
  chTimer = setInterval(() => {
    if (!CHG) return clearInterval(chTimer);
    const sec = CHG.segundos(), t = $('#ch-txt');
    if (t) t.placeholder = `Ouvindo… ${Math.floor(sec / 60)}:${String(Math.floor(sec % 60)).padStart(2, '0')} · toque no visto quando terminar`;
    if (sec >= VOZ_MAX_S) terminarDitado();
  }, 250);
}
export function pararDitado() { clearInterval(chTimer); if (CHG) CHG.cancel(); CHG = null; }
export async function terminarDitado() {
  const g = CHG, s = CH;
  if (!g || !s) return;
  clearInterval(chTimer); CHG = null;
  const pcm = g.stop();
  if (pcm.length < VOZ_TAXA * 0.4) { s.rec = 'off'; s.erro = 'Não ouvi nada. Toque no microfone e fale.'; pintarFolha(); return; }
  s.rec = 'transcrevendo'; pintarFolha();
  try {
    const r = await api.vozTexto(pcm);
    if (CH !== s) return;
    s.rec = 'off';
    if (!String(r.texto || '').trim()) { s.erro = 'Não ouvi nada. Toque no microfone e fale.'; pintarFolha(); return; }
    enviarChat(r.texto, true);
  } catch (e) {
    if (CH !== s) return;
    s.rec = 'off'; s.erro = e.message || 'Não consegui transcrever.'; pintarFolha();
  }
}
// ---- as ações que a IA propôs: Confirmar faz direto; Editar abre a janela de sempre por cima da conversa
function acaoChat(mid, chave) {
  const m = CH && (CH.msgs || []).find(x => x.id === mid);
  const [g, i] = String(chave || '').split('.');
  if (!m || !m.acoes || !(m.acoes[g] || []).length || (m.estado || {})[chave]) return null;
  const lista = i == null ? m.acoes[g] : [m.acoes[g][+i]].filter(Boolean);
  return lista.length ? { m, g, chave, lista } : null;
}
export function marcarAcaoChat(mid, chave) {
  const marcarAqui = () => { const m = CH && (CH.msgs || []).find(x => x.id === mid); if (m) { m.estado = Object.assign({}, m.estado, { [chave]: 'feito' }); pintarFolha(); } };
  marcarAqui();
  return api.chatAcao(mid, chave, 'feito').then(r => { if (CH && r && r.mensagens) { CH.msgs = r.mensagens; pintarFolha(); } }).catch(() => { /* feito nos dados; o cartão fica marcado aqui */ });
}
// os lançamentos e investimentos propostos passam pelo mesmo caminho da leitura por IA (conta, categoria, repetidos, parcelas)
function iasDoChat(a) {
  setIAS({ dica: a.g === 'investimentos' ? 'invest' : 'caixa', etapa: 'revisao', rec: 'off', arquivo: null, texto: '', erro: '', conta: '', cartao: false,
    situacao: 'auto', futuras: true, ouvido: '', saldos: false, pessoa: '', soInvest: false, so: '',
    itens: a.g === 'lancamentos' ? clone(a.lista).map(it => Object.assign({ marcado: true }, it)) : [],
    invs: a.g === 'investimentos' ? clone(a.lista).map(it => Object.assign({ marcado: true }, it, { dono: donoDe(it.dono) })) : [],
    chat: { id: a.m.id, chave: a.chave }, vistos: iaVistos() });
  if (IAS.itens.length) prepararRevisaoCaixa();
  return IAS;
}
export function editarAcaoChat(mid, chave) {
  const a = acaoChat(mid, chave);
  if (!a) return;
  if (a.g === 'pagar') { if (!a.lista[0].id.startsWith('f:') && acharLanc(a.lista[0].id)) abrirPagar(a.lista[0].id, { id: mid, chave }, a.lista[0].valor); else pagarDoChat(a, true); return; }
  iasDoChat(a);
  abrirFolha(montarIA, () => { setIAS(null); }, true);
}
export function confirmarAcaoChat(mid, chave) {
  const a = acaoChat(mid, chave);
  if (!a) return;
  if (a.g === 'pagar') { pagarDoChat(a); return; }
  const s = iasDoChat(a);
  // parece repetido (já tem um igual lançado): mostra a conferência em vez de lançar direto
  if (s.itens.some(i => i.dup)) { abrirFolha(montarIA, () => { setIAS(null); }, true); return; }
  const ml = s.itens.filter(i => i.marcado), mi = s.invs.filter(i => i.marcado);
  const msg = ml.length ? (ml.length > 1 ? `${ml.length} lançamentos lançados` : 'Lançado') : mi.length > 1 ? 'Investimentos atualizados' : mi[0]?.aporte > 0 && !(mi[0]?.valor > 0) ? 'Aporte aplicado' : 'Investimento atualizado';
  persistir(d => { conferirRepetidos(d, s, ml, mi); if (ml.length) aplicarIACaixa(d, ml); if (mi.length) aplicarIAInvest(d, mi); }, msg)
    .then(ok => {
      // O outro aparelho já lançou uma parte: a conferência abre com o que falta marcado
      if (!ok && IAS === s && [...s.itens, ...s.invs].some(i => i.dup)) { abrirFolha(montarIA, () => { setIAS(null); }, true); return; }
      if (IAS === s) setIAS(null);
      if (ok) marcarAcaoChat(mid, chave);
    });
}
// na prévia, sem IA: respostas de exemplo com os dados da tela (como a IA simulada do servidor, chat.simulado)
export const CHAT_DEMO = [];
export function chatDemo(texto, anexos = 0) {
  const t = semAcento(texto), hj = iso(hoje()), ym = hj.slice(0, 7);
  // com um arquivo e sem pedido conhecido, a nota de exemplo (como o chat.simulado do servidor)
  if (anexos && !/\b(paguei|apliquei|investi|guardei|gastei|comprei)\b|saldo d/.test(t)) return { texto: 'Li o arquivo: uma compra de **R$ 45,00** no mercado. Confira e confirme.',
    acoes: { lancamentos: [{ tipo: 'despesa', descricao: 'Mercado', valor: 45, data: hj, categoria: 'c-mercado', parcela_atual: 0, parcelas_total: 0, cartao: false, banco: '', situacao: 'feito', confianca: 'alta' }] } };
  const valor = (x => x ? parseNum(x[1]) * (x[2] ? 1000 : 1) : 0)(/(\d+(?:[.,]\d{1,2})?)\s*(mil\b)?/.exec(t));
  const abertas = lancamentosEntre(addYm(ym, -1), addYm(ym, 1)).filter(l => !l.pago && l.tipo !== 'receita' && !l.ajuste);
  const conta = /\bpaguei\b/.test(t) && abertas.find(l => t.includes(semAcento(l.descricao)));
  if (conta) {
    const v = (x => x ? parseNum(x[1]) : 0)(/(\d+(?:[.,]\d{1,2})?)/.exec(t.split(semAcento(conta.descricao))[1] || ''));
    return { texto: `Certo: marco **${conta.descricao}** como paga. Confira e confirme.`,
      acoes: { pagar: [{ id: conta.id, descricao: conta.descricao, vencimento: conta.dc || conta.data, valor_conta: +conta.valor, valor: v || +conta.valor, tipo: conta.recorrencia ? 'fixo' : 'conta' }] } };
  }
  const inv = /\b(apliquei|investi|guardei)\b/.test(t) && S.d.investimentos.find(i => semAcento(i.nome).split(/\s+/).some(w => w.length > 3 && t.includes(w)));
  if (inv && valor) return { texto: `Anotei o aporte em **${inv.nome}**. Confira e confirme.`,
    acoes: { investimentos: [{ existente: inv.id, nome: inv.nome, banco: '', tipo: inv.tipo, valor: 0, aporte: valor, indexador: inv.indexador, taxa: inv.taxa, vencimento: '', liquidez: inv.liquidez || 'vencimento', dono: '', confianca: 'alta' }] } };
  if (/\b(gastei|comprei|paguei)\b/.test(t) && valor) {
    const m = /\b(?:no|na|em|de|do|da)\s+([a-z]+)/.exec(t), nome = m ? m[1][0].toUpperCase() + m[1].slice(1) : 'Gasto';
    return { texto: `Lanço **${nome}**, ${brl(valor)}. Confira e confirme.`,
      acoes: { lancamentos: [{ tipo: 'despesa', descricao: nome, valor, data: hj, categoria: /mercado/.test(t) ? 'c-mercado' : 'c-outros-gastos', parcela_atual: 0, parcelas_total: 0,
        cartao: /cartao/.test(t), banco: '', situacao: 'feito', confianca: 'alta' }] } };
  }
  if (/saldo|caixa|quanto (eu )?tenho/.test(t)) return { texto: `O saldo do caixa hoje é **${brl(saldoCaixa())}**.` };
  if (/vence|a pagar|\bcontas\b/.test(t)) {
    const prox = abertas.filter(l => (l.dc || l.data) >= hj).sort((x, y) => (x.dc || x.data).localeCompare(y.dc || y.data)).slice(0, 5);
    return { texto: prox.length ? 'As próximas contas:\n' + prox.map(l => `- ${l.descricao}: ${brl(+l.valor)}, ${fDataC(pData(l.dc || l.data))}`).join('\n') : 'Não tem conta a pagar nos próximos dias.' };
  }
  return { texto: 'Na prévia eu respondo só exemplos. No GerencIA, a IA do Home Assistant responde sobre o seu caixa, as contas e os investimentos, lança, marca contas pagas, atualiza saldos e conversa sobre outros assuntos.' };
}
function pagarDoChat(a, editar) {
  const it = a.lista[0];
  if (it.id.startsWith('f:')) {
    const f = faturaPorChave(it.id.slice(2));
    if (!f || f.itens.every(l => l.pago)) { toast('Essa fatura não está mais em aberto.'); return; }
    // o valor que a pessoa disse não é o da fatura (ou ela tocou em Editar): a janela mostra a diferença antes
    if (editar || (it.valor > 0 && Math.abs(it.valor - f.total) > 0.005)) { pagarFatura(f.k, { id: a.m.id, chave: a.chave }, it.valor); return; }
    persistir(d => mutPagarFatura(d, f.k, null), 'Fatura paga', true).then(ok => { if (ok) marcarAcaoChat(a.m.id, a.chave); });
    return;
  }
  const l = acharLanc(it.id);
  if (!l || l.pago) { toast('Essa conta não está mais em aberto.'); return; }
  // aporte: precisa dizer em qual investimento foi aplicado, como no Apliquei do caixa; E a conta sem valor, quanto foi
  if ((ehAporte(l) && invsDoAporte().length) || !((it.valor > 0 ? it.valor : +l.valor) > 0)) { abrirPagar(it.id, { id: a.m.id, chave: a.chave }, it.valor); return; }
  persistir(d => mutPagar(d, l, it.valor > 0 ? it.valor : +l.valor || 0, null), ehRec(l) ? 'Recebimento confirmado' : 'Pagamento confirmado')
    .then(ok => { if (ok) marcarAcaoChat(a.m.id, a.chave); });
}
