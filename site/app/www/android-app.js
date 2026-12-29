/* O aplicativo do Android em volta do site (a pasta apk): o que só ele faz, pedido por um canal que só existe dentro dele. */
const canal = window.correriaCanal || null, espera = new Map(), ouve = new Map();
let n = 0;

/** O site está aberto dentro do aplicativo. */
export const NO_APP = !!canal;

if (canal) canal.onmessage = (e) => {
  const d = JSON.parse(e.data), certo = espera.get(d.n);
  if (certo) {
    espera.delete(d.n);
    certo(d);
  } else if (ouve.has(d.avisa)) ouve.get(d.avisa)(d);
};

/** Pede ao aplicativo e espera a resposta: o que ele devolve, ou o erro com a frase dele. */
export async function aoApp(fazer, d = {}) {
  const r = await new Promise((ok) => {
    espera.set(++n, ok);
    canal.postMessage(JSON.stringify({ ...d, n, fazer }));
  });
  if (r.erro) throw new Error(r.erro);
  return r;
}

/** O que o aplicativo diz sem ninguém pedir: "abrir" (o toque num aviso) ou "compartilhado" (algo chegou pelo Compartilhar). */
export const quandoApp = (nome, fazer) => ouve.set(nome, fazer);
