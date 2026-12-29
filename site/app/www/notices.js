/* Os avisos do site neste navegador (Web Push): mostra o que chega, mesmo com o site fechado, e leva a resposta. Quem manda é o lib/notices.js. */
const API = "/correria/-/api/avisos";
const pedir = (rota, d) => fetch(`${API}${rota}`, d ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(d) } : {});

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));

self.addEventListener("push", (e) => e.waitUntil(chegou(e.data ? e.data.json() : {})));

async function chegou(d) {
  if (d.tira) {
    for (const n of await self.registration.getNotifications({ tag: d.tira })) n.close();
    return;
  }
  await self.registration.showNotification(d.titulo || "CorrerIA", {
    body: d.texto || "", icon: "/correria/-/icon-192.png", badge: "/correria/-/notice-96.png", lang: "pt-BR", data: d, requireInteraction: !!d.fica, silent: !!d.quieto,
    ...(d.tag ? { tag: d.tag, renotify: !d.quieto && !d.umaVez } : {}), actions: (d.acoes || []).map((a, i) => ({ action: String(i), title: a.nome })),
  });
}

/** Abre um lugar: na janela do site que já está aberta ou numa nova. Uma página de fora, sempre numa nova. */
async function abrir(lugar) {
  const u = new URL(lugar || "/correria", location.origin);
  if (u.origin !== location.origin) return self.clients.openWindow(u.href);
  const l = (await self.clients.matchAll({ type: "window", includeUncontrolled: true })).filter((c) => c.frameType !== "nested");
  const c = l.find((x) => x.focused) || l.find((x) => x.visibilityState === "visible") || l[0];
  if (!c) return self.clients.openWindow(u.href);
  await c.focus().catch(() => {});
  c.postMessage({ abrir: u.pathname + u.search + u.hash });
}

self.addEventListener("notificationclick", (e) => {
  const d = e.notification.data || {}, a = e.action && (d.acoes || [])[Number(e.action)];
  e.notification.close();
  e.waitUntil(a ? tocou(d, a) : abrir(d.abre));
});

async function tocou(d, a) {
  if (a.abre) return abrir(a.abre);
  // o que pede o aparelho desbloqueado é respondido dentro do site
  if (a.confere) return abrir(`/correria/-/responder#${encodeURIComponent(JSON.stringify({ titulo: d.titulo, texto: d.texto, tag: d.tag, acao: a.acao, nome: a.nome, abre: d.abre }))}`);
  const r = await pedir("/tocou", { acao: a.acao, tag: d.tag }).catch(() => null);
  if (r && r.ok) return;
  await chegou({ ...d, titulo: "A resposta não foi", texto: `${r && r.status === 401 ? "Entre de novo no site." : "Sem ligação com o site."} ${d.texto || ""}`.trim(), acoes: r && r.status === 401 ? [] : d.acoes });
}

/** O navegador trocou o endereço dele: o site precisa do novo. */
self.addEventListener("pushsubscriptionchange", (e) => e.waitUntil((async () => {
  const { chave } = await (await pedir("")).json();
  const s = e.newSubscription || (await self.registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: chave }));
  await pedir("/ligar", { assinatura: s.toJSON() });
})()));
