"""O que nem todo modelo do Gemini aceita: o nível de raciocínio e o texto do PDF. Se o modelo pensa, quem diz é a lista que o Google manda com a chave (o thinking do
/v1beta/models). O resto se descobre no pedido: recusado, ele vai sem os dois, e o que deu certo vale até o CorrerIA reiniciar (o gemini_generate do provider_apis.py)."""
import re

CHEAPEST = re.compile(r"-lite(?:-|$)")  # os Flash-Lite ficam no nível deles, o mínimo: é o que os faz baratos
FREE_PDF_TEXT = re.compile(r"^gemini-[23](?:[.-]|$)")  # as famílias antigas leem o texto do PDF sem cobrar por ele; pedido, cobram. Uma família nova sempre pede


def thinks(_model):
    """O modelo pensa? O servidor troca esta função pela que olha a lista guardada; sem ela, tenta."""
    return True


def add(model, body, effort):
    """(o corpo com os opcionais, a marca deles): o thinkingLevel escrito (sem ele, cada modelo tem o seu, e os novos gastam o
    máximo) e o texto do PDF (o Helium só vê a imagem das páginas). Sem nenhum dos dois, o corpo como veio e a marca só com o modelo."""
    def is_pdf(part):
        return (part.get("inline_data") or {}).get("mime_type") == "application/pdf"
    new, which = dict(body), []
    if thinks(model) and not CHEAPEST.search(model):
        which.append("esforço")
        new["generationConfig"] = dict(body.get("generationConfig") or {}, thinkingConfig={"thinkingLevel": effort})
    if not FREE_PDF_TEXT.match(model) and any(is_pdf(p) for m in body["contents"] for p in m["parts"]):
        which.append("PDF")
        new["contents"] = [dict(m, parts=[dict(p, documentMetadata={"contentLayers": ["PAGE_IMAGE", "PAGE_TEXT"]}) if is_pdf(p) else p for p in m["parts"]]) for m in body["contents"]]
    return new, (model, *which)
