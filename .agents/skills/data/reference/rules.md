# Dados e segredos

As regras de sempre. Onde guardar uma coisa nova e como provar: o `SKILL.md`.

- Exemplos, testes e capturas sempre inventados (Ana, Beto, itens e valores fictícios): nunca dados de verdade.
- Tokens, chaves e senhas só em `/data`, com permissão 600; nunca voltam para a tela (só o fim, ••••1234) nem vão ao GitHub.
- **Dados**, nesta ordem: Exportar › Backup na pasta share (quantos a casa escolher) › Tabelas › Apagados › Importar › Versões anteriores (cópias
  automáticas, também antes de importar, restaurar ou começar do zero) › Onde ficam os dados › Começar do zero. Restaurar,
  importar e começar do zero pedem confirmação. Como fica na tela: **A aba Dados**, no `settings.md` da skill `ui-standards`.
- O que um app guarda para outros (a Memória da IA, o `integracao.json`) fica fora do Exportar e do Começar do zero.
- **A proteção do app** (`apparmor.txt`, ao lado do `config.yaml`): o Home Assistant só deixa o app abrir as pastas e rodar
  os programas que estão nesse arquivo. Pasta nova, arquivo de outro app na pasta share, programa novo ou conexão de outro
  tipo entra nele na mesma versão. Um arquivo errado impede o app de abrir: a publicação (`release.yml`) liga a imagem com ele
  e reprova o que ele barrar. Aqui, sem o Home Assistant, nada é barrado: o teste local não vê isso.
- **O banco**: os dados da casa ficam num arquivo SQLite por app (`/data/<app>.db`), em documentos, lidos e gravados só pelo
  `shared/python/database.py` ou pelo `shared/node/database.js`; as visões `v_…` abrem os dados no Excel e no Power BI, pelo **Baixar
  banco**. As chaves, as senhas e as sessões ficam fora do banco. Dado novo, campo novo, visão: o `SKILL.md`.
- **O que vem de fora tem limite**: o corpo do pedido, o que um ZIP, um gzip ou um PDF vira ao abrir,
  e o tempo. Um endereço escrito por alguém só abre pela função que barra a rede de casa, também nos redirecionamentos. Quem
  decide o que cada pessoa pode é o servidor. A skill `security` tem a lista.
- **O arquivo dos dados estragado**: um arquivo que existe e não abre nunca é trocado por um
  vazio. O app guarda uma cópia dele ao lado, com outro nome, volta sozinho à versão anterior mais nova que abre e avisa no
  alto do Agora (no CorrerIA, onde a casa vê primeiro), no cartão **Os dados não abriram**: «O arquivo dos dados estragou.
  Voltei à versão de 22/12/2026, 22:10. O que mudou depois dela se perdeu.», com **Ver versões** e **Entendi**. Sem nenhuma
  versão que abra, nada é gravado por cima até alguém restaurar, importar ou começar do zero; o cartão diz isso, com o
  **Ver backups**, e o Criar backup, o Exportar e o PDF do Relatório ficam desligados.
- **A mesma mudança vale uma vez só**: a conexão pode cair depois de o app gravar e antes de a
  resposta chegar, e a pessoa toca em Salvar de novo; dois aparelhos podem confirmar a mesma coisa. Nos dois casos o app
  reconhece o que já foi feito e não repete. O que o outro aparelho mudou fica, e o que ele apagou não volta. Quando não dá
  para juntar, a janela mostra os valores de agora e diz «Os dados mudaram em outro aparelho. Confira e tente de novo.»
