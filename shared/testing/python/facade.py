"""Os testes falam com o servidor por um nome só (`S.salvar`, `S.AGORA = …`), mesmo com o código em vários módulos.

`facade.install(server, "data.store services.titles …")` faz o módulo server achar cada nome no módulo onde ele mora (data/store.py, services/titles.py…). Trocar um nome troca nele
e em todo módulo que o importou, e o mock.patch.object funciona igual. Só os testes usam: no app, cada módulo chama o outro pelo nome."""
import glob
import importlib
import os
import sys
import types


class Facade(types.ModuleType):
    """Um nome igual pode ser outra coisa em outro módulo (o datetime é a classe num e o módulo no outro): vale o do primeiro que o tem, e a troca vai só
    para os que têm esse mesmo objeto. Só a função text() de um passa na frente do módulo do servidor que outro importou «as text»."""

    def __getattribute__(self, name):
        value = super().__getattribute__(name)
        # o server.py importou o services/at_home.py: quem pede S.at_home quer a função at_home() que mora nele (o time.time() do Python, não)
        if isinstance(value, types.ModuleType) and value in self.__dict__["_facade_modules"]:
            return value.__dict__.get(name, value)
        return value

    def _homes(self, name):
        modules = self.__dict__["_facade_modules"]
        found = [m for m in modules if name in m.__dict__]
        own = os.path.dirname(os.path.abspath(getattr(modules[0], "__file__", "") or "."))
        if found and os.path.abspath(str(getattr(found[0].__dict__[name], "__file__", "") or os.sep)).startswith(own):  # um módulo do próprio app (import state): a coisa state() passa na frente
            found = [m for m in found if not isinstance(m.__dict__[name], types.ModuleType)] or found
        return [m for m in found if m.__dict__[name] is found[0].__dict__[name]]

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        homes = [] if name in self.__dict__["_facade_gone"] else self._homes(name)
        if not homes:
            raise AttributeError(f"nenhum módulo do servidor tem «{name}»")
        return homes[0].__dict__[name]

    def __setattr__(self, name, value):
        for m in self.__dict__["_facade_gone"].pop(name, None) or self._homes(name) or [self]:
            m.__dict__[name] = value

    def __delattr__(self, name):
        homes = self._homes(name)
        if not homes:
            raise AttributeError(name)
        self.__dict__["_facade_gone"][name] = homes  # o mock.patch apaga e põe de volta: volta para o mesmo lugar
        for m in homes:
            del m.__dict__[name]


def install(server, modules):
    server.__dict__["_facade_modules"] = [server, *(importlib.import_module(m) for m in modules.split())]
    server.__dict__["_facade_gone"] = {}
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
