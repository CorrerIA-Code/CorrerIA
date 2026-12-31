/* Escrever dinheiro, datas, nomes e plurais. */
import { S } from "../core/state.js";
import { intercalar } from "../shared/lit.js";
import { yearHolidays } from "./cash-math.js";

export const uid = () => Math.random().toString(36).slice(2, 9) + Date.now().toString(36).slice(-4);
export const clone = o => structuredClone(o);
export const colorOk = c => (/^#[0-9a-f]{6}$/i.test(c || '') ? c : null);
export const store = {
  get(k, d) { try { const v = localStorage.getItem('gerencia.' + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem('gerencia.' + k, JSON.stringify(v)); } catch { /* sem armazenamento */ } },
};

export const today = () => { const d = new Date(); d.setHours(0, 0, 0, 0); return d; };
export const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
export const pData = s => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s || ''); return m ? new Date(+m[1], +m[2] - 1, +m[3]) : null; };
export const daysBetween = (a, b) => Math.round((b - a) / 86400000);
// no mês sem esse dia, o último dele: 31/01 e mais um mês é 28/02, nunca março
export const addMonths = (d, n) => new Date(d.getFullYear(), d.getMonth() + n, Math.min(d.getDate(), new Date(d.getFullYear(), d.getMonth() + n + 1, 0).getDate()));
export const fData = d => d ? d.toLocaleDateString('pt-BR') : '';
export const fDataC = d => d ? `${String(d.getDate()).padStart(2, '0')}/${String(d.getMonth() + 1).padStart(2, '0')}` : '';
export const MONTHS = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];
export const fMonthYear = d => `${MONTHS[d.getMonth()]}/${String(d.getFullYear()).slice(2)}`;

// de segunda a sexta, sem os feriados nacionais (os do feriado); a mesma conta do calc.dias_uteis
export function businessDays(d0, d1) {
  if (!d0 || !d1 || d1 <= d0) return 0;
  const total = daysBetween(d0, d1);
  let n = Math.floor(total / 7) * 5;
  const wd = (d0.getDay() + 6) % 7; // segunda = 0
  for (let i = 1; i <= total % 7; i++) if ((wd + i) % 7 < 5) n++;
  for (let a = d0.getFullYear(); a <= d1.getFullYear(); a++)
    for (const s of Object.keys(yearHolidays(a))) { const f = pData(s); if (f && f > d0 && f <= d1 && f.getDay() > 0 && f.getDay() < 6) n--; }
  return n;
}

export const NF2 = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const NF0 = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 });
const NFP = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 });
const COMPACT_NUMBER = new Intl.NumberFormat('pt-BR', { notation: 'compact', maximumFractionDigits: 1 });
export const OC = '•••••';
// O que arredonda para zero sai sem o sinal (o «R$ -0 por mês» dos Fixos)
const noMinusZero = (v, c) => Math.abs(v) < (c ? 0.005 : 0.5) ? 0 : v;
// O «R$» preso ao número (o espaço que não quebra: ele não fica sozinho no fim da linha) e o negativo sempre com o sinal na frente, «−R$ 5» (o Caixa
// escrevia «R$ -5»), como o fmt_brl do calc.py
export const RS = 'R$\u00a0';
// o outsideBrl não esconde: o preço de uma loja ou de um plano (não é da casa) e o que vai para os dados
export const outsideBrl = (v, c = 2) => { const x = noMinusZero(v, c); return (x < 0 ? '−' : '') + RS + (c ? NF2 : NF0).format(Math.abs(x)); };
export const brl = (v, c = 2) => S.oculto ? RS + OC : outsideBrl(v, c);
export const numf = (v, c = 2) => S.oculto ? OC : (c ? NF2 : NF0).format(v);
export const pct = v => NFP.format(v);
// fatias (categorias, divisão da carteira): sempre uma casa, para os números ficarem do mesmo tamanho
const NF1 = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
export const pct1 = v => NF1.format(v);
// «Sobrou R$ 2.281» ou, no vermelho, «Faltou R$ 49.081»: a palavra diz o sinal, como no Fim do mês («Vai faltar»)
export const wasLeft = v => [noMinusZero(v, 0) < 0 ? 'Faltou' : 'Sobrou', brl(Math.abs(v), 0)];
// Os pedaços de uma linha (texto, ou marcação) com « · » no meio; na quebra, o ponto fica no fim da linha de cima
export const merge = l => {
  const parts = l.filter(Boolean).map(x => (typeof x === 'string' ? x.replace(/ · /g, '\u00a0· ') : x));
  return parts.every(x => typeof x === 'string') ? parts.join('\u00a0· ') : intercalar(parts, '\u00a0· ');
};
// «712» (sem centavos), «1,5 mil», «2,3 mi»: o compacto do graficos.py
const short = v => { const a = Math.abs(v), t = COMPACT_NUMBER.format(a < 1000 ? Math.round(a) : a); return (v < 0 && t !== '0' ? '−' : '') + t; };
export const compact = v => S.oculto ? '•••' : short(v);
// O dinheiro curto com o R$
export const sideBrl = v => S.oculto ? '•••' : RS + short(v);
// dinheiro digitado: "100.000", "100000", "1.234,56" ou "1234,5"
export const moneyNum = t => { const s = String(t ?? '').trim().replace(/[\sR$]/g, '').replace('−', '-'); if (!s) return NaN; return parseFloat(s.includes(',') ? s.replace(/\./g, '').replace(',', '.') : /^-?[1-9]\d{0,2}(\.\d{3})+$/.test(s) ? s.replace(/\./g, '') : s); };
export const parseNum = t => { const s = String(t ?? '').trim().replace(/\s/g, ''); if (!s) return NaN; return parseFloat(s.includes(',') ? s.replace(/\./g, '').replace(',', '.') : s); };
export const plural = (n, s, p) => `${n} ${n === 1 ? s : p}`;
