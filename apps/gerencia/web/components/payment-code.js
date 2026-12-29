/* O código do boleto e do Pix. */
import { ajustaFds, somaDia } from "../helpers/cash-math.js";
import { brl, fData, pData } from "../helpers/format.js";
import { LF, round2 } from "../screens/entry-form-parts.js";
import { camOk } from "../shared/camera.js";
import { classes, html, valorVivo } from "../shared/lit.js";
import { ic } from "./date-field.js";

/* O código do boleto e do Pix copia e cola, a mesma conta do payment_code.py (o tests/test_screen_payment_code.py compara os dois): {tipo, codigo, valor, vence}
   ou {erro}. Fica só no lançamento, nunca no fixo (cada mês tem o seu), e nunca vai para a IA. */
const COD_INCOMPLETO = 'Falta um pedaço do código. Copie de novo, do começo ao fim.', COD_NAO_BATE = 'Os números do código não batem. Confira ou copie de novo.',
  COD_NAO_E = 'Isso não parece um código de boleto nem de Pix.';
const codMod10 = s => { let t = 0; [...s].reverse().forEach((c, i) => { const n = +c * (2 - i % 2); t += Math.floor(n / 10) + n % 10; }); return (10 - t % 10) % 10; };
function codMod11(s, banco) {
  let t = 0; [...s].reverse().forEach((c, i) => { t += +c * (2 + i % 8); });
  const r = 11 - t % 11;
  return banco ? (r > 9 ? 1 : r) : r > 9 ? 0 : r;
}
function codCrc(s) {
  let r = 0xFFFF;
  for (const b of new TextEncoder().encode(s)) { r ^= b << 8; for (let k = 0; k < 8; k++) r = (r & 0x8000 ? (r << 1) ^ 0x1021 : r << 1) & 0xFFFF; }
  return r.toString(16).toUpperCase().padStart(4, '0');
}
function codPix(s) {
  if (!/6304[0-9A-F]{4}$/i.test(s)) return { erro: COD_INCOMPLETO };
  if (codCrc(s.slice(0, -4)) !== s.slice(-4).toUpperCase()) return { erro: COD_NAO_BATE };
  let v = '';
  for (let i = 0; /^\d{4}/.test(s.slice(i, i + 4));) { const n = +s.slice(i + 2, i + 4); if (s.slice(i, i + 2) === '54') v = s.slice(i + 4, i + 4 + n); i += 4 + n; }
  return { tipo: 'pix', codigo: s, valor: (/^\d{1,10}(\.\d{1,2})?$/.test(v) && round2(+v)) || null, vence: null };
}
export function lerCodigo(texto) {
  const s = String(texto || '').trim().replace(/\s+/g, ' ');
  if (!s || s.length > 700) return { erro: COD_NAO_E };
  if (s.startsWith('0002')) return codPix(s);
  const d = s.replace(/\D/g, '');
  if (/[^\d .-]/.test(s) || d.length < 30) return { erro: COD_NAO_E };
  const consumo = d[0] === '8', dv = consumo && '67'.includes(d[2]) ? codMod10 : x => codMod11(x, !consumo);
  if (!(d.length === 44 || d.length === (consumo ? 48 : 47))) return { erro: COD_INCOMPLETO };
  let b = d;
  if (consumo) {
    if (!'6789'.includes(d[2])) return { erro: COD_NAO_BATE };
    if (d.length === 48) {
      const bl = [0, 12, 24, 36].map(i => d.slice(i, i + 12));
      if (bl.some(x => dv(x.slice(0, 11)) !== +x[11])) return { erro: COD_NAO_BATE };
      b = bl.map(x => x.slice(0, 11)).join('');
    }
    if (dv(b.slice(0, 3) + b.slice(4)) !== +b[3]) return { erro: COD_NAO_BATE };
    return { tipo: 'consumo', codigo: [0, 11, 22, 33].map(i => b.slice(i, i + 11) + dv(b.slice(i, i + 11))).join(''),
      valor: ('68'.includes(b[2]) && +b.slice(4, 15) / 100) || null, vence: null };
  }
  if (d.length === 47) {
    if ([[0, 9], [10, 20], [21, 31]].some(([i, f]) => codMod10(d.slice(i, f)) !== +d[f])) return { erro: COD_NAO_BATE };
    b = d.slice(0, 4) + d.slice(32) + d.slice(4, 9) + d.slice(10, 20) + d.slice(21, 31);
  }
  if (dv(b.slice(0, 4) + b.slice(5)) !== +b[4]) return { erro: COD_NAO_BATE };
  const l = b.slice(19), campos = [b.slice(0, 4) + l.slice(0, 5), l.slice(5, 15), l.slice(15)], fator = +b.slice(5, 9);
  return { tipo: 'banco', codigo: campos.map(x => x + codMod10(x)).join('') + b[4] + b.slice(5, 19), valor: +b.slice(9, 19) / 100 || null,
    vence: fator >= 1000 ? somaDia('2025-02-22', fator - 1000) : null };
}
// o que dizer antes de pagar (igual ao conferir do payment_code.py); '': está tudo certo
function avisoCodigo(l) {
  const c = lerCodigo(l.codigo);
  if (c.erro) return c.erro;
  if (c.valor == null) return `${c.tipo === 'pix' ? 'O Pix' : 'O código'} não traz o valor. Confira no banco.`;
  const dif = [];
  if (Math.abs(c.valor - (+l.valor || 0)) > 0.005) dif.push(`é de ${brl(c.valor)}`);
  if (c.vence && ![c.vence, ajustaFds(c.vence, 'seg'), ajustaFds(c.vence, 'sex')].includes(l.data)) dif.push(`vence em ${fData(pData(c.vence))}`);
  return dif.length ? `Confira antes de pagar: o código ${dif.join(' e ')}.` : '';
}
// o código que ficou no campo: numa conta nova, o valor e o vencimento que faltam vêm dele
export function porCodigo(texto) {
  const f = LF, c = lerCodigo(texto);
  f.codigo = c.erro ? String(texto || '').trim() : c.codigo;
  delete f.erros.codigo;
  if (c.erro || f.id) return;
  if (c.valor && !f.valor) { f.valor = c.valor; delete f.erros.valor; }
  if (c.vence && !f.dataMexida) f.data = c.vence;
  f.pago = false; f.pagoMexido = true;
}
const leCodigos = () => typeof window.BarcodeDetector === 'function' && camOk();
export function campoCodigo(f) {
  const tem = !!f.codigo, c = tem ? lerCodigo(f.codigo) : null, aberto = f.codAberto ?? tem, aviso = tem && !c.erro ? avisoCodigo(f) : '';
  const cam = leCodigos() ? html`<button type="button" class="btn out" data-a="lf-cod-cam">${ic('scan')}Ler com a câmera</button>` : '';
  const cop = tem && !c.erro ? html`<button type="button" class="btn out" data-a="cod-copiar" data-v="${f.codigo}">${ic('copy')}Copiar código</button>` : '';
  return html`<div class="campo lf-cod"><button type="button" class="abre ttl${aberto ? ' on' : ''}" data-a="lf-cod" aria-expanded="${aberto}">${ic('scan', 'ic-s campo-ic')}<span>Código do boleto ou do Pix</span></button>
    ${aberto ? html`<textarea class="inp obs-txt" ${classes({ erro: tem && c.erro })} id="lf-codigo" data-lf="codigo" rows="2" placeholder="Cole o código" autocomplete="off" spellcheck="false" .value=${valorVivo(f.codigo || '')}></textarea>
      ${tem && c.erro ? html`<div class="msg-erro">${c.erro}</div>` : aviso ? html`<div class="msg-erro">${aviso}</div>` : ''}${cam || cop ? html`<div class="cod-bts">${cam}${cop}</div>` : ''}` : ''}</div>`;
}
// na lista, embaixo da conta que falta pagar
export function linhaCodigo(l) {
  if (l.pago || !l.codigo) return '';
  const aviso = avisoCodigo(l);
  return html`<div class="lanc-cod">${aviso ? html`<span class="msg-erro">${aviso}</span>` : ''}<button class="btn out" data-a="cod-copiar" data-v="${l.codigo}">${ic('copy')}Copiar código</button></div>`;
}
