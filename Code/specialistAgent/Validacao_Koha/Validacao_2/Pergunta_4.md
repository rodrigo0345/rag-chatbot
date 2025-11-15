# Pedido de alteração dos empréstimos cuja data de devolução recai entre os dias 23 e 24 de junho

2025-06-18 18:44 - Maria

## Descrição

Boa tarde,

considerando que a biblioteca está encerrada no dia 23 de junho, venho solicitar o Vosso apoio para transitarem todos os empréstimos

que estão previstos recair entre os dias 21 de junho e 24 de junho, passarem para o dia 26 de junho. É possível?

Se doravante precisarmos de fazer autonomamente esta tarefa, como fazer?

Cordialmente,

Maria

## Histórico

**#1 - 2025-06-20 12:22 - Técnico**

Bom dia Dra. Maria,

Querem alterar para dia 25 ou dia 26?

De notar que o dia 23 ainda não está marcado como fechado no calendário do Koha:
/cgi-bin/koha/tools/holidays.pl
Querem marcar o dia como fechado?

Em relação à alteração dos empréstimos, anteriormente tinha que ser feita diretamente na base de dados.
No entanto a nova versão do Koha traz uma ferramenta que permite alterar em bloco os empréstimos.
Para tal basta ir às Ferramentas e escolher a opção "Extensão de datas de empréstimo em lote" (/cgi-bin/koha/tools/batch_extend_due_dates.pl).
Na primeira secção podem selecionar os empréstimos por categoria, biblioteca, tipo de documento e por período da data de fim de empréstimos.
Na segunda secção definem qual a nova data de fim de empréstimo ou o número de dias que vão ser adicionados à data.
Na terceira secção não devem retirar a seleção na caixa porque assim vão ver os empréstimos afetados e como vai ficar a nova data de fim de
empréstimo.
Posteriormente, continuam com o processo e o Koha vai mostrar os empréstimos afetados. Após confirmarem que está tudo bem, podem clicar no
botão de confirmação e os empréstimos vão ser alterados.

## Resposta Chatbot

### Pergunta utilizada 

considerando que a biblioteca está encerrada no dia 23 de junho, venho solicitar o Vosso apoio para transitarem todos os empréstimos que estão previstos recair entre os dias 21 de junho e 24 de junho, passarem para o dia 26 de junho. É possível? Se doravante precisarmos de fazer autonomamente esta tarefa, como fazer?

