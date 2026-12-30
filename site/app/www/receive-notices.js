/* Receber os avisos do site neste aparelho: ligar, desligar e conferir. Usado pela conta (site.js) e pela casca. No aplicativo do Android quem
   recebe é ele (android-app.js): aqui só se pede. */
import { NO_APP, toApp, whenApp } from "./android-app.js";

const API = "/correria/-/api/avisos", BRAND = "correria-avisos";

export const CAN = NO_APP || "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
/** O navegador recusou, e só a pessoa desfaz. O aplicativo diz isso ao ligar. */
export const isBlocked = () => !NO_APP && Notification.permission === "denied";

async function askFor(route, d) {
  let r;
  try {
    r = await fetch(`${API}${route}`, d ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(d) } : {});
  } catch {
    throw new Error("Sem ligação com o site. Confira a internet e tente de novo.");
  }
  const v = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(v.erro || "Algo deu errado aqui. Tente de novo.");
  return v;
}

/** O programa que mostra os avisos, pronto. */
async function program() {
  const r = await navigator.serviceWorker.register("/correria/-/notices.js", { scope: "/correria/-/" });
  const w = r.installing || r.waiting;
  if (!r.active && w) await new Promise((ok) => w.addEventListener("statechange", () => w.state === "activated" && ok()));
  return r;
}

const isEqual = (a, b) => btoa(String.fromCharCode(...new Uint8Array(a))).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "") === b;

async function sign(key) {
  const { pushManager: p } = await program();
  let s = await p.getSubscription();
  if (s && !isEqual(s.options.applicationServerKey, key)) {
    await s.unsubscribe(); // a chave de outro site neste mesmo endereço: o serviço não aceitaria
    s = null;
  }
  return (s || (await p.subscribe({ userVisibleOnly: true, applicationServerKey: key }))).toJSON();
}

export const IS_BLOCKED = "O navegador está bloqueando os avisos deste site. Toque no cadeado ao lado do endereço, permita as notificações e ligue aqui.";

export async function enable() {
  if (NO_APP) return toApp("ligar", await askFor(""));
  if ((await Notification.requestPermission()) !== "granted") throw new Error(IS_BLOCKED);
  const { chave: key } = await askFor("");
  let subscription;
  try {
    subscription = await sign(key);
  } catch {
    throw new Error("O navegador não conseguiu ligar os avisos. Confira a internet e tente de novo.");
  }
  await askFor("/ligar", { assinatura: subscription });
  localStorage.setItem(BRAND, "1");
}

export async function disable() {
  await askFor("/desligar", {});
  if (NO_APP) return toApp("desligar");
  localStorage.removeItem(BRAND);
  const r = await navigator.serviceWorker.getRegistration("/correria/-/");
  const s = r && (await r.pushManager.getSubscription());
  if (s) await s.unsubscribe();
}

/** O aplicativo do Home Assistant também está neste celular: com a base lá, os avisos dos apps chegam nos dois. */
export const doubled = async (base) => NO_APP && base === "ha" && (await toApp("tem-ha")).tem;

export const testar = () => askFor("/testar", {});

/** Ao abrir o site: quem já recebia aqui e entrou de novo continua recebendo. O aplicativo também volta a contar o que a pessoa escolheu. */
export async function check(person, ha, baseHA) {
  if (NO_APP) return toApp("conferir", { ...(await askFor("")), pessoa: person, ha, baseHA });
  if (!CAN || Notification.permission !== "granted" || !localStorage.getItem(BRAND)) return;
  const { chave: key } = await askFor("");
  await askFor("/ligar", { assinatura: await sign(key), deNovo: true });
}

/** O toque num aviso com o site aberto: fazer(lugar). */
export function onOpen(make) {
  if (NO_APP) return whenApp("abrir", (d) => make(d.lugar));
  if (!CAN) return;
  navigator.serviceWorker.addEventListener("message", (e) => e.data && typeof e.data.abrir === "string" && make(e.data.abrir));
  navigator.serviceWorker.startMessages();
}
