/* Escolher, encolher e mandar fotos. */
import { DEMO } from "../core/constants.js";
import { api } from "../core/save.js";
import { S } from "../core/state.js";
import { plural } from "../helpers/format.js";
import { F } from "../screens/investment-form.js";
import { html } from "../shared/lit.js";
import { ic } from "./date-field.js";
import { abrirFolha, iconeCampo } from "./sheet.js";

/* ------------------------------------------------------------------ imagens e leitura por IA */
export const DEMO_FOTOS = {};
const fotoSrc = n => DEMO ? (DEMO_FOTOS[n] || '') : 'fotos/' + encodeURIComponent(n);

export function lerArquivo(file) {
  return new Promise((res, rej) => { const r = new FileReader(); r.onload = () => res(r.result); r.onerror = () => rej(new Error('Não consegui ler o arquivo.')); r.readAsDataURL(file); });
}
export async function imagemJPG(file, max = 1600) {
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
export function escolherArquivo(accept, capture) {
  return new Promise(res => {
    const inp = document.createElement('input');
    inp.type = 'file'; inp.accept = accept; inp.style.display = 'none';
    if (capture) inp.setAttribute('capture', 'environment');
    inp.onchange = () => { res(inp.files && inp.files[0]); inp.remove(); };
    document.body.appendChild(inp); inp.click();
  });
}
export async function enviarFoto(file) {
  const jpg = await imagemJPG(file);
  const r = await api.foto(jpg);
  if (DEMO) DEMO_FOTOS[r.arquivo] = jpg;
  return r.arquivo;
}

// o rendimento em palavras, ao lado do título fechado: 110% do CDI, CDI + 1,5% a.a., Prefixado 13,5% a.a., Poupança
export function rendTexto(ix, taxa) {
  if (!ix.taxa || taxa === '' || taxa == null || isNaN(taxa)) return ix.nome;
  const t = String(taxa).replace('.', ',');
  return ix.pre ? `${ix.pre} ${t}${ix.suf}` : ix.id === 'cdi_pct' ? `${t}${ix.suf}` : `${ix.nome} ${t}${ix.suf}`;
}
// Observação do lançamento e do investimento: o título com o ícone e a seta no fim, como os campos que fecham; fechada, a primeira linha ao lado
export function botaoObs(f, acao) {
  const t = String(f.obs || '').trim().split('\n')[0];
  return html`<button class="abre ttl${f.obsAberta ? ' on' : ''}" data-a="${acao}" aria-expanded="${!!f.obsAberta}">${ic(iconeCampo('Observação'), 'ic-s campo-ic')}<span>Observação</span>${!f.obsAberta && t ? html`<span class="fl-val">· ${t}</span>` : ''}</button>`;
}

/* --------- imagens no formulário de investimento */
// Imagens guardadas com o investimento: só guardar, sem IA (como combinado). Quem lê com IA é o Ler com IA do Adicionar.
export function fotosFormHTML() {
  const fotos = F.fotos || [];
  return html`<div class="campo dobra-c" data-dobra="inv-fotos"><div class="lbl">Imagens guardadas${fotos.length ? html`<span class="fl-val">· ${plural(fotos.length, 'imagem', 'imagens')}</span>` : ''}</div><div class="fotos">
    ${fotos.map(n => html`<div class="foto"><img src="${fotoSrc(n)}" alt="Imagem do investimento" width="96" height="96" loading="lazy" decoding="async" data-a="foto-ver" data-v="${n}">
      <button class="foto-x" data-a="f-foto-rm" data-v="${n}" aria-label="Tirar foto da lista">${ic('x', 'ic-s')}</button></div>`)}
    <button class="foto add" data-a="f-foto-add">${ic('camera')}<span>Guardar</span></button></div>
    <div class="ajuda">Comprovante, print ou extrato.</div></div>`;
}
export function verFoto(n) {
  abrirFolha(() => ({ titulo: 'Imagem', corpo: html`<img class="foto-grande" src="${fotoSrc(n)}" alt="Imagem do investimento" decoding="async" fetchpriority="high">` }), null, true);
}
export function bancoPorNome(nome, d = S.d) {
  const n = semAcento(nome);
  if (!n) return null;
  return d.bancos.find(b => semAcento(b.nome) === n) || d.bancos.find(b => semAcento(b.nome).includes(n) || n.includes(semAcento(b.nome)));
}
export const semAcento = s => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().trim();
