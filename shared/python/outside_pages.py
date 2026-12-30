"""As páginas de fora que a tela só abre, da tabela que fica no GitHub (shared/tables/service-addresses.json). O domínio de cada uma fica no código de quem mostra. Vazia: a página saiu do
ar, e a tela tira o botão ou diz onde procurar."""
from shared.live_tables import is_page


def check_pages(data, pages):
    """pages: {nome: domínio}. Todas têm de estar na tabela, cada uma no domínio de sempre ou vazia."""
    for name, domain in pages.items():
        value = data.get(name) if isinstance(data, dict) else None
        if value != "" and not is_page(value, domain):
            raise ValueError(f"a página {name}")
