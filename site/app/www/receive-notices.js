/* Receber os avisos do site neste aparelho: ligar, desligar e conferir. Usado pela conta (site.js) e pela casca. No aplicativo do Android quem
   recebe é ele (android-app.js): aqui só se pede. */
import { NO_APP, aoApp, quandoApp } from "./android-app.js";

const API = "/correria/-/api/avisos", MARCA = "correria-avisos";

export const PODE = NO_APP || "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
/** O navegador recusou, e só a pessoa desfaz. O aplicativo diz isso ao ligar. */
export const bloqueado = () => !NO_APP && Notification.permission === "denied";

async function pedir(rota, d) {
  let r;
  try {
    r = await fetch(`${API}${rota}`, d ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(d) } : {});
  } catch {
    throw new Error("Sem ligação com o site. Confira a internet e tente de novo.");
  }
  const v = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(v.erro || "Algo deu errado aqui. Tente de novo.");
  return v;
}

/** O programa que mostra os avisos, pronto. */
async function programa() {
  const r = await navigator.serviceWorker.register("/correria/-/notices.js", { scope: "/correria/-/" });
  const w = r.installing || r.waiting;
  if (!r.active && w) await new Promise((ok) => w.addEventListener("statechange", () => w.state === "activated" && ok()));
  return r;
}

const igual = (a, b) => btoa(String.fromCharCode(...new Uint8Array(a))).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "") === b;

async function assinar(chave) {
  const { pushManager: p } = await programa();
  let s = await p.getSubscription();
  if (s && !igual(s.options.applicationServerKey, chave)) {
    await s.unsubscribe(); // a chave de outro site neste mesmo endereço: o serviço não aceitaria
    s = null;
  }
  return (s || (await p.subscribe({ userVisibleOnly: true, applicationServerKey: chave }))).toJSON();
}

export const BLOQUEADO = "O navegador está bloqueando os avisos deste site. Toque no cadeado ao lado do endereço, permita as notificações e ligue aqui.";

export async function ligar() {
  if (NO_APP) return aoApp("ligar", await pedir(""));
  if ((await Notification.requestPermission()) !== "granted") throw new Error(BLOQUEADO);
  const { chave } = await pedir("");
  let assinatura;
  try {
    assinatura = await assinar(chave);
  } catch {
    throw new Error("O navegador não conseguiu ligar os avisos. Confira a internet e tente de novo.");
  }
  await pedir("/ligar", { assinatura });
  localStorage.setItem(MARCA, "1");
}

export async function desligar() {
  await pedir("/desligar", {});
  if (NO_APP) return aoApp("desligar");
  localStorage.removeItem(MARCA);
  const r = await navigator.serviceWorker.getRegistration("/correria/-/");
  const s = r && (await r.pushManager.getSubscription());
  if (s) await s.unsubscribe();
}

/** O aplicativo do Home Assistant também está neste celular: com a base lá, os avisos dos apps chegam nos dois. */
export const emDobro = async (base) => NO_APP && base === "ha" && (await aoApp("tem-ha")).tem;

export const testar = () => pedir("/testar", {});

/** Ao abrir o site: quem já recebia aqui e entrou de novo continua recebendo. O aplicativo também volta a contar o que a pessoa escolheu. */
export async function conferir(pessoa, ha, baseHA) {
  if (NO_APP) return aoApp("conferir", { ...(await pedir("")), pessoa, ha, baseHA });
  if (!PODE || Notification.permission !== "granted" || !localStorage.getItem(MARCA)) return;
  const { chave } = await pedir("");
  await pedir("/ligar", { assinatura: await assinar(chave), deNovo: true });
}

/** O toque num aviso com o site aberto: fazer(lugar). */
export function aoAbrir(fazer) {
  if (NO_APP) return quandoApp("abrir", (d) => fazer(d.lugar));
  if (!PODE) return;
  navigator.serviceWorker.addEventListener("message", (e) => e.data && typeof e.data.abrir === "string" && fazer(e.data.abrir));
  navigator.serviceWorker.startMessages();
}
