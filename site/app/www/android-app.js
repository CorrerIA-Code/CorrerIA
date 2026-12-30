/* O aplicativo do Android em volta do site (a pasta apk): o que só ele faz, pedido por um canal que só existe dentro dele. */
const channel = window.correriaCanal || null, waits = new Map(), listens = new Map();
let n = 0;

/** O site está aberto dentro do aplicativo. */
export const NO_APP = !!channel;

if (channel) channel.onmessage = (e) => {
  const d = JSON.parse(e.data), correct = waits.get(d.n);
  if (correct) {
    waits.delete(d.n);
    correct(d);
  } else if (listens.has(d.avisa)) listens.get(d.avisa)(d);
};

/** Pede ao aplicativo e espera a resposta: o que ele devolve, ou o erro com a frase dele. */
export async function toApp(make, d = {}) {
  const r = await new Promise((ok) => {
    waits.set(++n, ok);
    channel.postMessage(JSON.stringify({ ...d, n, fazer: make }));
  });
  if (r.erro) throw new Error(r.erro);
  return r;
}

/** O que o aplicativo diz sem ninguém pedir: "abrir" (o toque num aviso) ou "compartilhado" (algo chegou pelo Compartilhar). */
export const whenApp = (name, make) => listens.set(name, make);
