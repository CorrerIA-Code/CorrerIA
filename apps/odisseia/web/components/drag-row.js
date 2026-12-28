/* Arrastar a linha para mudar a ordem. */
aoPegarAlca((ev, grip) => {
  const linhas = linhasIrmas(grip.closest('[data-cartao]'), '[data-cartao]'), rola = grip.closest('.folha-corpo');
  if (rola) levarLinha(ev, grip, linhas, (de, para) => soltarCartao(linhas[de].dataset.cartao, linhas[para].dataset.cartao), { rola, pe: rola.querySelector(':scope > .folha-pe') });
});
