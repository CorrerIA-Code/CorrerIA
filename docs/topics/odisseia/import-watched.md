### Importar o que já vi

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/docs/importar-vistos.webp" width="260" alt="Importar o que já vi"></p>

Em **Configurações › Dados**: o que você já viu nos streamings, com o dia. Precisa da chave do TMDB e do **Guardar o que foi concluído** ligado.

- **Netflix**: em [netflix.com/settings/viewed](https://www.netflix.com/settings/viewed), no perfil certo, toque em **Baixar tudo**. É um arquivo por perfil.
- **Prime Video**: na hora, com o [exportador da comunidade](https://github.com/caret-collective/watch-history-exporter-for-amazon-prime-video) (CSV ou JSON), que não é da Amazon. Ou pedindo à Amazon, em **Conta > Dados e privacidade > Solicitar meus dados**: o .zip chega em 1 a 3 dias. Dá também para copiar a página do [Histórico de exibição](https://www.primevideo.com/settings/watch-history) e colar na janela.
- **Outro**: uma planilha CSV ou uma lista colada, um título por linha, com o dia ou sem ele. Numa série, escreva o episódio assim: «Vale Cinza T1E5».
- **Disney+, HBO Max, Globoplay e Apple TV** não têm um arquivo para baixar:
  1. No computador, abra o site no Chrome ou no Edge, no seu perfil. Na janela do OdisseIA, toque em **Copiar o programa**.
  2. No site, abra F12 › **Console**, cole e aperte Enter. Se o navegador não deixar colar, ele diz o que escrever antes.
  3. Abra as séries e os filmes que já viu: os que o site marca como vistos entram sozinhos, com o dia quando o site diz. Os só começados vêm sem marca.
  4. O que não entrar, traga com **Escolher uma fileira da página** e um toque na capa: os títulos da mesma fileira entram juntos. Desmarque o que não viu.
  5. **Baixar a lista** dá a planilha, para o **Escolher arquivo**. Recarregou a página? Cole de novo: a lista continua de onde parou, até você tocar em **Fechar**.

  Não entrou nada? **Baixar o relato** guarda só os nomes dos campos que o site usa, sem nenhum título, para ajustar o programa. Ele só lê o que o site mostra: não vê a senha, não faz pedidos e não manda nada para fora. Cole só o que copiou daqui: nesse lugar do navegador, um programa de outra pessoa pode mexer na sua conta.

Depois de escolher o arquivo:

- **As colunas**: o OdisseIA reconhece o título, o dia, o episódio e o perfil, em português ou em inglês. Numa planilha com outros nomes, a janela pergunta qual coluna é qual. Com a **IA** ligada, ela sugere antes: vê só o nome das colunas e poucas linhas.
- **De quem é o histórico** (com o **Marcar quem vê** ligado): as pessoas marcadas entram em Quem. Um perfil dividido pode ter mais de uma.
- **A conferência**: **Certos** já vêm marcados, **Dúvidas** pedem que você escolha o título, e **Não achei** mostra os nomes que o TMDB não tem. Nada entra na lista antes do **Importar**.
- **O que entra**: o filme, como Visto, no dia em que foi visto. A série com todos os episódios, como Vista; pela metade, em Continuar vendo, no episódio em que parou. Sem o dia, o título fica sem a data.
- **O que já está na lista** ganha só o dia, quem viu ou o episódio mais à frente. Nada volta para trás. O filme posto em Quero ver depois daquele dia continua lá, e o que é também de outra pessoa não muda.
- **Desfazer** tira tudo o que a última importação pôs. O que a casa mudou depois fica como está.
- O arquivo não fica guardado. Só os nomes dos títulos vão ao TMDB, para a procura. A lista vai até 3.000 títulos.
