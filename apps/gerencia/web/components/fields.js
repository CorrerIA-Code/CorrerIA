/* Os campos das janelas: fechar pelo título, dizer o escolhido e recusar o vazio. */
import { NF0 } from "../helpers/format.js";
import { FB } from "../screens/bank-form.js";
import { numInt } from "../screens/benefit-form.js";
import { HF, hhmm, minDe, pauseOf, pauseTxt } from "../screens/salary-hours.js";
import { rowsBetween } from "../shared/fixed-lines.js";

/* Um campo de uma janela ou de uma tela (Cor, Observação, Página de ofertas, Toque para cadastrar) também fecha num toque no título (.fold-c, o
   título é o primeiro .lbl); fechado, o escolhido ou o escrito ao lado (.fl-val) */
const FIELDS_KEY = 'gerencia.campos';
let FIELDS_F = null;
function closedFields() {
  if (!FIELDS_F) { try { FIELDS_F = new Set(JSON.parse(localStorage.getItem(FIELDS_KEY) || '[]')); } catch { FIELDS_F = new Set(); } }
  return FIELDS_F;
}
/* Nas janelas, todo campo de escolher (os chips, as opções lado a lado, os quadrinhos, as datas) fecha pelo título, como nos outros apps; fechado, o
   escolhido vai ao lado (.fl-val.fl-auto, lido dos botões marcados), menos quando o campo já diz o seu (a .fl-val dele) */
