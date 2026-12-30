// A ligação com outro app da família que não respondeu: tenta de novo em 5, 15 e 30 segundos, e depois de minuto em minuto até
// ela responder.
// Depois de uma queda de luz os apps abrem juntos, e um pode ficar pronto antes do outro.
export const AGAIN = [5000, 15000, 30000, 60000];

/**
 * deNovo(ler)(falhou): diz, a cada leitura, se ela falhou. A próxima tentativa fica marcada (ou sai, quando deu certo); uma
 * leitura que falha com a tentativa já marcada (uma tela que abriu) não gasta outra.
 */
export function again(read) {
  let occasion = 0;
  let timer = null;
  return (failed) => {
    if (!failed) {
      clearTimeout(timer);
      timer = null;
      occasion = 0;
    } else if (!timer) {
      timer = setTimeout(() => {
        timer = null;
        read();
      }, AGAIN[Math.min(occasion++, AGAIN.length - 1)]);
      timer.unref?.();
    }
  };
}

/** A leitura que uma ferramenta pede, para achar o que acabou de ser cadastrado lá: espera a resposta até 8 segundos. */
export async function readNow(connection, ms = 8000) {
  let clock;
  await Promise.race([connection.refresh().catch(() => {}), new Promise((ok) => (clock = setTimeout(ok, ms)))]);
  clearTimeout(clock);
}
