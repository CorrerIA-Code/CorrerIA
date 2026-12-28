/* Os pedidos ao servidor. */
import { $, esc, ic } from "../components/icons.js";
import { FALTOU, deNovo, lerNovas, pintarNovas, religar, semDescer, veio } from "../components/news-badge.js";
import { linhaGoogle } from "../components/quota.js";
import { render } from "../core/render.js";
import { S, SEM_REDE, caiu, ok } from "../core/state.js";
import { itensGov } from "../screens/gov-emails.js";
import { avisoDados, pendentes } from "../screens/settings.js";
import { toast } from "../shared/toast.js";

export const pedir = (rota, op = { cache: 'no-store' }) => fetch('api/' + rota, op).catch(() => { throw caiu(SEM_REDE); }).then(ok);
export const api = {
  get: () => pedir('estado'),
  post: (rota, corpo) => pedir(rota, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo || {}) }),
  conversa: () => pedir('conversa'),
  rondas: () => pedir('rondas'),
  relatorio: qs => pedir('relatorio' + (qs ? '?' + qs : '')),
  ano: qs => pedir('ano?' + qs),
  conversas: () => pedir('conversas'),
};

// na conversa, só redesenha quando muda o que ela mostra (um pedido para conectar, os apps): assim a lista não pula
const assinatura = e => (S.tela ? JSON.stringify(e) : JSON.stringify([(e.mcp || {}).pedidos, e.apps.map(a => [a.app, a.anexos, a.guarda]), e.painel, e.dados, linhaGoogle(e), itensGov(e)]));
/* A leitura de cada poucos segundos que saiu antes de uma mudança e chegou depois traz o que havia antes dela: a chave que a pessoa acabou de ligar
   voltava atrás até a leitura seguinte. Essa não vale, e a tela lê de novo */
let mudouEm = 0;
// Os e-mails do governo que chegaram só vêm na leitura e nos botões deles: na resposta de uma chave, valem os de antes
export const mudou = e => { if (e.emails && !e.emails.itens) e.emails.itens = itensGov(S.e); S.e = e; mudouEm = Date.now(); };
export async function carregar() {
  const saiu = Date.now(), c = S.ch;
  try {
    const { nao_lidas: novas = {}, ...e } = await api.get();
    if (saiu < mudouEm) return carregar();
    const outro = !S.e || assinatura(e) !== assinatura(S.e);
    // O que a pessoa não leu; a leitura que saiu antes de a tela marcar uma mensagem como lida não vale
    const mudaram = !c.lendo && saiu >= (c.lidaEm || 0) && JSON.stringify(novas) !== JSON.stringify(c.novas);
    if (mudaram) c.novas = novas;
    // o que chegou embaixo da última mensagem (um pedido de conexão, os dados que não abriram) é para ver já: a tela vai até lá
    const noFim = x => pendentes(x) + avisoDados(x), parada = !!S.e && (!noFim(e) || noFim(e) === noFim(S.e));
    S.e = e; veio('abertura');
    if (outro) (parada ? semDescer : f => f())(render);
    if (mudaram) { pintarNovas(); lerNovas(); }
    religar();
  } catch (err) {
    if (S.e) return;
    FALTOU.abertura = err;
    $('#app').innerHTML = `<div class="boot">${deNovo('abertura', err.caiu ? '' : 'Não consegui abrir o CorrerIA. ')}</div>`;
  }
}
export async function acao(rota, corpo, msg) {
  try {
    const r = await api.post(rota, corpo);
    if (r && r.versao) mudou(r);
    if (rota === 'config') { S.agEm = 0; veio('agora'); }  // O Agora lê de novo assim que se volta a ele (o servidor também limpa o dele)
    if (msg) toast(msg);
    render();
    return r;
  } catch (err) {
    toast(err.message);
    return null;
  }
}

// quem recebe e as listas de botões: o mesmo toque põe e tira. Dois toques seguidos: o segundo espera o primeiro voltar, para contar
// com ele (saía da lista de antes, e um dos dois se perdia)
let VEZ = Promise.resolve();
export const poeTira = (v, ler, grava) => (VEZ = VEZ.then(() => {
  const l = new Set(ler());
  if (l.has(v)) l.delete(v); else l.add(v);
  return grava([...l]);
}).catch(() => null));

/* ---------- toques */
/* Arrastar e soltar pela alça, como os itens de uma lista do ResolvIA (o _dragStart). A alça (alca) é o .grip com o data-arrasta do grupo; a linha é
   o pai mais perto com o data-ordem (o índice dela na lista que se grava); as linhas do mesmo grupo e do mesmo pai abrem espaço e o soltar chama o
   soltou(grupo, de, para). Pelo ponteiro: o dedo e o mouse. */
export function alca(grupo, nome) {
  return `<button type="button" class="bt-icone grip" data-arrasta="${grupo}" tabindex="-1" aria-label="Arrastar ${esc(nome)}" title="Arrastar para mudar a ordem">${ic('grip-vertical')}</button>`;
}
