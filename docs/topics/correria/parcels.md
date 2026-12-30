## <img src="../../../apps/correria/docs/icons/package.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Rastreio de encomendas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/rastreio.webp" width="260" alt="O Rastreio de encomendas"></p>

Mostra onde está cada compra, pelo código de rastreio dos Correios e de outras transportadoras. A janela **Acompanhar encomenda** diz quais. Não precisa ler e-mails nem ter conta do Google. As consultas são do [PacoteVício](https://pacotevicio.dev), com uma chave sua. O site dele diz quantas consultas o plano grátis dá, e o cartão mostra quantas você já usou no mês.

Para ligar (só quem administra põe a chave):

1. Abra **Mais › Configurações › Integrações › Rastreio de encomendas** e ligue **Acompanhar pelo código**.
2. No site do [PacoteVício](https://pacotevicio.dev), crie a conta, confirme o telefone e escolha o plano. O site mostra qual é grátis.
3. Em **Chaves de API**, crie uma chave e copie.
4. Cole no cartão e toque em **Salvar e testar**. O teste não gasta consulta.

Para acompanhar uma encomenda, abra **Mais › Encomendas**, toque em **Acompanhar encomenda** e cole o código. O nome é opcional: «Tênis da Ana». Pela Conversa: «acompanha a encomenda AA123456785BR, é o tênis da Ana».

- Cada encomenda mostra a situação, a transportadora e a última movimentação. **Histórico** abre todas, com o **Atualizar agora**.
- **Chegou** marca e oferece guardar no InventarIA. O **X** tira da lista, com o **Desfazer**. A que a transportadora entregou vai para **Chegaram** sozinha depois de 3 dias.
- O CorrerIA pergunta sozinho umas 4 vezes por dia, fora do **Não avisar entre** (**Configurações › Opções › Avisos**), e de hora em hora quando a encomenda sai para entrega. Com muitas encomendas, pergunta menos vezes, para as consultas durarem o mês.
- Perto do fim das consultas, ele para e guarda as últimas para o **Atualizar agora**. A tela diz até quando.
- Depois de 30 dias sem notícia, ele para de perguntar por aquela encomenda. Com muitas encomendas, ele pergunta menos vezes por dia por cada uma, para as consultas do mês durarem. O cartão mostra quantas já foram.
- **CPF**: algumas transportadoras só respondem com o CPF de quem recebe. O cartão diz quais. Escreva em **CPF de quem recebe**: ele só vai na consulta das encomendas dessas transportadoras.
- **Avisar no celular**: saiu para entrega, esperando você retirar, tem imposto a pagar, a entrega não deu certo e chegou. Um aviso para cada mudança, nunca de madrugada. O **Quem recebe** é o mesmo das [Encomendas por e-mail](#encomendas-por-e-mail).
- Com as **Encomendas por e-mail** ligadas, a compra que traz um código dos Correios no e-mail passa a ser acompanhada sozinha, e as duas aparecem como uma só.
- **Rastreio fornecido por PacoteVicio.dev** aparece no histórico e embaixo da lista: é o que o plano grátis pede.
- **Falta o CPF**, **Sem notícia da transportadora** ou outro problema: a frase em vermelho diz o que fazer.
- A chave e o CPF ficam só no CorrerIA, fora do Exportar e do backup. Num backup restaurado, a lista volta, e você cola a chave de novo. **Apagar a chave** apaga também o CPF.
