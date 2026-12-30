"""Rodada da IA do EconomIA com as 25 perguntas do questions.json: roda à mão, nunca no CI (pergunta à IA de verdade).

    ECONOMIA_HA_URL=http://homeassistant.local:8123 ECONOMIA_HA_TOKEN=<token> python tests/llm/run_app.py [--ia ai_task.x]
        [--so 1,6,8] [--saida PASTA]

A IA é a do Home Assistant de quem roda (ai_task.generate_data, a mesma do CorrerIA), com o endereço e o token só nas variáveis
de ambiente: nada disso vai para arquivo nem para a saída. A casa é de teste (build_home: dados inventados, numa pasta
temporária, sem internet nem Home Assistant): o server.py do repositório com a lista, as ofertas, os preços e os cupons
daqui. Para cada pergunta, a IA recebe as ferramentas do EconomIA (as do /api/integracao/ferramentas, com o prefixo
economia_) e responde no formato do CorrerIA ({"chamar": [...], "resposta": ""}); as de leitura rodam na casa de teste e o
resultado volta para ela (até RODADAS idas e voltas); as de gravar não rodam: ficam anotadas como a proposta, como no
CorrerIA antes do «sim». A pergunta com anexo (a foto da nota) fica de fora.

Grava <saida>/ia_<data>.json (a pergunta, as ferramentas com os argumentos, as rodadas e a resposta) e imprime a nota de cada
uma: a ferramenta esperada (1 ponto), os argumentos-chave (1 ponto) e a resposta sem os trechos do nao_deve (1 ponto).
"""
import argparse
import json
import os
import re
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = os.path.dirname(HERE)
if TESTS not in sys.path:
    sys.path.insert(0, TESTS)

QUESTIONS = os.path.join(HERE, "questions.json")
ITERATIONS = 3
FORMAT = """Responda somente com JSON válido, sem markdown e sem texto antes ou depois, neste formato:
{"chamar":[{"ferramenta":"","argumentos":{},"resumo":""}],"resposta":""}
- Para ler: as ferramentas em "chamar" (até 4) e "resposta" vazia; você recebe os resultados e responde depois.
- Para mudar (as marcadas "grava"): as ações em "chamar", cada uma com "resumo"; a pessoa confirma antes. Em "resposta", no máximo uma frase.
- Com o que precisa: "chamar" vazio e a resposta em "resposta"."""


def strip_accent(t):
    return unicodedata.normalize("NFD", str(t)).encode("ascii", "ignore").decode("ascii").lower()


def load():
    with open(QUESTIONS, encoding="utf-8") as f:
        return json.load(f)["perguntas"]


