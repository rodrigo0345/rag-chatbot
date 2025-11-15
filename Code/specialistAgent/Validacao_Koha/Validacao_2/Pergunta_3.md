# Extração de inventário

## Descrição

Muito bom dia,

Espero que se encontrem bem.

Tenho uma questão relativa à extração de um inventário dos exemplares a partir do Koha. Retirando o ficheiro em formato CSV, o mesmo apresenta caracteres alterados, quando existe por exemplo uma vogal com acento, ou um "ç" - existe alguma forma de estes caracteres não serem substituídos quando se faz a transferência do ficheiro?

Obrigada!

## Histórico

**#1 - 2025-01-10 13:48 - Técnico**

Olá Maria,

Consegui abrir o ficheiro CSV corretamente.
Já tem acontecido com alguns clientes o Excel não lidar corretamente com ficheiros CSV exportados do Koha. Tente a seguinte solução, por favor.
https://answers.microsoft.com/en-us/msoffice/forum/all/how-to-open-utf-8-csv-file-in-excel-without-mis/1eb15700-d235-441e-8b99-db10fafff3c

Cumprimentos,
Técnico

## Resposta Chatbot

### Pergunta utilizada 

Tenho uma questão relativa à extração de um inventário dos exemplares a partir do Koha. Retirando o ficheiro em formato CSV, o mesmo apresenta caracteres alterados, quando existe por exemplo uma vogal com acento, ou um "ç" - existe alguma forma de estes caracteres não serem substituídos quando se faz a transferência do ficheiro?

### Resposta 

Olá,

A alteração de caracteres ao exportar um ficheiro em formato CSV é um problema comum de codificação. Para garantir que os caracteres especiais (acentos, ç, etc.) são apresentados corretamente, é necessário configurar o Koha para exportar os dados no formato `UTF-8` e, posteriormente, abrir o ficheiro de forma correta no seu programa de folhas de cálculo (como o Microsoft Excel).

Siga estes dois passos:

### 1. Configurar a preferência de sistema no Koha

Para que as exportações sejam geradas com a codificação correta, ajuste a seguinte preferência de sistema:
*   **Nome da preferência:** `ExportCharset`
*   **Ação:** Defina o valor como **UTF-8**.

Pode encontrar esta opção navegando até:
`Administração > Preferências do sistema > Exportação de dados`

### 2. Importar corretamente o ficheiro CSV no Excel

Evite abrir o ficheiro CSV diretamente com um duplo clique, pois o Excel pode não reconhecer a codificação `UTF-8` automaticamente. Em vez disso, utilize a ferramenta de importação:

1.  Abra uma folha de cálculo em branco no Excel.
2.  Aceda ao separador **"Dados"**.
3.  Clique na opção **"Do Texto/CSV"**.
4.  Selecione o ficheiro CSV que exportou do Koha e clique em **"Importar"**.
5.  Na janela de pré-visualização, localize a opção **"Origem do Ficheiro"** e certifique-se de que está selecionada a opção **"65001: Unicode (UTF-8)"**.
6.  Verifique se o delimitador está correto (normalmente vírgula ou ponto e vírgula).
7.  Clique em **"Carregar"** para concluir a importação.

Ao seguir estes passos, os dados no seu ficheiro de inventário deverão ser apresentados com todos os caracteres corretamente.

Fonte: Google-Gemini

# Notas 

Nao existe nenhuma informação relativa a utf-8 na base de dados

