"""Uma função que só é procurada na hora da chamada. Serve para montar um objeto com funções de módulos que ainda estão carregando (eles se importam em
círculo) e para o teste que troca a função depois."""
import sys


def after(module, name):
    """modulo: o módulo, ou o nome dele (__name__, para uma função que vem mais abaixo no mesmo arquivo)."""
    def call_fn(*args, **options):
        return getattr(sys.modules[module] if isinstance(module, str) else module, name)(*args, **options)
    return call_fn
