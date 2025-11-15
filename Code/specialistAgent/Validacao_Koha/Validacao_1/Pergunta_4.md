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

Pedido de alteração dos empréstimos cuja data de devolução recai entre os dias 23 e 24 de junho

### Resposta 

Não há informação suficiente para responder completamente a esta pergunta.