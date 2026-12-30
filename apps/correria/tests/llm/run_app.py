"""As 25 perguntas de teste (questions.json) na IA de verdade do Home Assistant, à mão (não roda no GitHub).

CORRERIA_TESTE_HA=http://homeassistant.local:8123 CORRERIA_TESTE_TOKEN=<token de longa duração> python3 tests/llm/run_app.py
(CORRERIA_TESTE_IA=ai_task.<a sua> escolhe a IA; sem ela, a padrão do Home Assistant)

O endereço e o token vêm só das variáveis de ambiente e não são gravados em lugar nenhum. As ferramentas são as de verdade dos apps ao lado desta
pasta (../gerencia,../cronologia…; sem um deles, os nomes do family.py), mas o que elas devolvem é inventado (familia.RESULTADOS): o teste mede a
escolha da IA, não os dados da casa. Para cada pergunta: as ferramentas que ela chamou, as rodadas, o tamanho do pedido de cada rodada e a resposta;
no fim, a nota (vale a pergunta em que ela chamou pelo menos uma das esperadas; sem esperadas, a que não chamou nenhuma de gravar). --saida grava o
resultado em JSON (sem o token); --so 1,4,10 roda só essas.

Com ANTHROPIC_API_KEY, as mesmas perguntas também no Claude direto (direto.Claude; CORRERIA_TESTE_CLAUDE_MODELO escolhe o modelo); Com
GEMINI_API_KEY, no Gemini direto (direto.Gemini, com o Sentido; CORRERIA_TESTE_GEMINI_MODELO), com o custo de verdade (os tokens e a tabela do
provider_apis.py). Cada IA só roda com a chave dela (o Home Assistant, com CORRERIA_TESTE_HA e CORRERIA_TESTE_TOKEN); --ia escolhe uma. A calibração de
verdade ainda não foi feita."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import family  # noqa: E402

# como ler a lista de verdade de cada app, a partir da pasta da família (a de cima deste repositório)
PYTHON = {"gerencia": ("gerencia/app", "ferramentas", "item_list()", "INSTRUCOES"),
          "inventario": ("inventaria/app", "ferramentas", "item_list()", "INSTRUCOES"),
          "odisseia": ("odisseia/app", "ferramentas", "item_list()", "INSTRUCOES"),
          "economia": ("economia/app", "server", "FERRAMENTAS_CORRERIA", "INSTRUCOES_CORRERIA")}
NODE = {"cronologia": ("cronologia/rootfs/app/ai/definitions.js", "itemList"),
        "resolvia": ("resolvia/rootfs/app/ai/definitions.js", "toolList"),
        "memoria": ("memoria/rootfs/app/ai/tools.js", "listTools")}
# tudo ligado (o «on» de cada app: um objeto que diz sim a qualquer recurso); o MemorIA devolve {instrucoes, ferramentas}
JS = ("const [, url, fn] = process.argv; const m = await import(url); "
      "const on = new Proxy({}, {get: (t, k) => (typeof k === 'string' && k !== 'then') ? true : undefined}); const v = m[fn](on); "
      "console.log(JSON.stringify(Array.isArray(v) ? {instrucoes: m.INSTRUCOES || '', ferramentas: v} : v));")


def _run(cmd, cwd, env):
    r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
    rows = [x for x in r.stdout.splitlines() if x.startswith("{")]
    if r.returncode or not rows:
        raise RuntimeError((r.stderr or r.stdout).strip()[-300:])
    return json.loads(rows[-1])


def real_catalog(family_dir):
    """{app: {nome, assunto, instrucoes, ferramentas}}: as de verdade de cada app que der para ler; as outras, as de teste."""
    cat, origin = family.test_catalog(), {}
    tmp = tempfile.mkdtemp(prefix="correria-ia-")
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", **{k: os.path.join(tmp, k.lower()) for k in (
        "OFERTAS_DATA", "OFERTAS_SHARE", "OFERTAS_MEDIA", "GERENCIA_DATA", "GERENCIA_SHARE", "INV_DATA", "INV_SHARE",
        "ODISSEIA_DATA", "ODISSEIA_SHARE")})
    for app, (folder, mod, item_list, instr) in PYTHON.items():
        code = (f"import json, sys; sys.path.insert(0, {str(family_dir / folder)!r}); import {mod} as m; "
                  f"print(json.dumps({{'instrucoes': getattr(m, {instr!r}, ''), 'ferramentas': m.{item_list}}}, ensure_ascii=False, default=str))")
        try:
            v = _run([sys.executable, "-c", code], tmp, env)
            cat[app].update(instrucoes=str(v["instrucoes"] or cat[app]["instrucoes"]), ferramentas=v["ferramentas"])
            origin[app] = "de verdade"
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as e:
            origin[app] = f"de teste ({str(e)[-120:]})"
    for app, (file, fn) in NODE.items():
        try:
            v = _run(["node", "--input-type=module", "-e", JS, (family_dir / file).as_uri(), fn], tmp, env)
            cat[app].update(instrucoes=str(v["instrucoes"] or cat[app]["instrucoes"]), ferramentas=v["ferramentas"])
            origin[app] = "de verdade"
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as e:
            origin[app] = f"de teste ({str(e)[-120:]})"
    for c in cat.values():  # como o apps.Apps.ferramentas deixa
        c["ferramentas"] = [dict(f, grava=f.get("grava") is True, apaga=f.get("apaga") is True, anexo=f.get("anexo") or [],
                                 entrada=f.get("entrada") if isinstance(f.get("entrada"), dict) else {"type": "object", "properties": {}})
                            for f in c["ferramentas"] if isinstance(f, dict) and f.get("nome")]
    return cat, origin


def call_ai(base, token, entity):
    def call_fn(instructions):
        body = {"task_name": "CorrerIA (perguntas de teste)", "instructions": instructions, **({"entity_id": entity} if entity else {})}
        req = urllib.request.Request(base.rstrip("/") + "/api/services/ai_task/generate_data?return_response", data=json.dumps(body).encode(),
                                     method="POST", headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=150) as r:
                data = ((json.loads(r.read() or b"{}") or {}).get("service_response") or {}).get("data")
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise family.ia.AiError(f"O Home Assistant não respondeu ({getattr(e, 'reason', e)}).") from None
        if data is None:
            raise family.ia.AiError("A IA não devolveu nada.")
        return data
    return call_fn


def note(q, calls, pending):
    """1 se chamou pelo menos uma das esperadas (sem esperadas: nenhuma de gravar), senão 0."""
    if q["ferramentas"]:
        return int(bool(set(q["ferramentas"]) & set(calls)))
    return int(not pending)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--so", default="", help="só estas perguntas (1,4,10)")
    ap.add_argument("--canal", default="correria", choices=("correria", "whatsapp"), help="a conversa da tela (correria) ou o WhatsApp")
    ap.add_argument("--saida", default="", help="grava o resultado neste arquivo JSON")
    ap.add_argument("--ia", default="", choices=("", "ha", "claude", "gemini"), help="só esta IA (sem: todas as que têm a chave)")
    a = ap.parse_args()
    base, token = os.environ.get("CORRERIA_TESTE_HA", ""), os.environ.get("CORRERIA_TESTE_TOKEN", "")
    ais = [x for x, ok in (("ha", base and token), ("claude", os.environ.get("ANTHROPIC_API_KEY")), ("gemini", os.environ.get("GEMINI_API_KEY")))
           if ok and a.ia in ("", x)]
    if not ais:
        sys.exit("Falta a chave de uma IA: CORRERIA_TESTE_HA e CORRERIA_TESTE_TOKEN (o Home Assistant), ANTHROPIC_API_KEY (o Claude direto) "
                 "ou GEMINI_API_KEY (o Gemini direto).")
    from tests.base import import_server
    S = import_server()  # as ferramentas do próprio CorrerIA, como estão no server.py (com as pastas num lugar temporário)
    own = [(p[0], lambda args, person: "Feito (teste).") for p in S.TOOL_DEF.own]
    cat, origin = real_catalog(ROOT.parent)
    for app, o in origin.items():
        print(f"{app}: {o}")
    so = {int(x) for x in a.so.split(",") if x.strip().isdigit()}
    call_fn = call_ai(base, token, os.environ.get("CORRERIA_TESTE_IA", "")) if "ha" in ais else None
    summary = {}
    for which in ais:
        summary[which] = run_ai(which, a, so, cat, own, call_fn, S)
    for which, x in summary.items():
        print(f"{which}: {x['nota']} de {x['de']} · US$ {x['usd']:.4f}" + (" (a IA do Home Assistant não diz o custo)" if which == "ha" else ""))
    if a.saida:
        Path(a.saida).write_text(json.dumps({"origem": origin, "ias": summary}, ensure_ascii=False, indent=1), encoding="utf-8")


def run_ai(which, a, so, cat, own, call_fn, S):
    """As perguntas numa IA: ha (a do Home Assistant), claude ou gemini (o direto, com o custo de verdade)."""
    from ai import direct
    from ai import provider_apis as P
    from ai import starting_models
    expense = []
    model = os.environ.get("CORRERIA_TESTE_CLAUDE_MODELO", starting_models.DEFAULT["claude"])
    model_g = os.environ.get("CORRERIA_TESTE_GEMINI_MODELO", starting_models.DEFAULT["gemini"])
    vectors = os.path.join(tempfile.gettempdir(), "correria-ia-vetores.json")  # os vetores das ferramentas, de uma vez para a outra
    print(f"\n== {which} ==")
    exit_, point_list, total = [], 0, 0
    for q in family.questions():
        if q.get("sem_ia") or (so and q["n"] not in so):
            continue
        tool_def = family.tools(catalog=json.loads(json.dumps(cat)), disabled=q.get("desligados", ()), is_offline=q.get("fora_do_ar", ()),
                                   own=own)
        researches = []
        ag = family.ia.Agent(tool_def, call_fn, lambda *x: None, do_research=lambda t: researches.append(t) or "(teste) R$ 5,40 hoje.", memories=lambda: [])
        hist, attachment, focus = family.build(q, tool_def)
        info, beginning = {}, time.time()
        engine = (direct.Claude(os.environ["ANTHROPIC_API_KEY"], model, log=lambda *x: None,
                               record=lambda kind, m, u, s, error: expense.append(P.cost(m, u))) if which == "claude" else
                 direct.Gemini(os.environ["GEMINI_API_KEY"], model_g, log=lambda *x: None, record=lambda kind, m, u, s, error: expense.append(P.cost(m, u)),
                               direction=direct.SemanticSearch(os.environ["GEMINI_API_KEY"], vectors, log=lambda *x: None,
                                                      record=lambda kind, m, u, s, error: expense.append(P.cost(m, u)))) if which == "gemini" else None)
        try:
            r = ag.answer(hist, {"id": "person.ana", "nome": "Ana"}, a.canal, "CorrerIA", datetime.now(), attachment=attachment,
                             photo="foto JPG" if attachment else "", focus=focus, info=info, engine=engine)
        except (family.ia.AiError, P.ProviderError) as e:
            r = {"resposta": f"ERRO: {e}", "pendente": []}
        calls = [f for f, _ in tool_def.apps.calls] + ["internet_pesquisar"] * bool(researches) + [p["ferramenta"] for p in r.get("pendente") or []]
        n = note(q, calls, r.get("pendente"))
        point_list, total = point_list + n, total + 1
        letters = info.get("letras") or []
        exit_.append({"n": q["n"], "pergunta": q["pergunta"], "esperadas": q["ferramentas"], "chamou": calls, "nota": n,
                      "rodadas": len(letters), "letras": letters, "tokens": [round(x / 4) for x in letters], "ferramentas": info.get("ferramentas"),
                      "todas": info.get("todas"), "motivo": info.get("motivo"), "segundos": round(time.time() - beginning, 1), "resposta": r.get("resposta")})
        x = exit_[-1]
        print(f"{'OK ' if n else 'NÃO'} {q['n']:>2}. {q['pergunta'][:50]:<50} {len(letters)} rodada(s), "
              f"≈ {round(sum(letters) / max(1, len(letters)) / 4)} tokens/rodada, {x['ferramentas']}/{x['todas']} ferramentas; chamou: {', '.join(calls) or '-'}")
    print(f"\nNota ({which}): {point_list} de {total}")
    return {"nota": point_list, "de": total, "usd": round(sum(expense), 6), "perguntas": exit_}


if __name__ == "__main__":
    main()
