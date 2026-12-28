/* A linha fina em volta dos campos que nunca fecham. */
/* numa janela, o trecho do que nunca fecha entre dois campos que fecham tem a linha fina acima (.fixo-ini) e no fim (.fixo-fim); no começo ou no fim
   da janela, só a do lado de dentro. forma: onde ficam os campos; campo: um campo; fecha: o que fecha; pula: o que não conta */
export function linhasEntre(raiz, { forma, campo, fecha, pula = '' }) {
  const formas = raiz.matches && raiz.matches(forma) ? [raiz] : [...raiz.querySelectorAll(forma)];
  for (const f of formas) {
    const filhos = [...f.children].filter(e => !e.matches(`datalist, .dobrar-linha, script, template${pula}`) && getComputedStyle(e).display !== 'none');
    for (const e of filhos) e.classList.remove('fixo-ini', 'fixo-fim');
    const dobra = e => e.matches(fecha);
    const borda = (e, lado) => parseFloat(getComputedStyle(e)[lado]) > 0;
    filhos.forEach((e, i) => {
      if (dobra(e) || !e.matches(campo)) return;
      let a = i, z = i;
      while (a > 0 && !dobra(filhos[a - 1])) a--;
      while (z < filhos.length - 1 && !dobra(filhos[z + 1])) z++;
      if (a > 0 && !borda(filhos[a - 1], 'borderBottomWidth')) filhos[a].classList.add('fixo-ini');
      if (z < filhos.length - 1 && !borda(filhos[z + 1], 'borderTopWidth')) filhos[z].classList.add('fixo-fim');
    });
  }
}
