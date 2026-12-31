// A Tabela FIPE da demonstração: umas marcas e um valor inventados (nada é consultado).
/* exported vehicleDemo */
function vehicleDemo(path, items) {
  const q = new URLSearchParams(path.split("?")[1]), named = (...names) => ({ itens: names.map((nome, i) => ({ id: String(i + 1), nome })) });
  const price = (more) => ({ valor: 60000, mes: "novembro de 2026", ...more });
  if (path.startsWith("api/fipe/escolher?")) {
    if (q.get("ano")) return price({ codigo: "001234-5", ano: +q.get("ano").split("-")[0], marca: "Aurora", modelo: "Brisa 1.0 Flex 4p", combustivel: "Flex" });
    if (q.get("modelo")) return { itens: [2024, 2023, 2022, 2021, 2020].map((y) => ({ id: `${y}-5`, nome: `${y} Flex` })) };
    if (q.get("marca")) return named("Brisa 1.0 Flex 4p", "Brisa 1.6 Automático", "Duna 2.0 Turbo 4x4", "Lagoa 1.3 Flex", "Lagoa 1.3 Conversível", "Mirante 1.8", "Mirante 1.8 Aventura", "Serra Cabine Dupla 2.8");
    return q.get("tipo") === "carros" ? named("Aurora", "Colina", "Estrela Guia", "Horizonte", "Litoral", "Montanha", "Planalto", "Vento Sul") : named("Aurora", "Litoral", "Vento Sul");
  }
  const it = items.find((i) => i.id === q.get("item"));
  if (!it || !it.fipe) throw Object.assign(new Error("Esse item não tem o código da Tabela FIPE."), { status: 400 });
  return price({ codigo: it.fipe, ano: it.fipeYear, marca: "Marca Exemplo", modelo: "Modelo Exemplo 1.0", combustivel: "Gasolina", anos: [it.fipeYear] });
}
