"""O passo a passo das issues em que uma pessoa confere: as tabelas que nenhum robô lê (o BY_HAND do update.py), a página oficial que mudou e a versão nova de uma API.
Diz o que abrir, onde olhar, quanto está na tabela hoje e o que fazer depois, para ninguém precisar conhecer a tabela nem o código. Um endereço só entra aqui depois de aberto ou achado numa busca: nunca de cabeça."""
import re

META = "https://developers.facebook.com/documentation/business-messaging/whatsapp"
EDIT, SEE = "https://github.com/CorrerIA-Code/.github/edit/main/tables/{}.json", "https://github.com/CorrerIA-Code/.github/blob/main/tables/{}.json"
PROJECT = "https://github.com/CorrerIA-Code/CorrerIA"
NO_ACCOUNT = "Não precisa entrar com uma conta."

# {tabela: (o nome dela em português, [(o título do passo, [o que fazer, em ordem], [(o que comparar, onde fica na tabela)], lista)])}
# lista: (o caminho, o campo do nome, o campo do endereço) de cada coisa que vira um item para marcar; sem os campos, é {código: frase}; None sem uma
STEPS = {
    "whatsapp-price": ("o preço do WhatsApp", [
        ("O preço de uma resposta no Brasil",
         [f"Abra [a página de preços da Meta]({META}/pricing). {NO_ACCOUNT}",
          "Procure nela por «rate card»: são as planilhas de preço, uma por moeda. Baixe a que está em dólar (USD).",
          "Ache a linha **Brazil** e a coluna **Service** (serviço). É o preço de uma resposta. Marketing, utility e authentication não contam: o CorrerIA só responde."],
         [("Preço de uma resposta, em dólar", "dolar_por_resposta")], None),
        ("As respostas grátis",
         ["Na mesma página, procure por «free»: ela diz quantas mensagens de serviço por mês não são cobradas, em cada número."],
         [("Respostas grátis por mês", "gratis_por_mes")], None)]),
    "api-versions": ("as versões da Meta e da Alexa", [
        ("A versão da Meta",
         [f"Abra [a lista de versões da Meta](https://developers.facebook.com/docs/graph-api/changelog/versions). {NO_ACCOUNT}",
          "Ache a linha da nossa versão e veja até quando ela vale (a coluna **Available until**). «TBD» quer dizer que ainda não há um dia.",
          "Só troque a versão se a nossa tiver um dia para acabar. Antes de trocar, teste o WhatsApp com a nova."],
         [("A nossa versão", "meta_graph")], None),
        ("O caminho dos alarmes da Alexa",
         ["Abra [o código do alexapy](https://gitlab.com/keatontaylor/alexapy/-/blob/dev/alexapy/alexaapi.py), o projeto que fala com a Alexa.",
          "Procure por `alerts/alarms`. O número entre barras antes dele é a versão: em `/v1/alerts/alarms`, é v1."],
         [("A nossa versão", "alexa_alarms")], None)]),
    "service-errors": ("as frases de erro do WhatsApp, da Shopee e do AliExpress", [
        ("Os códigos do WhatsApp",
         [f"Abra [a lista de códigos da Meta]({META}/support/error-codes/). {NO_ACCOUNT}",
          "Procure cada código da nossa lista e veja se ele ainda quer dizer a mesma coisa.",
          "Veja se há um código novo que uma casa encontraria, como um de pagamento ou de limite."],
         [], ("whatsapp", "", "")),
        ("Os códigos da Shopee",
         ["Só se você tem a conta de afiliado: abra a documentação da API dentro dela e procure cada código da nossa lista. Sem a conta, pule este passo."], [], ("shopee", "", "")),
        ("Os códigos do AliExpress", ["O mesmo, na conta de afiliado do AliExpress. Sem ela, pule este passo."], [], ("aliexpress", "", ""))]),
    "service-limits": ("os limites de uso dos serviços", [
        ("Os limites do WhatsApp",
         [f"Abra [a página das mensagens com botões]({META.replace('documentation/business-messaging/whatsapp', 'docs/whatsapp/cloud-api')}/messages/interactive-reply-buttons-messages/). {NO_ACCOUNT}",
          "Procure por «Maximum»: o texto com botões, quantos botões e o tamanho do título de cada um."],
         [("Letras de um texto com botões", "whatsapp.letras_com_botoes"), ("Botões por mensagem", "whatsapp.botoes"), ("Letras de um botão", "whatsapp.letras_do_botao")], None),
        ("O limite do Mercado Livre",
         ["Abra [a página do erro 429](https://developers.mercadolivre.com.br/pt-br/rate-limit-erro-429).",
          "Veja se ela passou a dizer quantas consultas por minuto valem para qualquer aplicação. Até hoje, não dizia: por isso ele não está na tabela."],
         [], None),
        ("A Alexa e o Xbox",
         ["A Amazon e a Microsoft não publicam estes números: são os que funcionam. Só mude se algo começou a falhar."],
         [("Letras de uma resposta da Alexa", "alexa.letras")], None)]),
    "starting-models": ("o modelo de IA indicado para começar", [
        ("A nota e o preço de cada modelo",
         ["Abra [a tabela de notas do Artificial Analysis](https://artificialanalysis.ai/leaderboards/models): ela põe todos os modelos lado a lado. Olhe a nota (**Intelligence Index**) no esforço médio (**medium**).",
          "O modelo sem nota (**N/A**) fica fora da disputa: ele não foi medido na versão atual do índice, e uma nota de outra versão não se compara.",
          f"Veja o preço de cada um na [nossa tabela de preços]({SEE.format('ai-prices')}), que o robô mantém em dia.",
          "Em cada empresa, tire da disputa quem tem menos da metade da nota do melhor. Entre os que ficam, o indicado é o de melhor nota pelo preço. Na dúvida entre dois, fica o padrão."],
         [("O padrão de cada empresa", "padrao"), ("Os indicados, com o dia em que cada um entra", "indicados")], None)]),
    "home-limits": ("os limites do ar e da terra dos vasos", [
        ("O ar",
         ["Abra [a tabela do índice dos Estados Unidos](https://www.epa.gov/system/files/documents/2024-02/pm-naaqs-air-quality-index-fact-sheet.pdf) e [a explicação das faixas](https://www.airnow.gov/aqi/aqi-basics).",
          "Compare até quanto vai cada faixa. O gás carbônico e a terra dos vasos são números de uso comum, sem uma página oficial."],
         [("Poeira fina boa, até", "pm25_bom"), ("Poeira fina média, até", "pm25_medio"), ("As faixas do ar da rua", "ar_da_rua")], None)]),
    "bank-notices": ("as frases dos avisos dos bancos", [
        ("Os avisos do seu celular",
         ["Veja, no celular, um aviso recente de compra de cada banco que você usa.", "No GerencIA, confira se ele achou essa compra.",
          "Se não achou, escreva aqui a frase do aviso, trocando o nome, a loja e o valor por inventados. **Nunca cole um aviso de verdade: esta página é pública.**"],
         [], None)]),
    "peak-hours": ("a hora mais cara da luz em cada distribuidora", [
        ("O painel da ANEEL",
         ["Abra [a página de tarifas da ANEEL](https://www.gov.br/aneel/pt-br/centrais-de-conteudos/relatorios-e-indicadores/tarifas-e-informacoes-economico-financeiras) e, nela, o painel «Postos tarifários das distribuidoras».",
          f"Compare a hora em que começa a **ponta** de cada distribuidora com a [nossa tabela]({SEE.format('peak-hours')}). Comece pela sua."],
         [("Horas de ponta por dia, em todas", "horas_da_ponta")], None)]),
    "service-addresses": ("os endereços dos serviços de fora", [
        ("Os serviços que os módulos usam",
         ["O robô já abre estes endereços e avisa quando um para de responder. Falta ver o que ele não vê: um serviço que anunciou que vai fechar, mudar de endereço ou passar a cobrar.",
          f"Passe os olhos pela [nossa lista]({SEE.format('service-addresses')}) e procure na internet o nome dos que você usa mais."],
         [], None)]),
    "robot-walls": ("como se reconhece uma página que barra robôs", [
        ("A página da Cloudflare",
         ["Abra [a explicação da Cloudflare](https://developers.cloudflare.com/cloudflare-challenges/challenge-types/challenge-pages/detect-response/).",
          "Veja se o cabeçalho que ela manda conferir ainda é o mesmo da nossa tabela."],
         [("Os cabeçalhos", "cabecalhos")], None)]),
    "ai-errors": ("as frases com que uma IA recusa um pedido", [
        ("As listas de erros das empresas",
         ["Abra [a do Gemini](https://ai.google.dev/gemini-api/docs/troubleshooting) e [a do Claude](https://platform.claude.com/docs/en/api/errors).",
          "Veja se há um código novo de crédito que acabou, de limite de uso, de pedido grande demais ou de IA fora do ar."],
         [("Os nossos códigos", "codigos")], None)]),
    "parcel-phrases": ("as frases dos e-mails de encomenda", [
        ("Os seus e-mails",
         ["Veja um e-mail recente de cada loja em que você compra: pedido feito, enviado, saiu para entrega e entregue.", "No CorrerIA, confira se a encomenda mudou de situação em cada um.",
          "Se não mudou, escreva aqui só a frase do e-mail. **Nunca cole o e-mail inteiro: esta página é pública.**"],
         [], None)]),
    "suggested-names": ("os nomes dos programas de milhas e dos clubes de loja", [
        ("Os nomes",
         ["Procure cada um no site da empresa e veja se ainda existe com esse nome.", "Veja também se falta um programa conhecido."],
         [("Os programas de milhas", "milhas"), ("Os níveis de conta e de cartão", "niveis")], ("clubes", "nome", "")) ]),
    "produce-season": ("a fruta e a verdura da época", [
        ("São Paulo, mês a mês",
         ["Abra [as notícias da Secretaria Municipal da Saúde de São Paulo](https://prefeitura.sp.gov.br/web/saude) e procure por «safra de janeiro», «safra de fevereiro» e assim por diante: cada mês tem uma matéria das frutas e outra dos legumes e das verduras.",
          "Em cada mês, compare a lista dela com a da tabela. O que some de três meses seguidos passa a dizer «Fora da época»."],
         [("Os meses de São Paulo", "estados.SP.meses")], None),
        ("Os outros estados",
         ["Veja se a Ceasa ou a secretaria de outro estado publica a mesma lista, mês a mês. A [Conab](https://www.gov.br/conab) diz o site de cada Ceasa.",
          "Ponha o estado só com os doze meses e a fonte dele. O estado que não está na tabela fica sem aviso."], [], None)]),
    "food-storage": ("quanto dura o que estraga", [
        ("O prazo de cada tipo",
         ["Abra [o FoodKeeper](https://www.foodsafety.gov/keep-food-safe/foodkeeper-app), do governo dos Estados Unidos, e procure cada tipo.",
          "Compare o maior prazo: na geladeira ou no armário e, no que se abre, depois de aberto. O tipo sem número não tem fonte: deixe vazio."],
         [("Os tipos", "tipos")], None)]),
    "dog-food": ("quanto come um cachorro", [
        ("A conta da ração",
         ["Abra [as diretrizes da FEDIAF](https://europeanpetfood.org/self-regulation/nutritional-guidelines/) e baixe o PDF mais novo. Procure por «daily energy requirements».",
          "Compare as kcal do cachorro de atividade moderada, de 1 a 3 horas por dia, e a energia de cada grama de ração seca."],
         [("Kcal por quilo elevado a 0,75", "kcal"), ("Kcal em cada grama de ração", "densidade")], None)]),
    "streamings": ("os streamings do Brasil", [
        ("Os que existem", ["Veja se algum fechou, mudou de nome ou se juntou a outro, e se falta um conhecido."], [], ("servicos", "nome", "")),
        ("A página do histórico de cada um", ["Abra cada uma, com a sua conta, nos que você assina. Ela tem de mostrar o que já foi visto."], [], ("historicos", "nome", "site"))]),
    "video-sites": ("os sites de vídeo e as redes sociais", [
        ("A lista", ["Veja se algum fechou ou mudou de endereço, e se falta um conhecido."], [("Os sites", "sites")], None)]),
    "calendar-services": ("os calendários do Home Assistant", [
        ("As integrações",
         ["Abra [a lista de calendários do Home Assistant](https://www.home-assistant.io/integrations/#calendar).", "Veja se entrou uma integração nova que uma casa do Brasil usaria, e se a nossa lista tem alguma que saiu."],
         [("Os que reconhecemos", "calendarios"), ("As videochamadas", "videochamadas")], None)]),
    "invoice-programs": ("o que cada estado devolve a quem pede o CPF na nota", [
        ("Cada programa", ["Abra a página de cada um. Ela tem de ter uma notícia, um sorteio ou um crédito deste ano.", "Veja se o que volta continua igual: parte do imposto, desconto no IPVA ou sorteio.",
                           "O programa acabou? Tire a linha do estado. Sobrou um estado? É o que não tem programa, ou o que ninguém conseguiu conferir: veja se um deles começou um."],
         [], ("programas", "nome", "pagina"))]),
    "stores": ("as lojas da internet", [
        ("Cada loja", ["Abra cada uma e veja se ela ainda existe com esse nome e esse endereço."], [], ("lojas", "nome", "site"))]),
    "subscriptions": ("as páginas de preço das assinaturas", [
        ("Vídeo, música e jogos", ["Abra cada uma. Ela tem de mostrar os planos e os preços do Brasil."], [], ("promocoes", "nome", "url")),
        ("As que têm um plano anual", ["Abra cada uma. Ela tem de mostrar o preço por mês e o por ano."], [], ("precos", "nome", "url"))]),
}


