/* Os campos das janelas: fechar pelo título, dizer o escolhido e recusar o vazio. */
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { append, html, nothing } from "../shared/lit.js";
import { stored, stash, ic } from "./icons.js";

/* Na janela, cada campo fecha pelo título, como nos outros apps; fechado, o escolhido ao lado do título (sem nada, «Nenhum»). O nome do
   que se cria não fecha, nem os campos de cada etapa de uma ronda (a etapa inteira é que fecha). O aparelho lembra (pelo título). */
export const rdClosedApps = () => { try { return new Set(JSON.parse(stored('correria-rd-apps') || '[]')); } catch { return new Set(); } };
const closedFields = () => { try { return new Set(JSON.parse(stored('correria-campos') || '[]')); } catch { return new Set(); } };
function fieldValue(c) {
  const myOne = x => x.closest('.form-field') === c && !x.closest('.fold-field');
  // O botão sem a linha de baixo (small) e sem os ícones, em qualquer nível (nos prontos, a small fica dentro de um span)
  const txt = b => { const k = b.cloneNode(true); k.querySelectorAll('small, svg').forEach(x => x.remove()); return k.textContent.replace(/\s+/g, ' ').trim(); };
  const v = [...c.querySelectorAll('.on, [aria-checked="true"]')].filter(b => myOne(b) && b.matches('button')).map(txt).filter(Boolean);
  if (v.length) return [...new Set(v)].join(', ');
  const names = [...c.querySelectorAll('.board-picker li b')].filter(myOne).map(b => b.textContent.trim()).filter(Boolean);
  if (names.length) return names.join(', ');
  return [...c.querySelectorAll('select, textarea, input')].filter(myOne)
    .map(x => (x.tagName === 'SELECT' ? (x.selectedOptions[0] || {}).textContent || '' : x.value || '').split('\n')[0].trim()).filter(Boolean).join(' · ');
}
// o título sem o escolhido, que da pintura de antes já está ao lado dele
function titleOf(label) {
  const copy = label.cloneNode(true);
  copy.querySelectorAll('.fl-val').forEach(x => x.remove());
  return copy.textContent.replace(/\s*\(.*\)\s*$/, '').trim();
}
// o campo que fechava e agora não fecha (o que se escolhe chegou depois do «Abrindo…»): é o mesmo elemento
function unfoldable(field, label) {
  if (!label.classList.contains('fold-field')) return;
  append(nothing, label);
  label.classList.remove('fold-field');
  field.classList.remove('is-closed');
  ['data-campo', 'role', 'tabindex', 'aria-expanded'].forEach(name => label.removeAttribute(name));
}
export function foldFields(root) {
  const F = closedFields();
  // O que mostrar, do Novo quadro, abre em todo quadro novo e fecha com o escolhido (não fica guardado no aparelho)
  if (S.qd && !S.qd.lista) F.add('#qd-pronto'); else F.delete('#qd-pronto');
  root.querySelectorAll('.window .form-field, .board-view-box .form-field').forEach(c => {
    const r = c.firstElementChild;
    if (!r || !r.matches('label, b') || !c.children[1] || c.closest('li') || c.querySelector('#qd-nome, #rd-nome, #f-parcel-name, #f-phone-name, .phone-where, #arrival-people, #mcp-nome, #alexa-recado, #alexa-end, #alexa-which, #prog-novo, #prog-mais, #trk-code, #pw-link, #tp-subject')) { if (r) unfoldable(c, r); return; }
    const k = c.id ? '#' + c.id : titleOf(r);  // com id, o do campo (dois «Sensores» na pronta)
    r.classList.add('fold-field');
    r.dataset.campo = k;
    r.setAttribute('role', 'button');
    r.setAttribute('tabindex', '-1');
    r.setAttribute('aria-expanded', String(!F.has(k)));
    const v = c.hasAttribute('data-sem-valor') ? '' : fieldValue(c) || (c.querySelector('#qd-busca') ? '' : 'Nenhum');  // A Prévia não tem escolhido
    append(html`${v ? html`<span class="fl-val">· ${v}</span>` : ''}${ic('chev', 'ic-s arrow')}`, r);
    c.classList.toggle('is-closed', F.has(k));
  });
}
export function foldField(r) {
  const F = closedFields(), k = r.dataset.campo;
  if (k === '#qd-pronto') { S.qd.lista = !S.qd.lista; render(); return; }
  if (F.has(k)) F.delete(k); else F.add(k);
  stash('correria-campos', JSON.stringify([...F]));
  render();
}
