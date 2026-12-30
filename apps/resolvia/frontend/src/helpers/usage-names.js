// Uso da IA: o nome de cada tipo que o servidor deste app grava (ai/ai.js: extract, suggest, chat, lerAnexo), dito pelo que é e de onde vem, nos
// Últimos pedidos. O usage-panel.js (igual nos apps em Lit) recebe este mapa no kinds.
export const USAGE_NAMES = {
  mensagem: "Ler mensagem colada", // Colar mensagem
  fotos: "Ler fotos e PDF", // Escolher fotos, Digitalizar
  anexo: "Ler anexo da tarefa", // Anexos › Ler com a IA
  arquivo: "Ler arquivo pelo CorrerIA", // a ferramenta resolvia_ler_arquivo
  sugestao: "Sugestões de tarefas para começar", // Agora › Sugerir com IA
  tempo: "Quanto tempo leva cada tarefa", // Agora › Quanto tempo você tem?
  voz: "Passar a fala para texto", // Falar, com o Gemini ou o ChatGPT (pelo CorrerIA)
  conversa: "Conversa por chat", // a tela Conversa
};
