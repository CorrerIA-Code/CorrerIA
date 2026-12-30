"""O que a Anthropic e a OpenAI podem tirar ou trocar de um dia para o outro: as partes de teste e as ferramentas do servidor. Recusado (400), o pedido vai sem a
menos importante e, se ainda não deu, sem todas; o que deu certo vale para aquele modelo até o CorrerIA reiniciar."""
import re

SERVER_TOOLS = re.compile(r"^(?:tool_search|web_search)")


def _without_tools(body):
    """O pedido sem as ferramentas do servidor (a busca na internet e a de ferramentas): todas as da casa vão à vista."""
    tools = [{k: v for k, v in t.items() if k != "defer_loading"} for t in body.get("tools") or [] if not SERVER_TOOLS.match(str(t.get("type") or ""))]
    flat = [f for t in tools for f in (t.get("tools") or [] if t.get("type") == "namespace" else [t])]
    return {**{k: v for k, v in body.items() if k != "tools"}, **({"tools": [{k: v for k, v in f.items() if k != "defer_loading"} for f in flat]} if flat else {})}


def _simpler(who, body, beta, keep_search=False):
    """[(a marca do que saiu, o corpo, o beta)], do pedido inteiro ao mais simples. keep_search: a busca nunca sai."""
    plain = {k: v for k, v in body.items() if k not in ("fallbacks", "reasoning")}
    if who == "claude":
        plain["output_config"] = {k: v for k, v in (body.get("output_config") or {}).items() if k != "effort"}
        if not plain["output_config"]:
            del plain["output_config"]
    out = [("", body, beta), ("esforço", plain, None)]
    if not keep_search and any(SERVER_TOOLS.match(str(t.get("type") or "")) for t in body.get("tools") or []):
        out.append(("ferramentas do servidor", _without_tools(plain), None))
    return out


def send_without_test_parts(who, body, send, beta, refused, known, keep_search=False):
    """Manda o pedido; a parte que a empresa tirou do ar não para a Conversa: vai de novo sem ela. refused(erro): a empresa não aceitou o pedido? known: {(modelo, o que saiu)}."""
    model, steps = body["model"], _simpler(who, body, beta, keep_search)
    first = next((i for i, (mark, _, _) in enumerate(steps) if mark and (model, mark) in known), 0)
    for i, (mark, now, header) in enumerate(steps[first:], first):
        try:
            r = send(now, header)
        except Exception as e:
            if not refused(e) or i == len(steps) - 1:
                raise
            continue
        if mark:
            known.add((model, mark))
        return r
    raise AssertionError  # pragma: no cover (o último passo devolve ou levanta)
