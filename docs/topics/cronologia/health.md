## <img src="../../../apps/cronologia/docs/icons/shield.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Vacinas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/vacinas.webp" width="260" alt="As vacinas"></p>

A lista de vacinas de cada pessoa e de cada pet, com o que falta e as próximas. Começa desligada.

1. Ligue **Mais › Configurações › Opções › Família › Vacinas**.
2. Abra **Mais › Família › Vacinas** e toque na pessoa.
3. Se faltar a data, toque em **Preencher o nascimento**, escolha o **Nascimento** e salve. As vacinas da idade aparecem. A data fica na janela da pessoa, em **Mais › Família**.
4. Marque as que ela já tomou: uma a uma, com **Já tomou todas** ou com **Ler a caderneta com IA**.

- **Confira na caderneta** tem as que já passaram da idade e não estão marcadas. O toque na dose abre **Quando tomou**, com **Hoje**, **Ontem** e **Outra data**, e também **Tomou, sem o dia** e **Não precisa**.
- **Próximas** tem as doses com a data. **Pôr na agenda** abre o compromisso já preenchido, e você escolhe a hora e o lugar.
- **Tomadas** tem as marcadas. O toque troca o dia ou desmarca.
- **Outra vacina** põe na lista uma que não está nela, como a V10 do cachorro ou a de herpes-zóster.
- **Ler a caderneta com IA** precisa da IA ligada. A foto vai para a IA escolhida e não fica guardada. Confira cada dose antes de marcar: a IA pode errar uma data escrita à mão.
- O **Agora** mostra quem tem vacina atrasada ou nas próximas duas semanas. Quem nunca marcou nenhuma dose não aparece ali. A atrasada aparece também no CorrerIA: no **Hoje nos módulos** e nos quadros **Agenda de hoje** e **Atenção agora**. Com a **Visita**, some.
- **Avisar das vacinas no celular** manda um aviso antes de cada dose. Escolha em **Quanto antes** e em **Horário**. Vai para o celular da pessoa ou, sem celular, para o de quem cuida.