def at(data, path):
    """O valor desse caminho; None se a tabela não o tem mais: uma issue com um buraco ainda serve, e um erro aqui pararia o robô inteiro."""
    for key in path.split("."):
        data = data.get(key) if isinstance(data, dict) else None
    return data


def shown(value):
    """O valor da tabela, do jeito que uma pessoa lê."""
    if value is None:
        return "não está mais na tabela"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        whole, _, rest = f"{value:,}".partition(".")
        return whole.replace(",", ".") + ("," + rest if rest else "")
    if isinstance(value, dict):
        if set(value) == {"desde", "modelo"}:
            return f"{value['modelo']} (desde {show_day(value['desde'])})"
        return "; ".join(f"{k}: {shown(v)}" for k, v in value.items())
    if isinstance(value, list):
        return ", ".join(shown(v[0] if isinstance(v, list) else v) for v in value)
    return str(value)


def show_day(day):
    return "/".join(reversed(day.split("-")))


def numbered(title, lines):
    """Um passo: o título e o que fazer, em ordem."""
    return f"### {title}\n" + "\n".join(f"{k}. {line}" for k, line in enumerate(lines, 1))


def changed_page(title, url, tables):
    """O passo a passo de uma página vigiada que mudou, para vir depois do quadro com o que saiu e o que entrou. tables: {tabela: o conteúdo dela}; vazio quando quem lê a
    página é o próprio módulo, e aí o título diz o arquivo dele."""
    look = numbered("1. Veja se isso muda algo nas casas", [
        "No quadro acima, a linha com `-` saiu da página, e a linha com `+` entrou.",
        f"Abra [a página oficial]({url}), ache esse trecho e leia o que está em volta: o quadro só traz a parte que o robô vigia.",
        "Mudou um valor, um prazo, um nome ou uma regra? Siga para o passo 2. Mudou só o jeito de escrever? Vá para **No fim**."])
    return "\n\n".join([look, *(_change_tables(title, tables) if tables else _change_code(title))])


