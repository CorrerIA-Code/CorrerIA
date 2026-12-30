/* A linha fina em volta dos campos que nunca fecham. */
/* numa janela, o trecho do que nunca fecha entre dois campos que fecham tem a linha fina acima (.fixed-ini) e no fim (.fixed-end); no começo ou no fim
   da janela, só a do lado de dentro. forma: onde ficam os campos; campo: um campo; fecha: o que fecha; pula: o que não conta */
export function rowsBetween(root, { forma: shape, campo: field, fecha: closes, pula: skips = '' }) {
  const shapes = root.matches && root.matches(shape) ? [root] : [...root.querySelectorAll(shape)];
  for (const f of shapes) {
    const children = [...f.children].filter(e => !e.matches(`datalist, .fold-all-line, script, template${skips}`) && getComputedStyle(e).display !== 'none');
    for (const e of children) e.classList.remove('fixed-ini', 'fixed-end');
    const fold = e => e.matches(closes);
    const border = (e, side) => parseFloat(getComputedStyle(e)[side]) > 0;
    children.forEach((e, i) => {
      if (fold(e) || !e.matches(field)) return;
      let a = i, z = i;
      while (a > 0 && !fold(children[a - 1])) a--;
      while (z < children.length - 1 && !fold(children[z + 1])) z++;
      if (a > 0 && !border(children[a - 1], 'borderBottomWidth')) children[a].classList.add('fixed-ini');
      if (z < children.length - 1 && !border(children[z + 1], 'borderTopWidth')) children[z].classList.add('fixed-end');
    });
  }
}
