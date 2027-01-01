"""As cores das pessoas e dos pets da casa. A CronologIA grava no share/cronologia/integracao.json o campo `pessoas`: [{nome, pet, cor}],
cada um com uma das 12 cores da paleta da família; os outros apps leem por aqui e pintam o botão da pessoa.

A pessoa é achada pelo nome inteiro, sem acento nem maiúsculas; senão, pelo primeiro nome, quando só uma da lista o tem. Sem o arquivo,
sem o campo ou sem a pessoa, nenhuma cor."""
from __future__ import annotations

import json
import os

from shared.text import fold

# a paleta da família, na ordem (igual em todos os apps)
COLORS = ("vermelho", "coral", "laranja", "ouro", "verde", "menta", "turquesa", "azul", "indigo", "lilas", "rosa", "grafite")

_read_data = {"arq": None, "mtime": None, "pessoas": []}


def read(file: str) -> list[dict]:
    """As pessoas e os pets da CronologIA, [{nome, pet, cor}] (lido de novo quando o arquivo muda); [] sem o arquivo, de
    outro app ou sem o campo. Só entram os que têm nome e uma cor da paleta."""
    try:
        st = os.stat(file)
    except (OSError, TypeError, ValueError):
        return []
    mt = (st.st_mtime_ns, st.st_size)  # a hora e o tamanho: gravado de novo no mesmo instante, o tamanho quase sempre muda
    if _read_data["arq"] == file and _read_data["mtime"] == mt:
        return [dict(p) for p in _read_data["pessoas"]]
    try:
        with open(file, encoding="utf-8") as f:
            info = json.load(f)
    except (OSError, ValueError):
        info = None
    out = []
    if isinstance(info, dict) and info.get("app") in ("cronologia", "CronologIA") and isinstance(info.get("pessoas"), list):
        for p in info["pessoas"][:300]:
            name = " ".join(p["nome"].split())[:200] if isinstance(p, dict) and isinstance(p.get("nome"), str) else ""
            if name and p.get("cor") in COLORS:
                out.append({"nome": name, "pet": p.get("pet") is True, "cor": p["cor"]})
    _read_data.update(arq=file, mtime=mt, pessoas=out)
    return [dict(p) for p in out]


def color_of(name, people_list: list[dict]) -> str:
    """A cor da pessoa com esse nome: o nome inteiro (sem acento nem maiúsculas) ou, senão, o primeiro nome quando só uma
    pessoa da lista o tem. "" sem ninguém."""
    n = fold(name)
    if not n:
        return ""
    for p in people_list:
        if fold(p.get("nome")) == n:
            return p.get("cor") if p.get("cor") in COLORS else ""
    first = n.split()[0]
    did_find = [p for p in people_list if fold(p.get("nome")).split()[:1] == [first]]
    return did_find[0].get("cor") if len(did_find) == 1 and did_find[0].get("cor") in COLORS else ""


def written(name, people_list: list[dict]) -> dict | None:
    """A pessoa que alguém escreveu ou disse: a do nome inteiro ou do id; senão, a única com esse primeiro nome («Ana Lima» não acha a Ana Souza). None sem
    ninguém; com duas Marias, «Maria» é um ValueError que diz quais. O mesmo do personWritten do people-colors.js."""
    n = fold(name)
    found = [p for p in people_list if n and n in (fold(p.get("nome")), p.get("id"))][:1] or [p for p in people_list if n and fold(p.get("nome")).split()[:1] == [n]]
    if len(found) > 1:
        raise ValueError(f"Há mais de uma pessoa com o nome {' '.join(str(name).split())}: {', '.join(p['nome'] for p in found)}. Diga qual, com o nome inteiro.")
    return found[0] if found else None


def colors_of(names, people_list: list[dict]) -> dict:
    """{nome: cor} de cada nome que tem cor (os sem cor ficam de fora)."""
    out = {}
    for name in names or []:
        c = color_of(name, people_list)
        if c:
            out[str(name)] = c
    return out
