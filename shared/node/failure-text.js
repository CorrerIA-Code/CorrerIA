// O que a tela lê quando é o programa que falha: nunca a mensagem dele, em inglês, que vai para o registro. Igual no CronologIA
// e no MemorIA; o ResolvIA tem a mesma frase no integrations/error-phrase.js.
export const FAILED_MSG = "Não deu certo. Tente de novo.";
export const DISK_FULL = "O disco do Home Assistant está cheio. Nada foi salvo.";
const FULL = new Set(["ENOSPC", "EDQUOT"]);
const OF_PROGRAM = [TypeError, RangeError, ReferenceError, SyntaxError];

/** A frase da tela quando o erro é do programa ou do sistema; "" quando a mensagem do erro já é do app. */
export function programFailure(err) {
  if (err && FULL.has(err.code)) return DISK_FULL;
  return !err || err.syscall || OF_PROGRAM.some((E) => err instanceof E) ? FAILED_MSG : "";
}
