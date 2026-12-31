// Uma porta livre para um servidor de teste (igual no ResolvIA, no CronologIA e no MemorIA), fora da faixa que o sistema dá a qualquer ligação (32768
// para cima no Linux, 49152 no Windows e no Mac). Pedida ao sistema, entre fechar a de prova e o servidor abrir outro programa podia pegá-la, e o teste
// caía às vezes com EADDRINUSE.
import net from "node:net";

const [FIRST, LAST] = [20_000, 32_000];

/** Dá para abrir nela agora? */
const isFree = (port) =>
  new Promise((ok) => {
    const s = net.createServer();
    s.once("error", () => ok(false));
    s.listen(port, "0.0.0.0", () => s.close(() => ok(true)));
  });

export async function freePort() {
  for (;;) {
    const port = FIRST + Math.floor(Math.random() * (LAST - FIRST));
    if (await isFree(port)) return port;
  }
}
