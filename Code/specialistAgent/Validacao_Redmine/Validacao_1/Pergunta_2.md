# Pergunta

Como faço para configurar notificações por e-mail no Redmine para receber alertas de atualização das tarefas?

## Resposta Chat-GPT

## 1. Configurar o envio de e-mail (SMTP)
1. Acesse **Administração → Configurações**.
2. Abra a aba **Notificações por e-mail**.
3. Preencha os campos de servidor SMTP conforme seu provedor.
4. Clique em **Enviar e-mail de teste**.
5. Salve as configurações.

## 2. Ajustar preferências do usuário
1. Clique no seu nome (canto superior direito).
2. Selecione **Minha conta**.
3. Vá até **Notificações**.
4. Escolha o tipo de eventos que deseja receber.
5. Salve as alterações.

## 3. Garantir que as tarefas geram alertas
- Verifique se você está:
  - designado à tarefa,  
  - autor da tarefa,  
  - ou adicionado como **observador**.

## 4. Verificações básicas
- Confirme que o SMTP está ativo.
- Certifique-se de que o e-mail da sua conta está correto.
- Confira se as permissões do projeto permitem notificações.

## ------------------- Resposta Chatbot -----------------------

Para configurar as notificações por e-mail no Redmine e receber alertas sobre atualizações de tarefas, deve seguir os passos de configuração a nível de utilizador, assumindo que as notificações já estão ativadas a nível do sistema por um administrador.

### Passos para Configuração Pessoal de Notificações

Pode personalizar as suas preferências de notificação para controlar que tipo de atualizações geram um e-mail.

1.  **Aceder às configurações da conta:**
    *   Clique em "A minha conta" na barra de menu superior para aceder ao seu perfil de utilizador.