def _change_tables(title, tables):
    compare = [f"Abra [a tabela `{t}`]({SEE.format(t)}), conferida pela última vez em {show_day(x['updated'])}. O `about`, no começo dela, diz o que é cada valor." for t, x in tables.items()]
    named = [(path, value) for x in tables.values() for path in re.findall(r"`([\w.]+)`", title) if (value := at(x["data"], path)) is not None]
    files = [f"shared/tables/{t}.json" for t in tables]
    edit = " ou ".join(f"[abra a tabela `{t}` para editar]({EDIT.format(t)})" for t in tables)
    return [
        numbered("2. Compare com a nossa tabela", [*compare, "Ache o valor que a página mudou."])
        + ("\n\n| O nome na tabela | Hoje |\n|---|---|\n" + "\n".join(f"| `{path}` | {shown(value).replace('|', '/')} |" for path, value in named) if named else ""),
        numbered("3. Teste a troca", [
            f"No [repositório CorrerIA]({PROJECT}), troque o valor em {' ou '.join(f"`{file}`" for file in files)} e ponha o dia de hoje em `updated`.",
            "Rode `python3 tools/build.py` e `python3 tools/test.py shared`.",
            f"Rode `python3 tools/sync_shared.py --apps {' '.join(files)}`: ele diz os módulos que a usam. Para cada um, rode `python3 tools/test.py <módulo>`. Um teste que falhou só por esperar o valor de antes muda junto."]),
        "### No fim\n- **Nada muda nas casas:** não mexa na tabela. Escreva aqui por quê e feche esta issue: a mesma mudança não avisa de novo.\n"
        f"- **Mudou um valor, e os testes passaram:** {edit}, faça a mesma troca, sem mexer nas aspas nem nas vírgulas, e ponha o dia de hoje na linha `updated`, no formato `AAAA-MM-DD`. Toque em **Commit changes**. "
        "As casas recebem em até um dia; para ver antes, abra o módulo em **Mais › Configurações › Dados › Tabelas** e toque em **Atualizar agora**. Publique também a troca do repositório CorrerIA (o caminho está em `.agents/skills/release/SKILL.md`) e feche esta issue.\n"
        "- **Mudou algo que a tabela não tem:** o código precisa aprender primeiro. Escreva aqui o que é e deixe esta issue aberta até lá.\n"
        "- **Sem mexer no arquivo:** escreva aqui o que você viu e peça à IA para testar e atualizar a tabela.\n"
        "- **A página não abriu ou não diz:** escreva isso aqui e não troque nada."]


