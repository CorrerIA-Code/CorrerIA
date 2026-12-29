// O aplicativo do relógio (a pasta apk/relogio). Ele entra por um código que o celular da pessoa pediu com a sessão dela, e fica com uma chave só
// dele: ela abre estas rotas e mais nada do site, e o cookie da pessoa não abre nenhuma delas. Quem sabe o que é o dia e a lista é o CorrerIA
// (apps/correria/app/watch_app.py), que recebe quem é a pessoa como em qualquer pedido da tela.
import { Recusa } from "./people.js";
import { corpoForaDoLugar } from "./gate.js";

const RELOGIO = "relogio";
/** As rotas do CorrerIA que um relógio alcança. */
const NO_APP = { hoje: "GET", feito: "POST", compras: "GET", comprei: "POST", perguntar: "POST" };
const METODOS = { ...NO_APP, entrar: "POST", sair: "POST" };
const ESPERA = 170 * 1000; // a resposta da IA; o relógio desiste um pouco depois
const limpo = (t) => String(t || "").replace(/[\0-\x1f\x7f]/g, " ").trim().slice(0, 40);

/** portao: quem confere o pedido, lê o corpo e responde. */
export async function doRelogio(portao, req, res, rota) {
  const { pessoas } = portao, metodo = Object.hasOwn(METODOS, rota) ? METODOS[rota] : "";
  if (!metodo) throw new Recusa("Não achei.", 404);
  if (req.method !== metodo) throw new Recusa("Este pedido veio errado.", 405);
  if (corpoForaDoLugar(req)) throw new Recusa("Este pedido veio errado.");
  if (!portao._daqui(req)) throw new Recusa("Este pedido não veio do relógio.", 403);
  if (rota === "entrar") {
    const d = await portao._corpo(req), nome = limpo(d.aparelho);
    const chave = pessoas.comCodigo(d.codigo, portao._ip(req), `Relógio${nome ? ` ${nome}` : ""}`, RELOGIO);
    const s = pessoas.sessao(chave, RELOGIO), quem = await portao.quemTem(s);
    if (!quem) {
      pessoas.sair(s.login, s.id);
      throw new Recusa("O seu login não está mais no Home Assistant. Fale com quem administra a casa.", 403);
    }
    return portao._json(res, 200, { chave, nome: quem.nome });
  }
  const chave = (/^Bearer ([\w-]{43})$/.exec(String(req.headers.authorization || "")) || [])[1];
  const quem = await portao.quemTem(pessoas.sessao(chave, RELOGIO));
  if (!quem) throw new Recusa("Este relógio saiu da casa. Ligue de novo pelo celular.", 401);
  if (rota === "sair") {
    pessoas.sair(quem.login, quem.id);
    return portao._json(res, 200, { ok: true });
  }
  const corpo = metodo === "POST" ? JSON.stringify(await portao._corpo(req)) : undefined, app = portao.apps.find((a) => a.id === "correria");
  if (!app) throw new Recusa("O CorrerIA não está neste site.", 404);
  let r, d;
  try {
    // só o que é daqui vai adiante: a chave do relógio fica no site, e a rota sai da lista
    r = await fetch(`${app.url}/api/relogio/${Object.keys(NO_APP).find((known) => known === rota)}`, { method: metodo, body: corpo, redirect: "error", signal: AbortSignal.timeout(ESPERA),
      headers: { ...(corpo ? { "content-type": "application/json" } : {}), ...portao._deQuem(req, app, quem) } });
    d = await r.json();
  } catch (e) {
    portao.log("Portão: o CorrerIA não respondeu ao relógio:", e.message);
    throw new Recusa("O CorrerIA não respondeu. Tente de novo.", 502);
  }
  return portao._json(res, r.status, d);
}
