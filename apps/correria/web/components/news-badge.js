/* O número de respostas novas da Conversa. */
import { api, carregar } from "../api/server.js";
import { carregarConversa } from "../core/navigation.js";
import { contarAoPainel } from "../core/panel-messages.js";
import { S, carregandoLista, vendoConversa } from "../core/state.js";
import { cabPainel } from "../screens/add-menu.js";
import { carregarAlexaListas } from "../screens/alexa.js";
import { carregarChegadas } from "../screens/arrival.js";
import { carregarCasa } from "../screens/charts.js";
import { carregarLista } from "../screens/conversations.js";
import { carregarAlexa, carregarMcps } from "../screens/external-mcps.js";
import { encComodos } from "../screens/find-things.js";
import { carregarBlocosG } from "../screens/google-outlook.js";
import { carregarEncomendas } from "../screens/gov-emails.js";
import { loadTopics } from "../screens/followed-topics.js";
import { loadWatchedPages } from "../screens/watched-pages.js";
import { carregarAgora } from "../screens/home.js";
import { carregarProg } from "../screens/program.js";
import { carregarRelatorio } from "../screens/report.js";
import { iaOn, lerEscolhaRondas } from "../screens/rounds-ask.js";
import { carregarDados } from "../screens/settings-data.js";
import { carregarBlocosCel, carregarCaixas, carregarCelular } from "../screens/settings-house.js";
import { carregarDesp, carregarLembrancas, carregarRondas } from "../screens/settings-messages.js";
import { carregarAcesso, carregarSaiu } from "../screens/settings.js";
import { carregarAno } from "../screens/year.js";
import { semPular } from "../shared/keep-scroll.js";
import { attrs, html, live } from "../shared/lit.js";
import { $, ic } from "./icons.js";

export function quantasNovas(id) {  // de uma conversa ou, sem o id, de todas
  if (!iaOn(S.e)) return 0;  // Sem a IA não há Conversa para abrir (os e-mails do governo ficam nos Gráficos)
  const { novas, conversa, msgs } = S.ch, vendo = vendoConversa();
  if (vendo && msgs === null) return 0;  // abrindo: a conversa que vai aparecer é quem diz
  return Object.keys(novas).reduce((t, k) => t + ((!id || k === id) && !(vendo && k === conversa) ? novas[k] : 0), 0);
}
const novasTxt = n => `${n} ${n === 1 ? 'mensagem não lida' : 'mensagens não lidas'}`;
export const nomeNovas = nome => (n => (n ? `${nome}: ${novasTxt(n)}` : nome))(quantasNovas());
const badgeText = n => (n > 99 ? '99+' : n ? String(n) : '');
const badgeAttributes = n => ({ hidden: !n, role: n ? 'img' : null, 'aria-label': n ? novasTxt(n) : null, title: n ? novasTxt(n) : null });
// o pintarNovas muda o número à mão: por isso o attrs e o live, que conferem o elemento
export const novasB = (id = '') => (n => html`<em class="n-atras" data-novas="${id}" ${attrs(badgeAttributes(n))} .textContent=${live(badgeText(n))}></em>`)(quantasNovas(id));
function updateBadge(el) {
  const n = quantasNovas(el.dataset.novas), { hidden, ...rest } = badgeAttributes(n);
  el.hidden = hidden;
  el.textContent = badgeText(n);
  for (const [name, value] of Object.entries(rest)) if (value == null) el.removeAttribute(name); else el.setAttribute(name, value);
}
export function pintarNovas() {  // só os números, sem desenhar a tela de novo (a conversa ficaria pulando)
  const L = S.ch.lista;
  if (L && !carregandoLista && Object.keys(S.ch.novas).some(id => !L.some(x => x.id === id))) carregarLista();  // o Resumo do dia abriu uma conversa
  document.querySelectorAll('[data-novas]').forEach(updateBadge);
  document.querySelectorAll('[data-novas-nome]').forEach(b => b.setAttribute('aria-label', nomeNovas(b.dataset.novasNome)));
  contarAoPainel();
}
export function lida(conversa, lidas) {
  const c = S.ch;
  c.lendo = (c.lendo || 0) + 1;
  return api.post('conversa/lida', { conversa, lidas }).then(r => { c.novas = r.nao_lidas || {}; }).catch(() => { /* a próxima leitura do estado traz o número de volta */ })
    .then(() => { c.lendo -= 1; c.lidaEm = Date.now(); pintarNovas(); });
}
// A tela, ao ser redesenhada sozinha, vai para o fim da conversa: quem está lendo o meio dela continua na mesma mensagem, também quando uma de cima
// muda de altura (outra pessoa dispensou um e-mail, e os botões dele saíram)
export function semDescer(fazer) {
  const lista = $('#ch-lista'), noPainel = cabPainel() && lista, r = noPainel || document.scrollingElement, topo = noPainel ? r.getBoundingClientRect().top : 0;
  const lendo = !S.tela && iaOn(S.e) && lista && r.scrollHeight - r.clientHeight - r.scrollTop > 8;
  const k = lendo ? [...lista.children].findIndex(m => m.matches('.ch-msg') && m.getBoundingClientRect().bottom > topo + 90) : -1;
  if (k < 0) fazer(); else semPular(`#ch-lista > :nth-child(${k + 1})`, fazer);
}
export function lerNovas(ja) {
  const c = S.ch, podeLer = () => c.novas[c.conversa] && c.msgs && vendoConversa() && !c.enviando && !c.trocando;
  const marcar = () => {
    c.vistaEm = clearTimeout(c.vistaEm);
    const N = podeLer() ? c.msgs.filter(m => m.nova) : [];
    if (!N.length) return;
    const lidas = N.map(m => m.nova);
    N.forEach(m => { delete m.nova; });
    delete c.novas[c.conversa];
    lida(c.conversa, lidas);
  };
  if (!podeLer()) return;
  if (!c.msgs.some(m => m.nova)) {  // chegou depois de a conversa carregar: lê de novo
    if (!c.relendo) { c.relendo = true; carregarConversa(semDescer).then(() => { c.relendo = false; }); }
  } else if (ja) marcar();
  else if (!c.vistaEm) c.vistaEm = setTimeout(marcar, 800);
}
document.addEventListener('visibilitychange', () => { if (!document.hidden && S.e) { lerNovas(); pintarNovas(); } });
/* Um valor não se parte em duas linhas: depois do R$ e do US$, o espaço que não quebra. O que chega pronto dos apps e do servidor só para mostrar
   passa pelo paraVer */
