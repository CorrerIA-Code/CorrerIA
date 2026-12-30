/* A Conversa. */
import { guarda } from "../components/fields.js";
import { guardar, ic } from "../components/icons.js";
import { falarConversa } from "../components/voice.js";
import { pintarJanela } from "../components/window.js";
import { conferirRev } from "../core/changes.js";
import { abrirFolha, ir } from "../core/navigation.js";
import { render } from "../core/render.js";
import { ABAS, FORA_DO_AR, S, api, lerJSON } from "../core/state.js";
import { ligados } from "../helpers/format.js";
import { html, pedacos, trechos, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { FALTA, faltaHtml, faltou } from "./home.js";
import { MAIS, novOn } from "./more.js";
import { bibOn } from "./prices.js";

/* ---------- a IA. A Conversa (a IA do Home Assistant com as ferramentas daqui: lê na hora, muda depois do Sim), o Falar (o microfone vira texto e
   vai para a Conversa), Escolher fotos (a IA vê a foto), a Memória da IA (a mesma de todos os apps) e o Uso da IA. Tudo só com Usar IA ligado e uma
   IA no Home Assistant. */
export const iaOn = () => !!(S.e && S.e.ajustes.ia && S.ia && S.ia.pronta);
export const falaOn = () => iaOn() && !!(S.ia.fala && S.ia.fala.pronta);
export const noCelular = () => { try { return matchMedia('(hover: none) and (pointer: coarse)').matches; } catch { return false; } };
export function carregarIA(novo) {
  FALTA.delete('ia');
  return api.get('ia' + (novo ? '?novo=1' : '')).then(r => { S.ia = r; render(); }).catch(err => {
    if (err.semRede) faltou('ia', err, carregarIA);  // A conexão volta, e a IA também
    S.ia = { ligada: S.e && S.e.ajustes.ia, pronta: false, motivo: err.semRede ? err.message : 'Não consegui ver a IA do Home Assistant. Toque em Verificar de novo.', entidades: [],
      fala: err.semRede ? { motivo: err.message, fora: true } : {} };  // fora: não se sabe; os passos de instalar não ajudam
    render();
  });
}
// a Conversa: o texto da IA com *negrito* e as listas com "- "
function md(t) {
  const blocos = [];  // o parágrafo ou os itens de uma lista
  let lista = null;
  const neg = s => trechos(s, /\*([^*\n]+)\*/g, (m) => html`<b>${m[1]}</b>`);
  for (const l of String(t || '').split('\n')) {
    const m = /^\s*[-•]\s+(.*)$/.exec(l);
    if (m) { if (!lista) blocos.push(lista = []); lista.push(html`<li>${neg(m[1])}</li>`); continue; }
    lista = null;
    if (l.trim()) blocos.push(html`<p>${neg(l)}</p>`);
  }
  return blocos.map(b => Array.isArray(b) ? html`<ul>${b}</ul>` : b);
}
/* as perguntas prontas: 6 à vista e, em Editar perguntas, as Mais perguntas (20 modelos; um toque põe), guardadas no aparelho
   (odisseia-perguntas). Todas gerais, que valem em qualquer casa: nada de títulos, pessoas ou categorias inventadas (o pedido com o
   detalhe é o que a pessoa escreve). */
const PERGUNTAS = ['O que tem de novo para ver?', 'Em que episódio paramos?', 'O que sai esta semana?', 'Me sugere um filme da nossa lista',
  'Quais jogos vão sair?', 'O que está em alta para ver?',
  'O que a casa viu este mês?', 'Quais séries estão em andamento?', 'O que tem em Quero ver?', 'Quais jogos estão em Quero jogar?',
  'Onde assistir o que está na lista?', 'Me sugere uma série para começar', 'Me sugere um jogo da nossa lista', 'Quais coleções estão pela metade?',
  'Qual série está mais perto do fim?', 'O que a casa viu por último?', 'Como faço para importar o que já vi?', 'Quais estreias valem a pena?',
  'Quais séries vão ter episódio novo?', 'O que está nos cinemas agora?', 'Quais são os mais bem avaliados para ver?', 'Me sugere algo para ver em família',
  'Quantos títulos a casa já concluiu?', 'Quais títulos estão sem categoria?', 'O que cada pessoa está vendo?', 'O que da lista está em algum streaming?',
  'O que estou lendo?', 'Me sugere um livro da nossa lista', 'Quantas páginas li este mês?'];
const PERG_LIVROS = ['O que estou lendo?', 'Me sugere um livro da nossa lista', 'Quantas páginas li este mês?'];  // Com os livros ligados
export const PERG = 'odisseia-perguntas';
const PERG_CONCLUIDOS = ['O que a casa viu este mês?', 'O que a casa viu por último?', 'Quantos títulos a casa já concluiu?'];
export function perguntas() {
  // Sem guardar o que foi concluído, as perguntas do que a casa já viu saem das Mais perguntas
  const pad = PERGUNTAS.slice(0, 6), v = lerJSON(PERG, null);
  const modelos = PERGUNTAS.slice(6).filter(q => (guarda() || !PERG_CONCLUIDOS.includes(q)) && (ligados().includes('livro') || !PERG_LIVROS.includes(q)));
  return { lista: Array.isArray(v) ? v.filter(x => typeof x === 'string' && x.trim()) : pad, pad, modelos };
}
// em Editar perguntas, as Perguntas prontas e as Mais perguntas fecham num toque no título (o aparelho lembra)
const edCab = (k, icone, titulo, fechada) => html`<button type="button" class="perg-h" data-a="perg-dobra" data-v="${k}" aria-expanded="${!fechada}">${ic(icone, 'ic-s')}<span>${titulo}</span>${ic('chev', 'ic-s seta')}</button>`;
function blocoPerguntas() {
  const ed = S.ch.editando, F = lerJSON('odisseia-perguntas-fechadas', {});
  if (ed) {
    const mais = perguntas().modelos.filter(q => !ed.lista.includes(q));
    return html`<div class="perg-ed">${edCab('prontas', 'pencil', `Perguntas prontas (${ed.lista.length})`, F.prontas)}
        ${F.prontas ? '' : html`${ed.lista.map((q, i) => html`<div class="perg-lin"><textarea class="perg-txt" data-ed-i="${i}" rows="1" maxlength="120" data-size="off" aria-label="Mudar “${q}”" .value=${valorVivo(q)}></textarea><button class="perg-x" data-a="perg-tirar" data-v="${i}" aria-label="Tirar “${q}”" title="Tirar">${ic('x', 'ic-s')}</button></div>`)}
        <div class="perg-nova"><textarea id="perg-nova" class="inp umalinha" rows="1" maxlength="120" placeholder="Nova pergunta" aria-label="Nova pergunta" .value=${valorVivo(ed.rascunho || '')}></textarea><button class="btn nova" data-a="perg-add">${ic('plus', 'ic-s')}Adicionar</button></div>`}
        ${mais.length ? html`${edCab('mais', 'sparkles', `Mais perguntas (${mais.length})`, F.mais)}
          ${F.mais ? '' : mais.map(q => html`<button class="perg-lin perg-modelo" data-a="perg-por" data-v="${q}" aria-label="Pôr “${q}”"><span>${q}</span>${ic('plus', 'ic-s')}</button>`)}` : ''}
        <div class="acoes dois"><button class="btn out" data-a="perg-padrao">${ic('rotate-ccw', 'ic-s')}Padrão</button><button class="btn pri" data-a="perg-pronto">${ic('check', 'ic-s')}Pronto</button></div></div>`;
  }
  const { lista } = perguntas();
  return html`${lista.length ? html`<div class="conv-ideias">${lista.map(t => html`<button class="btn" data-a="conv-ideia" data-v="${t}">${ic('sparkles', 'ic-s')}${t}</button>`)}</div>` : ''}
      <button class="perg-abrir" data-a="perg-editar">${ic('pencil', 'ic-s')}Editar perguntas</button>`;
}
// as perguntas prontas por cima da caixa (o ✨) e o Editar perguntas ocupam uma entrada no histórico: o Voltar fecha
export function abrirPerguntas(o) {
  const ja = S.ch.rapidas || S.ch.editando;
  Object.assign(S.ch, o);
  if (!ja && (S.ch.rapidas || S.ch.editando)) history.pushState(Object.assign({}, history.state, { painel: 1 }), '');
  pintarJanela();
}
export function fecharPerguntas() {
  if (!(S.ch.rapidas || S.ch.editando)) return;
  if (history.state && history.state.painel) history.back();
  else { S.ch.rapidas = false; S.ch.editando = null; pintarJanela(); }
}
export const MAX_FOTOS = 6;
// o app do Home Assistant no Android perde o que se escolhe com multiple: lá, uma de cada vez (o Adicionar mais põe a próxima)
export const haAndroid = () => /Home Assistant\//.test(navigator.userAgent) && /Android/.test(navigator.userAgent);
// As telas que a resposta diz, cada uma com o Abrir (o open-path.js, igual em todos os apps, abre a tela, a aba e o cartão e mostra o lugar)
export const mapaTelas = () => ({
  telas: MAIS.filter(([k]) => (k !== 'pesquisas' || novOn()) && (k !== 'biblioteca' || bibOn())).map(([k, , , n]) => [k, n]), abas: ABAS, config: 'config',
  abre: (tela, aba) => {
    if (S.folha) { S.folha = null; S.folhas = []; history.replaceState({ t: S.tela }, ''); }
    if (aba && aba !== S.aba) { S.aba = aba; S.conf = ''; guardar('odisseia-aba', aba); }
    if (tela === S.tela) render(); else ir(tela);
  },
  raiz: () => document, fora: '#lado, #nav, #janela, #toast, .abas-wrap', cor: 'var(--accent)' });
window.abreCaminho.mapa = mapaTelas;  // o teste abre cada caminho do manual
const telasDaResposta = m => pedacos((m.caminhos || []).filter(c => window.abreCaminho.sabe(c, mapaTelas())).map(c => html`<div class="msg-tela"><span class="rot-ic">${ic('map-pin')}</span>
      <span class="msg-tela-t"><b>${c[c.length - 1]}</b><small>${c.slice(0, -1).join(' › ')}</small></span><button class="btn out" data-a="abre-caminho" data-v="${c.map(encodeURIComponent).join('/')}">${ic('chev', 'ic-s')}Abrir</button></div>`));
export function folhaConversa() {
  const c = S.conv || { mensagens: [], pendente: null }, ch = S.ch, msgs = c.mensagens;
  const bolha = (m, i) => {
    const ult = i === msgs.length - 1;
    if (m.papel === 'eu') return html`<div class="msg eu">${m.minis && m.minis.length > 1 ? html`<div class="msg-minis">${m.minis.map(x => html`<img class="msg-mini" src="${x}" alt="Foto" width="72" height="72" loading="lazy" decoding="async">`)}</div>`
      : m.mini ? html`<img class="msg-mini" src="${m.mini}" alt="Foto" width="96" height="96" loading="lazy" decoding="async">` : m.foto ? html`<span class="msg-foto">${ic('image', 'ic-s')}${m.fotos > 1 ? `${m.fotos} fotos` : 'Foto'}</span>` : ''}${m.texto ? html`<div class="msg-t">${trechos(m.texto, /\n/g, () => html`<br>`)}</div>` : ''}</div>`;
    return html`<div class="msg ia${m.erro ? ' erro' : ''}"><div class="msg-t">${md(m.texto)}</div>${m.sim && ult && c.pendente ? html`<div class="acoes dois msg-sim">
          <button class="btn out" data-a="conv-sim" data-v="0">${ic('x', 'ic-s')}Não</button><button class="btn pri" data-a="conv-sim" data-v="1">${ic('check', 'ic-s')}Sim</button></div>`
      : m.decidido ? html`<p class="msg-dec">${m.decidido === 'sim' ? 'Você confirmou.' : 'Você disse não.'}</p>` : ''}${telasDaResposta(m)}</div>`;
  };
  const corpo = !S.conv && FALTA.has('conversa') ? faltaHtml('conversa') : !msgs.length && !ch.enviando
    ? html`<div class="conv-vazia"><p class="lead">Pergunte sobre a lista da casa, peça para pôr ou marcar um título, ou mande a foto de um pôster.</p>
          ${blocoPerguntas()}</div>`
    : html`<div class="conv-topo"><button class="btn fino" data-a="conv-nova" ?disabled=${ch.enviando}>${ic('plus', 'ic-s')}Nova conversa</button></div>
        <div class="msgs" aria-live="polite">${msgs.map(bolha)}${ch.enviando ? html`<div class="msg ia pensando"><span class="pontos"><i></i><i></i><i></i></span>Pensando…</div>` : ''}</div>`;
  const f = ch.fala, ouvindo = f === 'ouvindo' || f === 'abrindo';
  const vazio = !ch.texto.trim() && !ch.anexos.length;
  // Com foto e a caixa vazia, o Falar ao lado do Enviar; o que se fala vai junto com as fotos
  const junto = ch.anexos.length && !ch.texto.trim() && falaOn() && !ouvindo && f !== 'entendendo'
    ? html`<button class="conv-bt conv-falar2" data-a="conv-falar" aria-label="Falar: junto com as fotos" ?disabled=${ch.enviando}>${ic('mic')}<span class="cb-n">Falar</span></button>` : '';
  const pri = f === 'entendendo' ? html`<button class="conv-bt pri" disabled aria-label="Entendendo">${ic('hourglass')}<span class="cb-n">Entendendo</span></button>`
    : ouvindo ? html`<button class="conv-bt pri gravando" id="conv-pri" data-a="conv-falar" aria-label="Pronto: enviar o que falei" ?disabled=${f === 'abrindo'}>${ic('check')}<span class="cb-n">Pronto</span></button>`
    : vazio && falaOn() ? html`<button class="conv-bt" id="conv-pri" data-a="conv-falar" aria-label="Falar" ?disabled=${ch.enviando}>${ic('mic')}<span class="cb-n">Falar</span></button>`
    : html`<button class="conv-bt pri" id="conv-pri" data-a="conv-enviar" aria-label="Enviar" ?disabled=${ch.enviando || vazio}>${ic('send')}<span class="cb-n">Enviar</span></button>`;
  const rap = msgs.length && !ch.anexos.length && (ch.rapidas || ch.editando);
  // Até 6 fotos; o Adicionar mais escolhe outras
  const anexos = ch.anexos.length ? html`<div class="conv-anexos">${ch.anexos.map((a, i) => html`<div class="conv-anexo"><img src="${a.mini}" alt="" width="36" height="36" decoding="async"><span>${a.nome || 'Foto'}</span><button class="conv-bt" data-a="conv-tirar-foto" data-v="${i}" aria-label="Tirar ${a.nome || 'a foto'}" tabindex="-1">${ic('x')}</button></div>`)}${ch.anexos.length < MAX_FOTOS && !ouvindo && !ch.enviando ? html`<button class="conv-mais" data-a="conv-foto">${ic('plus', 'ic-s')}Adicionar mais</button>` : ''}</div>` : '';
  const pe = html`<div class="conv-pe">${rap ? html`<div class="conv-rapidas">${blocoPerguntas()}</div>` : ''}${anexos}
      <div class="conv-linha">${ouvindo ? html`<button class="conv-bt" data-a="conv-falar-x" aria-label="Cancelar">${ic('x')}<span class="cb-n">Cancelar</span></button>`
      : html`<button class="conv-bt" data-a="conv-foto" aria-label="Escolher fotos" ?disabled=${ch.enviando}>${ic('image')}<span class="cb-n">Escolher fotos</span></button>`}
        <textarea id="conv-texto" class="inp" rows="1" data-size="off" maxlength="2000" enterkeyhint="${noCelular() ? 'enter' : 'send'}" placeholder="${ouvindo ? 'Ouvindo… toque em ✓ quando terminar' : f === 'entendendo' ? 'Entendendo…' : 'Pergunte ou peça'}" aria-label="Mensagem" ?disabled=${ouvindo || f} .value=${valorVivo(ch.texto)}></textarea>${msgs.length && !ouvindo && !ch.anexos.length ? html`<button class="conv-bt${rap ? ' on' : ''}" data-a="perg-rapidas" aria-label="Perguntas prontas" title="Perguntas prontas" aria-expanded="${rap ? 'true' : 'false'}">${ic('sparkles')}<span class="cb-n">Perguntas prontas</span></button>` : ''}${junto}${pri}</div></div>`;
  return { titulo: 'Conversa', icone: 'chat', alta: true, corpo, pe, conversa: true };
}
export function abrirConversa(falar) {
  if (!iaOn()) return;
  Object.assign(S.ch, { rapidas: false, editando: null });  // a Conversa abre sempre no chat (o padrão da família)
  if (!(S.folha && S.folha.tipo === 'conversa')) abrirFolha({ tipo: 'conversa' });
  S.ch.rolar = true;
  if (!S.conv) carregarConversa();
  render();
  if (falar) setTimeout(falarConversa, 120);
}
// As mensagens de antes que não vieram: a frase na janela (era um aviso que sumia, e a Conversa parecia nova)
function carregarConversa() {
  FALTA.delete('conversa');
  api.get('conversa').then(r => { S.conv = r; S.ch.rolar = true; }).catch(err => faltou('conversa', err, carregarConversa)).finally(render);
}
/* A resposta que se perde no caminho (o celular bloqueou com a IA pensando, a rede trocou, o endereço de fora da casa cortou a espera): o servidor
   já fez o que foi pedido e guardou. A tela manda de novo, com o mesmo número, e ele faz uma vez só (o only_once.py). Se nem assim vier, o texto volta
   para a caixa, e o Enviar leva o mesmo número */
const CONV_ESPERAS = [600, 1800, 4000];
let convPerdida = null;  // {oQue, pedido}: o que ficou sem resposta
export async function convMandar(rota, corpo, oQue) {
  oQue = JSON.stringify([rota, oQue]);
  const pedido = convPerdida && convPerdida.oQue === oQue ? convPerdida.pedido : Date.now().toString(36) + Math.random().toString(36).slice(2);
  for (let i = 0; ; i++) {
    try {
      const r = await api.post(rota, Object.assign({}, corpo, { pedido }));
      convPerdida = null;
      return r;
    } catch (err) {
      convPerdida = err.semRede ? { oQue, pedido } : null;
      if (!err.semRede || err.message === FORA_DO_AR.sessao || i >= CONV_ESPERAS.length) throw err;
      await new Promise(foi => setTimeout(foi, CONV_ESPERAS[i]));
    }
  }
}
export async function enviarConversa(texto) {
  const ch = S.ch, t = String(texto != null ? texto : ch.texto).trim(), anexos = ch.anexos.slice();
  if (ch.enviando || (!t && !anexos.length)) return;
  const semAntes = !S.conv;  // As de antes não vieram: se esta também não for, a frase continua ali
  S.conv = S.conv || { mensagens: [], pendente: null };
  S.conv.mensagens = S.conv.mensagens.map(m => Object.assign({}, m, { sim: false }));
  S.conv.mensagens.push(Object.assign({ papel: 'eu', texto: t }, anexos.length ? { foto: true, fotos: anexos.length, mini: anexos[0].mini, minis: anexos.map(a => a.mini) } : {}));
  S.conv.pendente = null;
  ch.texto = ''; ch.anexos = []; ch.enviando = true; ch.rolar = true;
  render();
  try {
    S.conv = await convMandar('conversa', Object.assign({ texto: t }, anexos.length ? { anexos: anexos.map(a => ({ tipo: a.tipo, b64: a.b64, mini: a.mini })) } : {}),
      [t, anexos.map(a => [a.nome, a.b64.length])]);
  } catch (err) {
    S.conv.mensagens.pop();
    if (semAntes) S.conv = null;
    ch.texto = t; ch.anexos = anexos;
    toast(err.message);
  }
  ch.enviando = false; ch.rolar = true;
  render();
  // uma mudança feita pela Conversa: a lista da tela vem de novo
  try { await conferirRev(); } catch { /* depois, pela revisão */ }
}
