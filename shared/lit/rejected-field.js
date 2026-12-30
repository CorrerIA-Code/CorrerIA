// O campo obrigatório que o Salvar recusou vazio: no computador (o mouse), o foco nele, já à vista; no celular, nunca o foco: só a rolagem até ele,
// quando está fora da tela. A borda vermelha (o aria-invalid) fica com o app. Devolve o que fez: "foco", "rolou" ou "".
export function rejectedField(el, win = window) {
  if (!el) return "";
  if (win.matchMedia && win.matchMedia("(hover: hover) and (pointer: fine)").matches) {
    el.focus({ preventScroll: true });
    el.scrollIntoView({ block: "center" });
    return "foco";
  }
  const r = el.getBoundingClientRect();
  if (r.top < 0 || r.bottom > (win.innerHeight || 0)) {
    el.scrollIntoView({ block: "center" });
    return "rolou";
  }
  return "";
}
