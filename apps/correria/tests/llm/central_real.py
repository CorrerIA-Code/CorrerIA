"""A central do CorrerIA no Gemini e no Claude de verdade, à mão (não roda no GitHub nem nos testes).

GEMINI_API_KEY=<a chave> ANTHROPIC_API_KEY=<a chave> python3 tests/llm/central_real.py

Só roda o provedor com a chave na variável de ambiente (as chaves não são gravadas em lugar nenhum). Confere: os vetores (o par parecido mais perto
que o diferente, na ordem), a busca com fonte (o texto e as fontes) e o gerar com a estrutura do ai_task (o JSON no formato) em cada provedor, com os
tokens e o custo estimado de cada chamada. E a lista de modelos: o que vai para o campo Modelo, com o teste de cada um (um pedido bem pequeno).
Textos inventados. A calibração de verdade (os limites, o custo por app num mês) ainda está por fazer."""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "correria" / "app"))
from ai import model_list as M  # noqa: E402
from ai import provider_apis as P  # noqa: E402
from ai import starting_models  # noqa: E402

STRUCTURE = {"produto": {"selector": {"text": {}}, "required": True, "description": "O nome do produto."},
             "categoria": {"selector": {"select": {"options": ["mercado", "farmácia", "casa"]}}, "required": True},
             "preco": {"selector": {"number": {}}, "description": "O preço em reais."}}
REQUEST = "Leia a nota e diga o produto, a categoria e o preço: «Café torrado e moído 500 g ... R$ 18,90 — Mercado Exemplo»."


def row(name, model, usage, beginning, extra=""):
    usd, no_price = P.account(model, usage)
    print(f"  {name:<22} {time.time() - beginning:5.1f} s  {usage.get('entrada', 0):>6} → {usage.get('saida', 0):>5} tokens"
          f"  {'sem preço na tabela' if no_price else f'US$ {usd:.5f}'}  {extra}")


def model_field(prov, key, raw_items):
    """O que o campo Modelo mostraria, e se cada um responde ao teste (o formato, o esforço e, no Claude, o fallback)."""
    item_list, is_online = (M.from_claude if prov == "claude" else M.from_gemini)(raw_items)
    print(f"  a lista: {len(raw_items)} modelos, {len(is_online)} no ar, {len(item_list)} no campo Modelo:")
    for x in item_list:
        t = time.time()
        try:
            usage = P.testar_modelo(prov, key, x["id"])
            row("  " + x["nome"], usage.get("modelo") or x["id"], usage, t, x["id"])
        except P.ProviderError as e:
            print(f"    {x['nome']:<20} não respondeu: {e.technical}")


def gemini(key):
    model = os.environ.get("GEMINI_MODELO") or starting_models.DEFAULT["gemini"]
    print(f"Gemini ({model}):")
    t = time.time()
    a, b, c = P.vectors(key, ["café torrado e moído 500 g", "pó de café 500 gramas", "detergente de louça 500 ml"])
    near, far = sum(x * y for x, y in zip(a, b)), sum(x * y for x, y in zip(a, c))
    row("vetores", P.embedding_model(), {"entrada": 20}, t, f"parecido {near:.3f} × diferente {far:.3f} {'ok' if near > far else 'ERRO'}")
    t = time.time()
    r = P.fetch(key, model, "Qual é a capital do Brasil?", "Responda numa frase.", "texto")
    row("buscar", model, r["uso"], t, f"{len(r['fontes'])} fontes · {r['texto'][:60]!r}")
    t = time.time()
    data, usage = P.generate_gemini(key, model, REQUEST, STRUCTURE, [])
    row("gerar", model, usage, t, repr(data))
    model_field("gemini", key, P.list_gemini(key))
    print("  recusaram o esforço ou o texto do PDF:", ", ".join(" ".join(m) for m in sorted(P.BASICS_ONLY)) or "nenhum")


def claude(key):
    model = os.environ.get("CLAUDE_MODELO") or starting_models.DEFAULT["claude"]
    print(f"Claude ({model}):")
    raw_items = P.list_claude(key)
    t = time.time()
    data, usage, used = P.generate_claude(key, model, REQUEST, STRUCTURE, [])
    row("gerar", used, usage, t, repr(data))
    model_field("claude", key, raw_items)


if __name__ == "__main__":
    done = 0
    for var, f in (("GEMINI_API_KEY", gemini), ("ANTHROPIC_API_KEY", claude)):
        if os.environ.get(var):
            f(os.environ[var])
            done += 1
    if not done:
        print(__doc__)
