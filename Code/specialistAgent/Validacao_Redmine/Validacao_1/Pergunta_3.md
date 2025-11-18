# Pergunta

Como posso criar fluxos de trabalho (workflows) diferentes para cada tipo de tarefa ou função de utilizador?

## Resposta Chat-GPT

Para criar fluxos de trabalho (workflows) diferentes no Redmine, faça o seguinte:

Acesse Administração > Fluxos de trabalho.

Escolha o tipo de tarefa (tracker) e o perfil/função de utilizador.

Defina quais transições de estado cada função pode executar (ex.: "Novo" → "Em andamento").

Salve as alterações.

Assim, cada função e tipo de tarefa pode ter um fluxo de estados próprio.


## ------------------- Resposta Chatbot -----------------------

No Redmine, a criação de fluxos de trabalho (workflows) distintos é controlada pela combinação de **Funções (Roles)** e **Tipos de Tarefa (Trackers)**. Esta funcionalidade permite definir que transições de estado são permitidas e que campos são acessíveis para cada perfil de utilizador num determinado tipo de tarefa.

Para configurar fluxos de trabalho diferentes, siga estes passos:

1.  **Aceda à área de Administração:** No menu superior, clique em "Administração" e de seguida em "Fluxo de trabalho".
2.  **Selecione a Função e o Tipo de Tarefa:**
    *   No topo da página, irá encontrar dois menus de seleção: "Função" e "Tipo de tarefa".
    *   Escolha a combinação para a qual deseja definir um fluxo de trabalho específico (por exemplo, a função "Desenvolvedor" e o tipo de tarefa "Defeito").
    *   Clique em "Editar" para aceder à matriz de configuração.
3.  **Configure as Transições de Estado:**
    *   Será apresentada uma matriz onde as linhas representam o estado atual de uma tarefa e as colunas os novos estados possíveis.
    *   Marque as caixas de seleção para permitir a transição de um estado para outro. Por exemplo, pode definir que um "Desenvolvedor" só pode alterar o estado de "Novo" para "Em andamento".
4.  **Defina as Permissões dos Campos (Opcional):**
    *   Na mesma página de configuração do fluxo de trabalho, existe um separador chamado "Permissões dos campos".
    *   Nesta secção, pode definir para cada campo (padrão ou personalizado) se este será "Só de leitura" ou "Obrigatório" para a combinação de função e tipo de tarefa selecionada.

Em resumo, para ter um fluxo de trabalho distinto para um tipo de trabalho diferente (ex: "Bug" vs. "Funcionalidade"), deve criar Tipos de Tarefa (Trackers) diferentes. Para diferenciar as permissões e transições para utilizadores diferentes (ex: "Gestor" vs. "Desenvolvedor"), deve atribuir-lhes Funções (Roles) distintas e configurar o fluxo para cada uma.

Fonte: Google-Gemini