2.  **Configurar as preferências de notificação:**
    *   Na sua página de perfil, localize a secção de "Notificações por e-mail". [cite: https://www.redmine.org/projects/redmine/wiki/Redmineaccounts]
    *   Selecione a opção que melhor se adapta às suas necessidades. Uma configuração comum é "**Apenas para objetos que sou seguidor ou estou envolvido**". [cite: https://www.redmine.org/projects/redmine/wiki/Redmineaccounts, https://www.redmine.org/issues/7451, https://www.redmine.org/issues/29911] Esta opção garante que receberá notificações sobre tarefas que lhe foram atribuídas, que criou ou que decidiu seguir manualmente ("watch").

3.  **Selecionar os eventos a notificar:**
    *   Logo abaixo, encontrará uma lista de ações que podem despoletar notificações. Para ser alertado sobre atualizações de tarefas, marque as caixas correspondentes, como:
        *   Tarefa actualizada
        *   Nota adicionada
        *   Estado da tarefa actualizado
        *   Prioridade da tarefa actualizada [cite: https://www.redmine.org/issues/7451, https://www.redmine.org/issues/16362]

4.  **Guardar as alterações:**
    *   Após selecionar as suas preferências, clique no botão para guardar as alterações.

### Pré-requisito: Configuração do Servidor de E-mail

É importante notar que para que as notificações funcionem, o administrador do sistema Redmine deve primeiro configurar o servidor de e-mail (SMTP) no ficheiro de configuração da aplicação (`configuration.yml`). [cite: https://www.redmine.org/issues/31717, https://www.redmine.org/issues/12302, https://www.redmine.org/issues/19048] Se esta configuração não estiver ativa, as notificações por e-mail estarão desativadas para todos os utilizadores. [cite: https://www.redmine.org/issues/31717, https://www.redmine.org/issues/12302]

***
*Fontes:*
- *https://www.redmine.org/issues/12302*
- *https://www.redmine.org/issues/16362*
- *https://www.redmine.org/issues/19048*
- *https://www.redmine.org/issues/29911*
- *https://www.redmine.org/issues/31717*
- *https://www.redmine.org/issues/7451*
- *https://www.redmine.org/projects/redmine/wiki/Redmineaccounts*


Articles context:
Text: desactivadas porque el servidor de correo no está configurado configure el servidor de smtp en etcredmineconfigurationyml y reinicie la aplicación para activar los cambios answer comment 1 by marius bilteanu on 20190714 please post in english and please see submissions before comment 3 by alejandro mercado on 20190715 dear in the tab administration  configuration  notifications by mail the error appears notifications are disabled because the mail server is not configured configure the smtp
Source: https://www.redmine.org/issues/31717

Text: when i log into the system as admin go to administration  settings  email notifications i get this warning email delivery is not configured and notifications are disabled configure your smtp server in etcredmineemailyml and restart the application to enable them so apparently this warning is telling me to edit the config file for an older version of redmine answer comment 1 by jeanphilippe lang on 20121105 theres no reference in any translation files to emailyml in redmine 20 so there must be
Source: https://www.redmine.org/issues/12302

Text: notification settings with the option only for things i watch or im involved in once logs correctly set up i can identify which and when mails are sent or not what we are thinking about this option is once we have been involved in a task i mean assigned to we will then be notified for any changes even if we are not watcher but it appears a mail is sent to user only when heshe is assigned to if this is the expected behavior is there any configuration enabling the behavior i described  redmine
Source: https://www.redmine.org/issues/29911

Text: html  opción de notificación por defecto  solo para objetos que soy seguidor o estoy involucrado  seleccionar los eventos a notificar  petición añadida  petición actualizada  issue note added  issue status updated  issue priority updated  noticia añadida  documento añadido  fichero añadido  mensaje añadido  página wiki añadida  página wiki actualizada  seleccionar todo  no seleccionar nada summary this is a screenshot of the redmine configuration settings page specifically focusing on email
Source: https://www.redmine.org/issues/7451


Text: redmine dont sent emails notifications when some issues were created or updated the users are enabled for receive emails more details environment redmine version 261stable ruby version 200p594 20141027 i386mingw32 rails version 3221 environment production database adapter mysql2 configurationyml file  emaildelivery deliverymethod smtp smtpsettings address myaddresscom port 25 domain none authentication none  i use ms exchange email configuration without autentification thanks in advance answer
Source: https://www.redmine.org/issues/19048

Text: information section in a redmine user account form showing fields for first name last name email language and twofactor authentication mail notifications ¶ if the email notifications option is activated in the system configuration you will receive notifications about events that occur in the projects to which you belong problem added or edited new document  here you can set the events about which you want to be notified by email for all events in all my projects only for tasks that i observe or
Source: https://www.redmine.org/projects/redmine/wiki/Redmineaccounts

Text: jan inowolski on 20140316 imagetype screenshot text select actions for which email notifications should be sentissue addedissue updatednote addedstatus updatedpriority updatednews addedcomment added to a newsdocument addedfile addedmessage addedwiki page addedwiki page updatedcheck all  uncheck all summary the image shows a settings panel for email notifications within redmine allowing users to select which actions trigger an email the settings include options for issue creationupdates notes
Source: https://www.redmine.org/issues/16362

Text: notification settings with the option only for things i watch or im involved in once logs correctly set up i can identify which and when mails are sent or not what we are thinking about this option is once we have been involved in a task i mean assigned to we will then be notified for any changes even if we are not watcher but it appears a mail is sent to user only when heshe is assigned to if this is the expected behavior is there any configuration enabling the behavior i described  redmine
Source: https://www.redmine.org/issues/29911

Text: select actions for which email notifications should be sent  issue added  issue updated  issue note added  issue status updated  issue priority updated  news added  document added  file added  message added  wiki page added  wiki page updated  check all  uncheck all summary this screenshot shows the email notifications settings section within redmine it allows users to configure the emission email address bcc plain text preference default notification option and select specific events for which
Source: https://www.redmine.org/issues/7451

