// O que a IA não chegou a ler de uma mensagem ou das fotos, para o Ler o resto continuar dali.

/** {text, images}, junto com o que já faltava; null, quando ela leu tudo. */
export const unread = (before, text, images) => {
  const rest = { text: [before && before.text, text].filter(Boolean).join("\n"), images: [...((before && before.images) || []), ...images] };
  return rest.text || rest.images.length ? rest : null;
};

/** «faltam ler 3 fotos e o fim da mensagem» */
export const restOf = ({ text, images }) =>
  [images.length === 1 ? "falta ler 1 foto" : images.length ? `faltam ler ${images.length} fotos` : "", text ? (images.length ? "o fim da mensagem" : "falta ler o fim da mensagem") : ""].filter(Boolean).join(" e ");
