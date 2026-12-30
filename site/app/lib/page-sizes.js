/* Quantos itens pedir em cada página do Google e do Outlook (tables/service-limits.json, o bloco por_pagina). O serviço que baixa o teto dele recusa o pedido maior,
   e a agenda pararia; com menos do que o teto, a leitura só leva mais pedidos, porque ela sempre segue até a última página. */
export const TABLE = "service-limits";
const RANGES = { google_agenda: [10, 2500], google_agenda_inteira: [10, 2500], google_tarefas: [10, 1000], outlook_agenda: [10, 1000] };
let sizes = {};

export function checkPageSizes(data) {
  const given = data && data.por_pagina;
  for (const [name, [low, high]] of Object.entries(RANGES)) if (!given || !Number.isInteger(given[name]) || given[name] < low || given[name] > high) throw new Error(`o tamanho da página: ${name}`);
}

export const usePageSizes = (data) => void (sizes = data.por_pagina);

/** Sem a tabela lida, o menor que serve em qualquer um. */
export const perPage = (name) => sizes[name] || 100;
