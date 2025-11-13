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

## Resposta Chabot

### Pergunta utilizada 

Relativamente aos leitores inativos , ao serem eliminados da base o que acontece ao histórico dos empréstimos?

### Resposta 

No Koha, ao eliminar um leitor inativo que possui um histórico de empréstimos, a ação direta de exclusão geralmente não é permitida para preservar a integridade dos dados estatísticos. O procedimento recomendado é a anonimização do registo do leitor.

A ferramenta de "Eliminação/anonimização de leitores em lote", disponível no módulo Ferramentas, permite tornar o histórico de circulação anónimo. Isto significa que o sistema mantém os registos dos empréstimos para fins estatísticos, mas desvincula-os das informações pessoais do leitor.

Este processo envolve os seguintes passos:
*   **Anonimização**: As informações pessoais do leitor (nome, contacto, etc.) são removidas da base de dados.
*   **Preservação do Histórico**: O histórico de empréstimos é associado a um "leitor anónimo" genérico. Esta ação requer a configuração prévia de um leitor anónimo na preferência de sistema `AnonymousPatron`.
*   **Integridade Estatística**: Desta forma, a biblioteca não perde dados sobre a circulação dos exemplares, mantendo a capacidade de gerar relatórios de utilização precisos.

Em resumo, o histórico de empréstimos não é eliminado juntamente com o leitor. Em vez disso, os dados pessoais do leitor são removidos e o histórico é preservado de forma anónima.

Fonte: Google-Gemini