// O texto de cada folha como a IA leu por último, por quem pede. Com ele, um texto inteiro novo não passa por cima do que a pessoa escreveu na
// tela depois da leitura. Fica só na memória do servidor: depois de reiniciar, a IA lê de novo.
const MAX_READ = 500; // folhas lembradas por casa; passou, sai a que foi lida há mais tempo
const readByStore = new WeakMap();

const readPages = (store) => {
  if (!readByStore.has(store)) readByStore.set(store, new Map());
  return readByStore.get(store);
};
const keyOf = (reader, id) => `${id}|${reader}`;

/** Quem pede viu (ou acabou de escrever) a folha inteira como ela está agora. */
export function sawPage(store, reader, page) {
  const pages = readPages(store);
  const key = keyOf(reader, page.id);
  pages.delete(key); // volta para o fim da fila
  pages.set(key, page.text);
  if (pages.size > MAX_READ) pages.delete(pages.keys().next().value);
}

/** A folha mudou depois que quem pede leu. Sem leitura nenhuma, não há o que comparar: false. */
export function changedSinceRead(store, reader, page) {
  const text = readPages(store).get(keyOf(reader, page.id));
  return text !== undefined && text !== page.text;
}

/** Depois de gravar o que a IA pediu: quem já conhecia o texto de antes conhece o novo. Quem não conhecia ainda precisa ler. */
export function wrotePage(store, reader, before, saved) {
  if (readPages(store).get(keyOf(reader, saved.id)) === before) sawPage(store, reader, saved);
}
