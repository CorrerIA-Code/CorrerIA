/* As janelas: abrir, desenhar, fechar e perguntar se salva. */
import { mudouFolha } from "../core/navigation.js";
import { S, lerJSON } from "../core/state.js";
import { folhaAdicionar, folhaColar, folhaFalar } from "../screens/add-title.js";
import { folhaBib, folhaCategoria, folhaLote, folhaMao } from "../screens/categories.js";
import { folhaOrdem } from "../screens/charts.js";
import { folhaConversa, iaOn } from "../screens/chat.js";
import { folhaCatTitulo, folhaJuntos, folhaSorteio } from "../screens/draw-title.js";
import { olharNov } from "../screens/research.js";
import { folhaStream } from "../screens/search.js";
import { folhaAssistidos, folhaZips } from "../screens/settings-data.js";
import { folhaColecao, folhaSitTitulo, folhaTitulo } from "../screens/title-sheet.js";
import { focoDe, voltarFoco } from "../shared/keep-focus.js";
import { valorCampo, vazioDe } from "./fields.js";
import { $, esc, ic } from "./icons.js";

// O campo pintado de novo volta com a mesma seleção (o começo, o fim e o lado), não só com o cursor no começo dela: com o texto marcado para ser
// trocado, a lista que chega no meio (o «Em alta» do Adicionar) fazia o que se digitava entrar antes do texto («viagemvi») em vez de trocar
export function selecaoDe(a) { try { return a && a.selectionStart != null ? [a.selectionStart, a.selectionEnd, a.selectionDirection || 'none'] : null; } catch { return null; } }
export function voltarSelecao(x, s) { try { if (s) x.setSelectionRange(s[0], s[1], s[2]); } catch { /* sem seleção */ } }

/**
 * As janelas com campos (o Adicionar, a ficha do título, a categoria, o Alterar); a Conversa, os Backups, as Versões e a coleção ficam com os 600
 * px.
 */
const FOLHAS_LARGAS = ['adicionar', 'titulo', 'sit-titulo', 'mao', 'cat-titulo', 'categoria', 'lote'];
const NOME_CAMPO = '#cat-nome, #mao-nome';