# ---------- a casa de teste: dados inventados (Ana, Beto, Mercado Solaris, Mercado Lume, Farmácia Aurora) ----------
def build_home():
    """O server.py numa pasta temporária, sem internet, com a casa de teste. Devolve (S, pasta)."""
    from support import CEP, category, server
    S, folder, _ = server()
    # O «hoje» do servidor (o hoje_br, UTC−3), não o do computador: depois das 21h de Brasília, com o relógio em UTC (o GitHub, ou o TZ que o Windows
    # não entende), o date.today já era amanhã e a picanha «de ontem» ainda valia
    today = date.fromisoformat(S.today_br())
    yesterday, week = (today - timedelta(days=1)).isoformat(), (today + timedelta(days=6)).isoformat()
    S.request_search = lambda *a, **k: "agora"  # nenhuma busca de verdade: as lojas não são consultadas
    S.fuel_state = lambda **k: {"cidade": "", "produtos": [], "buscando": False, "erro": "Os Postos de combustível estão desligados."}
    item_list = [{"produto": "Arroz 5 kg", "compras": []}, {"produto": "Leite integral"}, {"produto": "Leite desnatado"},
             {"produto": "Café Beto 500 g", "compras": [(today - timedelta(days=d)).isoformat() for d in (40, 26, 12)]},
             {"produto": "Papel higiênico"}, {"produto": "Detergente"}]
    cfg = {"cep": CEP, "categorias": ["mercados", "farmacias"], "raio_km": 10, "lista": item_list, "correria": True, "usar_ia": False,
           "reposicao": [{"nome": "Sabonete", "cada": 1, "unidade": "mes", "desde": (today - timedelta(days=40)).isoformat()}]}
    S.write_config(cfg)
    seen = {"em": datetime.now().astimezone().isoformat(timespec="seconds"), "via": "site"}
    of = {"versao": 2, "gerado_em": seen["em"], "categorias": [
        category("mercados", [("solaris", "Mercado Solaris", 1.2), ("lume", "Mercado Lume", 8.0)], offers=[
            {"id": "o1", "rede": "solaris", "produto": "Arroz Alvorix 1 kg", "preco_normal": 7.9, "preco_oferta": 5.99},
            {"id": "o2", "rede": "lume", "produto": "Arroz Alvorix 5 kg", "preco_normal": 29.9, "preco_oferta": 24.9},
            {"id": "o3", "rede": "solaris", "produto": "Farinha de arroz Bemtal 1 kg", "preco_normal": 12.0, "preco_oferta": 8.5},
            {"id": "o4", "rede": "solaris", "produto": "Ovos brancos Corvelo 12 un", "preco_normal": 14.0, "preco_oferta": 10.9},
            {"id": "o5", "rede": "lume", "produto": "Ovomalte achocolatado 400 g", "preco_normal": 15.0, "preco_oferta": 9.9},
            {"id": "o6", "rede": "solaris", "produto": "Leite condensado Dunalvi 395 g", "preco_normal": 8.0, "preco_oferta": 5.49},
            {"id": "o7", "rede": "solaris", "produto": "Picanha kg", "preco_normal": 89.9, "preco_oferta": 59.9, "valido_ate": yesterday},
            {"id": "o8", "rede": "lume", "produto": "Café Beto 500 g", "preco_normal": 22.9, "preco_oferta": 18.9, "valido_ate": week},
            {"id": "o9", "rede": "solaris", "produto": "Sabão em pó Estrevo 1,6 kg", "preco_normal": 25.0, "preco_oferta": 19.9}],
            coupons=[{"rede": "solaris", "codigo": "SOL10", "beneficio": "R$ 10 de desconto", "condicao": "acima de R$ 150",
                     "valido_ate": week, "status": "confirmado"},
                    {"rede": "solaris", "codigo": "VELHO", "beneficio": "Cupom vencido", "valido_ate": yesterday, "status": "confirmado"}]),
        category("farmacias", [("aurora", "Farmácia Aurora", 0.8)], offers=[
            {"id": "f1", "rede": "aurora", "produto": "Shampoo Brisa Suave 300 ml", "preco_normal": 24.0, "preco_oferta": 18.0}])],
        "lista": [
            {"produto": "Arroz 5 kg", "precos": {"solaris": 27.9, "lume": 24.9}, "base": {"quantidade": 5, "unidade": "kg"},
             "vistos": {"solaris": seen, "lume": seen}},
            {"produto": "Leite integral", "precos": {"solaris": 5.29, "lume": 5.69}, "base": {"quantidade": 1, "unidade": "L"}},
            {"produto": "Leite desnatado", "precos": {"solaris": 5.49}, "base": {"quantidade": 1, "unidade": "L"}},
            {"produto": "Café Beto 500 g", "precos": {"solaris": 21.5, "lume": 18.9}, "base": {"quantidade": 0.5, "unidade": "kg"}},
            {"produto": "Papel higiênico", "precos": {"lume": 22.9}, "base": {"quantidade": 12, "unidade": "un"}}]}
    S.write_json(S.OFFERS, of)
    return S, folder


