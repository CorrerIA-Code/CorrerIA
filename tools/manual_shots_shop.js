// O EconomIA da demonstração mostra um exemplo pronto, sem servidor. Aqui, o que só o servidor responde, para as imagens que dependem dele: as marcas de um
// item, a foto do que foi comprado, o carrinho no site da loja, a loja no Reclame Aqui. Liga com __stage.shop(), que abre a página de novo. Tudo inventado.
(() => {
  if (location.pathname.split("/").at(-2) !== "economia" || sessionStorage.getItem("house") !== "shop") return;
  const DAY = 86400000, now = Date.now(), ymd = (n) => new Date(now + n * DAY - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  const fold = (t) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  const COFFEE = "Café torrado e moído · 500 g", MILK = "Leite UHT integral · 1 L", PAPER = "Papel higiênico folha dupla · 12 rolos", SOAP = "Sabão em pó · 4 kg", TOOTH = "Creme dental menta · 90 g", FREE = "Losartana 50 mg · 30 comprimidos";
  // o menor preço de cada dia do café, que cai de seis em seis semanas
  const days = Array.from({ length: 40 }, (_, k) => [ymd(-117 + k * 3), Math.round((21.9 + Math.sin(k * 1.7) * 0.9 - ([3, 4, 17, 18, 31, 32].includes(k) ? 5.2 : 0)) * 100) / 100, k % 3 ? "Atacado Estrela" : "Mercado Serra"]);
  const brand = (name, brand, price, store, contra, more = {}) => ({ chave: fold(`${name} ${store}`), nome: name, marca: brand, preco: price, loja: store, lojas: 1, quantidade: 1, unidade: "L", por_unidade: price, contra, foto: `leite-${brand.toLowerCase()}`, ...more });
  const BRANDS = { estado: "pronto", em: new Date(now - 600000).toISOString(), gostos: true, lojas: ["Mercado Sol", "Mercado Serra", "Atacado Estrela"], linhas: [
    brand("Leite UHT Integral Campo Lume 1 L", "Lume", 5.49, "Mercado Sol", 15, { amado: true }), brand("Leite UHT Integral Vale Exemplo 1 L", "Vale", 4.79, "Atacado Estrela", 0, { lojas: 2 }), brand("Leite Integral Serra Branca 1 L", "Serra", 4.99, "Mercado Serra", 4),
    brand("Leite UHT Integral da Colina 1 L", "Colina", 5.19, "Mercado Serra", 8), brand("Leite Integral Bom Pasto 1 L", "Pasto", 5.89, "Mercado Sol", 23, { odiado: true })] };
  const sample = () => JSON.parse(document.getElementById("dados").textContent);
  // os dias do exemplo andam até hoje, como a página faz
  const moved = (data) => {
    const from = Date.parse(data.gerado_em.slice(0, 10)), shift = Date.parse(ymd(0)) - from;
    return JSON.parse(JSON.stringify(data).replace(/"(\d{4}-\d{2}-\d{2})(T[^"]*)?"/g, (_, d, hour = "") => `"${new Date(Date.parse(d) + shift).toISOString().slice(0, 10)}${hour}"`));
  };
  // o mesmo produto em outras lojas: uma delas com o site feito há dois meses
  const compared = (price) => {
    const shop = (store, times, more) => ({ loja: store, preco: Math.round(price * times * 100) / 100, equivale: price * times, online: true, fonte: "https://loja.exemplo.com/produto", ...more });
    return { em: new Date(now).toISOString(), precos: [shop("Amazon", 0.94), shop("Mercado Serra", 1.06, { online: false }), shop("Ofertão Exemplo", 0.55, { site_novo: ymd(-68) })] };
  };
  const state = () => {
    const offers = moved(sample()), config = offers.config_exemplo;
    Object.assign(config, { cep: "01001000", repor: { ...config.repor, fotos: true }, lista: [{ produto: "Leite", compras: [] }, { produto: FREE, compras: [] }, ...config.lista] });
    offers.lista.unshift({ produto: "Leite", precos: {} }, { produto: FREE, precos: { flor: 18.9, verde: 17.49, azul: 21.9 } });
    return {
      config, ofertas: offers, usuario: "Ana", carrinho: ["Atacado Estrela", "Mercado Rio", "Mercado Sol", "Mercado Serra"], reclame_aqui: true, atalho: "/app/a1b2c3d4_economia",
      precos_dia: { [fold(COFFEE)]: days }, baixas: { [fold(COFFEE)]: { txt: "Costuma baixar a cada 6 semanas. A última foi há 3.", agora: false, proxima: ymd(21) } },
      amados: { [MILK]: { nome: "Leite Campo Lume", porque: "rende mais espuma no café", redes: ["sol"] } },
      farmacia_popular: { itens: { [fold(FREE)]: { nome: "Losartana potássica 50 mg", para: "pressão alta", codigo: false } }, ofertas: {}, lista: "outubro de 2026", farmacias: "https://www.gov.br/saude" },
      comparacoes: Object.fromEntries(offers.categorias.flatMap((c) => c.ofertas || []).map((o) => [o.id || `${o.rede}|${o.produto}`, compared(o.preco_oferta)])),
    };
  };
  const cart = ({ loja: store, itens: items }) => {
    const price = { [COFFEE]: [17.9, 18.9], [MILK]: [4.79], [PAPER]: [16.99], [SOAP]: [24.9], [TOOTH]: [8.99] }, inside = (items || []).filter((i) => price[i.produto]);
    const rows = inside.map(({ produto: product, quantidade: quantity = 1 }) => ({ produto: product, quantidade: quantity, total: price[product][0] * quantity, ...(price[product][1] ? { de: price[product][1] } : {}) }));
    return { loja: store, itens: rows, subtotal: rows.reduce((s, x) => s + x.total, 0), entrega: { preco: 9.9 }, retirada: { preco: 0, onde: "Rua das Flores, 100" }, frete_gratis: "Frete grátis para entregar acima de R$ 200,00", promocoes: ["Café: leve 2 e ganhe 5%"],
      fora: (items || []).filter((i) => !price[i.produto]).slice(0, 1).map((i) => i.produto) };
  };
  const bought = (name, photo, price, store, n) => ({ nome: name, foto: photo, preco: price, loja: store, dia: ymd(n) });
  const limit = (id, name, used, limit, freeOfCharge) => ({ id, nome: name, usadas: used, restam: limit - used, limite: limit, gratis: freeOfCharge, padrao: limit, proprio: 0 });
  const ANSWERS = {
    "api/estado": state,
    "api/fotos-da-lista": () => ({ tem: true, aviso: "", total: 5, itens: { [COFFEE]: bought("Café Bom Dia 500 g", "cafe", 18.9, "Atacado Estrela", -6), [MILK]: bought("Leite Campo Lume 1 L", "leite-lume", 5.49, "Mercado Sol", -4), [PAPER]: bought("Papel Nuvem 12 rolos", "papel", 16.99, "Atacado Estrela", -20),
      [SOAP]: bought("Sabão em pó Lume 4 kg", "sabao", 24.9, "Mercado Rio", -30), [TOOTH]: bought("Creme dental Menta Viva 90 g", "creme", 8.99, "Atacado Estrela", -30) } }),
    "api/marcas": () => BRANDS,
    "api/carrinho": cart,
    "api/site-da-loja": () => ({ ok: true, desde: ymd(-68), novo: true, site: "ofertao.exemplo.com" }),
    "api/reclame-aqui": () => ({ ok: true, em: new Date(now).toISOString(), empresa: { nome: "Ofertão Exemplo", site: "ofertao.exemplo.com", nota: 3.1, selo: "not_recommended", reputacao: "Não recomendada", reclamacoes: 214, resolve: 22.4, link: "https://www.reclameaqui.com.br/" } }),
    "api/integracoes": () => ({ ml: { app_id: "1234567890123456", tem_senha: true, conectado: true, ok: true, url_retorno: "https://www.google.com" }, serpapi: { tem_chave: true, ligado: true }, google: { tem_chave: true, ligado: true, limites: [limit("lojas", "Procurar lojas", 212, 900, 1000), limit("rotas", "Rota de carro", 48, 4500, 5000), limit("mapa", "Perto de casa", 31, 900, 1000)] } }),
    "api/config": () => ({ ok: true }),
  };
  const real = window.fetch.bind(window);
  window.fetch = async (url, options = {}) => {
    const path = String(url.url || url).split("?")[0];
    if (!path.startsWith("api/")) return real(url, options);
    let body = {};
    try { body = JSON.parse(options.body || "{}"); } catch { /* um arquivo */ }
    return new Response(JSON.stringify(ANSWERS[path] ? ANSWERS[path](body) : {}), { status: 200, headers: { "Content-Type": "application/json" } });
  };
})();
