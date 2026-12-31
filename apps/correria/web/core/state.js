/* O estado da tela e o que se guarda no aparelho. */
import { stored } from "../components/icons.js";
import { iaOn } from "../screens/rounds-ask.js";

export const S = { e: null, salvando: false, form: {}, tela: '', busca: {}, aba: stored('correria-aba') || 'apps', tema: stored('correria-tema') || 'auto', usoPor: stored('correria-uso-por') || 'linha',
  rel: { periodo: '30d', ronda: '', dados: null, lendo: false },  // o Mostrar histórico: relHist
  ano: { qual: 0, primeiro: 0, dados: null, lendo: false },  // O ano da casa; os valores em dinheiro: brlYear
  chTesta: {},  // {gemini, claude, chatgpt, openrouter}: o modelo que está respondendo ao teste
  outro: {}, num: {},  // O Outro aberto de cada tempo (TEMPOS) e o que se escreve no número dele, pelo id do campo
  ch: { msgs: null, texto: '', anexos: [], enviando: false, pessoa: '', ola: '', conversa: null, lista: undefined, fala: '', novas: {} } };
/** Ao trocar de tela ou de aba: o Outro que não foi salvo sai. O pedido do Programar e o recado da Alexa ficam, para mandar na volta. */
const DRAFTS = ['prog-texto', 'alexa-texto'];
export function dropUnsaved() {
  S.outro = {};
  S.num = Object.fromEntries(DRAFTS.filter(id => S.num[id]).map(id => [id, S.num[id]]));
}
/* No computador (1000 px ou mais, fora da Tela cheia), a barra lateral da família (como no GerencIA, no CronologIA e no ResolvIA), em todas as
   telas: o app, Conversa e Mais, as conversas e a versão (paintSide) */
export const DESK = window.matchMedia ? matchMedia('(min-width: 1000px)') : null;
export const lateral = () => !!(DESK && DESK.matches && !S.cheia);
export let loadingList = false;
export function setLoadingList(v) { return (loadingList = v); }
/* Sem rede, o navegador responde em inglês («Failed to fetch»); com o app reiniciando, sem corpo («Erro 502»). As frases da casa, num lugar só: todo
   pedido ao servidor passa por aqui. A sessão do Home Assistant que acabou tem a sua, porque tentar de novo não adianta */
export const NO_NETWORK = `Sem conexão com o ${globalThis.appsDoSite?.casa().onde || "Home Assistant"}. Tente de novo.`, NO_ANSWER = 'O CorrerIA não respondeu. Espere um pouco e tente de novo.',
  NO_SESSION = `A sessão do ${globalThis.appsDoSite?.casa().onde || "Home Assistant"} expirou. Recarregue a página.`;
export const fell = txt => Object.assign(new Error(txt), { caiu: true });
export async function ok(r) {
  let j = null;
  try { j = await r.json(); } catch { /* sem corpo */ }
  if (!r.ok && j && j.erro) throw new Error(j.erro);
  if (!r.ok || !j) throw fell(r.status === 401 || r.status === 403 ? NO_SESSION : NO_ANSWER);
  countNew(j);
  return j;
}
/* A resposta que chegou com a pessoa em outra tela (ou em outra conversa) e o Resumo do dia. O servidor guarda o que cada pessoa não leu; aqui,
   S.ch.novas ({conversa: quantas}). O número vai no menu do lado, na lista das conversas e, no celular, no botão Conversas e no ‹ Conversa; na Tela
   cheia, no botão de abrir. A conversa à vista não conta: um instante na tela e ela está lida (o readNew); a resposta da pergunta que a pessoa
   acabou de fazer, na hora em que chega */
export const viewingConversation = () => !S.tela && !document.hidden && (!S.cheia || !!S.aberta) && iaOn(S.e);
export function countNew(r) {  // uma resposta do servidor com as mensagens de uma conversa
  if (!r.conversa || !Array.isArray(r.mensagens)) return;
  const n = r.mensagens.filter(m => m.nova).length;
  if (n) S.ch.novas[r.conversa] = n; else delete S.ch.novas[r.conversa];
}