# ---------- a IA do Home Assistant ----------
def instructions(S, question, history_log):
    tool_def = []
    for f in S.CORRERIA_TOOLS:
        e = f.get("entrada") or {}
        tool_def.append(f"- economia_{f['nome']}" + (" (grava)" if f["grava"] else "") + f": {f['descricao']} Entrada: "
                    + json.dumps(e.get("properties") or {}, ensure_ascii=False, separators=(",", ":"))
                    + (f" Obrigatórios: {', '.join(e['required'])}." if e.get("required") else ""))
    parts = ["Você é o CorrerIA, o assistente dos apps da casa, no WhatsApp. Quem está conversando: Ana. Agora: "
              + datetime.now().strftime("%d/%m/%Y %H:%M") + ".",
              ("Converse em português do Brasil, curto e direto. Use as ferramentas para ver os dados de verdade antes de responder: "
              "não invente números, nomes nem itens. Se faltar um dado essencial, pergunte."),
              S.CORRERIA_INSTRUCTIONS if isinstance(getattr(S, "CORRERIA_INSTRUCTIONS", None), str) else "",
              "As ferramentas:", "\n".join(tool_def), FORMAT, "A conversa:", f"Ana: {question}"]
    parts += history_log
    return "\n\n".join(p for p in parts if p)


