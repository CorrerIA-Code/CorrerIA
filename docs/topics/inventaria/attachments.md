## <img src="../../../apps/inventaria/docs/icons/paperclip.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Anexos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/anexos.webp" width="260" alt="Os Anexos"></p>

Ligue **Usar anexos** em **Mais › Configurações › Opções › Anexos** (desligado de início). A ficha de um item da casa ou de um bem ganha a seção **Anexos**: a nota fiscal, o certificado de garantia, o manual, a escritura, o IPVA, o seguro. Cabem quantos você quiser, de até 15 MB cada: PDF, JPG, PNG ou WebP. Cada vendido, em **Mais › Vendas**, também tem. Cômodos, consumíveis e categorias, não.

- **Baixar**: o arquivo, com o nome que ele tinha.
- **Ler com a IA** (com **Usar IA**): sugere a **data da compra**, o **valor**, a **loja** e o fim da **garantia**. Você marca o que usar e toca em **Usar os marcados**, com **Desfazer**. A data da compra vira a data do valor. Número de série, IMEI, telefone, CPF, CNPJ, cartão, conta e boleto ficam de fora.
- **Mandar ao Gemini Notebook** (com o CorrerIA conectado a ele): o arquivo vai como está; se tiver o número de série, ele vai junto, e o InventarIA pergunta antes. A linha mostra **Na fila**, **Enviado em 13/12**, **Já estava no Gemini Notebook** ou o erro.
- **Apagar**, com a confirmação: o arquivo sai de vez.

Os anexos de um item apagado ficam com ele nos **Apagados** e saem junto. Eles vão no ZIP do Exportar e no backup. O CSV, os sensores, a Conversa e os outros módulos nunca recebem o conteúdo: o CorrerIA vê só os nomes.

### A nota no e-mail

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/ligar-correria.webp" width="260" alt="O cartão CorrerIA"></p>

Num item sem nota, **Procurar no e-mail** acha a nota no Gmail de quem está na tela.

1. No CorrerIA, ligue o Gmail na **Conta do Google** e ponha a pessoa em **Quem recebe**.
2. No InventarIA, ligue **Usar anexos** e, em **Mais › Configurações › Integrações › CorrerIA**, **A nota no e-mail**.
3. Na ficha do item, em **Anexos**, toque em **Procurar no e-mail**. A procura começa pelo nome e pela marca; troque as palavras se precisar.
4. Toque no e-mail da compra. O PDF vai para os Anexos, e a janela mostra o valor, a data e a loja. Marque o que está certo e toque em **Usar os marcados**.

Os dados saem do XML da nota, quando ele vem no e-mail. Sem o XML, a IA lê o PDF ou o texto. Cada pessoa procura só no próprio e-mail. Nada é gravado no Gmail.
