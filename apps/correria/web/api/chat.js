/* Mandar a pergunta e os arquivos à Conversa. */
import { $ } from "../components/icons.js";
import { readNew } from "../components/news-badge.js";
import { VOICE_PT, voiceKey, aloud } from "../components/voice.js";
import { openNfceReceipt, isNfceCoupon } from "../core/panel-messages.js";
import { render } from "../core/render.js";
import { S, NO_SESSION } from "../core/state.js";
import { showConversation } from "../screens/chat-pages.js";
import { armCollapse, ytRequest } from "../screens/full-screen.js";
import { toast } from "../shared/toast.js";
import { api, askFor } from "./server.js";

// No app do Home Assistant no Android, o Escolher fotos é de uma em uma (escolhendo várias, ele não entrega nenhuma). O Escolher arquivo
// também escolhe vários; no app do Android, os dois de um em um, com o Adicionar mais embaixo
if (/Home Assistant\//.test(navigator.userAgent) && /Android/.test(navigator.userAgent)) ['ch-galeria', 'ch-arquivo'].forEach(id => { const g = document.getElementById(id); if (g) g.multiple = false; });
// Quantos arquivos a pessoa quiser, até o que cabe num pedido ao servidor (o MAX_MB do server.py, com folga para o texto)
const MESSAGE_MB = 75;
export function putAttachment(a) {
  if ([...S.ch.anexos, a].reduce((n, x) => n + (x.b64 || '').length, 0) > MESSAGE_MB * 1024 * 1024) { toast('São arquivos demais para uma mensagem. Mande estes e depois os outros.'); return false; }
  S.ch.anexos.push(a);
  return true;
}
// a foto com até 1600 px, em JPEG (como a da câmera); a que não abre fica como veio
export function shrink(b64) {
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
function thumbnail(b64) {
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
let stepClock = 0;
function followStep(turnsOn) {
  clearInterval(stepClock);
  S.ch.passo = '';
  if (!turnsOn) return;
  stepClock = setInterval(() => {
    askFor('conversa/passo', { cache: 'no-store', priority: 'low' }).then(r => {
      if (!S.ch.enviando) return;
      S.ch.passo = r.passo || '';
      const e = $('#ch-passo');
      if (e) e.textContent = S.ch.passo;
    }).catch(() => {});
  }, 900);
}

// a conversa da tela mudou (Nova conversa, abrir, apagar) com uma resposta a caminho: o servidor grava a resposta na conversa em que a
// pergunta foi feita, e a tela não a desenha por cima da que está aberta agora
export function replaced() { S.ch.troca = (S.ch.troca || 0) + 1; }

/* A resposta que se perde no caminho (o celular bloqueou com a IA pensando, a rede trocou, o túnel cortou a espera): o servidor já fez o que foi
   pedido e guardou. A tela manda de novo, com o mesmo número, e ele faz uma vez só (o only_once.py): a mensagem não entra em dobro, e a ronda não pula
   etapa. Se nem assim vier, o texto volta para o campo, e o Enviar leva o mesmo número. Trocou de conversa no meio: não manda mais (iria para a
   conversa nova) */
const CH_WAITS = [600, 1800, 4000];
let lostCh = null;  // {oQue, pedido}: o que ficou sem resposta
export async function chSend(route, body) {
  const c = S.ch, swap = c.troca;
  const whatItIs = JSON.stringify([route, c.conversa, body], (k, v) => (typeof v === 'string' && v.length > 4000 ? v.length + v.slice(-80) : v));  // um arquivo, pelo tamanho e o fim
  const request = lostCh && lostCh.oQue === whatItIs ? lostCh.pedido : Date.now().toString(36) + Math.random().toString(36).slice(2);
  for (let i = 0; ; i++) {
    try {
      const r = await api.post(route, { ...body, pedido: request });
      lostCh = null;
      return r;
    } catch (err) {
      lostCh = err.caiu ? { oQue: whatItIs, pedido: request } : null;
      if (!err.caiu || err.message === NO_SESSION || i >= CH_WAITS.length || c.troca !== swap) throw err;
      await new Promise(wasDone => setTimeout(wasDone, CH_WAITS[i]));
    }
  }
}

/** O que está na caixa; ou text, o de um botão ou o que se falou (voiced), que não mexe no que está escrito nela. answer: o Sim, o Não, o Desfazer e o
    «É para o …» respondem à última mensagem, sem levar os anexos à espera. */
export async function sendConversation(text, { to, undo, voiced, answer } = {}) {
  const c = S.ch, typed = text == null;
  text = String(typed ? c.texto : text).trim();
  const attachments = answer ? [] : c.anexos;
  if ((!text && !attachments.length) || c.enviando) return;
  if (S.cheia && !c.anexos.length && isNfceCoupon(text)) {
    c.texto = '';
    render();
    openNfceReceipt(text, true);
    return;
  }
  const last = (c.msgs || []).filter(m => !m.gov).pop();  // O e-mail que chegou depois não tira o código
  const changeInfo = last && last.confirmar && last.mudanca;  // O Sim diz de qual mudança é (a mesma pessoa em duas telas)
  c.enviando = true;
  for (const a of attachments) if (!a.mini) a.mini = await thumbnail(a.b64);
  const name = attachments.length === 1 ? attachments[0].nome : attachments.length ? `${attachments.length} ${attachments.every(a => /^data:image\//.test(a.b64)) ? 'fotos' : 'arquivos'}` : '';
  c.msgs = (c.msgs || []).concat([{ papel: 'eu', texto: text, anexo: name, mini: attachments.length ? attachments[0].mini : '', ...(attachments.length > 1 ? { minis: attachments.map(a => a.mini).filter(Boolean) } : {}) }]);
  if (typed) c.texto = '';
  if (!answer) c.anexos = [];
  c.enviando = true;
  VOICE_PT.calar();
  const swap = c.troca;  // trocou de conversa no meio, a resposta fica na de antes (o servidor) e não vem para esta
  render();
  try {
    followStep(true);
    // As fotos vão todas juntas (até 6); uma só continua como antes
    const r = await chSend('conversa', { texto: text, ...(attachments.length === 1 ? { anexo: attachments[0] } : attachments.length ? { anexos: attachments } : {}), ...(to ? { para: to } : {}), ...(undo ? { desfazer: true } : {}), ...(changeInfo ? { mudanca: changeInfo } : {}) });
    if (r.aviso) toast(r.aviso);
    if (c.troca === swap) {
      showConversation(r);
      if (r.ronda) c.ronda = r.ronda.ativa || null;
      const spoken = c.msgs.filter(m => !m.gov).pop();  // Quem perguntou falando ouve a resposta
      if (voiced && aloud() && VOICE_PT.tem() && spoken && spoken.papel === 'ia') VOICE_PT.falar(voiceKey(spoken), spoken.texto);
    }
    c.lista = undefined;  // a lista muda (a conversa nova entra, a de agora sobe)
  } catch (err) {
    if (c.troca === swap) {  // volta para a caixa, com o que a pessoa escreveu enquanto esperava embaixo; o de um botão, que continua ali, só na vazia
      c.msgs = c.msgs.slice(0, -1); c.anexos = [...attachments, ...c.anexos];
      if (typed || voiced || !c.texto.trim()) c.texto = [text, c.texto].filter(x => x.trim()).join('\n');
    }
    toast(err.message);
  }
  c.enviando = false;
  if (c.troca === swap) readNew(true);  // A pessoa viu a resposta chegar: lida, mesmo que saia na hora
  followStep(false);
  render();
  armCollapse();
  ytRequest();  // «toca no YouTube…» abre na hora
}
