## <img src="../../../apps/inventaria/docs/icons/shield.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Garantia

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/garantia.webp" width="260" alt="O cartão Garantia"></p>

Ligue **Controlar garantia** em **Mais › Configurações › Opções › Garantia** (numa instalação nova, começa desligado). Cada item da casa e cada bem ganha a **Garantia até**: **Sem garantia**, **Em 1 ano**, **Em 2 anos** ou **Outra data**. Desligado, a garantia some, e a data gravada fica.

**Avisar a garantia que vence** (desligado de início): uma mensagem no celular antes de ela acabar, no **Horário** escolhido (10:00 de início), para quem está em **Quem recebe**. As do dia vão numa mensagem só, e a mesma garantia não avisa duas vezes, a não ser que a data mude.

Quem demora para marcar a assistência pode pedir o aviso mais cedo, em **Garantia: quantos dias antes**. O cartão **Garantias vencendo** do Agora usa o mesmo prazo. O gráfico tem o dele: **O gráfico mostra as que acabam nos próximos**.

### Devolver

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/devolver.webp" width="260" alt="Comprei pela internet"></p>

O que foi comprado pela internet ou pelo telefone pode ser devolvido sem motivo, com o dinheiro de volta (Código de Defesa do Consumidor, art. 49). O prazo conta do dia em que chegou, sem esse dia, e a ficha mostra até quando vai.

1. No item, abra **Comprei pela internet** e diga o dia em que chegou.
2. A ficha mostra **Devolver até**, e o Agora ganha o cartão **Dá para devolver**.

- Passado o prazo de devolver, a ficha mostra **Reclamar de defeito até**: o prazo da lei para um produto durável (art. 26). Com a **Garantia até** preenchida, ele conta depois dela, porque a garantia da loja soma com a da lei (art. 50). Se o termo diz que o prazo da lei já está dentro dela, vale a data do termo.
- **Avisar o prazo de devolver** (desligado de início) manda uma mensagem antes de o prazo acabar, no mesmo **Horário** e para as mesmas pessoas do aviso da garantia. **Devolver: quantos dias antes** diz com quanta antecedência.
- Na loja física, a troca de um produto sem defeito depende da regra da loja.
- Os prazos vêm da tabela **Prazos do Código do Consumidor**, que o InventarIA busca todo dia. O dia e a fonte ficam em **Mais › Configurações › Dados › Tabelas**, com o **Atualizar agora**.

### Garantia do cartão

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/garantia-cartao.webp" width="260" alt="O cartão GerencIA"></p>

Alguns cartões de crédito aumentam a garantia do que você compra neles, de graça. O comum é dobrar a do fabricante, até um limite que cada cartão diz. Para valer, a compra é paga com o cartão, e você emite o **bilhete** do seguro no site do cartão, antes do defeito e enquanto a garantia do fabricante vale. As regras mudam com o banco e o cartão: o InventarIA só lembra, quem confirma é o banco.

1. No **GerencIA**, em Benefícios, cadastre a **Garantia estendida** na conta do cartão e escolha até quanto tempo ele dá a mais.
2. Aqui, ligue a **Garantia do cartão**, em **Mais › Configurações › Integrações › GerencIA** (vem desligada; precisa do **Controlar garantia**).
3. No **Editar** do item, preencha a **Garantia até** (a do fabricante) e, em **Comprei no cartão**, escolha o cartão e o dia da compra. Pela **Nota fiscal**, com o gasto nesse cartão, o item já entra com os dois.

A ficha mostra a data que soma as duas garantias. O InventarIA conta quanto tempo o fabricante deu e põe outro tanto, até o limite do cartão. Sem o dia da compra, conta como 1 ano.

- **Sem o bilhete**, vale a do fabricante, e o item fica em **Bilhetes para emitir**, no Agora.
- **Já emiti o bilhete**: a **Garantia até** passa a ser a do cartão em todo lugar. **Desmarcar o bilhete** volta.
- **Bilhete**, **Nota** e **Fatura** (com os **Anexos** ligados): o que falta pede o arquivo e já dá o nome.
- O prazo para **reclamar de defeito** continua contado da garantia do fabricante.
- Pelo CorrerIA: «comprei a cafeteira no Banco Azul» ou «já emiti o bilhete da cafeteira».

### Consertar ou trocar?

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/consertar.webp" width="260" alt="Consertar ou trocar?"></p>

Na ficha de um item da casa ou de um veículo, em **Consertos**. Digite o **Preço do conserto**, e o palpite aparece, com o motivo e o que o InventarIA sabe:

- **Vale usado**: o **Preço de mercado** dos últimos 90 dias ou o valor do item (o de uma unidade).
- **Um novo**: quanto custa um igual, da mesma pesquisa. Sem ele, toque em **Pesquisar o preço de um novo**. Num veículo, o InventarIA compara só com o usado.
- **Idade**, **Garantia**, **Garantia do conserto** e **Já gasto**, a soma dos consertos anotados no ResolvIA.

A ordem do palpite:

1. Na garantia (do item, do cartão ou do último serviço): acione a garantia.
2. O conserto custa o mesmo que um novo ou mais: trocar.
3. Custa mais da metade de um novo: trocar, a não ser que o item tenha menos da metade do tempo que costuma durar.
4. Os consertos já feitos com este passam do preço de um novo: trocar.
5. No resto, consertar.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/quanto-dura.webp" width="260" alt="O cartão Quanto dura cada tipo"></p>

**Quanto dura cada tipo** fica em **Mais › Configurações › Opções**. Cada categoria vem com um número de anos, e você põe o seu: quem cuida bem de um móvel pode contar 20. O **Consertar ou trocar?** usa o número novo na hora. **Voltar ao número de sempre** aparece embaixo do que você mudou. Uma categoria criada por você começa sem número, e aí o **Consertar ou trocar?** olha só os preços. Os números vão no **Exportar** e no backup. Pelo CorrerIA: «os móveis daqui duram 20 anos».

É só uma conta com os preços: o InventarIA não conhece o defeito. Pelo CorrerIA: «vale a pena consertar a lava e seca por R$ 600?».
