"""A marca da casa (o lugar e o CEP), gravada junto do que depende dela: com outra marca, o guardado é da casa antiga, e não vale."""
import contextlib
import os
import re
import threading
import time

from data import config, documents, files as data_files
import settings
from shared import safe_files
from stores import map as map_mod, names

MARK = "casa"
# O que uma busca trouxe para esta casa. Ficam de fora o que a pessoa escreveu (a lista, as lojas postas à mão, os descontos, os clubes, o que pagou), o histórico de preços
# e o que já confere por conta própria de onde é: os combustíveis (a cidade e o lugar), as rotas (o resumo do lugar) e o endereço de cada CEP
OF_ONE_HOME = frozenset(os.path.join(settings.DATA, f) for f in (
    "ofertas.json", "lojas_mapa.json", "mercados_regiao.json", "locais.json", "lojas_site.json", "fontes_preco.json", "sites_ia.json", "marcas.json",
    "comparacoes.json", "similares.json", "parecidos.json", "procurados.json", "folhetos.json", "baixou.json"))
MOVED_KM = 0.2  # o pino da casa arrastado por uns metros não é uma mudança
PLACE_SECONDS = 60  # o sensor e a tela perguntam a toda hora
_place_read = {"em": None, "lugar": None}
_marked = {"casa": None}
_mark_lock = threading.Lock()


class Kept(dict):
    """O que foi lido, com a marca com que estava guardado: gravado depois de a casa mudar, continua a ser da antiga."""
    home = None


def home_place():
    """[lat, lon] da casa, da última vez em que se soube; None se ninguém disse ainda."""
    at = _place_read["em"]
    if map_mod.TEST_HOME or at is None or time.monotonic() - at > PLACE_SECONDS:
        _place_read["em"] = time.monotonic()
        with contextlib.suppress(Exception):
            _place_read["lugar"] = [round(x, 4) for x in map_mod.home()]
    return _place_read["lugar"]


def _home_cep():
    return _digits(config.home_cep())


def _digits(cep):
    return re.sub(r"\D", "", str(cep or ""))


def mark_of(cfg=None):
    """{cep, lugar} da casa, só com o que se sabe. cfg: a configuração com que a busca começou; sem ela, a de agora."""
    cep = _digits((cfg or {}).get("cep")) or _home_cep()
    place = home_place()
    return {**({"cep": cep} if cep else {}), **({"lugar": place} if place else {})}


def same_spot(a, b):
    """Os dois lugares são a mesma casa? Sem saber um deles, são."""
    try:
        return not a or not b or names.km_between(*a, *b) <= MOVED_KM
    except (TypeError, ValueError):
        return False


def same_home(a, b):
    """As duas marcas são da mesma casa? O que falta numa delas não diz que não; sem marca, é a casa de agora."""
    a, b = (x if isinstance(x, dict) else {} for x in (a, b))
    return (not a.get("cep") or not b.get("cep") or a["cep"] == b["cep"]) and same_spot(a.get("lugar"), b.get("lugar"))


def depends_on_home(path):
    return path in OF_ONE_HOME


def if_of_this_home(datum, default_value=None):
    """O guardado, sem a marca, ou o default_value quando ele é de outra casa."""
    mark, now = datum.get(MARK), mark_of()
    if mark and not same_home(mark, now):
        return default_value
    kept = Kept((k, v) for k, v in datum.items() if k != MARK)
    kept.home = mark or now
    return kept


def with_mark(datum):
    """O que vai ser gravado, com a marca: a que veio nele, a de quando foi lido ou a da casa de agora."""
    now, was = mark_of(), datum.get(MARK) or getattr(datum, "home", None)
    mark = {**now, **was} if was and same_home(was, now) else was or now
    return {**datum, MARK: mark} if mark else dict(datum)


def mark_what_is_kept():
    """O que foi gravado antes de haver marca vale como sendo da casa de agora. Roda ao ligar e antes de o CEP mudar; com tudo marcado, não lê nada."""
    with _mark_lock:
        now = mark_of()
        if not now or _marked["casa"] == now:
            return
        for path in sorted(OF_ONE_HOME):
            with documents.DATABASE.lock if documents._doc(path) else safe_files.lock(path):  # o que uma busca grava agora não se perde no meio
                datum = data_files.read_as_is(path)
                mark = datum.get(MARK) if isinstance(datum, dict) else None
                if datum and isinstance(datum, dict) and (not mark or same_home(mark, now) and len(mark) < len(now)):
                    data_files.write_as_is(path, with_mark(datum))
        _marked["casa"] = now


def before_writing(cfg):
    """Antes de gravar uma configuração com outro CEP, o que está guardado fica marcado com o de agora."""
    if _home_cep() and _digits(cfg.get("cep")) != _home_cep():
        mark_what_is_kept()


def came_from_backup():
    """Os dados restaurados entram sem a marca: são da casa da configuração que veio com eles."""
    _marked["casa"] = None