export function pintarJanela() {
  const el = $('#janela');
  const f = S.folha;
  const doTit = f && ['titulo', 'cat-titulo', 'sit-titulo'].includes(f.tipo), t = doTit ? S.e.titulos.find(x => x.id === f.id) : null;
  const j = !f || (doTit && !t) || (f.tipo === 'conversa' && !iaOn()) || (f.tipo === 'falar' && !S.add) ? null : f.tipo === 'conversa' ? folhaConversa() : f.tipo === 'falar' ? folhaFalar() : f.tipo === 'adicionar' ? folhaAdicionar() : f.tipo === 'colar' && S.add ? folhaColar() : f.tipo === 'colecao' ? folhaColecao(f)
    : f.tipo === 'gr-ordem' ? folhaOrdem(f) : f.tipo === 'categoria' ? folhaCategoria(f) : f.tipo === 'bib' ? folhaBib(f) : f.tipo === 'lote' ? folhaLote() : f.tipo === 'mao' ? folhaMao(f) : f.tipo === 'sorteio' ? folhaSorteio() : f.tipo === 'juntos' ? folhaJuntos() : f.tipo === 'stream' ? folhaStream(f) : f.tipo === 'sit-titulo' ? folhaSitTitulo(t) : f.tipo === 'cat-titulo' ? folhaCatTitulo(t)
      : f.tipo === 'backups' || f.tipo === 'versoes' ? folhaZips(f) : f.tipo === 'assistidos' ? folhaAssistidos() : folhaTitulo(t);
  if (!j) {
    if (el.hasChildNodes()) el.replaceChildren();
    document.body.classList.remove('com-folha');
    return;
  }
  const corpoAntes = el.querySelector('.folha-corpo'), rolou = corpoAntes && corpoAntes.dataset.k === (f.tipo + (f.id || '')) ? corpoAntes.scrollTop : 0;
  const foco = document.activeElement && el.contains(document.activeElement) ? document.activeElement.id : '';
  const sel = foco && selecaoDe(document.activeElement);
  const focoBt = !foco ? focoDe(el) : null;  // Um botão com o foco do teclado continua com ele
  // a mesma janela pintada de novo (um toque, a lista que chegou) não sobe outra vez
  const fixa = corpoAntes && corpoAntes.dataset.k === (f.tipo + (f.id || ''));
  // As de adicionar e de editar vão até 1280 px no computador (FOLHAS_LARGAS)
  const larga = FOLHAS_LARGAS.includes(f.tipo);
  // O Falar, pequeno no computador (o .falar): o pé fica dentro do que rola, preso no fim da janela (o position: sticky); o da Conversa é o campo de
  // escrever, que não rola
  const pe = j.pe ? `<div class="folha-pe">${j.pe}</div>` : '';
  el.innerHTML = `<div class="veu" data-a="fechar"></div><div class="folha${j.alta ? ' alta' : ''}${j.conversa ? ' conversa' : ''}${fixa ? ' fixa' : ''}${larga ? ' larga' : ''}${f.tipo === 'falar' ? ' falar' : ''}" role="dialog" aria-modal="true" tabindex="-1" aria-label="${esc(j.titulo)}">
      <div class="folha-cab"><h2><span class="folha-ic">${ic(j.icone)}</span><span class="folha-tt">${esc(j.titulo)}</span></h2><button class="fechar" data-a="fechar" tabindex="-1" aria-label="Fechar">${ic('x')}</button></div>
      <div class="folha-corpo" data-k="${f.tipo + (f.id || '')}"><div class="folha-meio">${j.corpo}</div>${j.conversa ? '' : pe}</div>${j.conversa ? pe : ''}</div>
      ${S.sair && mudouFolha() ? `<div class="sair-fundo" data-a="sair-ficar"><div class="sair-caixa" role="alertdialog" aria-modal="true" aria-labelledby="sair-t" data-a="sair-nada">
        <h2 id="sair-t"><span class="folha-ic" aria-hidden="true">${ic('alert')}</span>Salvar as mudanças?</h2>
        <div class="acoes dois"><button class="btn perigo" data-a="sair-descartar">${ic('trash', 'ic-s')}Descartar</button><button class="btn pri" data-a="sair-salvar">${ic('check', 'ic-s')}Salvar</button></div></div></div>` : ''}`;
  document.body.classList.add('com-folha');
  const corpo = el.querySelector('.folha-corpo');
  // Cada campo da janela fecha e abre pelo título, com a seta no canto; o aparelho lembra (pelo título): o nome do que se cria ou edita fica sempre
  // aberto, também no aparelho que o tinha fechado
  const F = new Set(lerJSON('odisseia-campos', []));
  corpo.querySelectorAll('.folha-meio > .campo, .folha-meio > .campos-par > .campo').forEach(c => {
    const r = c.querySelector(':scope > .lbl, :scope > label');
    if (!r || !c.children[1] || c.querySelector(NOME_CAMPO)) return;
    const k = r.textContent.trim().replace(/^\d+ /, '');
    r.classList.add('dobra-campo');
    r.dataset.campo = k;
    r.setAttribute('role', 'button');
    const fechado = F.has(k) && !(f.nov && c.classList.contains('nov-campo'));  // Quem veio pelas novidades acha a seção aberta
    r.setAttribute('aria-expanded', String(!fechado));
    // Fechado, o escolhido ou o escrito ao lado do título, como nos outros apps
    const v = valorCampo(c) || (c.dataset.resumo != null ? '' : vazioDe(k));
    r.insertAdjacentHTML('beforeend', (v ? `<span class="fl-val">· ${esc(v)}</span>` : '<span class="fl-val"></span>') + ic('chev', 'ic-s seta'));
    c.classList.toggle('fechado', fechado);
  });
  if (rolou) corpo.scrollTop = rolou;
  olharNov(f, corpo);
  if (j.conversa && S.ch.rolar) { corpo.scrollTop = corpo.scrollHeight; S.ch.rolar = false; }  // a mensagem nova à vista
  if (foco && $('#' + foco)) { const x = $('#' + foco); x.focus({ preventScroll: true }); voltarSelecao(x, sel); }
  else if (focoBt) voltarFoco(el, focoBt);
  else if (S.focarFolha) { S.focarFolha = false; const fo = el.querySelector('.folha'); if (fo) fo.focus({ preventScroll: true }); }
}
