// Recompensas em palavras: o nome de cada período, as cores e as ideias de demérito.

// a text of one line in a box that shows all of it: Enter doesn't break the line
export const oneLine = (e) => e.key === "Enter" && !e.shiftKey && e.preventDefault();
export const initial = (name) => (name || "?").trim().charAt(0).toUpperCase();
// Quem fez Todos, cada pessoa do placar com os pontos inteiros (o servidor: o ALL do services/points.js)
export const ALL = "*";
export const THIS = { semana: "desta semana", quinzena: "desta quinzena", mes: "deste mês", outro: "deste período" };
export const IN = { semana: "nesta semana", quinzena: "nesta quinzena", mes: "neste mês", outro: "neste período" };
