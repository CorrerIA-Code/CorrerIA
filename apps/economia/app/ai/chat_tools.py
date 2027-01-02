"""A Conversa daqui com as ferramentas do CorrerIA: ela lê com as mesmas, quando a pergunta pede, e sugere as mesmas mudanças, que só acontecem com o toque
da pessoa."""
import re

from assistant import run, schema
from data import config
from integrations import correria_economia as correria
from services import person_view
import settings
from shared.text_sizes import NAME

ROUNDS, PER_ROUND = 2, 4  # quantas vezes a Conversa consulta numa resposta, e quantas ferramentas de cada vez
# O que ela não consulta: a lista, o Roteiro e a Reposição já vão junto; o manual tem o seu lugar na pergunta; o CEP da casa não sai daqui
OWN = {"lista", "roteiro", "reposicao", "como_usar", "cep"}
# O que já tem o botão dela, com o Desfazer da tela, ou pede um arquivo
WITH_BUTTON = {"por_na_lista", "tirar_da_lista", "buscar_agora", "ler_arquivo"}


def _first_sentence(t, size):
    t = " ".join(str(t or "").split())
    m = re.match(r"(.+?[.:;])(?:\s|$)", t)
    return (m[1] if m and len(m[1]) <= size else t[:size]).rstrip(".:; ")


def _reads():
    return [f for f in correria.enabled_tools(config.load_config()) if not f["grava"] and f["nome"] not in OWN]


def _writes(also_with_button=False):
    return [f for f in correria.enabled_tools(config.load_config()) if f["grava"] and (also_with_button or f["nome"] not in WITH_BUTTON)]


def button(name, given, says):
    """Uma mudança sugerida: {tipo: "ferramenta", ferramenta, entrada, texto, detalhe}. O detalhe é o que vai ser feito, de verdade."""
    title = next((f["titulo"] for f in _writes(True) if f["nome"] == name), name)
    detail = f"{title}: " + "; ".join(f'{k.replace("_", " ")} {_spoken(v)}' for k, v in given.items())
    return {"tipo": "ferramenta", "ferramenta": name, "entrada": given, "texto": says or title, "detalhe": detail.rstrip(": ")[:400]}


def _line(f):
    fields = f["entrada"].get("properties") or {}
    needed = set(f["entrada"].get("required") or [])
    return f'- {f["nome"]}: {_first_sentence(f["descricao"], 180)}.' + (
        " Entrada: " + "; ".join(f'{k}{"" if k in needed else " (opcional)"}: {_first_sentence(v.get("description") or v.get("type"), 110)}' for k, v in fields.items()) + "." if fields else "")


def block():
    """O que a pergunta à IA diz das ferramentas."""
    return ("Se a pergunta pede um dado que não está aqui, não invente nem diga que não sabe: consulte. Responda só {\"consultar\": [{\"ferramenta\": \"nome\", "
            "\"entrada\": {…}}]}" + f", com até {PER_ROUND}, e a resposta delas volta para você responder. As que leem:\n" + "\n".join(map(_line, _reads()))
            + "\n\nO que a pessoa pedir para mudar e não tem ação acima vai em \"mudancas\": [{\"ferramenta\": \"nome\", \"entrada\": {…}, \"frase\": \"o que o botão diz, como "
            "«Café: 2 unidades»\"}]. Só o que ela pediu, com os valores que ela disse. As que mudam:\n" + "\n".join(map(_line, _writes())))


def _clean(x, allowed):
    name = str(x.get("ferramenta") or "").strip().removeprefix("economia_") if isinstance(x, dict) else ""
    given = x.get("entrada") if name in allowed and isinstance(x.get("entrada"), dict) else {}
    return {"ferramenta": name, "entrada": {k: v for k, v in given.items() if isinstance(k, str)}} if name in allowed else None


def asked(answer):
    """As ferramentas que a IA quer consultar."""
    names = {f["nome"] for f in _reads()}
    return [c for c in (_clean(x, names) for x in answer.get("consultar") or [] if isinstance(answer.get("consultar"), list)) if c][:PER_ROUND]


def read(requests):
    """O que as ferramentas respondem, para a pergunta seguinte à IA."""
    out = []
    for r in requests:
        try:
            said = run.use_tool(r["ferramenta"], r["entrada"], "Conversa")
        except schema.ToolError as e:
            said = f"Não deu: {e}"
        out.append(f'[{r["ferramenta"]}]\n{said}')
    return "\n\n".join(out)


def _spoken(v):
    if isinstance(v, bool):
        return "sim" if v else "não"
    return ", ".join(map(_spoken, v)) if isinstance(v, list) else str(v)


def changes(answer):
    """As mudanças sugeridas, como botões."""
    names, out = {f["nome"] for f in _writes()}, []
    for x in answer.get("mudancas") if isinstance(answer.get("mudancas"), list) else []:
        c = _clean(x, names)
        if c and c not in [{k: o[k] for k in c} for o in out]:
            out.append(button(c["ferramenta"], c["entrada"], " ".join(str(x.get("frase") or "").split())[:NAME]))
    return out


def do(action, who=""):
    """O toque da pessoa: a mudança sugerida, pela mesma função do CorrerIA. {texto, config}."""
    c = _clean(action, {f["nome"] for f in _writes(True)})
    if not c:
        raise settings.SearchError("Esta mudança não existe mais. Peça de novo na Conversa.")
    try:
        return {"texto": run.use_tool(c["ferramenta"], c["entrada"], "Conversa"), "config": person_view.hidden(config.load_config(), who)}
    except schema.ToolError as e:
        raise settings.SearchError(str(e)) from None

