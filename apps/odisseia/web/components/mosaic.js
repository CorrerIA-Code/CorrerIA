/* Os cartões em duas colunas, em mosaico. */
import { MOSAICO_LINHA } from "../screens/charts.js";

// O ingresso do Agora sozinho na coluna dele cresce até o fim da coluna do lado; se fosse deixar de parecer um ingresso, vai para a largura toda (o
// inteiro), com os cartões embaixo
export function mosaicoGrade(g, inteiro) {
  const cards = [...g.children].filter(c => !c.hidden), ing = cards.find(c => c.classList.contains('ingresso'));
  // Um .largo (os três Quero) corta o mosaico em trechos, e as duas colunas de cada um terminam juntas; o cartão sozinho no trecho dele e o ingresso
  // sem ninguém ao lado ocupam a largura toda: nada solto no vazio
  const largo = c => c.classList.contains('largo'), trechos = [[]];
  if (ing && cards.length > 1 && largo(cards[cards.indexOf(ing) + 1] || ing)) inteiro = true;
  cards.forEach(c => { if (largo(c) || (inteiro && c === ing)) trechos.push([]); else trechos[trechos.length - 1].push(c); });
  cards.forEach(c => { c.style.removeProperty('--mos'); c.classList.remove('mos-so'); });
  trechos.forEach(x => { if (x.length === 1) x[0].classList.add('mos-so'); });
  g.classList.remove('mos-on');
  g.classList.toggle('mos-um', cards.length - (inteiro ? 1 : 0) < 2);
  if (ing) ing.classList.toggle('inteiro', !!inteiro);
  if (ing && !ing.dataset.nivel) ing.style.removeProperty('min-height');
  if (cards.length < 2 || getComputedStyle(g).gridTemplateColumns.split(' ').length < 2) return;
  g.classList.add('mos-on', 'medindo');
  const vao = parseFloat(getComputedStyle(g).getPropertyValue('--mos-vao')) || 0;
  const span = new Map(cards.map(c => [c, Math.max(1, Math.ceil((c.getBoundingClientRect().height + vao) / MOSAICO_LINHA))]));
  g.classList.remove('medindo');
  span.forEach((n, c) => c.style.setProperty('--mos', n));
  // o último de cada coluna, em cada trecho
  const verFins = () => trechos.filter(x => x.length).map(x => {
    const ult = new Map();
    x.forEach(c => { const r = c.getBoundingClientRect(), k = Math.round(r.left); if (!ult.has(k) || r.bottom > ult.get(k).b) ult.set(k, { c, b: r.bottom }); });
    return { us: [...ult.values()], max: Math.max(...[...ult.values()].map(u => u.b)) };
  });
  let fins = verFins();
  if (ing && !inteiro && fins.some(f => f.us.some(u => u.c === ing && f.max > u.b))) {
    const r = ing.getBoundingClientRect(), f = fins.find(x => x.us.some(u => u.c === ing));
    if (f.max - r.top > Math.min(320, r.width / 1.5)) { mosaicoGrade(g, true); return; }
  }
  /* O cartão embaixo do ingresso começa na altura de um da outra coluna. Com o nome comprido, o ingresso passa dos dois cartões fechados e cresce
     até o seguinte */
  if (ing && !inteiro && !ing.dataset.nivel) {
    const r = ing.getBoundingClientRect(), fim = r.bottom + vao, topos = cards.map(c => c.getBoundingClientRect()).filter(c => Math.abs(c.left - r.left) > 1).map(c => c.top);
    const n = Math.round((Math.min(...topos.filter(y => y >= fim - 1)) - fim) / MOSAICO_LINHA);
    if (n > 0 && n * MOSAICO_LINHA <= 100) {
      ing.style.minHeight = `${r.height + n * MOSAICO_LINHA}px`; ing.dataset.nivel = '1';
      mosaicoGrade(g); delete ing.dataset.nivel; return;
    }
  }
  // dois cartões lado a lado que terminariam quase juntos terminam juntos, e os de baixo começam na mesma linha
  trechos.forEach(x => x.forEach(c => {
    if (c === ing || c.classList.contains('fechada')) return;
    const r = c.getBoundingClientRect(), falta = x.map(o => o.getBoundingClientRect()).filter(o => Math.abs(o.left - r.left) > 1).map(o => o.bottom - r.bottom).filter(d => d > 1 && d <= 24);
    if (!falta.length) return;
    span.set(c, span.get(c) + Math.round(Math.min(...falta) / MOSAICO_LINHA));
    c.style.setProperty('--mos', span.get(c));
  }));
  fins = verFins();
  fins.forEach(f => f.us.forEach(({ c, b }) => {
    const n = Math.round((f.max - b) / MOSAICO_LINHA);
    if (n > 0 && !c.classList.contains('fechada')) c.style.setProperty('--mos', span.get(c) + n);
  }));
}
/* No computador, os cartões de cada aba das Configurações em duas colunas. Sem o mosaico, em linhas de dois (o CSS: os dois de uma linha com a
   altura do maior); aqui só o .mos-um: o cartão que a busca deixou sozinho usa a largura toda. No celular, um embaixo do outro. */
// Também o que sobra sozinho na última linha (ou antes do Uso da IA, que já usa a largura toda): o .cfg-so
export function mosaico() {
  document.querySelectorAll('#app .cfg-grade').forEach(g => {
    const v = [...g.children].filter(c => { c.classList.remove('cfg-so'); return !c.hidden; });
    g.classList.toggle('mos-um', v.length < 2);
    let meia = null;  // o cartão à espera do par
    const so = c => c && c.classList.add('cfg-so');
    const toda = c => c.id === 'uso-ia' || c.id === 'streamings' || (c.id === 'novidades' && !!c.querySelector('.escolhas.cada'));  // Ligadas, as sete escolhas não cabem em meia tela
    v.forEach(c => {
      if (toda(c)) { so(meia); so(c); meia = null; } else meia = meia ? null : c;
    });
    so(meia);
  });
}
