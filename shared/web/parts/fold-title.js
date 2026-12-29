/* O título de um cartão que fecha: o <h2> continua título para o leitor de tela, e o botão que fecha e abre vai por dentro dele. */
/** O botão de dentro do título, com o aria-expanded; na primeira vez, nasce com o que já estava lá (as marcas do Lit vão junto, e o app continua desenhando
    no mesmo lugar). Fora do Tab, como todo título que fecha. */
export function foldButton(heading) {
  const found = heading.querySelector(':scope > .fold-btn');
  if (found) return found;
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'fold-btn';
  button.tabIndex = -1;
  button.append(...heading.childNodes);
  heading.append(button);
  return button;
}