As idades e os intervalos são os do [calendário nacional de vacinação](https://www.gov.br/saude/pt-br/vacinacao/publicacoes/instrucao-normativa-que-instrui-o-calendario-nacional-de-vacinacao-2026.pdf), do Ministério da Saúde. Quando ele muda, a tabela nova chega sozinha, uma vez por dia, sem atualizar o CronologIA. Em **Mais › Configurações › Dados › Tabelas**, você vê de quando ela é e busca na hora com **Atualizar agora**. A dose de daqui a mais de 12 anos não aparece. A lista não vale para gestante, povos indígenas, profissional de saúde nem quem tem doença crônica, que têm outras vacinas. A da raiva, para cão e gato, é uma por ano. O posto, o médico ou o veterinário decide a dose e a data.

## <img src="../../../apps/cronologia/docs/icons/thermometer.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Peso, pressão e febre

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/medidas.webp" width="260" alt="As medidas"></p>

As medidas de cada pessoa e de cada pet, com o gráfico. Começa desligado, em **Mais › Configurações › Opções › Família**.

- **Anotar medida**, no cartão do **Agora**: a pessoa, a medida (**Peso**, **Pressão** ou **Temperatura**), o número, o dia e a hora. Na pressão, 12 e 8 valem 120 e 80.
- Um toque na pessoa, no **Agora** ou em **Mais › Família**, abre as medidas dela: a última, o gráfico e a lista. O **Período** vai de 30 dias a **Tudo**, e o **Outro** aceita quantos dias, semanas, meses ou anos você quiser. Um toque numa linha da lista muda ou apaga a medida.
- A linha tracejada no gráfico é o dia em que um remédio começou. Só aparece o começo que o CronologIA viu.
- **Levar para o médico** monta o PDF com os remédios e as medidas do período.
- O CronologIA mostra os números e não diz se estão bons ou ruins. Quem avalia é o médico ou o veterinário.
- O cartão do **Agora** mostra as medidas dos últimos 60 dias. Na Tela cheia, ele não aparece.

### As medidas que chegam sozinhas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/sensores-medidas.webp" width="260" alt="Os sensores de uma pessoa"></p>

Com **Trazer do celular ou da balança**, embaixo de **Peso, pressão e febre**, a medida entra sem ninguém digitar. Você escolhe qual sensor da casa vale para cada pessoa e pet:

1. Toque no nome da pessoa. Se o CronologIA achar os sensores no celular dela, toque em **Usar as sugestões**.
2. Para escolher outro, toque em **Escolher** ou **Mudar**. A lista mostra o nome e o valor de agora de cada sensor que serve. **Nenhum** tira.

A pressão só entra com a máxima e a mínima. Se um sensor sair do Home Assistant, a linha da pessoa pede para escolher de novo.

O celular ainda não aparece na lista? Ligue os sensores nele:

1. No celular de cada pessoa, no app Home Assistant, abra **Configurações > Aplicativo complementar**.
2. No Android, abra **Gerenciar sensores**. No iPhone, abra **Sensores > Apple Health**.
3. Ligue o peso, as duas pressões e a temperatura do corpo, e deixe o app ler os dados do Saúde.

**Sem o Home Assistant**, quem manda é o aplicativo CorrerIA, no Android 14 ou mais novo: no celular, abra **A sua conta › Este celular › Escolher o que os módulos usam** e ligue **Peso, pressão e febre**. A primeira medida pode levar até 1 hora. Depois, escolha os sensores aqui do mesmo jeito.

O sensor manda só a última medida, então as de antes não vêm. O iPhone e a balança não dizem de que dia é a medida: a primeira que chega não entra na lista. As que vieram de um sensor têm o ícone do celular. A lista dos sensores do celular está na [documentação do aplicativo](https://companion.home-assistant.io/docs/core/sensors/).

## <img src="../../../apps/cronologia/docs/icons/moon.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;A noite

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/noite.webp" width="260" alt="Os sensores do sono"></p>

O **Agora** mostra quanto cada pessoa dormiu e de que horas a que horas, pelo relógio, pela pulseira ou pelo celular ligado ao Home Assistant. O toque abre a ficha com o que o aparelho mediu: o sono profundo, leve e REM, o tempo acordado, os batimentos em repouso, a oxigenação e a respiração. Só a noite que acabou hoje aparece.

1. No Home Assistant, configure o que mede o sono: a integração do relógio ou da pulseira (como a **Google Health**) ou, no celular, os sensores do sono do app Home Assistant.
2. Aqui, ligue **Mais › Configurações › Integrações › Sono › A noite no Agora** (vem desligado).
3. Toque no nome da pessoa e em **Usar as sugestões**, ou escolha o sensor de cada campo. Basta o **Quanto dormiu**, ou as duas horas. Quem fica sem nenhum sensor não aparece no cartão.

O sono de cada pessoa só aparece no CronologIA: não vai para a IA, para o CorrerIA nem para os outros módulos.

## <img src="../../../apps/cronologia/docs/icons/file.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Documentos que vencem

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/documentos.webp" width="260" alt="Os documentos"></p>

A validade dos documentos de cada pessoa e de cada pet. Começa desligado.

1. Ligue **Mais › Configurações › Opções › Família › Documentos que vencem**.
2. Abra **Mais › Família › Documentos que vencem**, toque na pessoa e em **Novo documento**.
3. Escolha o documento e a data em **Vence em**. Para ir mais depressa até o ano, toque no mês e depois no ano.

- O visto, o seguro e o **Outro** têm um nome, como «Seguro do carro». O CronologIA não pede o número de nenhum documento.
- **Não vence** serve para a identidade de quem não precisa renovar.
- **Anexos** guarda a foto ou o PDF, até 6 arquivos por documento. Eles ficam no CronologIA e nos backups dele. Não vão para a IA, para o Gemini Notebook nem para os outros módulos.
- O **Agora** mostra o que venceu ou vence em até 30 dias. A Tela cheia não tem esse cartão. O que já venceu aparece também no CorrerIA: no **Hoje nos módulos** e nos quadros **Agenda de hoje** e **Atenção agora**. Com a **Visita**, some.
- **Avisar dos documentos no celular** manda um aviso antes de cada documento vencer. Em **Quanto antes**, marque um ou mais, como **6 meses** para o passaporte e **No dia**; em **Horário**, a hora. Vai para o celular da pessoa ou, sem celular, para o de quem cuida.
- **Nas Férias**: com um voo marcado, o cartão mostra em vermelho o passaporte ou o visto que vence antes do voo ou da volta. Alguns países pedem mais meses de validade: confira a regra do país.
- Ao apagar um documento, as fotos dele saem um dia depois. Até lá, o **Desfazer** traz tudo de volta.

O passaporte não se prorroga: pede-se um novo, segundo a [Polícia Federal](https://www.gov.br/pf/pt-br/assuntos/passaporte/ajuda/duvidas_/caderneta/caderneta-validade-do-passaporte). O prazo da habilitação é com o Detran do seu estado.
