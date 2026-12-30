// Só quem administra o Home Assistant importa, restaura e apaga tudo (o combinado dos 8 apps; igual nos três em Node, e o
// admin_only.py é o mesmo nos cinco em Python). A tela esconde os botões de quem não administra; quem decide é o servidor.
const SO = "Só quem administra";
export const ONLY_WHO = {
  importar: `${SO} importa dados.`,
  restaurar: `${SO} restaura uma cópia.`,
  zerar: `${SO} apaga tudo.`,
  listas: `${SO} cria listas.`,
  banco: `${SO} baixa o banco de dados.`,
};
export const DONT_KNOW = "Não consegui conferir quem administra. Espere um pouco e tente de novo.";

/**
 * A pessoa administra o Home Assistant? true, false ou, sem a resposta dele, null. ha: a conexão do app (ha.send). Sem ninguém
 * identificado (a prévia e os testes), sim só no modo de desenvolvimento (dev).
 */
export async function manages(ha, userId, dev = false) {
  if (!userId) return !!dev;
  const users = await Promise.resolve()
    .then(() => ha.send({ type: "config/auth/list" }))
    .catch(() => null);
  if (!Array.isArray(users)) return null;
  const u = users.find((x) => x && x.id === userId);
  return !!(u && (u.is_owner || (u.group_ids || []).includes("system-admin")));
}

/** null quando a pessoa pode; senão, o que responder a ela: {code, status, message}. acao: uma chave do ONLY_WHO. */
export async function refusal(ha, userId, action, dev = false) {
  const yes = await manages(ha, userId, dev);
  if (yes) return null;
  return yes === null ? { code: "unavailable", status: 503, message: DONT_KNOW } : { code: "unauthorized", status: 403, message: ONLY_WHO[action] };
}
