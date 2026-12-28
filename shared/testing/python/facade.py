"""Os testes falam com o servidor por um nome só (`S.salvar`, `S.AGORA = …`), mesmo com o código em vários módulos.

`facade.install(server, "data.store services.titles …")` faz o módulo server achar cada nome no módulo onde ele mora (data/store.py, services/titles.py…). Trocar um nome troca nele
e em todo módulo que o importou, e o mock.patch.object funciona igual. Só os testes usam: no app, cada módulo chama o outro pelo nome."""
import glob
import importlib
import os
import sys
import types


class Facade(types.ModuleType):
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        for m in self.__dict__["_facade_modules"]:
            if name in m.__dict__:
                return m.__dict__[name]
        raise AttributeError(f"nenhum módulo do servidor tem «{name}»")

    def __setattr__(self, name, value):
        homes = [m for m in self.__dict__["_facade_modules"] if name in m.__dict__] or self.__dict__["_facade_homes"].get(name) or [self]
        for m in homes:
            m.__dict__[name] = value

    def __delattr__(self, name):
        homes = [m for m in self.__dict__["_facade_modules"] if name in m.__dict__]
        if not homes:
            raise AttributeError(name)
        self.__dict__["_facade_homes"][name] = homes  # o mock.patch apaga e põe de volta: volta para o mesmo lugar
        for m in homes:
            del m.__dict__[name]


def install(server, modules):
    server.__dict__["_facade_modules"] = [server, *(importlib.import_module(m) for m in modules.split())]
    server.__dict__["_facade_homes"] = {}
    server.__class__ = Facade
    return server


def forget(modules):
    """Tira o servidor da memória: o próximo import carrega tudo do zero, com a pasta de dados nova."""
    for name in ["server", *modules.split()]:
        sys.modules.pop(name, None)
        folder, _, leaf = name.rpartition(".")
        if folder in sys.modules:  # o «from data import store» acharia o módulo velho pendurado na pasta
            sys.modules[folder].__dict__.pop(leaf, None)


def source(app, *folders):
    """O código do servidor inteiro num texto só (sem as cópias de shared/), para os testes que conferem o que está escrito nele."""
    out = []
    for path in sorted(glob.glob(os.path.join(app, *folders, "**", "*.py"), recursive=True)):
        if os.sep + "shared" + os.sep not in path:
            with open(path, encoding="utf-8") as f:
                out.append(f.read())
    return "\n\n\n".join(out)
