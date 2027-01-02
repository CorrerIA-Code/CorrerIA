"""As frases no site próprio, sem o Home Assistant: o que o servidor diz do disco, da IA e de onde fica a casa, sem citar o que ali não existe."""

SAID = (  # a frase de dentro do Home Assistant, e a do site; a mais comprida primeiro
    ("Não achei a localização da Casa no Home Assistant. Confira em Configurações › Sistema › Geral.", "Não achei onde fica a casa. Confira em Administrar o site, em Casa."),
    ("O Home Assistant não disse onde fica a casa. Confira em Configurações › Áreas, etiquetas e zonas › Zonas.", "Não achei onde fica a casa. Confira em Administrar o site, em Casa."),
    ("O Home Assistant não tem nenhuma IA. Adicione uma IA, como o Google Gemini ou o OpenAI, em Configurações › Dispositivos e serviços. Depois, escolha a IA em Mais › Configurações › Integrações.",
     "Nenhuma IA ligada. No CorrerIA, abra Mais › Configurações › Integrações, cole a chave de uma IA e ligue Dividir com os outros módulos."),
    ("O EconomIA não tem permissão para usar o Home Assistant. Reinstale o EconomIA em Configurações › Aplicativos do Home Assistant.", "O site recusou o pedido do EconomIA. Reinicie o site e tente de novo."),
    ("O EconomIA não tem acesso ao Home Assistant. Reinstale o EconomIA em Configurações › Aplicativos do Home Assistant.", "O EconomIA não consegue falar com o site. Reinicie o site e tente de novo."),
    ("O EconomIA não consegue gravar na pasta do Home Assistant onde ficam os backups. Confira se há espaço livre e reinicie o EconomIA em Configurações › Aplicativos do Home Assistant.",
     "O EconomIA não consegue gravar na pasta dos backups. Confira se há espaço livre no computador do site."),
    (" e reinicie o EconomIA em Configurações › Aplicativos do Home Assistant.", " no computador do site."),
    ("A IA escolhida no Home Assistant não lê imagens.", "A IA escolhida não lê imagens."),
    ("Nenhuma tarefa de IA no Home Assistant.", "Nenhuma IA ligada."),
    ("Usando a IA preferida do Home Assistant.", "Usando a IA que estiver ligada no CorrerIA."),
    ("Essa IA não existe mais no Home Assistant.", "Essa IA não está mais ligada."),
    ("A lista do Home Assistant não respondeu.", "A lista de tarefas não respondeu."),
    ("espaço livre no Home Assistant", "espaço livre no computador do site"),
    ("O Home Assistant não respondeu.", "O site não respondeu."),
    ("O Home Assistant recusou o pedido.", "O site recusou o pedido."),
)


def is_site(headers):
    """O site diz o endereço da tela de outro jeito: o do Home Assistant é sempre /api/hassio_ingress/…"""
    path = (headers.get("X-Ingress-Path") if headers else "") or ""
    return bool(path) and not path.startswith("/api/hassio_ingress")


def said(request, text):
    """O said do pedido (shared/http_app.py): a resposta com as frases do site, quando é dele que a pessoa abriu."""
    if "Home Assistant" not in text or not is_site(request.headers):
        return text
    for there, here in SAID:
        text = text.replace(there, here)
    return text
