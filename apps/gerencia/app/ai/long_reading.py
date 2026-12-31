"""A leitura que não cabe num pedido só. O texto comprido vai em partes; as páginas fotografadas, algumas de cada vez; e, quando a resposta não cabe
inteira, a IA diz que falta e continua de onde parou. As partes se juntam. A que falha não apaga as outras: o que faltou é dito."""
from ai import prompts

LETTERS, PAGES = 12_000, 6  # o que vai em cada pedido
MOST = 60  # os pedidos de uma leitura: só contra uma IA que diz sem parar que falta
LISTS = ("itens", "lancamentos", "investimentos")


def text_parts(text, size=LETTERS):
    """O texto em pedaços de até size letras, sem partir uma linha (a que passa disso sozinha é partida)."""
    parts = [""]
    for line in str(text or "").splitlines():
        while len(line) > size:
            parts, line = [*parts, line[:size]], line[size:]
        if parts[-1] and len(parts[-1]) + len(line) + 1 > size:
            parts.append("")
        parts[-1] += ("\n" if parts[-1] else "") + line
    return [p for p in parts if p.strip()] or [""]


def pages(files, size=PAGES):
    return [files[k:k + size] for k in range(0, len(files), size)] or [[]]


def _as_lists(data):
    parsed = prompts.extract_json(data)
    if isinstance(parsed, list):
        return {"itens": parsed}, False
    if not isinstance(parsed, dict):
        return {}, False
    if "items" in parsed and "itens" not in parsed:
        parsed["itens"] = parsed["items"]
    return {k: parsed[k] for k in LISTS if isinstance(parsed.get(k), list)}, parsed.get("continua") is True


def _said(it):
    """Um item já lido, como a IA o reconhece na continuação."""
    if not isinstance(it, dict):
        return str(it)[:80]
    return " · ".join(str(it[k])[:80] for k in ("data", "descricao", "nome", "valor") if it.get(k))


def after(got):
    """O que dizer no pedido seguinte: até onde já foi lido."""
    n = sum(len(v) for v in got.values())
    last = [_said(v[-1]) for v in got.values() if v]
    return f"Você já leu os {n} primeiros; o último foi «{'» e «'.join(last)}». Continue do seguinte, sem repetir nenhum."


def read_all(parts, ask):
    """parts: [(arquivos, texto)]; ask(arquivos, texto, o que já foi lido) → a resposta da IA. Devolve (as listas juntas, quantas partes faltaram).
    A primeira que falha levanta o erro dela; depois de alguma lida, o resto que falhar conta como faltou."""
    merged, missing, asked, first = {}, 0, 0, None
    for files, text in parts:
        got, more = {}, True
        while more:
            asked += 1
            if asked > MOST:
                missing += 1
                break
            try:
                lists, more = _as_lists(ask(files, text, after(got) if got else ""))
            except ValueError as e:
                first, missing, more = first or e, missing + 1, False
                continue
            fresh = {k: [x for x in v if x not in got.get(k, [])[-3:]] for k, v in lists.items()}  # a emenda às vezes repete o último
            if more and not any(fresh.values()):
                more, missing = False, missing + 1  # diz que falta e não traz nada novo
            for k, v in fresh.items():
                got[k] = got.get(k, []) + v
        for k, v in got.items():
            merged[k] = merged.get(k, []) + v
    if first and not any(merged.values()):
        raise first
    return merged, missing


def notice(missing):
    """A frase para a tela, quando uma parte não foi lida."""
    return "" if not missing else "A IA não conseguiu ler tudo. Confira o que veio e leia de novo a parte que faltou."
