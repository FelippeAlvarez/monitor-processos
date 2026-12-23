POLÍTICA DE PRIVACIDADE — MONITOR DE PROCESSOS
*** MINUTA — revisar antes de distribuir a terceiros (controlador, encarregado, contato) ***

1. Funcionamento. O programa roda no computador ou servidor escolhido pelo usuário/escritório. Não há servidor do desenvolvedor,
   telemetria nem envio de dados ao desenvolvedor. A partir da v0.4 há contas de usuário da própria equipe, criadas e geridas
   pelo administrador, sobre uma base de dados comum.

2. Dados tratados. (a) Números de processos cadastrados e rótulos opcionais (apelido, cliente, pasta);
   (b) metadados processuais públicos retornados pelo DataJud (classe, órgão julgador, movimentações) e publicações
   do DJEN retornadas pela API Comunica PJe (texto, órgão, destinatários e advogados nomeados, que podem conter dados pessoais);
   (c) configurações, incluindo a chave pública da API e, se o alerta por e-mail for ativado,
   servidor, usuário, senha de aplicativo e e-mails de remetente e destinatário;
   (d) (v0.4) contas dos usuários da equipe (nome, login, e-mail, perfil e hash da senha — nunca a senha), sessões de acesso e um
   registro de atividades (quem fez login, tentativas falhas e alterações relevantes, com data, hora e endereço IP).

3. Conexões externas. Apenas (i) à API Pública do DataJud (CNJ) e (ii) à API Comunica PJe
   (comunicaapi.pje.jus.br), enviando em ambas o número do processo consultado, e (iii) ao servidor SMTP configurado
   pelo usuário, para enviar os alertas, que podem conter trechos do texto de publicações. A consulta ao DJEN pode ser
   desligada em Configurações.

4. Armazenamento. Tudo fica na pasta de dados (por padrão, "dados" ao lado do programa; configurável, inclusive em pasta do Dropbox)
   (processos.db e config.json). A senha de e-mail é gravada em texto simples no config.json; o acesso ao computador/servidor deve ser
   protegido. Backups diários do banco (sem o config.json) são gravados na pasta escolhida pelo administrador e contêm os dados dos
   processos e os hashes das senhas: a pasta de backup deve ter o mesmo nível de proteção do banco. Se a pasta de dados ou de backup
   estiver em serviço de nuvem (ex.: Dropbox), os dados passam a ficar também nos servidores desse serviço, sob os termos dele.

5. Terceiros. Os rótulos "cliente" e "pasta" podem identificar pessoas; o usuário é responsável pelo
   tratamento desses dados conforme a LGPD e o sigilo profissional.

5-B. Importação e descoberta (v0.5). A importação de planilhas lê o arquivo enviado pelo usuário e grava números de processo e, se houver,
   cliente, pasta e apelido; o arquivo em si não é guardado. A "descoberta" guarda, por filtro, apenas número do processo, tribunal, classe,
   órgão e datas/contagem de publicações (sem o texto). Processos arquivados continuam no banco até serem removidos.

5-A. Filtros de pesquisa (OAB, CPF/CNPJ, texto). Ao cadastrar filtros, o programa guarda localmente publicações do DJEN em que ela figura como
   advogado destinatário, inclusive de processos de terceiros (partes, advogados e texto), e pode enviá-las em trechos por
   e-mail. O usuário responde por essa finalidade (LGPD) e por proteger a máquina e a caixa de e-mail.

6. Exclusão. Remover um processo ou compromisso no painel o envia à Lixeira, onde uma cópia completa (incluindo dados do processo, publicações,
   andamentos, anotações e partes) fica por 30 dias, visível só ao administrador, e depois é apagada automaticamente; o administrador pode apagá-la antes.
   A cópia entra nos backups e no arquivo de migração. Para apagar tudo, feche o programa e exclua a pasta "dados" (e as cópias de backup que você fez).

6-B. Envelope e agenda (v0.8.9/0.8.9.1). Cada tarefa guarda também quais usuários podem enxergá-la. Guarda, por usuário, só quais itens do envelope ele marcou como visto/limpou (número interno do item e data); isso não altera processo, andamento nem publicação. Usuário comum não enxerga tarefas de outras pessoas.

6-D. Estatísticas e comarcas (v0.8.11). As estatísticas são calculadas na hora a partir do banco local e só o administrador as vê. A coluna "data de arquivamento" guarda apenas o dia. A tabela de comarcas guarda código, nome, quem editou e quando. A verificação "no DJEN agora" consulta o DJEN (já usado pelo programa) apenas com números de processos já cadastrados, e só quando o administrador clica.

6-C. Relatórios e dados do escritório (v0.8.10). Os dados do escritório (nome, documento, OAB, endereço, contato, logotipo) ficam só no arquivo de configuração local. Cada relatório gerado grava um registro de auditoria (quem, quando, quais filtros), sem o conteúdo. Os modelos salvos guardam apenas colunas e filtros. Nada é enviado a terceiros.

6-A. Carga de trabalho (v0.8.8). O programa passa a somar, por usuário, compromissos atribuídos/concluídos, publicações tratadas e anotações escritas
   (já registradas com o nome de quem agiu). Cada usuário vê só o próprio resumo; o administrador vê o de toda a equipe, pode exportá-lo em CSV/PDF e
   cada exportação fica na auditoria. É apoio à distribuição do trabalho, não avaliação de desempenho; informe a equipe.

7. Titular do programa: Felippe Alvarez de Sá. O tratamento de dados ocorre no computador do usuário, que é o responsável
   (controlador) pelos dados que cadastrar. Canal de contato: [PENDENTE DE DEFINIÇÃO]
5-C. Equipe e publicações (v0.6). O programa passa a guardar, para cada publicação, a situação (nova, em análise ou tratada), o NOME do usuário que a
   alterou e quando, além do usuário responsável por cada processo. O e-mail de um usuário é usado, se o envio de alertas estiver ligado, para
   avisá-lo das publicações dos processos sob sua responsabilidade. O cálculo de prazo não grava nada. Esses dados ficam só na pasta de dados do servidor.

