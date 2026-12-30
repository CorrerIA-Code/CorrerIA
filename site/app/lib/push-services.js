// Quem entrega o aviso de cada navegador, da tabela que fica no GitHub (tables/push-services.json). O endereço vem do navegador da pessoa, e o site manda o aviso para ele:
// por isso só vale o de um navegador conhecido.
export const TABLE = "push-services";
/** Os domínios de cada dono ficam aqui: a tabela só troca o nome do servidor dentro deles. */
const OWNERS = { google: ["googleapis.com", "google.com"], mozilla: ["mozilla.com"], microsoft: ["windows.com"], apple: ["apple.com"] };
const HOST = /^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$/;
const MAX_ROWS = 20;

/** Confere a tabela inteira; lança no primeiro erro. */
export function checkPushServices(data) {
  const rows = data && data.servicos;
  if (!Array.isArray(rows) || rows.length > MAX_ROWS) throw new Error("os serviços de avisos: a forma");
  for (const row of rows) {
    const domains = row && Object.hasOwn(OWNERS, row.dono) ? OWNERS[row.dono] : [], host = row && row.servidor;
    if (typeof host !== "string" || host.length > 100 || !HOST.test(host) || !domains.some((d) => host.endsWith(`.${d}`))) throw new Error(`os serviços de avisos: ${String(host).slice(0, 100)}`);
    if (![undefined, true, false].includes(row.abaixo)) throw new Error(`os serviços de avisos: o abaixo de ${host}`);
  }
  if (Object.keys(OWNERS).some((owner) => !rows.some((row) => row.dono === owner))) throw new Error("os serviços de avisos: falta um navegador");
}

/** Este servidor entrega avisos de um navegador conhecido? */
export const isPushService = (data, host) => data.servicos.some((row) => host === row.servidor || (row.abaixo === true && host.endsWith(`.${row.servidor}`)));
