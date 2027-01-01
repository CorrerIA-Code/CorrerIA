/* Os arquivos que a pessoa colou (Ctrl+V), para quem os anexa. */
// As células de uma planilha vêm como texto e também como imagem. Com o teclado num campo, vale o texto, que vai para ele: nenhum arquivo.
// Alguns aparelhos põem como texto o nome dos próprios arquivos copiados: esse não conta
export function pastedFiles(ev) {
  const data = ev.clipboardData || {}, files = Array.from(data.files || []), names = files.map(f => f.name);
  const text = ((data.getData && data.getData('text/plain')) || '').trim();
  const inField = !!(ev.target && ev.target.closest && ev.target.closest('input, textarea, [contenteditable]'));
  const isText = !!text && !text.split(/\s*\n\s*/).every(x => names.includes(x.split(/[\\/]/).pop()));
  return inField && isText ? [] : files;
}