const SUB_C = 'small, .sub, .badge, .help-text';
function buttonText(b) {
  let text = '', inText = false;  // o Lit parte um texto em pedaços: «Tudo (», «R$ 9,00» e «)» são um só
  for (const n of b.childNodes) {
    if (n.nodeType === 3) { text += (inText ? '' : ' ') + n.data; inText = true; }
    else if (n.nodeType === 1) { inText = false; if (!n.matches(SUB_C) && n.tagName !== 'svg') text += ' ' + n.textContent; }
  }
  return text.replace(/\s+/g, ' ').trim();
}
// Um campo com várias partes diz, fechado, o que elas formam: «07:30 às 17:30, 1 h de pausa» (dizia só a pausa) e as pessoas de um banco (dizia a
// primeira e o nome da aba aberta)
const SAYS_FIELD = {
  horario: () => {
    const p = pauseOf(HF), a = minDe(HF.ini), b = minDe(HF.fim);
    return a == null || b == null ? '' : `${hhmm(a)} às ${hhmm(b)}${p == null ? '' : `, ${p ? pauseTxt(p) + ' de' : 'sem'} pausa`}`;
  },
  pessoas: () => [...new Set(FB.contas.map(k => String(k.pessoa || '').trim()).filter(Boolean))].join(', '),
};
function fieldValue(c) {
  const says = SAYS_FIELD[c.dataset.valor];
  if (says) return says();
  if (c.hasAttribute('data-options')) return [...c.querySelectorAll('.sw.on')].map(b => b.getAttribute('aria-label')).join(', ');
  const myOne = el => el.closest('.form-field') === c && !el.closest('.lbl, .other-n') && !el.matches('.sw');  // O número do Outro já está no data-diz
  // Um campo que junta vários (Saldo e nível, Próximo nível) diz o escrito em cada um, com a unidade e o rótulo curto (data-rot): «Ouro, pede
  // 25.000, tem 3.200»
  if (c.hasAttribute('data-junta')) return [...c.querySelectorAll('input.inp, input[inputmode]')].filter(myOne).map(i => {
    const t = String(i.value || '').trim(), n = i.inputMode === 'numeric' ? numInt(t) : NaN, v = n > 0 ? NF0.format(n) : t, pre = i.closest('.prefix'), sp = pre && pre.querySelector(':scope > span');
    if (!v) return '';
    const before = sp && sp.compareDocumentPosition(i) & Node.DOCUMENT_POSITION_FOLLOWING;
    return [i.dataset.rot, before ? sp.textContent.trim() : '', v, sp && !before ? sp.textContent.trim() : ''].filter(Boolean).join(' ');
  }).filter(Boolean).join(', ');
  const v = [...c.querySelectorAll('.on, [aria-pressed="true"], [aria-checked="true"]')]
    .filter(b => myOne(b) && b.matches('button, .chip, .op, [role="radio"]'))
    .map(b => b.dataset.diz || buttonText(b) || b.getAttribute('title') || b.getAttribute('aria-label') || '').filter(Boolean);
  return [...new Set([fieldText(c), ...v].filter(Boolean))].join(', ');
}
// O escrito num campo de texto (com o R$ da frente); a senha nunca aparece
function fieldText(c) {
  const myOne = el => el.closest('.form-field') === c && !el.closest('.lbl, .other-n');
  const i = [...c.querySelectorAll('input:not([type="hidden"]):not([type="checkbox"]):not([type="radio"]):not([type="file"]), textarea, select')].find(myOne);
  const readData = !i && [...c.querySelectorAll('.prefix > b')].find(myOne);
  const v = i ? String(i.tagName === 'SELECT' ? ((i.selectedOptions || [])[0] || {}).textContent || '' : i.value || '').replace(/\s+/g, ' ').trim() : readData ? readData.textContent.trim() : '';
  if (!v) return '';
  if (i && (i.type === 'password' || i.id === 'password-form-value' || i.id === 'ai-password')) return '••••';
  const pre = (i || readData).closest('.prefix'), sp = pre && pre.querySelector(':scope > span');
  return (sp ? sp.textContent.trim() + ' ' : '') + v;
}
// Numa janela, todo campo com título fecha, também os de texto, menos o nome do que se cria
const FIELD_NAME = '#lf-value, #password-form-name, #b-name, #cat-nome, #fmeta-gain, #frem-name, #iae-nome, #f-nome, #lf-desc, [data-fben="nome"]';
const titleName = t => [...t.childNodes].filter(n => n.nodeType === 3 || (n.nodeType === 1 && !n.matches('.fl-val, .optional') && n.tagName !== 'svg')).map(n => n.textContent).join('').trim();
// sem nada escolhido: «Sem categoria», «Ninguém» (Quem…), «Nenhuma» (uma palavra feminina) ou «Nenhum», como nos outros apps
function emptyOf(title) {
  const t = String(title || '').trim();
  if (/^categoria/i.test(t)) return 'Sem categoria';
  if (/^quem\b/i.test(t)) return 'Ninguém';
  return /^(opç|notas?|observaç|lista|cor\b|fotos?|imagens?|descriç|data|hora|frequência|conta|pessoa|forma|parcela|situaç|moeda|trazer|senha|página|milhas|quantidade|taxa|qual conta|de qual conta|para qual conta)/i.test(t) ? 'Nenhuma' : 'Nenhum';
}
// os campos que fecham por estar numa janela (o template deles não diz), e se o título ganhou a classe lbl
const FOLDING = new Map();
export function clearFields(root) {
  for (const value of root.querySelectorAll('.fl-auto')) value.remove();
  for (const [field, gotLabel] of FOLDING) if (root.contains(field) || !field.isConnected) {
    const title = field.querySelector(':scope > .lbl');
    field.classList.remove('fold-c', 'shut');
    delete field.dataset.fold;
    if (title) { if (gotLabel) title.classList.remove('lbl'); for (const name of ['role', 'tabindex', 'aria-expanded']) title.removeAttribute(name); }
    FOLDING.delete(field);
  }
}
function choiceFields(root) {
  for (const c of root.querySelectorAll('.page-sheet .form-field:not(.fold-c)')) {
    const t = c.querySelector(':scope > .lbl, :scope > label');
    if (!t || c.hasAttribute('data-no-fold') || c.parentElement.closest('.form-field') || c.querySelector(FIELD_NAME)) continue;
    const name = titleName(t);
    if (!name) continue;
    FOLDING.set(c, !t.classList.contains('lbl'));
    t.classList.add('lbl');  // o <label> do campo de texto vira o título que fecha, como o .lbl
    c.classList.add('fold-c');
    c.dataset.fold = 'c:' + name;
  }
  for (const c of root.querySelectorAll('.fold-c')) {
    const t = c.querySelector(':scope > .lbl');
    if (!t || t.querySelector(':scope > .fl-val:not(.fl-auto)')) continue;
    const name = titleName(t);
    const v = fieldValue(c) || (c.classList.contains('date-choice') ? 'Sem data' : emptyOf(name));  // A data vazia, «Sem data»
    let span = t.querySelector(':scope > .fl-auto');
    if (!span) { span = document.createElement('span'); span.className = 'fl-val fl-auto'; t.append(span); }
    span.textContent = '· ' + v;
  }
}
export function applyFields(root = document) {
  const f = closedFields();
  choiceFields(root);
  for (const c of root.querySelectorAll('.fold-c')) {
    const t = c.querySelector(':scope > .lbl, :scope > .benefit-group-header'), k = c.dataset.fold;
    if (!t || !k) continue;
    // Um campo com data-fechado começa fechado (o Descontos na fonte vazio); aberto, fica guardado como «+chave»
    const off = (c.hasAttribute('data-fechado') ? !f.has('+' + k) : f.has(k)) && !c.querySelector('.error, [aria-invalid="true"], .msg-error');  // com erro, aberto
    c.classList.toggle('shut', off);
    t.setAttribute('role', 'button');
    t.tabIndex = -1;
    t.setAttribute('aria-expanded', off ? 'false' : 'true');
  }
  fixedRows(root);
}
// O que fecha: o campo que fecha pelo título e o que abre num botão dele (a Observação)
const fixedRows = root => rowsBetween(root, { forma: '.dialog-body', campo: '.form-field', fecha: '.fold-c, .form-field:has(> .opener)' });
export function toggleField(t) {
  const c = t.parentElement, k = (c.hasAttribute('data-fechado') ? '+' : '') + c.dataset.fold, f = closedFields();
  if (f.has(k)) f.delete(k); else f.add(k);
  try { localStorage.setItem(FIELDS_KEY, JSON.stringify([...f])); } catch { /* janela anônima: só por agora */ }
  applyFields();
}
const fieldTitle = ev => ev.target.closest && !ev.target.closest('button, a, input, select, textarea, [data-a]') ? ev.target.closest('.fold-c > .lbl, .fold-c > .benefit-group-header') : null;
document.addEventListener('click', ev => { const t = fieldTitle(ev); if (t) { ev.preventDefault(); toggleField(t); } });  // o <label> não põe o foco no campo (o teclado do celular)
document.addEventListener('keydown', ev => {
  if (ev.key !== 'Enter' && ev.key !== ' ') return;
  const t = fieldTitle(ev);
  if (t) { ev.preventDefault(); toggleField(t); }
});
