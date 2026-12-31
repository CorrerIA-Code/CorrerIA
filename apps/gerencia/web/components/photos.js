/* Escolher, encolher e mandar fotos. */
import { failedMsg } from "../api/server.js";
import { DEMO } from "../core/constants.js";
import { api } from "../core/save.js";
import { S } from "../core/state.js";
import { plural } from "../helpers/format.js";
import { F, buildInvForm } from "../screens/investment-form.js";
import { html } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { ic } from "./date-field.js";
import { openSheet, fieldIcon, renderSheet, sheetOpen } from "./sheet.js";
import { numberValue } from "./number-choice.js";

/* ------------------------------------------------------------------ imagens e leitura por IA */
export const DEMO_PHOTOS = {};
const photoSrc = n => DEMO ? (DEMO_PHOTOS[n] || '') : 'fotos/' + encodeURIComponent(n);

export function readFile(file) {
  return new Promise((res, rej) => { const r = new FileReader(); r.onload = () => res(r.result); r.onerror = () => rej(new Error('Não consegui ler o arquivo.')); r.readAsDataURL(file); });
}
export async function jpgImage(file, max = 1600) {
  const url = URL.createObjectURL(file);
  try {
    const img = await new Promise((res, rej) => { const i = new Image(); i.onload = () => res(i); i.onerror = () => rej(new Error('Não consegui abrir a imagem.')); i.src = url; });
    const k = Math.min(1, max / Math.max(img.naturalWidth, img.naturalHeight));
    const cv = document.createElement('canvas');
    cv.width = Math.max(1, Math.round(img.naturalWidth * k)); cv.height = Math.max(1, Math.round(img.naturalHeight * k));
    const g = cv.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, cv.width, cv.height); g.drawImage(img, 0, 0, cv.width, cv.height);
    return cv.toDataURL('image/jpeg', 0.86);
  } finally { URL.revokeObjectURL(url); }
}
export function chooseFile(accept, capture) {
  return new Promise(res => {
    const inp = document.createElement('input');
    inp.type = 'file'; inp.accept = accept; inp.style.display = 'none';
    if (capture) inp.setAttribute('capture', 'environment');
    inp.onchange = () => { res(inp.files && inp.files[0]); inp.remove(); };
    document.body.appendChild(inp); inp.click();
  });
}
export async function sendPhoto(file) {
  const jpg = await jpgImage(file, numberValue('foto_lado'));
  const r = await api.foto(jpg);
  if (DEMO) DEMO_PHOTOS[r.arquivo] = jpg;
  return r.arquivo;
}

// o rendimento em palavras, ao lado do título fechado: 110% do CDI, CDI + 1,5% a.a., Prefixado 13,5% a.a., Poupança
export function rendText(ix, rate) {
  if (!ix.taxa || rate === '' || rate == null || isNaN(rate)) return ix.nome;
  const t = String(rate).replace('.', ',');
  return ix.pre ? `${ix.pre} ${t}${ix.suf}` : ix.id === 'cdi_pct' ? `${t}${ix.suf}` : `${ix.nome} ${t}${ix.suf}`;
}
// Observação do lançamento e do investimento: o título com o ícone e a seta no fim, como os campos que fecham; fechada, a primeira linha ao lado
export function obsButton(f, action) {
  const t = String(f.obs || '').trim().split('\n')[0];
  return html`<button class="opener ttl${f.obsAberta ? ' on' : ''}" data-a="${action}" aria-expanded="${!!f.obsAberta}">${ic(fieldIcon('Observação'), 'ic-s field-ic')}<span>Observação</span>${!f.obsAberta && t ? html`<span class="fl-val">· ${t}</span>` : ''}</button>`;
}

/* --------- imagens no formulário de investimento */
// Imagens guardadas com o investimento: só guardar, sem IA (como combinado). Quem lê com IA é o Ler com IA do Adicionar.
export function photosFormHTML() {
  const photos = F.fotos || [];
  return html`<div class="form-field fold-c" data-fold="inv-fotos"><div class="lbl">Imagens guardadas${photos.length ? html`<span class="fl-val">· ${plural(photos.length, 'imagem', 'imagens')}</span>` : ''}</div><div class="photos">
    ${photos.map(n => html`<div class="picture"><img src="${photoSrc(n)}" alt="Imagem do investimento" width="96" height="96" loading="lazy" decoding="async" data-a="foto-ver" data-v="${n}">
      <button class="photo-x" data-a="f-foto-rm" data-v="${n}" aria-label="Tirar foto da lista">${ic('x', 'ic-s')}</button></div>`)}
    <button class="picture add" data-a="f-foto-add">${ic('camera')}<span>Guardar</span></button></div>
    <div class="help-text">Comprovante, print ou extrato.</div></div>`;
}
/** Guardar uma imagem no investimento aberto. A que chega com a janela já fechada, ou noutro investimento, não entra em nenhum. */
export async function addPhoto() {
  const form = F, file = await chooseFile('image/*');
  if (!file) return;
  try {
    const name = await sendPhoto(file);
    if (F !== form || !sheetOpen(buildInvForm)) { toast('A janela fechou antes de a imagem chegar. Abra o investimento e guarde de novo.'); return; }
    form.fotos = [...(form.fotos || []), name];
    renderSheet();
  } catch (e) { toast(failedMsg('Não consegui enviar a imagem.', e)); }
}
export function viewPhoto(n) {
  openSheet(() => ({ titulo: 'Imagem', corpo: html`<img class="photo-large" src="${photoSrc(n)}" alt="Imagem do investimento" decoding="async" fetchpriority="high">` }), null, true);
}
export function bankByName(name, d = S.d) {
  const n = noAccent(name);
  if (!n) return null;
  return d.bancos.find(b => noAccent(b.nome) === n) || d.bancos.find(b => noAccent(b.nome).includes(n) || n.includes(noAccent(b.nome)));
}
export const noAccent = s => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().trim();
