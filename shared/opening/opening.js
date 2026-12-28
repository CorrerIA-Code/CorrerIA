/* A logo da abertura, que já vem na página (o opening.html): sai quando a tela está pronta ou diz o que faltou, e volta no Tentar de novo.
   `dark`, quando quem sabe o tema é o app, e não a página. */
export function opening(on, dark = null) {
  const logo = document.getElementById("opening");
  if (!logo) return;
  if (dark !== null) logo.dataset.theme = dark ? "dark" : "light";
  if (logo.hidden === on) logo.hidden = !on;
}