def _change_code(title):
    file = re.search(r"`((?:apps|shared)/[\w./-]+)`", title)[1]
    apps = [file.split("/")[1]] if file.startswith("apps/") else [name.lower() for name in re.findall(r"\b[A-Z]\w+IA\b", title)]
    return [
        numbered("2. Compare com o nosso código", [
            f"Nenhuma tabela guarda isto: quem lê é o módulo. Abra [o arquivo dele]({PROJECT}/blob/main/{file}), o `{file}`.",
            "Procure nele as palavras que saíram da página (`-`): se ele ainda as usa, é ali que muda. Só entrou coisa nova (`+`)? Veja se ela avisa de um fim ou de uma troca."]),
        numbered("3. Teste a mudança", [
            f"No [repositório CorrerIA]({PROJECT}), corrija o arquivo e ponha um teste com a forma nova.",
            "Rode " + " e ".join(f"`python3 tools/test.py {app}`" for app in apps) + ". Esses testes usam um serviço de mentira.",
            "Abra o módulo no computador (o comando está no `AGENTS.md` da pasta dele, em `apps/`) e use, com a sua chave, a parte que fala com o serviço."]),
        "### No fim\n- **Nada muda nas casas:** escreva aqui por quê e feche esta issue: a mesma mudança não avisa de novo.\n"
        "- **O código mudou:** as casas só recebem numa versão nova do módulo. O caminho está em `.agents/skills/release/SKILL.md`. Publicada, feche esta issue.\n"
        "- **Sem mexer no código:** escreva aqui o que você viu e peça à IA para testar e corrigir.\n"
        "- **A página não abriu ou não diz:** escreva isso aqui e não troque nada."]


