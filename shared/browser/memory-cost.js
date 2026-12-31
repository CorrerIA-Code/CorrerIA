// O que a Memória da IA custa: as frases vão em toda pergunta, e cada uma gasta um pouco (uns 4 caracteres por token).

/** A frase do cartão, com quanto as frases somam; vazia enquanto é pouco. */
export function memoryCost(sentences) {
  const tokens = Math.round((sentences || []).reduce((sum, x) => sum + String(x.texto || "").length + 3, 0) / 400) * 100;
  return tokens < 300 ? "" : `As frases vão em toda pergunta à IA: hoje, uns ${tokens.toLocaleString("pt-BR")} tokens a mais em cada uma.`;
}