export const junto = t => String(t).replace(/(R\$|US\$) (?=[\d−-])/g, '$1\u00a0');
export const paraVer = j => JSON.parse(junto(JSON.stringify(j)));
export const usd = n => junto(n > 0 && n < 0.01 ? 'menos de US$ 0,01' : 'US$ ' + (Math.round(n * 100) / 100).toFixed(2).replace('.', ','));
/* O que não carregou. A tela diz o porquê, com o Tentar de novo embaixo; quando a conexão volta, tudo o que faltou por ela é lido sozinho (o
   religar, na próxima leitura do estado que dá certo) */
export const FALTOU = {};  // {o que: o erro}
export const LER = { abertura: () => carregar(), google_blocos: () => carregarBlocosG(), conversa: () => carregarConversa(), conversas: () => carregarLista(), agora: () => { carregarAgora(); if (FALTOU.casa) carregarCasa(); },
  casa: () => carregarCasa(), relatorio: () => carregarRelatorio(true), ano: () => carregarAno(true), rondas: () => carregarRondas(), escolha: () => (S.ch.rondas ? lerEscolhaRondas() : veio('escolha')),
  dados: () => carregarDados(), memoria: () => carregarLembrancas(), saiu: () => carregarSaiu(), desp: () => carregarDesp(), cheg: () => carregarChegadas(), mcps: () => carregarMcps(), alexa: () => carregarAlexa(), prog: () => carregarProg(), alexaListas: () => carregarAlexaListas(), caixas: () => carregarCaixas(), encomendas: () => carregarEncomendas(), paginas: () => loadWatchedPages(), assuntos: () => loadTopics(), celular: () => carregarCelular(), cel_blocos: () => carregarBlocosCel(), enc_comodos: () => encComodos(), acesso: () => carregarAcesso() };
export const veio = k => { delete FALTOU[k]; };
export const porque = k => FALTOU[k].message.replace(/ (Espere um pouco e tente|Tente) de novo\.$/, '');  // o botão já diz
// O caminho para ligar um app da família, o mesmo na Conversa vazia, em Rondas, em Roteiros e nos Gráficos
export const LIGAR_APPS = 'Em cada módulo, ligue Mais › Configurações › Integrações › CorrerIA.';
export const tentar = k => html`<button class="btn out" data-a="de-novo" data-v="${k}">${ic('refresh', 'ic-s')}Tentar de novo</button>`;
export const deNovo = (k, antes = '') => html`<p class="lead">${antes}${porque(k)}</p><div class="dados-acoes">${tentar(k)}</div>`;
export const cardDeNovo = (k, antes) => html`<section class="card">${deNovo(k, antes)}</section>`;
export function religar() {
  Object.keys(FALTOU).filter(k => FALTOU[k].caiu && !FALTOU[k].lendo && !(k === 'conversa' && S.ch.enviando)).forEach(k => { FALTOU[k].lendo = true; LER[k](); });
}
