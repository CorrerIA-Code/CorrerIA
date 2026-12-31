// Quem importa este arquivo antes do harness.mjs roda num fuso em que agora é meio-dia: as doses de mentira são de agora, e perto da meia-noite mudariam
// de dia. É o relógio de verdade, só com outro fuso.
const ahead = 12 - new Date().getUTCHours(); // de -11 a 12
process.env.CR_TEST_TZ = `Etc/GMT${ahead > 0 ? "-" : "+"}${Math.abs(ahead)}`; // no Etc, o sinal é ao contrário
