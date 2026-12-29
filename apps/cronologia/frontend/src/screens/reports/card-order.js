// A ordem dos cartões dos Gráficos e do Relatório, e a janela que a muda.
import { CARTOES_RELATORIO, ordemDosCartoes } from "../../../../rootfs/app/reports/report-texts.js";
import { ordemJanela } from "../../components/card-order-window.js";

/**
 * Os cartões dos Gráficos, na ordem de sempre, com o ícone e o nome da linha da Ordem dos cartões (o botão no fim dos Gráficos). A ordem e os
 * escondidos ficam nos ajustes do app (charts_order, charts_hidden): os mesmos em todo aparelho.
 */
export const CARTOES_GRAFICOS = [
  { id: "resumo", ic: "chart-column", titulo: "Resumo" },
  { id: "quem", ic: "users", titulo: "Quem faz o quê" },
  { id: "doses", ic: "pill", titulo: "Doses de remédio" },
  { id: "mensal", ic: "chart-column", titulo: "Feito × esperado por mês" },
  { id: "pontos", ic: "trophy", titulo: "Pontos por pessoa" },
  { id: "atrasadas", ic: "door-open", titulo: "Rotinas atrasadas por cômodo" },
  { id: "remedios", ic: "pill", titulo: "Remédios" },
  { id: "cotas", ic: "gauge", titulo: "Cotas das integrações" },
];

/** A ordem guardada dos Gráficos (ordemDosCartoes, a mesma do Relatório). */
export const ordemGraficos = (guardada, todos = CARTOES_GRAFICOS.map((c) => c.id)) => ordemDosCartoes(guardada, todos);

/** O cartão solto no lugar de outro, na ordem inteira. */
export function moverGrafico(ordem, id, para) {
  const ids = [...ordem];
  const i = ids.indexOf(id);
  const j = ids.indexOf(para);
  if (i < 0 || j < 0 || i === j) return ids;
  ids.splice(i, 1);
  ids.splice(j, 0, id);
  return ids;
}

/**
 * Gráficos › Ordem dos cartões: a janela da Agora (card-order-window.js), com a chave Mostrar de cada cartão. A do Relatório, igual, com a ordem dele.
 */
export const renderGraficosOrdem = (host, icon) => janelaDaOrdem(host, icon, CARTOES_GRAFICOS, ["charts_order", "charts_hidden"], "A ordem dos Gráficos e quais cartões aparecem, para todos da casa.");
export const renderRelatorioOrdem = (host, icon) => janelaDaOrdem(host, icon, CARTOES_RELATORIO, ["relatorio_ordem", "relatorio_ocultos"], "A ordem do Relatório e do PDF e quais cartões aparecem, para todos da casa.");

/** cartoes: [{id, ic, titulo}] na ordem de sempre; os ajustes da ordem e dos escondidos. */
function janelaDaOrdem(host, icon, cartoes, [kOrdem, kOcultos], note) {
  const sempre = cartoes.map((c) => c.id);
  const ocultos = new Set(host._app(kOcultos, null) || []);
  const ordem = ordemDosCartoes(host._app(kOrdem, null), sempre);
  const mostrar = (id, on) => {
    const h = [...ocultos].filter((x) => x !== id);
    if (!on) h.push(id);
    host._saveAppPrefs({ [kOcultos]: h.length ? h : null });
  };
  return ordemJanela(host, icon, {
    note,
    rows: ordem.map((id) => {
      const c = cartoes.find((x) => x.id === id);
      return { id, ic: c.ic, name: c.titulo, off: ocultos.has(id) };
    }),
    drop: (id, para) => host._saveAppPrefs({ [kOrdem]: moverGrafico(ordem, id, para) }),
    reset: ordem.join() !== sempre.join() ? () => host._saveAppPrefs({ [kOrdem]: null }) : null,
    show: mostrar,
  });
}
