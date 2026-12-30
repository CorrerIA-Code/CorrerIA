// Uso da IA: o nome de cada tipo que o servidor deste app grava (server.js: countAi), dito pelo que é e de onde vem, nos Últimos pedidos. O
// usage-panel.js (igual nos apps em Lit) recebe este mapa no kinds.
export const USAGE_NAMES = {
  mensagem: "Ler mensagem colada", // Colar mensagem
  fotos: "Ler fotos e PDF", // Escolher fotos ou PDF, Digitalizar com IA
  voz: "Passar a fala para texto", // Falar, com o Gemini ou o ChatGPT (pelo CorrerIA)
  gravada: "Escrever a conversa gravada", // O Gravar conversa, com o Gemini (pelo CorrerIA)
  resumo: "Resumir a conversa gravada",
  receita: "Ler receita de um site", // A Receita da internet
  olhar: "Descrever foto da folha", // O Procurar nas fotos
  conversa: "Conversa por chat", // a tela Conversa
};
