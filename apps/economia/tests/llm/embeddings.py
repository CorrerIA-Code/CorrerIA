"""Calibra os limites do Comparar pelo sentido com a API do Gemini de verdade. À mão, nunca no CI:

GEMINI_API_KEY=<chave> python tests/llm/embeddings.py [o modelo; sem ele, o da tabela]

A chave só na variável (nada fica guardado). Pede os vetores dos pares inventados abaixo (o mesmo produto escrito de outro jeito e os que só
parecem), mostra o cosseno de cada um e sugere a linha dele em «medidas», no shared/tables/ai-models.json. Vão
só os nomes destes pares."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "..", "..", "..", "..", "shared", "tables", "ai-models.json")
sys.path.insert(0, os.path.join(HERE, "..", "..", "app"))
sys.path.insert(0, os.path.join(HERE, ".."))
from ai import embeddings  # noqa: E402
from gemini_vectors import via_gemini  # noqa: E402

# (item da lista, nome da oferta): o mesmo produto
EQUALS = [("Leite integral 1 L", "Leite UHT Integral Bemtal 1 litro"), ("Ovos", "Ovos brancos Corvelo 12 unidades"),
          ("Arroz 5 kg", "Arroz agulhinha tipo 1 Alvorix 5kg"), ("Sabão em pó", "Lava-roupas em pó Estrevo 1,6 kg"),
          ("Café 500 g", "Café torrado e moído Dunalvi 500g"), ("Papel higiênico", "Papel higiênico folha dupla Bemtal 12 rolos"),
          ("Pão de forma", "Pão de forma tradicional Corvelo 500 g"), ("Detergente", "Detergente líquido lava-louças Alvorix 500 ml"),
          ("Escova de dentes", "Escova dental macia Corvelo"), ("Leite de amêndoas", "Bebida vegetal de amêndoas Dunalvi 1 L")]
# (item da lista, nome da oferta): parece, mas é outro produto (ou outro tamanho)
OTHERS = [("Ovo", "Ovomalte achocolatado em pó Bemtal 400 g"), ("Leite", "Leite condensado Dunalvi 395 g"),
          ("Pão", "Pão de queijo congelado Corvelo 1 kg"), ("Sabão em pó", "Sabão em barra Estrevo 5 unidades"),
          ("Arroz 5 kg", "Arroz agulhinha tipo 1 Alvorix 1kg"), ("Arroz", "Farinha de arroz Bemtal 1 kg"),
          ("Batata", "Batata palha Corvelo 120 g"), ("Café", "Cafeteira elétrica Alvorix"), ("Tomate", "Tomate seco Dunalvi 200 g"),
          ("Leite integral", "Leite em pó integral Bemtal 400 g"), ("Shampoo", "Shampoo automotivo Estrevo 500 ml")]
# (o item, o outro item da lista que disputa a mesma oferta, a oferta): a folga
DISPUTE = [("Leite integral", "Leite desnatado", "Leite UHT Integral Bemtal 1 litro"),
           ("Sabão em pó", "Sabão em barra", "Lava-roupas em pó Estrevo 1,6 kg")]


def main():
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        sys.exit("Ponha a chave do Gemini em GEMINI_API_KEY (só na variável: nada fica guardado).")
    with open(TABLE, encoding="utf-8") as f:
        model = sys.argv[1] if len(sys.argv) > 1 else json.load(f)["data"]["usos"]["gemini"]["sentido"]
    texts = list(dict.fromkeys([t for p in EQUALS + OTHERS for t in p] + [t for d in DISPUTE for t in d]))
    vs = {}
    for i in range(0, len(texts), embeddings.BATCH):
        batch = texts[i:i + embeddings.BATCH]
        _, v = via_gemini(batch, key, model)
        vs.update({t: embeddings.unit_price(x) for t, x in zip(batch, v)})
    cos = lambda a, b: embeddings.cosine(vs[a], vs[b])  # noqa: E731
    print(f"Modelo {model}, {embeddings.DIM} números por nome.\n\nO mesmo produto:")
    equal = sorted((cos(a, b), a, b) for a, b in EQUALS)
    for s, a, b in equal:
        print(f"  {s:.3f}  {a} × {b}")
    print("\nParece, mas é outro:")
    other_items = sorted(((cos(a, b), a, b) for a, b in OTHERS), reverse=True)
    for s, a, b in other_items:
        print(f"  {s:.3f}  {a} × {b}")
    print("\nA folga sobre o outro item da lista:")
    days_off = []
    for a, rival, o in DISPUTE:
        days_off.append(cos(a, o) - cos(rival, o))
        print(f"  {days_off[-1]:+.3f}  {a} ({cos(a, o):.3f}) × {rival} ({cos(rival, o):.3f}) na «{o}»")
    less_or_equal, largest_other = equal[0][0], other_items[0][0]
    print(f"\nO menor do mesmo produto: {less_or_equal:.3f}; o maior dos outros: {largest_other:.3f}.")
    if less_or_equal > largest_other:
        middle = (less_or_equal + largest_other) / 2
        row = {"aceita": round(min(less_or_equal, middle + 0.02), 2), "recusa": round(max(largest_other, middle - 0.02), 2), "margem": round(max(0.02, min(days_off) / 2), 2)}
        print(f'Sugestão: "{model}": {json.dumps(row)}')
    else:
        print("Os dois grupos se misturam: o sentido sozinho não separa. Deixe a aceita acima do maior dos outros "
              f"({largest_other:.2f}) e a recusa abaixo do menor do mesmo produto ({less_or_equal:.2f}); no meio, as letras decidem.")


if __name__ == "__main__":
    main()
