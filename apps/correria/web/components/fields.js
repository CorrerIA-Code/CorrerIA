/* Os campos das janelas: fechar pelo título, dizer o escolhido e recusar o vazio. */
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { esc, guardada, guardar, ic } from "./icons.js";

/* Na janela, cada campo fecha pelo título, como nos outros apps; fechado, o escolhido ao lado do título (sem nada, «Nenhum»). O nome do que se cria
   não fecha, nem os campos de cada etapa de uma ronda (a etapa inteira é que fecha, 1.158.0). O aparelho lembra (pelo título). */
export const rdAppsFechados = () => { try { return new Set(JSON.parse(guardada('correria-rd-apps') || '[]')); } catch { return new Set(); } };
const camposFechados = () => { try { return new Set(JSON.parse(guardada('correria-campos') || '[]')); } catch { return new Set(); } };
function valorCampo(c) {
  const meu = x => x.closest('.campo') === c && !x.closest('.dobra-campo');
  // O botão sem a linha de baixo (small) e sem os ícones, em qualquer nível (nos prontos, a small fica dentro de um span)
  const txt = b => { const k = b.cloneNode(true); k.querySelectorAll('small, svg').forEach(x => x.remove()); return k.textContent.replace(/\s+/g, ' ').trim(); };
  const v = [...c.querySelectorAll('.on, [aria-checked="true"]')].filter(b => meu(b) && b.matches('button')).map(txt).filter(Boolean);
  if (v.length) return [...new Set(v)].join(', ');
  const nomes = [...c.querySelectorAll('.qd-esc li b')].filter(meu).map(b => b.textContent.trim()).filter(Boolean);
  if (nomes.length) return nomes.join(', ');
  return [...c.querySelectorAll('select, textarea, input')].filter(meu)
    .map(x => (x.tagName === 'SELECT' ? (x.selectedOptions[0] || {}).textContent || '' : x.value || '').split('\n')[0].trim()).filter(Boolean).join(' · ');
}
export function dobrarCampos(raiz) {
  const F = camposFechados();
  // O que mostrar, do Novo quadro, abre em todo quadro novo e fecha com o escolhido (não fica guardado no aparelho)
  if (S.qd && !S.qd.lista) F.add('#qd-pronto'); else F.delete('#qd-pronto');
  raiz.querySelectorAll('.janela .campo, .qd-ver-caixa .campo').forEach(c => {
    const r = c.firstElementChild;
    if (!r || !r.matches('label, b') || !c.children[1] || c.closest('li') || c.querySelector('#qd-nome, #rd-nome, #f-enc-nome, #f-cel-nome, .cel-onde, #chg-pessoas, #mc-nome, #alexa-recado, #alexa-fim, #alexa-qual, #prog-novo, #prog-mais')) return;
    const k = c.id ? '#' + c.id : r.textContent.replace(/\s*\(.*\)\s*$/, '').trim();  // com id, o do campo (dois «Sensores» na pronta)
    r.classList.add('dobra-campo');
    r.dataset.campo = k;
    r.setAttribute('role', 'button');
    r.setAttribute('tabindex', '-1');
    r.setAttribute('aria-expanded', String(!F.has(k)));
    const v = c.hasAttribute('data-sem-valor') ? '' : valorCampo(c) || (c.querySelector('#qd-busca') ? '' : 'Nenhum');  // A Prévia não tem escolhido
    r.insertAdjacentHTML('beforeend', (v ? `<span class="fl-val">· ${esc(v)}</span>` : '') + ic('chev', 'ic-s seta'));
    c.classList.toggle('fechado', F.has(k));
  });
}
export function dobrarCampo(r) {
  const F = camposFechados(), k = r.dataset.campo;
  if (k === '#qd-pronto') { S.qd.lista = !S.qd.lista; render(); return; }
  if (F.has(k)) F.delete(k); else F.add(k);
  guardar('correria-campos', JSON.stringify([...F]));
  render();
}
