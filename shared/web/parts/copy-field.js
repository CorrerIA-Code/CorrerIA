/* Copiar o que está num campo. */
/* global toast -- de cada app */
// em http o navegador não deixa (sem área de transferência): o texto fica selecionado e o aviso explica
export async function copiarCampo(id) {
  const inp = document.getElementById(id);
  if (!inp) return;
  inp.focus(); inp.select();
  try {
    if (!navigator.clipboard) throw new Error('sem área de transferência');
    await navigator.clipboard.writeText(inp.value);
    toast('Copiado');
  } catch { toast('Toque e segure no texto para copiar'); }
}
