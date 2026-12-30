// Uso da IA: o nome de cada tipo que o servidor deste app grava (ai/ai.js: extract, chat, medInfo), dito pelo que é e de onde vem, nos Últimos
// pedidos. O usage-panel.js (igual nos apps em Lit) recebe este mapa no kinds.
export const USAGE_NAMES = {
  mensagem: "Ler mensagem colada", // Colar mensagem
  fotos: "Ler fotos e PDF", // Escolher fotos ou PDF, Digitalizar com IA
  anexo: "Ler anexo de conta, remédio ou manutenção", // Anexos › Ler com a IA (conta, manutenção, remédio)
  arquivo: "Ler arquivo pelo CorrerIA", // a ferramenta cronologia_ler_arquivo
  caderneta: "Ler caderneta de vacinas", // Mais › Família › Vacinas › Ler a caderneta
  sugestao: "Informações médicas", // as Informações médicas do remédio (medInfo)
  voz: "Passar a fala para texto", // Falar, com o Gemini ou o ChatGPT (pelo CorrerIA)
  conversa: "Conversa por chat", // a tela Conversa
};
