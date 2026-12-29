// O que a casa escreveu num ano, para a página do CorrerIA. Só os nomes dos blocos e os números: nada do texto das folhas, e nada dos blocos Só eu
// vejo (o CorrerIA recebe os dados já sem eles, pelo deFora). O formato é o mesmo nos 8 apps: {app, ano, desde, ate, feito: {n, um, muitos},
// pessoas: {nome: n}, meses: {"2026-07": n}, mais: [frase]}.
import { chaveItem, diaDe, histOk, itensDe } from "./chart-data.js";

const plural = (n, um, muitos) => `${n} ${n === 1 ? um : muitos}`;

export function anoDaCasa(data, hist, { ano, now = Date.now() }) {
  const hoje = diaDe(now);
  const de = `${ano}-01-01`;
  const nomes = new Map(((data && data.blocks) || []).map((b) => [b.id, b.name]));
  const meses = {};
  const blocos = new Map();
  let n = 0;
  let inicio = hoje;
  for (const p of (data && data.pages) || []) {
    const dia = diaDe(Number(p.created) || Number(p.updated) || now);
    if (dia < inicio) inicio = dia;
    if (dia.slice(0, 4) !== String(ano)) continue;
    n++;
    meses[dia.slice(0, 7)] = (meses[dia.slice(0, 7)] || 0) + 1;
    blocos.set(p.block, (blocos.get(p.block) || 0) + 1);
  }
  const mais = [];
  const [bloco] = [...blocos].filter(([id]) => nomes.get(id)).sort((a, b) => b[1] - a[1] || nomes.get(a[0]).localeCompare(nomes.get(b[0]), "pt-BR"));
  if (bloco && blocos.size > 1) mais.push(`O bloco que mais cresceu foi ${nomes.get(bloco[0])}, com ${plural(bloco[1], "folha", "folhas")}.`);
  // pelas folhas que vieram, e não pelo histórico inteiro: os itens dos blocos Só eu vejo ficam de fora
  const checks = histOk(hist).checks;
  const chaves = new Set(((data && data.pages) || []).flatMap((p) => itensDe(p.text).filter((x) => x.feito).map((x) => chaveItem(p.id, x.texto))));
  const marcados = [...chaves].filter((k) => Array.isArray(checks[k]) && typeof checks[k][1] === "string" && checks[k][1].slice(0, 4) === String(ano)).length;
  if (marcados) mais.push(`${plural(marcados, "item marcado", "itens marcados")} nas listas.`);
  return {
    app: "memoria",
    ano,
    desde: inicio > de ? inicio : de,
    ate: hoje.slice(0, 4) === String(ano) ? hoje : `${ano}-12-31`,
    feito: { n, um: "folha nova", muitos: "folhas novas" },
    pessoas: {},
    meses,
    mais,
  };
}
