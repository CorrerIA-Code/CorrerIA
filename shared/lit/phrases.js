// As frases do que não deu certo, iguais em toda a família (sem nada da tela: os testes abrem sozinho).
import { APP } from "../core/app.js";

const home = globalThis.appsDoSite?.casa().onde || "Home Assistant";
export const FAILED_MSG = "Não deu certo. Tente de novo.";
/** Sem a rede ou com o Home Assistant fora, a mesma frase em toda a família. */
export const NO_CONNECTION = `Sem conexão com o ${home}. Tente de novo.`;
/** Mandado e sem resposta: a mesma frase do servidor (shared/ha.js). */
export const NO_ANSWER = `O ${home} não respondeu. Espere um pouco e tente de novo.`;

export const failure = (text, code) => Object.assign(new Error(text), { code });

/** Uma resposta por HTTP sem a frase do servidor: quem respondeu está no caminho. A sessão que acabou (401, 403 ou a página de
 *  entrar no lugar dos dados), o arquivo que não passa (413) ou o app parado. */
export function noSentence(res) {
  if (res.ok || [401, 403].includes(res.status)) return failure(`A sessão do ${home} expirou. Recarregue a página.`, "sessao");
  if (res.status === 413) return failure("O arquivo é grande demais. Escolha um menor.", "too_big");
  return failure(`O ${APP.nome} não respondeu. Espere um pouco e tente de novo.`, "app_fora");
}
