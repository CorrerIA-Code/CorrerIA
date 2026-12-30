// O aplicativo do relógio (a pasta apk/relogio). Ele entra por um código que o celular da pessoa pediu com a sessão dela, e fica com uma chave só
// dele: ela abre estas rotas e mais nada do site, e o cookie da pessoa não abre nenhuma delas. Quem sabe o que é o dia e a lista é o CorrerIA
// (apps/correria/app/watch_app.py), que recebe quem é a pessoa como em qualquer pedido da tela.
import { Refusal } from "./people.js";
import { misplacedBody } from "./gate.js";

const CLOCK = "relogio";
/** As rotas do CorrerIA que um relógio alcança. */
const NO_APP = { hoje: "GET", feito: "POST", compras: "GET", comprei: "POST", perguntar: "POST" };
const METHODS = { ...NO_APP, entrar: "POST", sair: "POST" };
const WAITING = 170 * 1000; // a resposta da IA; o relógio desiste um pouco depois
const cleaned = (t) => String(t || "").replace(/[\0-\x1f\x7f]/g, " ").trim().slice(0, 40);

/** portao: quem confere o pedido, lê o corpo e responde. */
export async function fromWatch(gate, req, res, route) {
  const { pessoas: peopleList } = gate, method = Object.hasOwn(METHODS, route) ? METHODS[route] : "";
  if (!method) throw new Refusal("Não achei.", 404);
  if (req.method !== method) throw new Refusal("Este pedido veio errado.", 405);
  if (misplacedBody(req)) throw new Refusal("Este pedido veio errado.");
  if (!gate._fromHere(req)) throw new Refusal("Este pedido não veio do relógio.", 403);
  if (route === "entrar") {
    const d = await gate._body(req), name = cleaned(d.aparelho);
    const key = peopleList.withCode(d.codigo, gate._ip(req), `Relógio${name ? ` ${name}` : ""}`, CLOCK);
    const s = peopleList.sessao(key, CLOCK), who = await gate.whoHas(s);
    if (!who) {
      peopleList.sair(s.login, s.id);
      throw new Refusal("O seu login não está mais no Home Assistant. Fale com quem administra a casa.", 403);
    }
    return gate._json(res, 200, { chave: key, nome: who.nome });
  }
  const key = (/^Bearer ([\w-]{43})$/.exec(String(req.headers.authorization || "")) || [])[1];
  const who = await gate.whoHas(peopleList.sessao(key, CLOCK));
  if (!who) throw new Refusal("Este relógio saiu da casa. Ligue de novo pelo celular.", 401);
  if (route === "sair") {
    peopleList.sair(who.login, who.id);
    return gate._json(res, 200, { ok: true });
  }
  const body = method === "POST" ? JSON.stringify(await gate._body(req)) : undefined, app = gate.apps.find((a) => a.id === "correria");
  if (!app) throw new Refusal("O CorrerIA não está neste site.", 404);
  let r, d;
  try {
    // só o que é daqui vai adiante: a chave do relógio fica no site, e a rota sai da lista
    r = await fetch(`${app.url}/api/relogio/${Object.keys(NO_APP).find((known) => known === route)}`, { method: method, body: body, redirect: "error", signal: AbortSignal.timeout(WAITING),
      headers: { ...(body ? { "content-type": "application/json" } : {}), ...gate._whose(req, app, who) } });
    d = await r.json();
  } catch (e) {
    gate.log("Portão: o CorrerIA não respondeu ao relógio:", e.message);
    throw new Refusal("O CorrerIA não respondeu. Tente de novo.", 502);
  }
  return gate._json(res, r.status, d);
}