def new_version(name, service, ours, newest, where, table):
    """O passo a passo de uma versão nova da API de um serviço. service: o nome dele na tabela; where: a página de onde o robô tirou a versão."""
    return "\n\n".join([
        numbered("1. Veja o que a nova muda", [
            f"Abra [a página em que o robô viu a {newest}]({where}) e procure por `{newest}`.",
            f"Ela não conta o que mudou? Procure na internet por «{name} API {newest} changelog» ou «migration», e fique com a página da própria empresa ou do projeto.",
            f"Veja três coisas: o que saiu, o que mudou de nome e se a nossa, a {ours}, tem um dia para acabar.",
            f"A {ours} não tem um dia para acabar, e a {newest} não traz nada que faça falta? Dá para esperar: vá para **No fim**."]),
        numbered("2. Teste antes de trocar", [
            f"No [repositório CorrerIA]({PROJECT}), rode `git grep -lw {service} -- apps site/app/lib`: a pasta depois de `apps/` é o módulo que usa o serviço, e `site/` é o CorrerIA sem o Home Assistant, com os testes no `site/README.md`.",
            f"Em `shared/tables/{table}.json`, na linha `{service}`, troque `{ours}` por `{newest}`, e ponha o dia de hoje em `updated`.",
            f"Rode `python3 tools/build.py`, `python3 tools/test.py shared` e, para cada módulo da lista, `python3 tools/test.py <módulo>`. Esses testes usam um serviço de mentira: mostram que o módulo aceita o número, não que o serviço responde. Um deles falhou porque o serviço de mentira só atende a {ours}? Troque o número ali também.",
            "Abra o módulo no computador (o comando está no `AGENTS.md` da pasta dele, em `apps/`), ligue-o ao serviço de verdade e use a parte que depende dele. Tem de aparecer o mesmo que com a versão de hoje."]),
        f"### No fim\n- **A {newest} funcionou:** [abra a tabela para editar]({EDIT.format(table)}), faça a mesma troca na linha `{service}`, sem mexer nas aspas nem nas vírgulas, e ponha o dia de hoje na linha `updated`, no formato `AAAA-MM-DD`. Toque em **Commit changes**. "
        "As casas recebem em até um dia. Publique também a troca do repositório CorrerIA (o caminho está em `.agents/skills/release/SKILL.md`) e feche esta issue.\n"
        "- **A resposta mudou de forma:** não troque o número, porque as casas com o módulo de hoje parariam de ler o serviço. O código aprende a nova primeiro, com uma linha nova na tabela, e a de hoje fica. Escreva aqui o que mudou e deixe esta issue aberta até lá.\n"
        "- **Vai esperar:** feche esta issue: esta versão não avisa de novo.\n"
        "- **Sem mexer no arquivo:** escreva aqui o que você viu e peça à IA para testar e trocar a versão.\n"
        "- **A página não abriu ou não diz:** escreva isso aqui e não troque nada."])


