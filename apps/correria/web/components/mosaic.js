/* Os cartões em duas colunas, em mosaico. */
import { DESK } from "../core/state.js";

/* No computador, a .ag-grade é um mosaico. As linhas da grade têm 2 px e cada cartão ocupa as linhas da altura dele (com o vão), então o seguinte
   entra na coluna mais curta, logo embaixo do que acabou. No fim de cada trecho (até um cartão na largura toda, como o Hoje nos apps), o último de
   cada coluna estica até o fim do mais comprido: a borda de baixo continua alinhada; o fechado não estica. As Configurações (a .cfg-grade de cada
   aba) em duas colunas; sem o mosaico, em linhas de dois (o CSS), e aqui só o .mos-um: o cartão que a busca deixou sozinho usa a largura toda. */
const MOSAICO_LINHA = 2, MOSAICO_VAO = 18;
export function mosaico() {
  document.querySelectorAll('#app .ag-grade').forEach(mosaicoGrade);
  document.querySelectorAll('#app .cfg-grade').forEach(g => {
    g.classList.toggle('mos-um', [...g.children].filter(c => !c.hidden).length < 2);
  });
}
function mosaicoGrade(g) {
  const cards = [...g.children].filter(c => !c.hidden);
  [...g.children].forEach(c => { c.style.removeProperty('--mos'); });  // as linhas de cada um (o CSS só usa no computador)
  g.classList.remove('mosaico');
  g.classList.toggle('mos-um', cards.length < 2);
  if (cards.length < 2 || !(DESK && DESK.matches) || getComputedStyle(g).gridTemplateColumns.split(' ').length < 2) return;
  g.classList.add('mosaico', 'medindo');  // as alturas sem esticar
  const alt = cards.map(c => c.getBoundingClientRect().height);
  g.classList.remove('medindo');
  const span = cards.map((c, i) => Math.max(1, Math.ceil((alt[i] + MOSAICO_VAO) / MOSAICO_LINHA)));
  cards.forEach((c, i) => { c.style.setProperty('--mos', span[i]); });
  const larg = g.getBoundingClientRect().width;
  const fim = ts => {  // o último de cada coluna do trecho estica até o mais comprido
    const ult = new Map();
    ts.forEach(i => {
      const r = cards[i].getBoundingClientRect(), x = Math.round(r.left);
      if (!ult.has(x) || r.bottom > ult.get(x).b) ult.set(x, { i, b: r.bottom });
    });
    const max = Math.max(...[...ult.values()].map(u => u.b));
    ult.forEach(({ i, b }) => {
      const n = Math.round((max - b) / MOSAICO_LINHA);
      if (n > 0 && !cards[i].classList.contains('fechada')) cards[i].style.setProperty('--mos', span[i] + n);
    });
  };
  let trecho = [];
  cards.forEach((c, i) => {
    if (c.getBoundingClientRect().width > larg * 0.75) { if (trecho.length) fim(trecho); trecho = []; } else trecho.push(i);
  });
  if (trecho.length) fim(trecho);
}
let mosaicoAgendado = false;
export const mosaicoDepois = () => {
  if (mosaicoAgendado) return;
  mosaicoAgendado = true;
  requestAnimationFrame(() => { mosaicoAgendado = false; mosaico(); });
};
window.addEventListener('resize', mosaicoDepois);
if (DESK && DESK.addEventListener) DESK.addEventListener('change', mosaicoDepois);
if (document.fonts && document.fonts.ready) document.fonts.ready.then(mosaicoDepois);
