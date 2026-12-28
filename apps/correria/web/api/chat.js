/* Mandar a pergunta e os arquivos à Conversa. */
import { $ } from "../components/icons.js";
import { lerNovas } from "../components/news-badge.js";
import { VOZ, chaveDaVoz, vozAlta } from "../components/voice.js";
import { abrirCupomNfce, ehCupomNfce } from "../core/panel-messages.js";
import { render } from "../core/render.js";
import { S, SEM_SESSAO } from "../core/state.js";
import { armarRecolher, ytPedido } from "../screens/full-screen.js";
import { toast } from "../shared/toast.js";
import { api, pedir } from "./server.js";

// No app do Home Assistant no Android, o Escolher fotos é de uma em uma (escolhendo várias, ele não entrega nenhuma) 1.100.0: o Escolher arquivo
// também escolhe vários; no app do Android, os dois de um em um, com o Adicionar mais embaixo
if (/Home Assistant\//.test(navigator.userAgent) && /Android/.test(navigator.userAgent)) ['ch-galeria', 'ch-arquivo'].forEach(id => { const g = document.getElementById(id); if (g) g.multiple = false; });
// Até 6 fotos (ou arquivos) por mensagem
export const MAX_ANEXOS = 6;
export function poeAnexo(a) {
  if (S.ch.anexos.length >= MAX_ANEXOS) { toast(`Até ${MAX_ANEXOS} arquivos por mensagem.`); return false; }
  S.ch.anexos.push(a);
  return true;
}
// a foto com até 1600 px, em JPEG (como a da câmera); a que não abre fica como veio
export function encolher(b64) {
  return new Promise(ok2 => {
    const im = new Image();
    im.onload = () => {
      try {
        const e = Math.min(1, 1600 / Math.max(im.naturalWidth, im.naturalHeight));
        const cv = document.createElement('canvas');
        cv.width = Math.max(1, Math.round(im.naturalWidth * e)); cv.height = Math.max(1, Math.round(im.naturalHeight * e));
        cv.getContext('2d').drawImage(im, 0, 0, cv.width, cv.height);
        ok2(cv.toDataURL('image/jpeg', 0.86));
      } catch { ok2(b64); }
    };
    im.onerror = () => ok2(b64);
    im.src = b64;
  });
}
// A miniatura da foto (96 px, JPEG), para a conversa mostrar qual foto foi; um PDF ou uma foto que não abre: nenhuma
function miniatura(b64) {
  return new Promise(ok2 => {
    if (!/^data:image\//.test(String(b64 || ''))) return ok2('');
    const im = new Image();
    im.onload = () => {
      try {
        const l = 96, e = Math.min(1, l / Math.max(im.naturalWidth, im.naturalHeight));
        const cv = document.createElement('canvas');
        cv.width = Math.max(1, Math.round(im.naturalWidth * e)); cv.height = Math.max(1, Math.round(im.naturalHeight * e));
        cv.getContext('2d').drawImage(im, 0, 0, cv.width, cv.height);
        ok2(cv.toDataURL('image/jpeg', 0.7));
      } catch { ok2(''); }
    };
    im.onerror = () => ok2('');
    im.src = b64;
  });
}

// Enquanto a IA trabalha, a tela pergunta o passo de agora («Consultando o InventarIA…») e escreve ao lado dos pontos
let relogioPasso = 0;
function seguirPasso(liga) {
  clearInterval(relogioPasso);
  S.ch.passo = '';
  if (!liga) return;
  relogioPasso = setInterval(() => {
    pedir('conversa/passo', { cache: 'no-store', priority: 'low' }).then(r => {
      if (!S.ch.enviando) return;
      S.ch.passo = r.passo || '';
      const e = $('#ch-passo');
      if (e) e.textContent = S.ch.passo;
    }).catch(() => {});
  }, 900);
}

// A revisão: a conversa da tela mudou (Nova conversa, abrir, apagar) com uma resposta a caminho: o servidor grava a resposta na
// conversa em que a pergunta foi feita, e a tela não a desenha por cima da que está aberta agora
export function trocou() { S.ch.troca = (S.ch.troca || 0) + 1; }

/* A resposta que se perde no caminho (o celular bloqueou com a IA pensando, a rede trocou, o túnel cortou a espera): o servidor já fez o que foi
   pedido e guardou. A tela manda de novo, com o mesmo número, e ele faz uma vez só (o uma_vez.py): a mensagem não entra em dobro, e a ronda não pula
   etapa. Se nem assim vier, o texto volta para o campo, e o Enviar leva o mesmo número. Trocou de conversa no meio: não manda mais (iria para a
   conversa nova) */
const CH_ESPERAS = [600, 1800, 4000];
let chPerdida = null;  // {oQue, pedido}: o que ficou sem resposta
export async function chMandar(rota, corpo) {
  const c = S.ch, troca = c.troca;
  const oQue = JSON.stringify([rota, c.conversa, corpo], (k, v) => (typeof v === 'string' && v.length > 4000 ? v.length + v.slice(-80) : v));  // um arquivo, pelo tamanho e o fim
  const pedido = chPerdida && chPerdida.oQue === oQue ? chPerdida.pedido : Date.now().toString(36) + Math.random().toString(36).slice(2);
  for (let i = 0; ; i++) {
    try {
      const r = await api.post(rota, { ...corpo, pedido });
      chPerdida = null;
      return r;
    } catch (err) {
      chPerdida = err.caiu ? { oQue, pedido } : null;
      if (!err.caiu || err.message === SEM_SESSAO || i >= CH_ESPERAS.length || c.troca !== troca) throw err;
      await new Promise(foi => setTimeout(foi, CH_ESPERAS[i]));
    }
  }
}

export async function enviarConversa(texto, para, desfazer, falada) {
  const c = S.ch;
  texto = String(texto == null ? c.texto : texto).trim();
  if ((!texto && !c.anexos.length) || c.enviando) return;
  if (S.cheia && !c.anexos.length && ehCupomNfce(texto)) {
    c.texto = '';
    render();
    abrirCupomNfce(texto, true);
    return;
  }
  const anexos = c.anexos, ult = (c.msgs || []).filter(m => !m.gov).pop();  // O e-mail que chegou depois não tira o código
  const mudanca = ult && ult.confirmar && ult.mudanca;  // O Sim diz de qual mudança é (a mesma pessoa em duas telas)
  c.enviando = true;
  for (const a of anexos) if (!a.mini) a.mini = await miniatura(a.b64);
  const nome = anexos.length === 1 ? anexos[0].nome : anexos.length ? `${anexos.length} ${anexos.every(a => /^data:image\//.test(a.b64)) ? 'fotos' : 'arquivos'}` : '';
  c.msgs = (c.msgs || []).concat([{ papel: 'eu', texto, anexo: nome, mini: anexos.length ? anexos[0].mini : '', ...(anexos.length > 1 ? { minis: anexos.map(a => a.mini).filter(Boolean) } : {}) }]);
  c.texto = ''; c.anexos = []; c.enviando = true;
  VOZ.calar();
  const troca = c.troca;  // a revisão: trocou de conversa no meio, a resposta fica na de antes (o servidor) e não vem para esta
  render();
  try {
    seguirPasso(true);
    // As fotos vão todas juntas (até 6); uma só continua como antes
    const r = await chMandar('conversa', { texto, ...(anexos.length === 1 ? { anexo: anexos[0] } : anexos.length ? { anexos } : {}), ...(para ? { para } : {}), ...(desfazer ? { desfazer: true } : {}), ...(mudanca ? { mudanca } : {}) });
    if (r.aviso) toast(r.aviso);
    if (c.troca === troca) {
      c.msgs = r.mensagens || [];
      c.conversa = r.conversa || null;
      if (r.ronda) c.ronda = r.ronda.ativa || null;
      const dita = c.msgs.filter(m => !m.gov).pop();  // Quem perguntou falando ouve a resposta
      if (falada && vozAlta() && VOZ.tem() && dita && dita.papel === 'ia') VOZ.falar(chaveDaVoz(dita), dita.texto);
    }
    c.lista = undefined;  // a lista muda (a conversa nova entra, a de agora sobe)
  } catch (err) {
    if (c.troca === troca) { c.msgs = c.msgs.slice(0, -1); c.texto = texto; c.anexos = anexos; }
    toast(err.message);
  }
  c.enviando = false;
  if (c.troca === troca) lerNovas(true);  // A pessoa viu a resposta chegar: lida, mesmo que saia na hora
  seguirPasso(false);
  render();
  armarRecolher();
  ytPedido();  // «toca no YouTube…» abre na hora
}
