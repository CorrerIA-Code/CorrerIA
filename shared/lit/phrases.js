// As frases do que não deu certo, iguais em toda a família (sem nada da tela: os testes abrem sozinho).
import { APP } from "../core/app.js";

const casa = globalThis.appsDoSite?.casa().onde || "Home Assistant";
export const NAO_DEU = "Não deu certo. Tente de novo.";
/** Sem a rede ou com o Home Assistant fora, a mesma frase em toda a família. */
export const SEM_CONEXAO = `Sem conexão com o ${casa}. Tente de novo.`;
/** Mandado e sem resposta: a mesma frase do servidor (shared/ha.js). */
export const SEM_RESPOSTA = `O ${casa} não respondeu. Espere um pouco e tente de novo.`;

export const falha = (texto, code) => Object.assign(new Error(texto), { code });

/** Uma resposta por HTTP sem a frase do servidor: quem respondeu está no caminho. A sessão que acabou (401, 403 ou a página de
 *  entrar no lugar dos dados), o arquivo que não passa (413) ou o app parado. */
export function semFrase(res) {
  if (res.ok || [401, 403].includes(res.status)) return falha(`A sessão do ${casa} expirou. Recarregue a página.`, "sessao");
  if (res.status === 413) return falha("O arquivo é grande demais. Escolha um menor.", "too_big");
  return falha(`O ${APP.nome} não respondeu. Espere um pouco e tente de novo.`, "app_fora");
}