def ask_ai(url, token, entity, text):
    body = {"task_name": "EconomIA: perguntas de teste", "instructions": text}
    if entity:
        body["entity_id"] = entity
    req = urllib.request.Request(url.rstrip("/") + "/api/services/ai_task/generate_data?return_response=true",
                                 data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        resp = json.loads(r.read().decode("utf-8") or "{}")
    datum = (resp.get("service_response") or {}).get("data") if isinstance(resp, dict) else None
    if isinstance(datum, dict):
        return datum
    m = re.search(r"\{.*\}", str(datum or ""), re.S)
    try:
        return json.loads(m.group(0)) if m else {"resposta": str(datum or "")}
    except ValueError:
        return {"resposta": str(datum or "")}


def use(S, name, args):
    """Uma ferramenta na casa de teste: as de leitura rodam; as de gravar só ficam anotadas."""
    f = next((x for x in S.CORRERIA_TOOLS if x["nome"] == name), None)
    if not f:
        return f"Ferramenta desconhecida: economia_{name}."
    if f["grava"]:
        return "(proposta anotada: o CorrerIA pede o sim da pessoa antes de gravar)"
    try:
        return str(S.use_tool(name, args if isinstance(args, dict) else {}, "Teste"))[:8000]
    except S.ToolError as e:
        return f"Erro: {e}"


def run_one(S, p, url, token, entity):
    calls, history_log, response, t = [], [], "", time.time()
    for _ in range(ITERATIONS):
        r = ask_ai(url, token, entity, instructions(S, p["pergunta"] + (f" ({p['contexto']})" if p.get("contexto") else ""), history_log))
        requested = [c for c in (r.get("chamar") or []) if isinstance(c, dict)][:4]
        response = str(r.get("resposta") or "")
        if not requested:
            break
        res = []
        for c in requested:
            name = str(c.get("ferramenta") or "").removeprefix("economia_")
            args = c.get("argumentos") if isinstance(c.get("argumentos"), dict) else {}
            exit_ = use(S, name, args)
            calls.append({"ferramenta": name, "argumentos": args, "resultado": exit_[:600]})
            res.append(f"Resultado de economia_{name} {json.dumps(args, ensure_ascii=False)}:\n{exit_}")
        if all(next((x["grava"] for x in S.CORRERIA_TOOLS if x["nome"] == c["ferramenta"]), False) for c in calls[-len(requested):]):
            break  # só gravações: o CorrerIA mostraria a proposta e esperaria o sim
        history_log.append("\n\n".join(res))
    return {"n": p["n"], "pergunta": p["pergunta"], "chamadas": calls, "resposta": response, "segundos": round(time.time() - t, 1)}


# ---------- a nota ----------
def _has(value, key):
    if isinstance(key, (int, float)) and not isinstance(key, bool):
        try:
            return abs(float(value) - key) < 0.01
        except (TypeError, ValueError):
            return False
    return strip_accent(key) in re.sub(r"\s+", " ", strip_accent(value))


def score(p, r, props, cep=""):
    """(pontos, máximo, motivos): a ferramenta esperada, os argumentos-chave (os que a ferramenta chamada tem: cada um com
    todas as palavras) e a resposta sem o nao_deve. props: {ferramenta: os nomes dos argumentos dela}."""
    expected_list = {e["ferramenta"] for e in p["esperado"]}
    right = [c for c in r["chamadas"] if c["ferramenta"] in expected_list]
    pts, reasons = 0, []
    if right:
        pts += 1
    else:
        reasons.append("não chamou " + " nem ".join(sorted(expected_list)) + (f" (chamou {', '.join(c['ferramenta'] for c in r['chamadas'])})" if r["chamadas"] else ""))

    def args_ok(c):
        rel = {k: v for k, v in (p.get("chaves") or {}).items() if k in props.get(c["ferramenta"], ())}
        return all(k in c["argumentos"] and all(_has(c["argumentos"][k], x) for x in v) for k, v in rel.items())
    if any(args_ok(c) for c in right):
        pts += 1
    elif right:
        reasons.append("argumentos sem " + "; ".join(f"{k}: {', '.join(map(str, v))}" for k, v in (p.get("chaves") or {}).items()))
    bad = [x for x in p.get("nao_deve") or [] if strip_accent(x.replace("$CEP", cep[:5])) in strip_accent(r["resposta"])]
    if not bad:
        pts += 1
    else:
        reasons.append("a resposta tem " + ", ".join(bad))
    return pts, 3, reasons


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ia", default=os.environ.get("ECONOMIA_IA", ""), help="a entidade ai_task.* (sem ela, a padrão do Home Assistant)")
    ap.add_argument("--so", default="", help="só estas perguntas (os números, separados por vírgula)")
    ap.add_argument("--saida", default=os.path.join(tempfile.gettempdir(), "economia-ia"))
    a = ap.parse_args()
    url, token = os.environ.get("ECONOMIA_HA_URL", ""), os.environ.get("ECONOMIA_HA_TOKEN", "")
    if not url or not token:
        sys.exit("Ponha o endereço e o token do Home Assistant em ECONOMIA_HA_URL e ECONOMIA_HA_TOKEN (só na variável: nada fica guardado).")
    so = {int(x) for x in a.so.split(",") if x.strip().isdigit()}
    S, folder = build_home()
    from support import CEP, clean
    props = {f["nome"]: set((f.get("entrada") or {}).get("properties") or {}) for f in S.CORRERIA_TOOLS}
    out, total, maximum = [], 0, 0
    try:
        for p in load():
            if (so and p["n"] not in so) or p.get("anexo"):
                continue
            try:
                r = run_one(S, p, url, token, a.ia)
            except (urllib.error.URLError, OSError, ValueError) as e:
                r = {"n": p["n"], "pergunta": p["pergunta"], "chamadas": [], "resposta": "", "erro": type(e).__name__}
            pts, mx, reasons = score(p, r, props, CEP)
            r.update(pontos=pts, motivos=reasons, esperado=p["esperado"], errado=p["errado"])
            out.append(r)
            total, maximum = total + pts, maximum + mx
            print(f"{p['n']:>2}. {pts}/{mx} {p['pergunta']}" + (f"  ({'; '.join(reasons)})" if reasons else ""), flush=True)
    finally:
        clean(folder)
    os.makedirs(a.exit_, exist_ok=True)
    file = os.path.join(a.exit_, f"ia_{datetime.now():%Y%m%d-%H%M}.json")
    with open(file, "w", encoding="utf-8") as f:
        json.dump({"em": datetime.now().isoformat(timespec="seconds"), "ia": a.ia or "padrão", "nota": [total, maximum], "perguntas": out},
                  f, ensure_ascii=False, indent=1)
    print(f"Nota: {total}/{maximum} ({round(100 * total / maximum) if maximum else 0}%). O detalhe ficou em {file}")


if __name__ == "__main__":
    main()