### Resposta 
(
Sim, é possível realizar essa alteração. O procedimento pode ser feito de duas formas: uma ação imediata para resolver o problema atual e uma configuração para automatizar o processo no futuro.

### 1. Ação imediata: Alterar em lote as datas de devolução

Para alterar as datas de devolução dos empréstimos já existentes, pode utilizar a ferramenta de alteração em lote. Esta funcionalidade é útil quando a biblioteca precisa de encerrar inesperadamente.

O processo é o seguinte:
1.  Aceda ao módulo **Ferramentas**.
2.  Na secção "Utlizadores e Circulação", clique em **Alterar datas de devolução em lote**.
3.  Utilize os filtros para selecionar os empréstimos que pretende alterar. Pode definir um **intervalo de datas de devolução** (neste caso, de 21 a 24 de junho).
4.  É também possível filtrar por tipo de leitor, tipo de item ou biblioteca.
5.  Defina a **nova data de devolução** (neste caso, 26 de junho).
6.  O sistema irá apresentar uma lista dos empréstimos que serão modificados para sua confirmação.
7.  Após confirmar, clique em **Modificar os empréstimos selecionados** para aplicar as alterações.

### 2. Ação futura: Configurar o calendário para automatizar o processo

Para que, no futuro, o sistema não defina datas de devolução em dias em que a biblioteca está encerrada, deve configurar o calendário e uma preferência de sistema.

**Passo 1: Configurar o Calendário**
É necessário registar no calendário do Koha os dias em que a biblioteca estará encerrada.
*   Aceda ao módulo **Ferramentas** e procure a ferramenta **Calendário**.
*   Selecione a biblioteca pretendida.
*   Clique na data em que a biblioteca estará encerrada (por exemplo, 23 de junho) e preencha a informação para adicionar o evento.

**Passo 2: Configurar a Preferência de Sistema `useDaysMode`**
Esta preferência de sistema define como a data de devolução é calculada em relação aos dias de encerramento da biblioteca.

*   Aceda a **Administração do Koha > Preferências de Sistema Globais**.
*   Procure pela preferência `useDaysMode`.
*   Selecione a opção **"use the calendar to push the due date to the next open day"** (usar o calendário para adiar a data de devolução para o próximo dia útil).

Com esta configuração, se a data de devolução de um empréstimo calhar num dia em que a biblioteca está registada como encerrada no calendário, o sistema adiará automaticamente a data de devolução para o dia útil seguinte.

***
**Fonte:** MU17976.7 - Manual de utilização do Koha.pdf, https://kohacommunity.org/manual/latest/en/epub/circulationpreferences.xhtml, https://kohacommunity.org/manual/latest/en/html/circulationpreferences.html#allowoffl, https://kohacommunity.org/manual/latest/en/epub/tools.xhtml
"""
)

### CHUNKS

Text: carregado isto poderá tornar o processo de empréstimos ao balcão da biblioteca mais ágil e rápido configurações de empréstimo para ter acesso a mais opções de empréstimo existe a opção “configurações de empréstimo” debaixo da caixa de inserção do código de barras figura 40 figura 40  configurações de empréstimo nas configurações do empréstimo é possível definirsobrepor a data final do empréstimo por omissão para o exemplar a ser emprestado esta opção apenas fica disponível caso a preferência de
Source: MU17976.7 - Manual de utilização do Koha.pdf

Text: permite sobrepor as regras gerais de empréstimo a pedido do bibliotecário que está a processar o empréstimo a tabela de empréstimos está localizada na zona de sumário do leitor nesta zona encontrase a tabela de empréstimos com os empréstimos do leitor mostrando também a data de fim de empréstimos aparecendo os empréstimos mais recentes no topo os empréstimos com duração inferior a 1 dia irão incluir a hora na data de término do empréstimo as consultas locais aparecem devidamente identificadas
Source: MU17976.7 - Manual de utilização do Koha.pdf

Text: nas regras de empréstimo de acordo com as seguintes preferências de sistema usedaysmode define o método de cálculo da data de término de empréstimo podendo contar ou não os dias em que a biblioteca está fechada finescalendar  define se o calendário é usado ou não no cálculo das multas antes de adicionar eventos é necessário selecionar a biblioteca à qual deseja efetuar as respetivas alterações de calendário para adicionar novos eventos basta carregar na data do evento e preencher o formulário
Source: MU17976.7 - Manual de utilização do Koha.pdf

Text: library has put december 24th and 25th in as closures on the calendar a book checked out by a patron has a due date of december 25th according to the circulation and fine rules if this preference is set to ‘ignore the calendar’ then the item will remain due on the 25th if the preference is set to ‘use the calendar to push the due date to the next open day’ then the due date will be december 26th if the preference is set to ‘use the calendar to skip all days the library is closed’ then the due
Source: https://kohacommunity.org/manual/latest/en/epub/circulationpreferences.xhtml

Text: skip all days the library is closed’ then the due date will be pushed to the 27th of december to accommodate for the two closed days if the preference is set to ‘use the calendar to push the due date to the next open matching weekday for weekly loan periods or the next open day otherwise’ the item would be due back on january 1st if january 1st was also a closed day then the item would be due back on the next available open day the calendar is defined on a branch by branch basis to learn more
Source: https://kohacommunity.org/manual/latest/en/html/circulationpreferences.html#allowoffl

Text: a library needs to close unexpectedly and cannot accept returns you can filter the selection of checkouts based on patron category item types library or a combination tip if needed you can select multiple options in the dropdown lists by holding the ctrl key while selecting the options version the option to filter by item type is available from koha version 2311 next specify a date range for the current due date of the materials on loan for example you may want to extend the due dates for
Source: https://kohacommunity.org/manual/latest/en/epub/tools.xhtml

### Notas

Resposta mais que completa e apresenta uma maneira de automizar o processo.

