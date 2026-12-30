// A ordem dos cartões dos Gráficos e do Relatório, e a janela que a muda.
import { REPORT_CARDS, orderOfCards } from "../../../../rootfs/app/reports/report-texts.js";
import { dialogOrder } from "../../components/card-order-window.js";

/**
 * Os cartões dos Gráficos, na ordem de sempre, com o ícone e o nome da linha da Ordem dos cartões (o botão no fim dos Gráficos). A ordem e os
 * escondidos ficam nos ajustes do app (charts_order, charts_hidden): os mesmos em todo aparelho.
 */
export const CHART_CARDS = [
  { id: "resumo", ic: "chart-column", titulo: "Resumo" },
  { id: "quem", ic: "users", titulo: "Quem faz o quê" },
  { id: "doses", ic: "pill", titulo: "Doses de remédio" },
  { id: "mensal", ic: "chart-column", titulo: "Feito × esperado por mês" },
  { id: "pontos", ic: "trophy", titulo: "Pontos por pessoa" },
  { id: "atrasadas", ic: "door-open", titulo: "Rotinas atrasadas por cômodo" },
  { id: "remedios", ic: "pill", titulo: "Remédios" },
  { id: "cotas", ic: "gauge", titulo: "Limites das integrações" },
];

/** A ordem guardada dos Gráficos (orderOfCards, a mesma do Relatório). */
export const chartsSortOrder = (stored, allItems = CHART_CARDS.map((c) => c.id)) => orderOfCards(stored, allItems);

/** O cartão solto no lugar de outro, na ordem inteira. */
export function moveChart(order, id, to) {
  const ids = [...order];
  const i = ids.indexOf(id);
  const j = ids.indexOf(to);
  if (i < 0 || j < 0 || i === j) return ids;
  ids.splice(i, 1);
  ids.splice(j, 0, id);
  return ids;
}

/**
 * Gráficos › Ordem dos cartões: a janela da Agora (card-order-window.js), com a chave Mostrar de cada cartão. A do Relatório, igual, com a ordem dele.
 */
export const renderChartsOrder = (host, icon) => orderDialog(host, icon, CHART_CARDS, ["charts_order", "charts_hidden"], "A ordem dos Gráficos e quais cartões aparecem, para todos da casa.");
export const renderReportOrder = (host, icon) => orderDialog(host, icon, REPORT_CARDS, ["relatorio_ordem", "relatorio_ocultos"], "A ordem do Relatório e do PDF e quais cartões aparecem, para todos da casa.");

/** cartoes: [{id, ic, titulo}] na ordem de sempre; os ajustes da ordem e dos escondidos. */
function orderDialog(host, icon, cardList, [kOrder, kHidden], note) {
  const always = cardList.map((c) => c.id);
  const hiddenItems = new Set(host._app(kHidden, null) || []);
  const order = orderOfCards(host._app(kOrder, null), always);
  const show = (id, on) => {
    const h = [...hiddenItems].filter((x) => x !== id);
    if (!on) h.push(id);
    host._saveAppPrefs({ [kHidden]: h.length ? h : null });
  };
  return dialogOrder(host, icon, {
    note,
    rows: order.map((id) => {
      const c = cardList.find((x) => x.id === id);
      return { id, ic: c.ic, name: c.titulo, off: hiddenItems.has(id) };
    }),
    drop: (id, to) => host._saveAppPrefs({ [kOrder]: moveChart(order, id, to) }),
    reset: order.join() !== always.join() ? () => host._saveAppPrefs({ [kOrder]: null }) : null,
    show: show,
  });
}
