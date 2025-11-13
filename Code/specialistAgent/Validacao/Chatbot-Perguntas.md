
## Descrição

Bom dia,
pretendemos importar registos bibliográficos e o fornecedor questiona formato pretendido.
Agradecia confirmação da opção compatível com o nosso sistema.
Obrigada,

## Histórico

**#1 - 2024-12-02 11:15 - Técnico**

Bom dia,

O Koha suporta ficheiros ISO (MARC) ou ficheiros em MARCXML.
A codificação por norma é UTF-8.

# Helpdesk | Koha@Cliente - Support #

# Como ver todas as notícias já publicadas no catálogo

2025-01-10 10:18 - Maria

## Descrição

Bom dia,

É possível ver todas as notícias publicadas no catálogo (as expiradas)? Obrigada.

## Histórico

**#1 - 2025-01-10 13:32 - Técnico**

Boa tarde,

Sim, é possível.
Acedendo à página das notícias (/cgi-bin/koha/tools/koha-news.pl) e clicando do lado esquerdo em "Mostrar expiradas"



# Helpdesk | Koha@Cliente - Support #

# Extração de inventário

2025-01-10 12:00 - Maria

## Descrição

Muito bom dia,

Espero que se encontrem bem.

Tenho uma questão relativa à extração de um inventário dos exemplares a partir do Koha. Retirando o ficheiro em formato CSV, o

mesmo apresenta caracteres alterados, quando existe por exemplo uma vogal com acento, ou um "ç" - existe alguma forma de

estes caracteres não serem substituídos quando se faz a transferência do ficheiro?

Obrigada!

## Histórico

**#1 - 2025-01-10 13:48 - Técnico**

Olá Maria,

Consegui abrir o ficheiro CSV corretamente.
Já tem acontecido com alguns clientes o Excel não lidar corretamente com ficheiros CSV exportados do Koha. Tente a seguinte solução, por favor.
https://answers.microsoft.com/en-us/msoffice/forum/all/how-to-open-utf-8-csv-file-in-excel-without-mis/1eb15700-d235-441e-8b99-db10fafff3c

Cumprimentos,
Técnico




# Helpdesk | Koha@Client - Support #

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





# Helpdesk | Koha@Client - Support #

# Pergunta

2025-07-03 16:30 - Maria

## Descrição

Eng.º,

Relativamente aos leitores inativos , ao serem eliminados da base o que acontece ao histórico dos empréstimos?

## Histórico

**#1 - 2025-07-03 16:37 - Técnico**

Dra. Maria,
O histórico de empréstimos continua com a informação do empréstimo menos o nome do leitor. Essa coluna ficará em branco.
Os relatórios, dependendo do tipo de ligações entre a tabela de empréstimos e a tabela de leitores podem ser afetados. No entanto, o registo do
empréstimo persiste na base de dados.
Cumprimentos,
Técnico