def issue(table, content, when, why):
    """(o título, o texto) da issue: cada passo com o endereço, o que olhar e o valor de hoje, e o que fazer se mudou e se não mudou."""
    name, steps = STEPS[table]
    data, updated, parts = content["data"], content["updated"], []
    for n, (title, todo, compare, listed) in enumerate(steps, 1):
        part = f"### {n}. {title}\n" + "\n".join(f"{k}. {line}" for k, line in enumerate(todo, 1))
        if compare:
            part += "\n\n| O que comparar | Na nossa tabela, hoje | O nome na tabela |\n|---|---|---|\n" + "\n".join(
                f"| {label} | {shown(at(data, path)).replace('|', '/')} | `{path}` |" for label, path in compare)
        if listed:
            path, field, address = listed
            rows = at(data, path) or []
            part += "\n\n" + "\n".join([f"- [ ] `{code}`: {phrase}" for code, phrase in rows.items()] if isinstance(rows, dict) else
                                       [f"- [ ] [{x[field]}]({x[address]})" if address else f"- [ ] {x[field]}" for x in rows if x.get(field)])
        parts.append(part)
    last = (f"### No fim\n- **Nada mudou:** [abra a tabela para editar]({EDIT.format(table)}), na linha `updated` troque `{updated}` pelo dia de hoje, no mesmo formato, e toque em **Commit changes**. Depois, feche esta issue.\n"
            "- **Mudou:** no mesmo arquivo, troque também o valor ao lado do nome da última coluna, sem mexer nas aspas nem nas vírgulas. As casas recebem em até um dia.\n"
            "- **Sem mexer no arquivo:** escreva aqui o que você viu e peça à IA para atualizar a tabela.\n"
            "- **A página não abriu ou não diz:** escreva isso aqui e não troque a data.")
    return f"Conferir {name}: {when}", f"Conferida pela última vez em {show_day(updated)}. {why}\n\n" + "\n\n".join([*parts, last])
