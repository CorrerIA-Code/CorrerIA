// A conferência dos endereços da tabela service-addresses.json (o check_addresses do shared/python/live_tables.py).

/** Os endereços que o módulo usa ({nome: domínio}): cada um tem de ser https e do domínio de sempre, para nenhuma tabela mandar a casa a outro site. */
export function checkAddresses(data, domains) {
  for (const [name, domain] of Object.entries(domains)) {
    const text = String((data && data[name]) || "");
    const url = URL.canParse(text) ? new URL(text) : null;
    const mine = url && (url.hostname === domain || url.hostname.endsWith(`.${domain}`));
    if (!mine || url.protocol !== "https:" || url.username || url.port || url.search || url.hash || text.endsWith("/")) throw new Error(`o endereço ${name}`);
  }
}
