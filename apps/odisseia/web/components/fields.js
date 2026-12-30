/* Os campos das janelas: fechar pelo título, dizer o escolhido e recusar o vazio. */
import { S } from "../core/state.js";
import { filterOnly } from "./nav.js";

/* O que um campo de janela tem escolhido ou escrito (para o campo fechado): os botões marcados, senão a caixa de
   seleção, senão o texto */
const SUB_FIELD = 'small, .sub, .badge, .n, .cont';
const buttonText = b => [...b.childNodes].filter(n => n.nodeType === 3 || (n.nodeType === 1 && !n.matches(SUB_FIELD) && n.tagName !== 'svg'))
  .map(n => n.textContent).join(' ').replace(/\s+/g, ' ').trim();
// sem nada escolhido nem escrito: «Sem categoria», «Ninguém» (Quem…), «Nenhuma» (uma palavra feminina) ou «Nenhum»
export function emptyOf(title) {
  const t = String(title || '').trim();
  if (/^categoria/i.test(t)) return 'Sem categoria';
  if (/^quem\b/i.test(t)) return 'Ninguém';
  return /^(notas?|observaç|lista|cor\b|fotos?|descriç|data|hora|temporada|plataforma|situaç|coleç)/i.test(t) ? 'Nenhuma' : 'Nenhum';
}
export function fieldValue(c) {
  const myOne = el => el.closest('.form-field') === c && !el.closest('.lbl, .fold-field');
  const v = [...c.querySelectorAll('.on, .sel, [aria-pressed="true"], [aria-checked="true"]')]
    .filter(b => myOne(b) && b.matches('button, .chip, .choice, [role="radio"], [role="checkbox"]'))
    .map(b => buttonText(b) || b.getAttribute('title') || b.getAttribute('aria-label') || '').filter(Boolean);
  // Um campo de ler (a Sinopse, o Autor, o Onde assistir) diz o que mostrar no data-resumo; dizia «Nenhum» com o campo cheio
  let t = v.length ? [...new Set(v)].join(', ') : c.dataset.resumo != null ? c.dataset.resumo : [...c.querySelectorAll('select, textarea, input:not([type=checkbox]):not([type=radio]):not([type=file]):not([type=hidden])')]
    .filter(myOne)
    .map(x => (x.tagName === 'SELECT' ? (x.value !== '' ? (x.selectedOptions[0] || {}).textContent || '' : '') : (x.value || '').split('\n')[0]).replace(/\s+/g, ' ').trim())
    .filter(Boolean).join(' · ');
  if (t.length > 48) t = t.slice(0, 47) + '…';
  return t;
}

/* ---------- a barra de baixo e a lateral (o padrão da família) */
const NAV = [['agora', 'Agora', 'clock'], ['buscar', 'Mídias', 'midias'], ['+', 'Adicionar', 'plus'], ['vistos', 'Concluídos', 'visto'], ['mais', 'Mais', 'mais']];
/* Opções › Guardar o que foi concluído. Desligado, o Concluídos sai da barra (a de baixo fica com quatro, o + no lugar dele), o Visto sai da lateral
   e dos filtros, o Já vi do + some e concluir tira o título da lista (o servidor tira e devolve como estava, para o Desfazer) */
export const stashes = () => !S.e || S.e.ajustes.historico !== false;
/* Desligado, os Gráficos ficam na barra de baixo no lugar do Concluídos (aceso na tela deles) e saem do Mais; o Relatório continua no Mais. Na
   lateral eles já estavam logo depois do Buscar: ficam lá, uma vez só */
const NAV_CHARTS = ['graficos', 'Gráficos', 'chart'];
export const navItems = () => NAV.map(x => (x[0] === 'vistos' && !stashes() ? NAV_CHARTS : x));
// o toque no Ver todos do Agora e o link /buscar/quero deixam só a situação
export const statusOnly = (situation, kind = '') => filterOnly({ situacao: situation, tipo: kind });
