MONITOR DE PROCESSOS — MANUAL DE USO (v0.8.2)

1. O QUE É
Programa local que consulta periodicamente a API Pública do DataJud (CNJ) e o DJEN (publicações, via Comunica PJe)
e mostra, num painel, as movimentações e publicações novas dos processos que você cadastrou. Pode avisar por e-mail.

2. O QUE NÃO É
Não substitui intimações, a conferência da publicação oficial, o Domicílio Judicial Eletrônico nem o controle de prazos.
O DataJud é uma base de metadados: tem defasagem em relação ao tribunal, não traz o teor das peças
e decisões, e não mostra processos sigilosos. Nunca conte prazo a partir de um alerta deste programa: confira sempre a publicação/intimação oficial.

3. REQUISITOS
Windows com Python 3.9 ou superior (python.org; marque "Add python.exe to PATH").
Não é preciso instalar mais nada.

4. COMO INICIAR
Dê dois cliques em iniciar.bat. O painel abre no navegador em http://127.0.0.1:8765.
Mantenha a janela preta aberta: ela é o programa. Para encerrar, feche-a.
Acesso só pelo próprio computador.

5. PASSO A PASSO
a) Aba "Adicionar": cole um ou vários números CNJ (NNNNNNN-DD.AAAA.J.TR.OOOO). O dígito verificador é conferido.
b) O programa consulta na hora. Na 1ª consulta, o histórico existente vira base de comparação:
   só movimentações posteriores geram "nova(s)".
c) No Painel, "Movimentos" mostra o histórico; "Marcar como visto" zera o contador de novidades.
d) Aba "Configurações": defina o intervalo das consultas automáticas e o e-mail de alerta.

6. TRIBUNAIS
O tribunal é identificado pelo próprio número (campos J.TR). Cobre, em tese, STJ, TST, TRFs, TRTs, TJs,
TREs e os TJMs. O STF não tem índice na API pública. Os nomes dos índices seguem o padrão da wiki do
DataJud e foram conferidos apenas para alguns tribunais: se aparecer "Índice não encontrado (404)",
informe o tribunal ao desenvolvedor. Processos do STJ costumam ter numeração própria; confira no primeiro teste.

7. CHAVE DA API
A chave é pública e fornecida pelo CNJ (datajud-wiki.cnj.jus.br/api-publica/acesso). O CNJ pode trocá-la
sem aviso. Se surgir erro 401/403, copie a chave nova e cole em Configurações.

8. E-MAIL
Informe servidor SMTP, usuário, senha de aplicativo e destinatário. No Gmail, crie uma "senha de app"
exclusiva (exige verificação em duas etapas) e nunca use a senha da conta. A senha fica em texto simples
em dados/config.json: proteja o computador e não compartilhe essa pasta.

9. ONDE FICAM OS DADOS
Pasta "dados" ao lado do programa: processos.db (processos e histórico) e config.json.
Para fazer backup, copie essa pasta. Para apagar tudo, feche o programa e apague a pasta.

10. PROBLEMAS COMUNS
- "Não encontrado": processo sigiloso, ainda não sincronizado com o CNJ, ou tribunal sem dados na API.
- "Sem conexão": verifique internet/firewall.
- "Porta em uso": já há outra janela do programa aberta.

11. FILA, LIMITE DE REQUISIÇÕES E TENTATIVAS AUTOMÁTICAS (novo na v0.1.1)
- Todo pedido de consulta entra numa fila; nada é descartado se já houver consulta em andamento.
- Processos do mesmo tribunal são consultados em lote (menos requisições ao CNJ).
- Erro 429 (limite de requisições): o programa espera e repete; se persistir, pausa ~15 minutos e o restante
  fica "Na fila", sem ser marcado como erro. A pausa aparece no painel.
- Processos com erro ou na fila são reenviados automaticamente, com espera progressiva (2, 5, 15, 30, 60 min).
- "Consultar agora" ignora a pausa e tenta de novo imediatamente.
- Aba Sobre > "Registro de diagnóstico (log)": mostra o que o programa fez (tribunal, tempo, erro HTTP).
  O arquivo fica em dados/monitor.log e não contém a chave da API nem senhas. Se algo falhar, envie-o ao desenvolvedor.
- Atualização de uma versão anterior: copie a pasta "dados" para dentro da nova pasta; o banco é migrado sozinho.

12. RESPOSTAS INCOMPLETAS DO CNJ E "NÃO ENCONTRADO" (novo na v0.1.2)
- O DataJud, quando sobrecarregado, pode devolver uma resposta INCOMPLETA sem avisar com erro. A partir da v0.1.2
  o programa detecta isso, repete a consulta e, se preciso, consulta o processo individualmente.
- "Não constam no DataJud" só aparece depois de confirmação em consulta individual. Causa mais comum:
  processo em segredo de justiça (não aparece na API pública); também pode não ter sido enviado pelo tribunal.
- Se um processo que já foi encontrado deixar de aparecer, o programa mantém os dados anteriores e mostra um aviso,
  em vez de trocar para "não encontrado".
- Movimentações com data muito anterior (mais de 7 dias) à mais recente já conhecida, que surjam depois, entram
  como "vistas" e não geram alerta (evita falsos alertas quando o histórico completo só aparece mais tarde).
- Cada processo mostra "registro do CNJ atualizado em ..." para você enxergar a defasagem da base.
- Se você vinha usando a v0.1.1 e há contadores de "novas" exagerados, clique em "Marcar tudo como visto".

13. PUBLICAÇÕES DO DJEN (novo na v0.2.0)
- Além do DataJud, o programa consulta, para cada processo, as publicações do Diário de Justiça Eletrônico Nacional
  (API Comunica PJe, do CNJ: comunicaapi.pje.jus.br, sem login). Diferente do DataJud, traz o TEXTO da publicação.
- Aba "Publicações": lista, da mais recente à mais antiga, com data, tipo, órgão, destinatários, advogados e texto.
  Pode filtrar por situação (novas, em análise, tratadas, todas). Publicações canceladas pelo tribunal aparecem marcadas e não alertam.
  A partir da v0.6 a "vista" virou SITUAÇÃO COMPARTILHADA (veja a seção 24); o botão "Passar as novas para em análise" faz o papel do antigo "marcar como vistas".
- Na 1ª consulta de cada processo, só publicações dos últimos 15 dias contam como novas; as mais antigas entram como vistas.
- O alerta por e-mail passa a trazer um trecho (até 700 caracteres) do texto da publicação. Atenção: isso põe conteúdo
  processual no seu e-mail; use uma caixa sua e protegida.
- Processos em segredo de justiça, ausentes do DataJud, podem ou não aparecer no DJEN; teste com os seus.
- O DJEN tem erro e limite próprios: se falhar, o DataJud continua funcionando e o DJEN é repetido sozinho (mesma espera
  progressiva). Em Configurações é possível desligá-lo.
- LIMITAÇÕES: não encontrei documentação oficial dessa API; o formato foi deduzido de respostas reais. A paginação e os limites
  de uso não foram confirmados. A publicação pode não existir no DJEN (intimação por outro meio) ou chegar com atraso.
  A data de disponibilização NÃO é o termo inicial do prazo: a contagem é responsabilidade do advogado.
- (v0.3.1) O DJEN envia o texto em HTML; o programa converte para texto simples. Processos em segredo de justiça aparecem
  no DJEN com o texto da publicação (partes ocultadas), o que o DataJud não mostra.

14. MONITORAMENTO POR OAB (novo na v0.3.0)
- Aba "OAB": cadastre quantas OABs quiser (número e UF; letra final opcional). Qualquer OAB pode ser cadastrada; é só um filtro de pesquisa.
- O programa consulta o DJEN por essa OAB (advogado destinatário) e avisa só de publicações NOVAS em processos que você ainda NÃO
  cadastrou. Processos já cadastrados continuam na aba Publicações (sem alerta em duplicidade).
- Ao cadastrar, valem só as publicações dos últimos 2 dias em diante: o histórico antigo não é buscado nem guardado.
  Cada consulta volta 3 dias para pegar publicações que chegam com atraso (sem repetir alertas).
- Em cada publicação, "Cadastrar processo" inclui o processo no monitor com um clique.
- A OAB é comparada como texto exato pela API do DJEN: se o tribunal grava o número com sufixo (-A, -O), cadastre também a variante.
- Se aparecer o aviso "não foi possível carregar todas as publicações", há mais itens do que a API entregou; confira no portal do DJEN.
- A consulta por OAB não é prova de que todas as publicações foram captadas. Não conte prazo por este aviso.
- Remover uma OAB apaga as publicações guardadas dela.


15. FILTROS POR CPF/CNPJ E POR TEXTO (novo na v0.3.1)
- Na aba "Filtros" (antes "OAB") escolha o tipo: OAB, CPF/CNPJ ou trecho de texto. Valem as mesmas regras da OAB:
  só publicações novas, só de processos ainda não cadastrados, botão "Cadastrar processo".
- CPF/CNPJ: o DJEN não tem filtro próprio; o programa procura o número NO TEXTO das publicações, nas duas formas
  (com pontuação e só dígitos). Os dígitos verificadores são conferidos ao cadastrar.
- LIMITAÇÃO IMPORTANTE: só aparecem publicações que citam o documento no texto. Despachos e atos ordinatórios curtos,
  em geral, trazem só o nome da parte. Por isso este filtro pode perder publicações; use como alerta adicional.
- Para uma parte com muitas ações (ex.: uma cooperativa grande) o volume pode ser alto: use com critério.
- Os textos podem conter CPF/CNPJ e dados de terceiros: tratamento local, sob sua responsabilidade (LGPD).

16. USAR PELO CELULAR (atualizado na v0.4.0)
- Dê dois cliques em iniciar-celular.bat (em vez de iniciar.bat). A janela mostra o endereço do tipo http://192.168.x.x:8765.
  Com o celular no MESMO Wi-Fi do computador, abra esse endereço e entre com seu usuário e senha (seção 17).
- O computador precisa estar ligado, com a janela aberta. Se o Windows perguntar sobre o Firewall, permita em "Redes privadas".
- Fora de casa: Tailscale (gratuito) no computador e no celular, ou um servidor na nuvem com HTTPS (seção 18).
- Em Wi-Fi público não use o modo rede sem HTTPS: a senha viajaria sem criptografia.

17. USUÁRIOS, LOGIN E PERFIS (novo na v0.4.0)
- Todo acesso exige usuário e senha. O código de acesso da v0.3.3 foi abolido.
- Primeiro acesso: a janela do programa mostra um "código de configuração". Abra o endereço, preencha o formulário de
  primeiro acesso (nome, usuário, senha) e esse código. Isso cria o administrador. O código vale só enquanto não houver usuários.
- Perfis: ADMINISTRADOR (gerencia usuários, filtros de pesquisa, configurações, backup e vê o registro de atividades; faz também
  tudo o que o usuário faz) e USUÁRIO (processos, publicações, consultas). O perfil CLIENTE está previsto para a v0.9.
- Aba "Equipe" (só administrador): criar usuários, mudar o perfil, desativar/reativar e redefinir a senha. Usuários não são
  apagados, só desativados, para preservar o histórico. Quem recebe senha provisória é obrigado a trocá-la no primeiro acesso.
- Senhas: mínimo de 10 caracteres, guardadas só como hash (scrypt). Após 5 senhas erradas seguidas a conta fica bloqueada por 15 minutos.
  A sessão dura até 14 dias sem uso; "Sair" encerra a sessão. Desativar um usuário ou redefinir sua senha o desconecta na hora.
- O sistema não deixa desativar nem rebaixar o último administrador, nem a própria conta.
- Registro de atividades (aba Equipe): logins (e tentativas falhas), alterações de usuários e configurações, processos e filtros
  incluídos/removidos, backups. As senhas nunca são registradas.
- E-mails de alerta: o campo "Destinatário" aceita vários endereços separados por vírgula. (O envio por responsável vem na v0.6.)

18. PASTA DE DADOS, DROPBOX, BACKUP E SERVIDOR (novo na v0.4.0)
- A pasta de dados (banco, configuração e log) fica por padrão na pasta "dados" ao lado do programa. Para usar outra pasta,
  inclusive uma pasta do Dropbox, crie ao lado de app.py o arquivo local.json (modelo em local.json.exemplo):
      {"pasta_dados": "C:\\Users\\SeuNome\\Dropbox\\Monitor"}
  (no JSON, cada barra invertida é escrita em dobro). Outra opção é definir a variável de ambiente MONITOR_DADOS.
- ATENÇÃO — REGRA DE OURO: só UM computador pode executar o programa sobre a mesma pasta de dados. O Dropbox sincroniza o
  arquivo inteiro e não sabe mesclar: dois computadores gravando no mesmo banco geram cópias "em conflito" e podem corromper os
  dados. O programa impede isso (arquivo servidor.lock) e se recusa a abrir se outro computador estiver usando a pasta.
  O desenho recomendado: UM computador/servidor roda o programa; os demais usam pelo navegador, com login.
- Mesmo com um só computador, o Dropbox pode enviar o processos.db enquanto o programa o usa; por isso o backup diário (arquivo
  novo e consistente) é a cópia confiável, e o arquivo vivo não deve ser aberto em outro lugar.
- Dropbox como destino de backup é seguro (cada backup é um arquivo novo). Aba Equipe > Backup: defina a pasta (ex.: uma pasta
  do Dropbox), a hora (padrão 02:00) e quantos backups guardar (padrão 30). O backup é uma cópia consistente do banco; não inclui
  config.json (que tem a senha do e-mail). Ele inclui os hashes das senhas dos usuários e os dados dos processos: trate a pasta
  de backup com o mesmo cuidado do banco. Para restaurar: feche o programa, copie o backup desejado sobre processos.db (na pasta de
  dados) e abra de novo.
- Servidor na internet (necessário para clientes e para acesso de qualquer lugar): defina MONITOR_REDE=1, MONITOR_PROXY=1 e
  MONITOR_ENDERECO=127.0.0.1, e coloque na frente um servidor web com HTTPS (por exemplo o Caddy, que obtém o certificado sozinho:
  "seudominio.com.br { reverse_proxy 127.0.0.1:8765 }"). Sem HTTPS, não exponha o programa à internet. Com MONITOR_PROXY=1 o
  programa confia nos cabeçalhos X-Forwarded-For/Proto do proxy; só ligue isso se o programa for acessível apenas por ele.

19. VARREDURA DIÁRIA EM BLOCOS (novo na v0.5.0)
- Para carteiras grandes (centenas ou milhares de processos), o programa não consulta tudo de uma vez: a cada N minutos ele pega um
  BLOCO de processos MONITORADOS (ver seção 21) ainda não consultados HOJE e consulta o DataJud e o DJEN de cada um. Cada um é consultado uma vez por dia.
  Os nunca consultados vão primeiro; depois, os de consulta mais antiga. No dia seguinte recomeça.
- Configurações > "Varredura diária em blocos": tamanho do bloco (padrão 100), minutos entre blocos (padrão 10) e HORA DE INÍCIO
  (padrão 02:00, de madrugada, quando o CNJ tem menos acessos). Não há horário final: a varredura segue, bloco após bloco, até
  consultar todos os processos do dia. Exemplo: 1.400 processos em blocos de 100 a cada 10 min = 14 blocos, cerca de 2 a 3 horas.
- Computador desligado ou em repouso às 02:00? A varredura do dia roda assim que o programa estiver aberto e o computador ligado
  (retoma de onde parou, sem repetir quem já foi consultado). Desative a suspensão automática do Windows se quiser a varredura de madrugada.
- Painel: barra "Varredura diária" mostra quantos já foram consultados hoje. Se a API reclamar de excesso de requisições (429), o
  programa pausa sozinho e o restante segue no bloco seguinte. Processos com erro voltam por nova tentativa automática.
- Respostas parciais do DataJud (a base do CNJ estoura o tempo interno): o programa repete o MESMO lote após uma espera (20 s, 60 s, 180 s)
  e aumenta a pausa entre as requisições seguintes (a pausa extra volta ao normal conforme as respostas voltam a vir completas).
  Se continuar sobrecarregada, o bloco fica pendente e o DataJud descansa por 15 min. O programa NÃO passa a consultar um a um nesse caso,
  porque isso só aumentaria a carga. Consulta individual só é feita para confirmar a ausência de um processo que o lote não devolveu.
- Os filtros de pesquisa (OAB, CPF/CNPJ, texto) continuam rodando a cada "intervalo" (Configurações; padrão 24 h desde a v0.8.6; instalações antigas mantêm o valor que já tinham — ajuste em Configurações) — é a forma mais
  rápida de saber de publicações novas, inclusive em processos ainda não cadastrados.
- O horário de início é o do relógio do computador/servidor onde o programa roda. Num servidor na nuvem, confira o fuso horário
  (muitos vêm em UTC, 3 horas à frente de Brasília) e ajuste o fuso do servidor para America/Sao_Paulo.
- Desligando a varredura em blocos, o programa volta ao modo clássico (consulta todos os processos a cada intervalo).
- Alertas: movimentação ou publicação nova aparecem no Painel/Publicações e, se o e-mail estiver ligado, são enviados por bloco.

20. ORGANIZAR A CARTEIRA (novo na v0.5.0)
- Importar de planilha (aba Adicionar): aceita .xlsx, .csv, .txt ou relatório exportado como página web. Procura números CNJ em qualquer
  célula; se houver cabeçalho com "Cliente", "Pasta" ou "Apelido", essas colunas acompanham cada processo. Mostra uma prévia (novos,
  repetidos, rejeitados) antes de cadastrar. Por padrão, os importados ficam SÓ NO CADASTRO (sem consulta diária; ver seção 21); há uma
  opção para monitorar todos. Em lotes grandes, a conferência de cada um é feita aos poucos, pela varredura diária.
  Arquivo .xls antigo (Excel 97-2003) não é lido: salve como .xlsx ou copie e cole as células na caixa de texto da aba Adicionar.
- Descobrir processos pela OAB (aba Filtros): em um filtro de OAB, "Descobrir processos" busca no DJEN os processos que tiveram ao menos
  uma publicação nos últimos N meses (padrão 12). "Ver descobertos" lista número, tribunal, classe, última publicação e quantas
  publicações; processos já cadastrados ou arquivados são sinalizados, e você cadastra os novos de uma vez ou só os marcados.
  Só guarda número, tribunal, classe, órgão e datas (não guarda o texto). Se o resultado vier parcial, o programa avisa (a API limita
  a quantidade por consulta). Limite: só enxerga processos com publicação no DJEN em nome desse filtro; não é um inventário completo.
- Arquivar: o botão "Arquivar" tira o processo das consultas sem apagá-lo (e "Reativar" o devolve). "Arquivar parados…" arquiva de uma vez
  os processos sem NENHUMA movimentação nem publicação há mais de N meses (padrão 12), com prévia e confirmação. Processos nunca
  consultados ou sem datas conhecidas não são arquivados. Se um processo arquivado voltar a aparecer numa publicação de um filtro, você é avisado.
- Painel: busca por número, apelido, cliente ou pasta (sem diferenciar acentos) e filtro Ativos/Só com novidades/Com erro/Arquivados.

21. MONITORAR OU NÃO MONITORAR (novo na v0.5.2)
- Nem todo processo precisa de consulta diária. Cada processo tem a marcação "monitorar diariamente": só os monitorados entram na
  varredura em blocos (DataJud + DJEN, uma vez por dia) e no botão "Consultar monitorados agora". Os demais ficam só no cadastro
  (para pasta, cliente, histórico) e continuam sendo acompanhados de duas formas: (a) as publicações em que a sua OAB aparece chegam
  pelo filtro de OAB (aba Filtros) e entram no próprio processo, com alerta; (b) o botão "Atualizar" consulta o processo na hora.
- Quando um processo é monitorado, informe o MOTIVO: processo estratégico, alto valor, tribunal pouco frequente, sem OAB cadastrada no
  processo, ou outro (com observação livre de até 120 caracteres). O motivo aparece no painel e serve para você revisar a lista depois.
- Padrões: processo cadastrado à mão (aba Adicionar) nasce MONITORADO (desmarque a caixa se não quiser). Processo importado de planilha
  ou cadastrado a partir dos "descobertos" nasce NÃO monitorado (há caixas para monitorar todos). Quem já estava cadastrado antes da
  v0.5.2 continua monitorado. No Painel: botão "Monitorar"/"Parar de monitorar" em cada linha; "Monitorar os da lista…" e "Parar de
  monitorar os da lista…" agem sobre tudo o que o filtro/busca atual mostra (até 5.000 por vez).
- OAB automática (Configurações > Monitoramento automático por OAB; ligado por padrão). O programa guarda, para cada processo, se a sua
  OAB (qualquer filtro do tipo OAB na aba Filtros) aparece na lista de advogados das publicações dele:
    "OAB aparece" = alguma publicação cita a OAB; "OAB não consta" = há publicações e nenhuma cita a OAB; sem publicação = indeterminado.
  Para descobrir isso nos processos NÃO monitorados, a varredura confere cada um no DJEN (só o DJEN, que é rápido), e repete a conferência
  no máximo a cada 7 dias enquanto a OAB não aparecer. Depois que a OAB aparece, o processo sai dessa conferência.
  Regras: (1) OAB não consta + publicação nos últimos N dias (padrão 180) + processo não monitorado + você nunca o desmarcou à mão =>
  ENTRA no monitoramento (motivo "sem OAB", "automático") e fica um aviso no painel. (2) Se um processo que entrou assim passar a ter a
  OAB numa publicação, SAI sozinho do monitoramento, com aviso. (3) Se você marcou o processo à mão com o motivo "sem OAB", ele não sai
  sozinho: só aparece o aviso sugerindo parar de monitorar. (4) Processo que você desmarcou à mão nunca é incluído pela automação.
  Avisos ficam no cartão "Avisos" e no filtro "Com aviso" até você clicar em "Dispensar".
- Limites que você precisa conhecer:
    * "OAB aparece nas publicações" não prova que você está habilitado nem que receberá toda intimação: o filtro de OAB não pega
      publicação em que o número da OAB esteja errado ou ausente, nem intimação feita só pelo portal do tribunal. Para processos críticos,
      mantenha o monitoramento diário ligado e confira no portal.
    * Ao sair do monitoramento, o processo deixa de ter os MOVIMENTOS do DataJud acompanhados (só as publicações chegam, pelo filtro de OAB).
    * "OAB não consta" é uma inferência a partir das publicações já vistas; processo sem nenhuma publicação fica indeterminado e a
      automação não age sobre ele.
    * Se nenhuma OAB do tipo "OAB" estiver cadastrada na aba Filtros, a automação não faz nada.
    * Na primeira conferência de uma carteira grande, publicações dos últimos 15 dias de processos conferidos contam como novas e podem
      gerar um e-mail único com várias publicações.

22. APARÊNCIA (novo na v0.5.3)
- Aba "Aparência": cada pessoa escolhe como quer ver o programa. A escolha vale só para o seu usuário, fica guardada no servidor
  e acompanha você em qualquer aparelho (computador ou celular).
- Estilo: "Claro" (padrão; visual limpo, letras sem serifa, azul do logotipo, mais compacto para tabelas grandes) ou
  "Clássico ASA" (fundo creme, letras com serifa e detalhes dourados, no padrão do app ASA Direto).
- Modo: Automático (segue o aparelho), Claro ou Escuro. Tamanho do texto: Normal ou Grande.
- O logotipo do escritório está embutido no programa. Para trocá-lo por outro arquivo, é preciso alterar o programa.
- As confirmações ("Remover processo?", "Parar de monitorar…") agora aparecem em janelas do próprio programa, no lugar das caixas do navegador.
- Se a escolha não puder ser salva no servidor (ex.: sem conexão), ela continua valendo naquele navegador e a página avisa.
- Limite: a fonte do estilo Clássico (serifada) depende de estar instalada no aparelho; se não estiver, o navegador usa uma serifada comum.

23. DIAGNÓSTICO DO DJEN (novo na v0.5.4, só administrador)
Aba Configurações, no fim da página, cartão "Diagnóstico do DJEN".
- Digite o número do processo (formato CNJ), se quiser limite as datas de disponibilização e clique em "Consultar o DJEN".
- O programa consulta o DJEN naquele momento e mostra o resultado em duas partes: "itens_brutos" (o texto EXATAMENTE como a API devolveu) e "itens_normalizados" (o que o programa guardaria).
- "Copiar resultado" copia tudo para a área de transferência, para você colar numa conversa de suporte ou comparação.
- Não grava nada no banco. A consulta fica registrada na auditoria. O resultado traz o texto das publicações: use só para conferência interna.

24. PUBLICAÇÕES PARA A EQUIPE (novo na v0.6)
a) Situação compartilhada. Cada publicação tem uma situação: NOVA, EM ANÁLISE ou TRATADA. Troque no seletor "Situação" do cartão da publicação.
   Vale para toda a equipe e mostra quem mudou e quando. Pode voltar a "nova". O contador do Painel conta só as novas.
   O botão "Passar as novas para em análise" (aba Publicações) tira o selo "nova" de todas de uma vez, sem marcá-las como tratadas.
   O que já estava "visto" antes da v0.6 vira "tratada (antes da v0.6)"; o histórico dos primeiros 15 dias, "tratada (histórico)".
b) Responsável por processo. Na lista de processos: botão "Responsável" (um processo) ou "Definir responsável dos da lista…" (todos os da lista atual).
   O responsável aparece na lista e nas publicações e recebe por e-mail as publicações novas dos seus processos (precisa ter e-mail no cadastro de usuário
   e o envio de alertas ligado; quem já está na lista de destinatários gerais não recebe em duplicidade). Usuário desativado não pode ser responsável.
c) Publicações repetidas (muito comuns na Justiça do Trabalho: uma cópia por parte). Aparecem UMA VEZ SÓ, com "×N cópias", e os intimados de cada cópia
   ficam numa lista recolhível. Situação, contadores, alerta e e-mail valem para o grupo. REGRA: só agrupa se processo, data, tipo, órgão, tipo de documento
   e TEXTO forem idênticos (descontados apenas o bloco "Intimado(s) / Citado(s)", o marcador de id e a frase fixa do cabeçalho do DJEN). Se o texto
   diferir em qualquer palavra, NÃO agrupa. Cópia que chega depois herda a situação do grupo e não alerta de novo.
   Limite: a regra foi calibrada com publicações do TRT1; confira se o agrupamento se comporta como esperado com os textos que a API entrega.
d) Calcular prazo (botão no cartão da publicação). Você informa a data de disponibilização (já preenchida) e o número de dias ÚTEIS. O programa mostra o
   vencimento e a MEMÓRIA DE CÁLCULO. Nada é automático.
   Regras (conferidas no texto legal em 23/11/2026): CPC art. 219 (dias úteis); art. 224, caput (exclui o dia do começo, inclui o do vencimento),
   § 2º (publicação = 1º dia útil seguinte à disponibilização) e § 3º (contagem começa no 1º dia útil seguinte à publicação); Lei 11.419/2006 art. 4º, §§ 3º e 4º;
   CPC art. 220 (suspensão de 20/12 a 20/01, INCLUSIVE). Feriados nacionais: Lei 662/1949 (1/1, 21/4, 1/5, 7/9, 2/11, 15/11, 25/12), Lei 6.802/1980 (12/10) e
   Lei 14.759/2023 (20/11).
   ATENÇÃO: o recesso está padronizado em 20/12 a 19/01, inclusive (decisão do escritório em 26/11/2026; o texto do CPC art. 220 vai até 20/01, então o padrão dá prazo MAIS CURTO, o lado seguro). 20/01 conta como dia útil, pois só se consideram feriados nacionais (o feriado de 20/01 é só do município do Rio). Para seguir o texto da lei, ajuste em Configurações > Cálculo de prazo.
   Interpretação adotada (não escrita na lei): a data da publicação usa dias úteis comuns; o recesso só suspende a CONTAGEM.
   NÃO considera: feriados estaduais/municipais, Carnaval, Semana Santa e Corpus Christi (só se cadastrados em Configurações > Feriados extras), suspensões
   ou prorrogações por ato do tribunal, indisponibilidade do sistema, prazo em dobro ou diferenciado. Na dúvida o programa escolhe o prazo mais curto.
   FERRAMENTA DE APOIO: não substitui a conferência nos portais do tribunal nem a análise do advogado. O aviso aparece sempre na janela do cálculo.

25. INSTALAÇÃO COM ATALHO E ATUALIZAÇÕES (v0.6.2)
Instalação: dê dois cliques em Instalar-MonitorProcessos-vX.Y.Z.exe e responda às perguntas. O programa é instalado em
%LOCALAPPDATA%\MonitorProcessos (não exige senha de administrador) e cria o atalho "Monitor de Processos" na Área de Trabalho
e no Menu Iniciar. O Python 3.9+ continua sendo necessário (python.org; marque "Add python.exe to PATH"): o instalador avisa se faltar.
O Windows pode mostrar "O Windows protegeu o computador" (SmartScreen), pois o instalador não tem assinatura digital paga:
clique em "Mais informações" > "Executar assim mesmo", se o arquivo veio de quem faz a manutenção.

Como as atualizações preservam o atalho:
- O atalho aponta sempre para MonitorProcessos.exe, que nunca muda de nome nem de lugar. Ele só abre o programa.
- Cada atualização troca apenas a pasta "app". A versão anterior fica em "app.anterior" (para voltar, se for preciso).
- A pasta "dados" (banco, configuração, log) e o arquivo local.json NUNCA são apagados nem sobrescritos.
- No fim de cada instalação/atualização o instalador confere se os atalhos existem e apontam para o lugar certo; se faltar um, recria.
  Um atalho que já está certo não é mexido (a posição na Área de Trabalho é preservada).
Para atualizar: feche a janela preta do Monitor e execute o novo Instalar-MonitorProcessos. Para remover: Configurações do Windows >
Aplicativos > "Monitor de Processos" (os dados NÃO são apagados). Pasta de dados em outro lugar (Dropbox): crie local.json na pasta
%LOCALAPPDATA%\MonitorProcessos com {"pasta_dados": "C:\\Users\\Fulano\\Dropbox\\Monitor"}.
Rotina de manutenção (quem gera o instalador): instalador\build.sh, descrito em instalador\LEIA-ME.txt.

26. DJEN SEPARADO DO DATAJUD (v0.6.2)
- Botão "Atualizar só o DJEN agora" (aba Processos): consulta apenas as publicações (DJEN) dos processos monitorados e os filtros de
  OAB/CPF/texto. Não consulta o DataJud. Serve para ver as publicações do dia sem esperar a varredura.
- Na varredura automática o DJEN passou a ter a sua própria conta diária: um processo cujo DataJud já foi consultado hoje, mas cujo DJEN
  ainda não, é consultado no DJEN no bloco seguinte. O Painel mostra "DJEN: N de M consultados hoje".
- A varredura só acontece com o computador LIGADO e o programa ABERTO (janela preta) depois da hora de início (Configurações). Se o computador
  estava desligado às 02:00, ela começa assim que o programa é aberto. Se o painel mostrar "DJEN: DESLIGADO", marque
  "Consultar também as publicações do DJEN" em Configurações.

27. PÁGINA INICIAL (v0.6.3)
A aba "Início" é a primeira tela e resume a carteira. A aba que antes se chamava "Painel" passou a se chamar "Processos" (a lista de
processos, com os botões de consulta); nada mudou nela.
- Cartões (clique para ir ao assunto): processos ativos (monitorados e não monitorados); andamentos novos (DataJud) e em quantos
  processos; publicações novas (DJEN), quantas estão em análise e quantas saíram nos últimos 7 dias; filtros de pesquisa (OAB/CPF/texto); atenção
  (processos com erro, que não constam no DataJud, com aviso ou com erro no DJEN).
- Faixa de estado: última consulta e o andamento da varredura de hoje, separado entre DataJud e DJEN.
- Gráfico dos últimos 14 dias: andamentos (pela data do andamento) e publicações (pela data de disponibilização).
- Publicações por situação (novas, em análise, tratadas), processos por tribunal, equipe (processos e publicações novas por responsável),
  os andamentos e publicações novos mais recentes e a lista de processos que precisam de atenção.
Regras: só processos ativos entram; cópias idênticas de uma publicação contam uma vez; a página se atualiza sozinha a cada 30 segundos.
Os números vêm do que o programa já guardou: não é uma consulta nova ao CNJ. Andamentos têm a defasagem do DataJud.
Filtros da página inicial (v0.6.4): no alto da aba "Início" há o período do gráfico (7, 14, 30, 60 ou 90 dias), o responsável e o cliente.
Os filtros valem para TODA a página (cartões, gráfico, listas, equipe), exceto a faixa "Última consulta/varredura", que é do programa inteiro.
"Limpar filtros" volta ao padrão. O filtro de cliente usa o nome exatamente como foi cadastrado no processo.

28. AGENDA E CALENDÁRIO (v0.7.0)
A aba "Calendário" reúne audiências, prazos, diligências e outros compromissos, com ou sem processo vinculado.
- Visões: Mês (grade com feriados em fundo amarelo e recesso forense em cinza) e Lista (agrupada por data). Compromissos em aberto com data vencida aparecem em vermelho; concluídos e cancelados ficam esmaecidos.
- Criar: botão "+ Novo evento", clique em um dia da grade, ou botão "Agendar" na lista de Processos. O responsável sugerido é o do processo.
- Campos: título, tipo, data, hora (opcional), local/link, processo, responsável, teor/descrição (explicação da tarefa) e lembretes (dias antes: 30, 15, 10, 7, 5, 3, 2, 1 ou no dia — escolhidos em cada evento).
- Editar: clique no evento; tipo, data, teor etc. podem ser alterados a qualquer momento. Se outra pessoa alterou o evento depois que você o abriu, o programa avisa (não sobrescreve em silêncio).
- Concluir (com observação opcional), Reabrir, Cancelar evento (sai da agenda mas fica registrado) e Excluir (vai para a Lixeira por 30 dias; só o administrador ou quem criou). Cada evento guarda um histórico de alterações.
- Filtros: processo, responsável (inclui "sem responsável"), tipos (vários), situação, período (na Lista) e texto.
- Tipos de evento: o administrador cria, renomeia, muda a cor, desativa ou exclui tipos (exclusão só se nenhum evento usa o tipo) em "Tipos de evento".
- Exportar .ics: baixa os eventos filtrados para abrir no Outlook, Google Agenda ou celular.
- Início: cartão "Prazos e compromissos" (vencidos, hoje, próximos 7 dias) e lista dos próximos; o selo na aba Calendário mostra vencidos/hoje.
- Lembretes: ver a seção 30 (resumo diário por e-mail). As datas são sempre conferidas e informadas por você.
- Remover um processo apaga também os eventos ligados a ele.

29. HISTÓRICO DO PROCESSO (v0.7.1)
A aba "Histórico" mostra, numa única linha do tempo (do mais novo para o mais antigo), tudo o que o programa guardou sobre um processo:
andamentos do DataJud, publicações do DJEN, compromissos da agenda (audiências, prazos, diligências) e anotações internas da equipe.
- Como abrir: escolha o processo no campo do alto (digite número, apelido ou cliente), ou use o botão "Histórico" na lista de Processos, ou clique em um andamento no Início.
- Filtros: marcar/desmarcar as fontes, período (De/Até) e busca por texto. Publicações idênticas (mesma intimação enviada a várias partes) aparecem uma vez, com "×N".
- Muitos itens: a tela carrega 40 por vez; "Carregar mais antigos" traz os seguintes.
- Anotações internas: escreva no quadro "Nova anotação"; entram no histórico com a data e hora de hoje e o nome de quem escreveu. Quem escreveu (ou o administrador) pode editar e excluir; se duas pessoas editarem ao mesmo tempo, o programa avisa em vez de sobrescrever.
- "Agendar prazo" em uma publicação abre o novo compromisso já ligado ao processo, com o trecho da publicação no teor. A DATA não é calculada nesta versão: você a informa (o cálculo automático como sugestão chega na v0.7.2).
- A tela não consulta o CNJ: mostra só o que já foi guardado. Remover o processo apaga também as anotações e os eventos dele.

30. PRAZOS E LEMBRETES (v0.7.2)
Agendar um prazo a partir de uma publicação
- Em Publicações, "Calcular prazo" (ou, no Histórico, "Agendar prazo" na publicação): informe os dias úteis e clique em Calcular. Aparecem o vencimento e a memória de cálculo (CPC arts. 219, 220 e 224; Lei 11.419/2006, art. 4º; feriados e recesso das Configurações).
- "Agendar este prazo" abre o novo evento (tipo Prazo fatal) já ligado ao processo, com a data calculada como SUGESTÃO. Você confere, pode mudar a data, o teor, o responsável e os lembretes, e só então salva. Vale sempre a data gravada no evento; se ela diferir da calculada, o programa avisa na própria tela.
- A memória de cálculo fica guardada no evento (e o histórico do evento registra que a data veio de cálculo). Se uma regra mudar depois (novo feriado, por exemplo), o evento NÃO é recalculado sozinho: confira os prazos importantes.
Resumo diário da agenda por e-mail
- Configurações > "Resumo diário da agenda por e-mail": ligar/desligar, horário a partir do qual envia (padrão 07:00) e se os destinatários gerais recebem tudo. Usa o servidor de e-mail já configurado (e a chave "Enviar alerta por e-mail" precisa estar ligada).
- Cada responsável recebe os eventos dele; os destinatários gerais recebem tudo (ou só os eventos sem responsável). Ninguém recebe o mesmo aviso duas vezes.
- O e-mail traz: VENCIDOS (em aberto com data passada; repetido todo dia até concluir ou cancelar), HOJE e PRÓXIMOS (conforme os lembretes escolhidos em cada evento). Mudar a data de um evento reabilita os lembretes dele.
- Computador desligado: o programa só envia com o computador ligado e o Monitor aberto. Ao ligar, o aviso atrasado sai de uma vez, num único e-mail. Por isso, para prazo fatal, use também o "Exportar .ics" (os alarmes dos lembretes vão junto no arquivo) e, quando o programa estiver na VPS, o envio passa a ser contínuo.
- Se o envio falhar (sem internet, senha errada), o programa tenta de novo depois de 30 minutos; o botão "Enviar o resumo agora (teste)" tenta imediatamente. Falhas ficam no log.
- Ferramenta de apoio: não substitui a conferência nos autos, nos portais dos tribunais e na intimação oficial.

31. RISCO DE PENHORA (v0.7.3)
Para que serve: avisar a equipe, com antecedência, que um processo de execução ou de cumprimento de sentença caminha para penhora (inclusive de dinheiro em conta), para orientar o cliente e abrir negociação (acordo, parcelamento) antes do bloqueio. Não serve — e o programa não orienta — para movimentar ou alienar bens a fim de frustrar a execução: isso pode ser fraude à execução (CPC, art. 792).
Como usar
- Aba "Risco de penhora" > "Incluir processo na análise": escolha o processo e informe se o NOSSO CLIENTE é executado (devedor) ou exequente (credor). Só processos marcados são avaliados. "Remover da análise" desfaz a marcação (não apaga nada do processo).
- Para cliente EXECUTADO, o grau é: sem sinais; baixo (execução em curso, sem sinal de citação ou penhora); médio (ordem de pagamento ou citação do executado — prazo em curso); alto (pedido de penhora do exequente ou prazo de pagamento aparentemente vencido); crítico (penhora ou bloqueio determinados ou efetivados). Acordo/suspensão, desbloqueio e extinção por pagamento reduzem o grau.
- Para cliente EXEQUENTE, o programa mostra a situação do crédito e, quando o prazo de pagamento do executado aparenta ter vencido sem sinal de pedido de penhora, a "oportunidade" de avaliar o requerimento.
- Prazo de pagamento (aproximado): 15 dias úteis no cumprimento de sentença (CPC, art. 523) e 3 dias úteis na execução de título extrajudicial (CPC, art. 829), contados do último sinal de citação/intimação, com os feriados e o recesso das Configurações. É estimativa: a data certa depende da forma da intimação/citação; confira nos autos.
- Cada cartão traz o rótulo, as sugestões, os "sinais encontrados" (data, fonte e trecho do texto) e os botões Histórico e Agendar (cria um compromisso de negociação/avaliação já ligado ao processo). "Agrupar por cliente" reúne os processos do mesmo cliente.
- Início: cartão "Risco de penhora" (críticos, altos, médios e oportunidades). O selo da aba soma críticos, altos e oportunidades.
- Avisos por e-mail (mesmo servidor de e-mail das Configurações): o responsável pelo processo e os destinatários gerais recebem um e-mail quando o grau SOBE para alto ou crítico (cliente executado) ou surge uma oportunidade (cliente exequente). Não repete o mesmo grau; se o grau cair e subir de novo, avisa de novo. O envio só ocorre com o computador ligado e o Monitor aberto. O administrador pode usar "Enviar avisos agora".
Limites (leia): a leitura é por palavras-chave nos andamentos do DataJud e nas publicações do DJEN já guardados. Pode errar para mais ou para menos, e não vê o que não foi publicado (por exemplo, citação por oficial de justiça sem andamento). O programa não consulta contas, SISBAJUD nem qualquer sistema de bloqueio. Não substitui a conferência nos autos.
Consulta por CPF/CNPJ: não há (nesta versão) monitor separado por documento; use o campo "Cliente" dos processos ("Agrupar por cliente") e os filtros por CPF/CNPJ da aba Filtros para descobrir processos novos.
Base legal conferida no texto compilado do Planalto (arquivo de 10/10/2026): CPC arts. 523, 829, 854 e 792.

32. PARTES, EDIÇÃO DO PROCESSO E JANELA PRÓPRIA (v0.7.4)
Partes e dados do processo
- A aba Processos mostra, em cada processo, "Cliente: ... × Parte contrária: ...", o tipo de ação, a vara e a comarca. A aba Publicações mostra a mesma linha em cada publicação, para identificar de qual processo ela é.
- De onde vêm os nomes: o DataJud público NÃO informa as partes. Elas são lidas das publicações do DJEN: (1) do campo "destinatários" (a "Lista de distribuição" costuma trazer todas as partes; uma intimação traz só quem foi intimado) e (2) do cabeçalho do texto (linhas como "EXEQUENTE : ...", "EXECUTADO : ...", "ADVOGADO(A) : ... (OAB RJ123)"). Por isso, em processo onde só o nosso cliente foi intimado, a parte contrária pode não aparecer: é o limite da fonte. Complete com "Editar".
- Lado automático: o programa deduz qual polo é o do nosso cliente pela nossa OAB (cadastrada em OABs/filtros) entre os advogados e pelo nome do campo "Cliente". Quando não consegue, mostra "Polo ativo × Polo passivo" em vez de "Cliente × Parte contrária".
- Tipo de ação e vara automáticos vêm da classe e do órgão (DataJud ou publicações); a comarca não é automática.
Editar (botão "Editar" no processo, ou "Editar processo" na publicação)
- Campos: apelido, cliente, pasta, tipo de ação, vara/órgão e comarca; lista de partes (nome, polo ativo/passivo, lado nosso cliente/parte contrária); lista de advogados (nome, OAB, lado).
- Dá para incluir, excluir e renomear partes, inverter o polo (botão "Inverter polos de todas" ou escolhendo por parte) e mover uma parte, mesmo litisconsorte do mesmo polo, para o lado da parte contrária por não ser o cliente.
- O que você edita nunca é sobrescrito pelas consultas seguintes, e o que você exclui não volta. "Voltar ao automático" descarta as edições de partes, advogados, vara, comarca e tipo de ação (apelido, cliente e pasta não mudam). Campo de vara ou tipo em branco usa o automático.
- Se outra pessoa da equipe salvar o mesmo processo enquanto você edita, o programa avisa em vez de sobrescrever. Quem alterou fica no registro de auditoria.
- A busca da aba Processos e a da aba Publicações encontram também pelo nome das partes, vara e tipo de ação.
Janela própria
- O painel abre numa janela de aplicativo do Chrome (ou do Edge, se não houver Chrome), sem barra de endereço, com perfil separado do navegador do dia a dia. Nada é instalado. Se não achar nenhum dos dois, abre o navegador padrão.
- Configurações > "Janela do programa" desliga a opção (vale na próxima vez que o Monitor for iniciado).
- Fechar a janela NÃO encerra o Monitor (ele continua na janela preta, fazendo as consultas). Para encerrar, feche a janela preta.
- Para abrir de novo sem reiniciar: no navegador, endereço http://127.0.0.1:8765.


33. PESQUISA NO DJEN (v0.7.5)

Onde: aba Publicações > "Pesquisar no DJEN".
Filtros (use um ou combine): OAB + UF, número do processo (20 dígitos, com ou sem máscara), nome da parte e sigla do tribunal (ex.: TJRJ).
Período: "Só hoje" (padrão), "Últimos N dias" ou "Data inicial/final". Máximo de 366 dias; datas futuras são limitadas a hoje.
O que faz: consulta o DJEN ao vivo e mostra o resultado. NÃO grava nada no banco. Para cada processo encontrado há os botões "Cadastrar no monitor", "Histórico" (se já cadastrado) e "Abrir no tribunal".
Limites e cuidados:
- Cada resultado é conferido localmente contra os filtros; se a fonte ignorar um filtro, o item é descartado (o contador "descartados" aparece).
- A busca por nome da parte usa o parâmetro nomeParte do DJEN, cujo funcionamento não pôde ser verificado na construção. Se o DJEN recusá-lo, o programa refaz a busca como texto e avisa ("modo: nome no texto"), o que pode ser menos completo.
- A pesquisa para após ~150 segundos ou 20 páginas e avisa que o resultado foi truncado: reduza o período.
- Só uma pesquisa por vez.
- O DJEN só traz o que foi publicado: partes que nunca constaram em publicação não são encontradas.


34. RECESSO FORENSE E ROTEIRO (v0.7.6)

Recesso: o padrão passou a ser 20/12 a 19/01, inclusive (decisão do escritório, 26/11/2026). O texto do CPC, art. 220, vai até 20/01, inclusive; o padrão do programa é mais curto de propósito (na dúvida, prazo mais curto). O dia 20/01 conta como dia útil, pois só entram feriados nacionais.
Quem já salvou a configuração antiga: Configurações > Cálculo de prazo > "Fim do recesso" = 01-19, e salvar. A mudança de padrão só vale para instalações novas.

Roteiro (servidor continua LOCAL, no PC do escritório):
  v0.8   painel de gestão (feito na v0.8.0, seção 35)
  v0.9   segurança: 2FA, limite de tentativas de login, backup automático
  depois perfil/portal do cliente; IA local; CPF/CNPJ por cliente na análise de penhora
  PWA (ícone no menu Iniciar) e início automático com o Windows (pasta Inicializar): quando o programa passar a rodar em um computador fixo do escritório.
Observação: o PWA só abre a janela; o servidor Python precisa estar ligado (hoje, pelo iniciar.bat).


35. PAINEL DE GESTÃO (v0.8.0)

Onde: aba "Gestão" (só administrador; só leitura — não altera nenhum dado).
O que mostra:
- Faixa de números: publicações a tratar, compromissos vencidos, prazos fatais até 7 dias, penhora crítico/alto, processos parados e falhas de consulta. Os cartões com seta levam à aba correspondente.
- Publicações do DJEN: disponibilizadas hoje (data de disponibilização = hoje), detectadas hoje (o programa as encontrou hoje), novas sem tratamento (e desde quando), publicações de filtros (OAB) ainda não vistas, e gráfico dos últimos 7 dias. Publicações iguais enviadas a várias partes contam uma vez.
- Carga da equipe: por responsável, processos ativos, compromissos vencidos / de hoje / dos próximos 7 dias, publicações novas e em análise nos processos dele. Usuário ativo sem nada aparece com zeros (útil para ver quem está livre); "(sem responsável)" reúne o que ninguém assumiu.
- Risco e alertas: processos de penhora em grau crítico/alto e oportunidades; prazos fatais (tipo "Prazo fatal" da agenda) vencidos ou até 7 dias.
- Falhas de consulta: processos monitorados com erro no DataJud, "não encontrado" ou erro no DJEN, e filtros de OAB com erro.
- Processos parados: monitorados, já consultados com sucesso, sem andamento nem publicação há N dias (30, 60, 90, 180 ou 365; padrão 90). Mostra os 50 mais antigos.
- Carteira: ativos, monitorados, não monitorados, arquivados; por cliente (15 maiores), por tribunal e por classe.
Limites e cuidados:
- "Parado" é indício, não certeza: o DataJud tem defasagem e o DJEN só traz o que foi publicado. Processo sem nenhuma data conhecida não entra na lista (conta como "sem dados"). Processo não monitorado não entra, pois não é consultado com frequência.
- Compromissos da agenda sem responsável aparecem em "(sem responsável)".
- A classe e o tribunal vêm do DataJud: processos ainda não consultados aparecem como "(sem classe)".
- O número de "disponibilizadas hoje" fica zero em fins de semana e feriados, pois o DJEN só publica em dias úteis.


36. NÚMERO DO PROCESSO COMO LINK (v0.8.1)

Em todas as abas, o número do processo (em azul, com pontilhado) é um link: clicar nele abre a aba Histórico já com aquele processo.
Onde: Início (andamentos novos), Processos, Publicações, Calendário (lista de compromissos), Risco de penhora, Filtros (publicações e processos descobertos, quando o processo já está cadastrado), pesquisa no DJEN (quando cadastrado) e Gestão (processos parados).
Não vira link: número de processo ainda não cadastrado (não há histórico para abrir) e números dentro de janelas de edição.


37. DADOS DO PROCESSO NO HISTÓRICO E LINK DO ATO (v0.8.2)

Quadro "Dados do processo" (topo da aba Histórico, antes da linha do tempo): nosso cliente, parte contrária, partes sem lado definido, advogados (com OAB; "nosso" marca os da equipe), tipo de ação, vara/órgão, comarca, classe (DataJud), tribunal, pasta, responsável, situação de penhora (se marcada), monitoramento e datas da última consulta. O botão "Editar dados" abre a mesma janela de edição da aba Processos; ao salvar, o quadro é atualizado.
Link do ato: cada publicação ganhou o botão "Abrir no tribunal" (abre o endereço do ato informado pelo DJEN). Aparece em Publicações, no Histórico e em Filtros.
- Esse endereço só passa a ser guardado a partir desta versão. Publicações antigas ganham o link na PRÓXIMA consulta do DJEN do processo (botão de consulta ou varredura diária), se o DJEN o informar.
- O DJEN nem sempre informa o endereço. Quando não informa, e a publicação tem o código (hash) da comunicação, aparece "Certidão (CNJ)": é o endereço da certidão no servidor do CNJ. ATENÇÃO: o programa não conseguiu verificar esse endereço contra o servidor real; se não abrir, avise para corrigirmos.
- Só são aceitos endereços que começam com http:// ou https://.


38. MARCAR PROCESSOS NO RISCO DE PENHORA, SEM TRABALHEIRA (v0.8.3)

Quatro jeitos de incluir ou tirar processos da análise de penhora (todos com o mesmo significado: informar se o NOSSO CLIENTE é executado ou exequente).
1) Um clique: em cada processo da aba Processos há uma caixa "Penhora: não analisar / cliente executado / cliente exequente". A mesma caixa aparece em "Dados do processo", no Histórico.
2) Vários de uma vez, pela aba Processos: marque as caixinhas à esquerda de cada processo (a caixa do cabeçalho seleciona TODOS os processos da lista atual, inclusive os que não aparecem por causa do limite de exibição; use a busca/filtro antes, por exemplo pelo nome do cliente). Aparece uma barra azul com "Penhora: cliente executado", "cliente exequente" e "Tirar da análise de penhora". Acima de 20 processos o programa pede confirmação.
3) Vários de uma vez, colando números: aba Risco de penhora > "Marcar vários de uma vez". Cole os números (um por linha, com ou sem pontuação), escolha a posição e aplique. Números que não estão cadastrados são informados no aviso e não são criados.
4) Sugestões: aba Risco de penhora > "Sugestões" lista os processos ATIVOS, sem marcação, cuja classe (DataJud) é de execução ou cumprimento de sentença (embargos e impugnações ficam de fora). A sugestão vem do polo do nosso cliente nas partes: polo ativo = exequente; polo passivo = executado. Botões: "Aceitar", "Inverter" (se a sugestão estiver errada) ou, quando o cliente não foi identificado, "Executado" / "Exequente". "Aceitar as N sugestões" aplica todas as exibidas, com confirmação. NADA é marcado sem o seu aceite.
Desfazer: depois de qualquer marcação aparece, por 15 segundos, o aviso escuro no canto inferior esquerdo com o botão "Desfazer", que devolve cada processo à posição anterior.

Limites e cuidados (leia):
- Marcar mais processos gera mais alertas, e a leitura de risco é aproximada, por palavras-chave. Marque aos poucos e confira os primeiros resultados antes de marcar a carteira inteira.
- A sugestão só existe se (a) o processo já foi consultado no DataJud (é dele que vem a classe) e (b) o nosso cliente foi identificado nas partes. Sem isso, o processo aparece na lista sem sugestão. Se o cliente aparece nos dois polos, o programa também não sugere: confira.
- O polo nem sempre diz quem executa quem (reconvenção, cumprimento de sentença em ação com polos invertidos, litisconsórcio). Por isso a aceitação é sua.
- Desfazer devolve a posição, mas não restaura o histórico de avisos já enviados por e-mail: um processo restaurado pode voltar a gerar aviso.
- Ainda não existe: sugestão de retirada quando o processo se encerra, nem regra "este cliente é sempre exequente" (ficaram para uma próxima versão, justamente pelo risco de erro: o mesmo cliente pode ser executado em outro processo).


39. CNJ INSTÁVEL, FILA DE ERROS E REGISTRO BAIXÁVEL (v0.8.3.1)

Por que existe: em 27/11/2026 a varredura terminou com 181 de 205 processos em "erro". O log mostrou erro 504 (tempo esgotado no servidor do CNJ) em consultas em lote do TJRJ e erro 429 (limite de requisições). O programa antigo marcava como erro TODOS os processos do lote quando o lote falhava por problema do servidor.
O que mudou:
- Erro 5xx ou tempo esgotado em um lote: o lote é dividido ao meio e tentado de novo. Se o servidor continuar falhando (duas falhas seguidas), o programa PARA de consultar por 15 minutos e deixa os processos como "pendentes", sem marcar erro. Nenhum dado é perdido.
- Durante a pausa, nenhum novo ciclo automático insiste no CNJ. O botão manual de consulta ignora a pausa.
- Um processo que falha sozinho (enquanto os outros funcionam) fica com erro e é tentado de novo com intervalos crescentes (2, 5, 15, 30 e 60 minutos). Depois de 2 falhas seguidas ele vai para o FIM da fila, para não atrasar os demais.
- Painel inicial: a linha da varredura agora diz "DataJud X ok de Y (Z com erro)" e informa se há pausa em curso e até que horas.
Registro (log): agora guarda até 60 MB (6 arquivos de 10 MB, em vez de 3 MB) e registra, ao final de cada ciclo, um resumo por tribunal (ok, erro, adiados) e as pausas. Em Sobre > Registro: "Ver as últimas 5.000 linhas" (na tela) e "Baixar o registro completo (.txt)" (salva o arquivo no computador, com data e hora no nome; é só anexar ao chat). O registro não contém chave da API nem senha.
Limites: o 504 vem do servidor do CNJ; o programa só deixa de piorar a situação, não a resolve. Se o CNJ ficar fora do ar por horas, os processos ficam pendentes até ele voltar. Esta correção foi testada com um servidor simulado, não com o CNJ real.


40. PROCESSOS RELACIONADOS: APENSOS, RECURSOS E CORRELATOS (v0.8.4)

Para que serve: ligar, dentro do programa, processos que têm relação entre si, mesmo em varas ou tribunais diferentes, e fazer a novidade de um apenso ou recurso aparecer também no processo principal.
Tipos de vínculo:
- Apenso: o processo é apenso (ou incidente em autos apensos) de outro, que é o principal.
- Recurso: o processo é recurso em autos próprios (por exemplo, agravo de instrumento) de outro, que é o principal. Recurso que corre nos mesmos autos (apelação) não precisa de vínculo, porque o número não muda.
- Correlato: os processos se relacionam por outra razão (conexão, mesmo contrato, mesma causa de pedir, cumprimento de sentença etc.). A RAZÃO é obrigatória e você pode editá-la depois.
Como vincular: abra o Histórico do processo > quadro "Processos relacionados" > "Vincular processo". Escolha o tipo, o sentido (quem é o principal), o outro processo (da lista ou digitando o número CNJ completo) e, se quiser, uma observação. Todo vínculo é criado por uma pessoa; o programa nunca vincula sozinho.
Editar e desfazer: em cada vínculo há "Editar" (muda o tipo, a razão ou inverte o sentido) e "Desfazer vínculo". Depois de desfazer aparece, por 15 segundos, o botão "Desfazer" no canto inferior esquerdo, que restaura o vínculo.
O que o vínculo faz:
- Quadro "Processos relacionados" nos dois processos, com número (clicável), tipo, razão, último andamento, quem criou e quando, e quem alterou por último e quando.
- Alerta cruzado: andamento ou publicação NOVOS de um apenso ou recurso aparecem também no principal (selo vermelho na lista, aviso no quadro do Histórico e uma linha no e-mail citando o processo principal). Se o apenso é apenso de outro apenso, o aviso sobe até o principal. O alerta some quando as novidades do apenso/recurso forem vistas ou tratadas. A novidade vai só do apenso/recurso para o principal, nunca no sentido contrário.
- Correlato não troca informação alguma: só guarda a relação e o atalho para abrir o outro processo.
- Filtros: nada fica escondido. Cada processo continua aparecendo como antes e o selo "🔗 N relacionados" aparece ao lado. Quando mais de um processo da mesma família cai no resultado de uma busca ou filtro, eles aparecem em sequência (principal primeiro) e com uma marca dourada na lateral. Processos da família que não casam com o filtro NÃO são trazidos para a lista. O filtro "Com novidades" também inclui o principal que tem novidade em apenso/recurso.
- Processo ainda não cadastrado: dá para vincular digitando o número. O vínculo fica "pendente" e passa a valer sozinho quando o processo for cadastrado; no quadro há o botão "Cadastrar processo" (cadastra sem monitoramento diário).
- Processo arquivado ou removido: o vínculo NÃO é apagado. Ele aparece marcado como "arquivado" ou "ainda não cadastrado".
- Auditoria (Equipe > Auditoria): cada criação, edição, remoção e restauração registra quem fez, o que mudou (antes e depois) e a data e hora.
Proteções: o programa recusa vínculo de um processo com ele mesmo, vínculo repetido entre os mesmos dois processos e vínculo que formaria um ciclo (A recurso de B e B recurso de A). Números com dígito verificador inválido também são recusados.
Limites e cuidados:
- O quadro mostra os vínculos diretos de cada processo; o alerta, porém, sobe toda a cadeia até o principal.
- "Risco de penhora por família" NÃO existe (decisão de projeto): cada processo continua avaliado sozinho.
- Ainda não há sugestão automática de vínculos (prevista para a v0.8.5, sempre dependendo da sua aceitação).
- Um processo com vários vínculos mostra todos; um processo pode ter mais de um principal, se você assim registrar.
- Esta versão foi testada com dados fictícios (inclusive com os números de processo que você informou como exemplo), não com consultas reais ao CNJ.


41. SUGESTÕES DE VÍNCULO E RELATÓRIO DE DIAGNÓSTICO (v0.8.5)

O que faz: procura, nos andamentos (DataJud) e nas publicações (DJEN) que o programa JÁ guardou, números de outros processos citados no texto, e sugere vínculos (apenso, recurso ou correlato). Não consulta nada na internet: use antes "Atualizar só o DJEN agora" para trazer publicações novas.
Como usar: aba Processos > "Sugestões de vínculo…". Cada sugestão mostra os dois processos, o tipo sugerido, o sentido (quem é o principal, com o botão ⇄ para inverter), a confiança (alta, média ou baixa), quantas vezes o número foi citado e o trecho do texto. Marque as que quiser e use "Aceitar as marcadas" (antes, ajuste o tipo, o sentido e, no correlato, a razão) ou "Recusar as marcadas" (a recusa é lembrada e o par não volta a ser sugerido). Nada é vinculado sem a sua aceitação. Vínculos aceitos ficam marcados como "sugestão aceita" no quadro e na auditoria, e podem ser editados e desfeitos como os manuais.
Como o programa decide (aproximado):
- Procura números no padrão CNJ com dígito verificador válido, diferentes do próprio processo.
- Lê o trecho em volta do número: "processo de origem", "autos principais", "apensado ao" indicam que o processo do texto é o apenso/recurso do número citado (confiança alta); "agravo", "recurso", "apelação" sugerem recurso; "apenso", "embargos", "incidente" sugerem apenso. Quando só um dos dois números é de 2º grau do TJRJ (final .0000) e o texto fala em recurso, o de 2º grau é o recurso (confiança média). Sem nenhuma pista, a sugestão sai como correlato com confiança baixa.
- Só lê processos ativos. Pares já vinculados (ou vinculados e desfeitos) ou recusados não voltam.
Relatório de diagnóstico (.txt): botão "Baixar relatório de diagnóstico" na mesma janela. Mostra (1) para cada vínculo que você cadastrou, se os textos guardados citam o outro processo (é o teste de quanto a leitura automática ajudaria), (2) os pares citados nos textos e ainda sem vínculo e (3) os processos sem nenhum texto guardado, para você não confundir "sem vínculo" com "sem dados". O arquivo contém trechos de publicações: confira antes de enviar a alguém.
Limites e cuidados:
- A leitura é por palavras-chave e erra: um número citado pode ser de um precedente ou de outro caso, e o sentido (quem é o principal) pode vir invertido. Por isso a aceitação é sua, e a confiança baixa/média pede conferência do trecho.
- O DJEN só traz comunicações de intimação: se o texto de um recurso não cita o processo de origem, o programa não tem como descobrir. O vínculo manual continua sendo o caminho principal.
- Mostra, no máximo, as 300 sugestões mais fortes de cada vez.
- Esta versão foi testada com textos fictícios. A taxa de acerto com seus processos reais só se conhece rodando o relatório de diagnóstico.


42. MODO CELULAR (v0.8.6)

O que é: a mesma página, aberta no navegador do celular (Android/Chrome), muda de aparência sozinha quando a tela é estreita. Não é um aplicativo separado nem outra base de dados: é o mesmo programa e os mesmos dados.
Como funciona: barra fixa embaixo com Início, Gestão (administradores), Calendário, Publicações e "Mais ⋯". Em "Mais" ficam Processos, Histórico, Risco de penhora, Filtros, Adicionar, Equipe, Configurações, Aparência e Sobre. A tela Sobre (licença, termos, privacidade, créditos, versão) está sempre ali.
Listas (Processos, Publicações, Filtros, Equipe) aparecem como cartões em vez de tabelas. Janelas abrem em tela cheia. Botões e campos são maiores. No Calendário, os filtros ficam recolhidos no botão "Filtros".
Para o celular alcançar o programa é preciso que o computador esteja ligado e acessível (rede/servidor: versão 0.8.7). Instalar como ícone na tela inicial também fica para a 0.8.7 (exige HTTPS).
Limites: testado em tela simulada (360×800 e 412×915), não em aparelho real. Tabelas largas de Gestão rolam para o lado. Configurações é longa no celular: use com calma. Se algo ficar ruim, avise qual tela e o que aconteceu.


43. TAMANHO DO TEXTO E AJUSTES NO RISCO DE PENHORA (v0.8.6.1)

Tamanho do texto: botões "A−" e "A+" no cabeçalho (ao lado do seu nome) mudam o app inteiro, em 8 passos de 85% a 150%. O padrão (100%) ficou um pouco maior que antes (base de 16 px, textos de apoio com no mínimo 13 px). O passo escolhido fica guardado neste navegador, ou seja, vale por aparelho: o computador e o celular são ajustados separadamente. Em Aparência, "Normal" volta a 100% e "Grande" vai a 120%. Também continua valendo Ctrl + roda do mouse (zoom do navegador), que amplia a página inteira.
Limite: em 150% as tabelas largas rolam para o lado no celular, e o rótulo "Publicações" da barra inferior pode aparecer abreviado.

Risco de penhora: os níveis crítico, alto, médio e baixo só contam processos em que o nosso cliente é o EXECUTADO. Para o EXEQUENTE (credor) aparecem a situação no cartão ("acompanhar" ou "oportunidade") e, agora, o contador "acompanhar (credor)". Quando nenhum processo está marcado como executado, uma frase explica por que os níveis estão em zero.


44. MENU REDUZIDO, MENSAGENS E PEDIDO DE EXCLUSÃO (v0.8.6.2)

Menu: Início, Processos, Calendário, Risco de penhora, Publicações e Apps. As demais telas viraram abas logo abaixo do menu: em Início, "Gestão da equipe" (só administrador); em Processos, "Histórico" e "Adicionar processo"; em Publicações, "Filtros de OAB". O botão com o seu nome abre Aparência, Sobre o programa, Alterar senha e Sair. O botão "Administração" (só administrador) abre Equipe e Configurações. No celular, a barra de baixo mostra Início, Processos, Calendário, Publicações e "Mais", e em "Mais" ficam todas as outras telas e os apps.
Apps: abre, em outra aba, Cálculos de Cobrança, Cobrança Condominial e Administração de Locação. Cada app tem o seu próprio acesso (não há login único). Os endereços estão na chave "apps_externos" do arquivo de configuração (config.json); ainda não há tela para editá-los.
Mensagens (envelope no cabeçalho): o número vermelho soma os pedidos de exclusão pendentes (administrador), as respostas aos seus pedidos e os processos com andamentos ou publicações novas. A janela mostra, nessa ordem, os pedidos de exclusão, as respostas e os processos com novidades (com botão para abrir o histórico). Ao entrar, o administrador recebe um aviso se houver pedido pendente.
Excluir processo: o administrador clica em "Remover", digita EXCLUIR e o processo some da lista na hora, com tudo o que está ligado a ele, e uma cópia fica na Lixeira por 30 dias (seção 48); Arquivar permite reativar. Quem não é administrador clica em "Pedir exclusão": o processo continua normal e o pedido vai para o administrador, que pode Confirmar (exclui; a cópia fica na Lixeira por 30 dias), Recusar (nada muda) ou Aguardar (fica na fila, por exemplo para verificar algo). O solicitante vê a resposta no envelope e clica em "Ok, ciente". Tudo fica na auditoria.
Etiqueta "só cadastro": o processo está cadastrado mas não é consultado todo dia (recebe publicações pelo filtro de OAB). Atenção: a automação pode colocá-lo no monitoramento se a OAB deixar de aparecer nas publicações e houver publicação recente; para impedir, use "Parar de monitorar".


45. FERIADOS E DIAS SEM PRAZO (v0.8.6.3)

Onde: Administração > Configurações > Cálculo de prazo. Sempre entram os feriados nacionais fixos (Leis 662/1949, 6.802/1980 e 14.759/2023). Carnaval, Quarta-feira de Cinzas, Sexta-feira Santa, Corpus Christi, feriados estaduais ou municipais e suspensões por ato do tribunal NÃO entram sozinhos: cadastre-os.
Cadastro: a lista mostra data, nome e "vale para". Incluir, Editar e Excluir gravam na hora (não existe outro botão; o botão "Salvar" lá embaixo é só das demais configurações; o recesso tem o seu "Salvar recesso"). Só administradores alteram; os demais veem.
Vale para: "Nacional" (todos os tribunais) ou "só os tribunais marcados" (grupos: Superiores, Federal, Trabalho, Estadual, Eleitoral, Militar). O tribunal do processo é identificado pelo número CNJ. Quando o tribunal não é identificado (por exemplo, cálculo sem processo), só valem os nacionais e a memória de cálculo avisa — isso encurta o prazo, que é o lado mais seguro.
Feriados móveis: informe UMA data (terça-feira de Carnaval, domingo de Páscoa ou Corpus Christi); o programa calcula as outras, confere o dia da semana e se bate com a Páscoa do ano (se não bater, avisa e não grava). Cadastra Carnaval (segunda e terça), Quarta-feira de Cinzas (sempre; expediente parcial não conta prazo), Sexta-feira Santa e Corpus Christi, com a abrangência escolhida; dá para desmarcar os que não quiser. Pode repetir sem duplicar. Depois cada dia pode ser editado ou excluído.
Antes de cadastrar, confira o ato do tribunal de cada ano: o programa não sabe quais dias o seu tribunal declarou sem expediente. A lista antiga (texto livre) é convertida sozinha em feriados nacionais na primeira abertura.
O calendário mostra todos os feriados cadastrados, com a sigla dos tribunais quando não forem nacionais. Os prazos e o risco de penhora usam o tribunal de cada processo.


46. SERVIDOR, BACKUP E TROCA DE COMPUTADOR (v0.8.7)

Quando usar: o Monitor roda em UM computador (o servidor) e as outras pessoas abrem o endereço dele no navegador, com login e senha de cada uma. Primeiro em um computador de teste; depois, no definitivo. Nunca rode o programa em dois computadores ao mesmo tempo sobre o mesmo banco de dados.

Arquivos desta versão (na pasta do programa):
- iniciar-servidor.bat: abre o Monitor em modo servidor (acessível pela rede), sem abrir janela de painel, e o reinicia sozinho se ele parar (espera 15 s). Para encerrar de vez, feche a janela preta.
- instalar-inicio-automatico.bat: cria no Windows uma tarefa que roda o iniciar-servidor.bat 30 segundos depois que o usuário entrar no Windows. remover-inicio-automatico.bat desfaz.
- restaurar.bat: restaura o arquivo de migração (veja abaixo). Só com o Monitor FECHADO.

Passo a passo no computador servidor:
1) Instale o Python 3.9 ou mais novo (python.org, marcando "Add python.exe to PATH") e copie a pasta do programa.
2) Dê dois cliques em iniciar-servidor.bat. Na primeira vez, crie o administrador com o código mostrado na janela preta. Se o Windows perguntar sobre o Firewall, permita em "Redes privadas".
3) A janela mostra o endereço da rede (algo como http://192.168.x.x:8765). Esse endereço também aparece em Administração > Servidor e backup > "Servidor e troca de computador". Nos outros computadores e nos celulares (mesmo Wi-Fi), abra esse endereço.
4) Ainda nessa tela, em "Endereços permitidos", você pode listar os nomes/IPs aceitos (por exemplo, o IP do servidor). Qualquer outro endereço passa a ser recusado. O próprio servidor (localhost) sempre entra, então você não se tranca para fora. Se o IP do servidor mudar, ajuste a lista no próprio servidor.
5) Para o servidor ligar sozinho: dê dois cliques em instalar-inicio-automatico.bat (se falhar, botão direito > Executar como administrador). Atenção: ele inicia quando o USUÁRIO ENTRA no Windows. Para voltar sozinho depois de uma queda de energia, o Windows precisa entrar sozinho nesse usuário (entrada automática, que reduz a segurança do computador: use só em computador do escritório, em local protegido) e a suspensão automática deve estar desligada (Configurações do Windows > Sistema > Energia: "Suspender" = Nunca quando ligado na tomada). Os nomes exatos dos menus variam conforme a versão do Windows. Isso não foi testado por mim em Windows real.
6) Backup: em Administração > Servidor e backup > "Backup e pasta de dados", aponte a pasta dos backups para uma pasta do Dropbox (fora da pasta de dados). A cada backup o programa confere se a cópia abre e passa no teste de integridade; se não passar, o arquivo recebe o final .INVALIDO e o erro vai para o log.

Avisos e página de saúde: a cada 10 minutos o programa confere (a) se o backup diário está atrasado (mais de 30 h) e (b) se nenhum processo foi consultado há mais de 36 h (ou 3 intervalos). Havendo problema, aparece em "Servidor e troca de computador" e, com o e-mail ativado, é enviado 1 e-mail por problema por dia. Além disso, se o servidor iniciar depois de um encerramento sem aviso (queda de energia, janela fechada à força, travamento), ele envia um e-mail "servidor reiniciado". A página /saude (sem login e sem dados de processos) responde "ok" ou erro 503: outro computador ou um serviço de monitoramento pode consultá-la.
Limite importante: se o programa ou o computador parar de vez, ele não consegue avisar ninguém. Quem protege disso é o reinício automático e a tarefa do Windows; para ser avisado de uma parada total, é preciso algo fora do servidor (por exemplo, abrir /saude de outro lugar), que ainda não está montado.

Trocar o servidor de computador: (1) no servidor antigo: Administração > Servidor e backup > "Baixar arquivo de migração (.zip)". (2) No computador novo: copie a pasta do programa, instale o Python, dê dois cliques em restaurar.bat e arraste o .zip para a janela. O programa confere o arquivo, guarda numa pasta "antes-da-restauracao-..." o que já existia e então troca o banco e as configurações. (3) Abra o iniciar-servidor.bat no computador novo, entre e digite de novo a senha do e-mail (ela não vai no arquivo, por segurança). (4) Só depois feche o programa no computador antigo e remova o início automático dele. O arquivo contém todos os dados (processos, usuários, anotações): guarde como documento confidencial e apague depois.

Instalar como app (celular/computador): a página tem ícone e manifesto. No Chrome do Android, em endereço http comum de rede local o Chrome costuma oferecer só "Adicionar à tela inicial" (atalho); a instalação completa como app exige endereço HTTPS (veja a seção 18 e o acesso remoto, que ainda será montado). O programa não guarda dados de processos no aparelho por esse mecanismo.

Limites: nada disto foi testado em Windows real (tarefa agendada, reinício, entrada automática, Firewall); o ambiente de desenvolvimento só testou migração, saúde, endereços permitidos e os arquivos do app instalável com dados fictícios. Acesso remoto por 4G (Tailscale) e segurança extra (2FA, limite de tentativas) ficam para a v0.9.


47. PARTES NO EVENTO, BOTÃO VOLTAR E "SERVIDOR E BACKUP" (v0.8.7.1)

Partes na tela do evento: ao escolher (ou abrir um evento que já tem) um processo, aparece abaixo do campo "Processo" o resumo "Nosso cliente" e "Parte contrária" (sem advogados). Os nomes vêm da leitura automática das publicações do DJEN e podem estar incompletos; quando a parte contrária não é conhecida, o programa avisa em vez de deixar em branco. Para corrigir, use "Editar dados" no Histórico do processo. O botão "Ver histórico do processo" abre o Histórico; se o evento tiver alterações não salvas, o programa pergunta antes.
Voltar: quando você chega a uma tela a partir de outra (por exemplo, de uma publicação para o Histórico), aparece abaixo do menu o botão "← Voltar para <tela anterior>". Ele devolve você à tela e ao processo em que estava, na mesma posição da rolagem. O botão voltar do navegador (e Alt+←) e o botão voltar do celular Android fazem o mesmo. Na primeira tela depois do login o botão não aparece; voltar além disso sai do programa, como em qualquer site. Janelas abertas por cima (como o evento) não entram nessa pilha.
Servidor e backup: agora é um item próprio do menu Administração (no celular, em "Mais"). Ali ficam o estado do servidor, os endereços permitidos, o arquivo de migração e o backup diário (antes ficavam no fim da tela Equipe).


48. LIXEIRA (v0.8.8)

O que vai para a lixeira: todo processo excluído (pelo administrador ou por pedido de exclusão confirmado) e todo compromisso excluído. A cópia do processo leva junto os compromissos, publicações, andamentos, anotações e partes. A cópia fica 30 dias e depois é apagada sozinha (a verificação roda a cada hora, com o programa aberto). Ela fica no mesmo banco de dados, portanto entra nos backups e no arquivo de migração.
Onde ver: menu Administração > Lixeira (só o administrador). Cada linha mostra o que foi, quem excluiu, quando, em quantos dias será apagada e o que está guardado. "Restaurar" devolve tudo como estava (mesmo número interno); "Apagar de vez" elimina a cópia na hora, sem volta.
Quando a restauração é recusada: se o mesmo número de processo já foi cadastrado de novo (o programa não junta dois cadastros; exclua o novo ou apague a cópia antiga); se o compromisso era de um processo que não existe mais (restaure o processo primeiro, que já traz os seus compromissos). Se o tipo do compromisso foi removido depois, ele volta com o primeiro tipo disponível.
Ao cadastrar um número que está na lixeira (cadastro manual, a partir de publicações, vínculos ou descobertos): o programa NÃO cadastra sozinho; mostra quem excluiu, quando e o que há na cópia, e pergunta: Restaurar (só o administrador), Recadastrar do zero (cadastro novo, sem compromissos, anotações, publicações e andamentos antigos; a cópia antiga continua na lixeira até vencer e não poderá mais ser restaurada por cima) ou Cancelar. Na importação de planilha, os números que estão na lixeira ficam de fora e a tela avisa; marque "Recadastrar também os que estão na lixeira, do zero" para incluí-los.
Limites: a lixeira não guarda configurações, usuários, filtros de OAB nem publicações de filtro (só o que pertence ao processo ou ao compromisso). Excluir o próprio arquivo de dados não passa pela lixeira. Testada só em ambiente de desenvolvimento (restauração, conflito, vencimento, backup); não testada com um banco grande real.


49. CARGA DE TRABALHO (v0.8.8)

Onde: aba "Carga de trabalho" (em Início). Administrador vê todos os usuários, a linha "(sem responsável)" e o total; os demais usuários veem só a própria carga.
Agenda prevista: compromissos EM ABERTO por responsável. "Atrasados" são os com data anterior a hoje; depois, uma coluna por semana a partir de hoje, até 7, 15, 30, 60 ou 90 dias (a escolha é sua), o total e a quebra por tipo (audiência, prazo fatal etc.). Concluídos e cancelados não entram. Clique em um número para abrir o Calendário em lista, já filtrado (responsável, período e "só em aberto").
Relatório do passado: período de 30, 90, 180 dias, 12 meses ou datas à escolha (até 10 anos). Por pessoa: compromissos no período (pela data do compromisso, sem cancelados), concluídos no prazo, concluídos com atraso (e o atraso médio em dias), em aberto e vencidos, em aberto a vencer, cancelados, % no prazo, concluídos por ela, criados por ela, publicações tratadas e levadas a análise por ela, anotações que escreveu, processos sob sua responsabilidade hoje e a quebra por tipo.
Exportar: "Baixar CSV (Excel)" (separador ponto e vírgula, abre direto no Excel em português) e "Imprimir / salvar em PDF" (abre a impressão do navegador, em folha A4 deitada, só com a tabela escolhida; em "Destino", escolha "Salvar como PDF"). Cada exportação fica na auditoria.
Como ler (limites): (1) o compromisso é atribuído ao responsável ATUAL; se mudou de dono, o passado dele aparece com o dono de hoje, porque o programa não guarda quem era o responsável em cada data. (2) "% no prazo" = concluídos no prazo ÷ (concluídos no prazo + concluídos com atraso + em aberto e vencidos). (3) "Concluído no prazo" compara o dia em que alguém clicou em Concluir com a data do compromisso; se o trabalho foi feito antes e só marcado depois, aparece como atraso. (4) Contagem não mede esforço nem horas: uma audiência pesa mais que uma diligência; use a quebra por tipo. (5) É apoio para distribuir o trabalho, não avaliação de desempenho; avise a equipe de que o relatório existe. (6) Usuário inativado aparece como "(inativo)" só para o administrador e só se tiver dados no período. Testada em ambiente de desenvolvimento com dados fictícios; não testada com a rotina real da equipe.


50. AGENDA POR TAREFA, CALENDÁRIO DIA/SEMANA E ENVELOPE (v0.8.9)

Quem vê o quê: todos veem todos os processos. O administrador é o responsável por eles e PASSA TAREFAS (compromissos) para a equipe. Na agenda, o usuário comum só vê as tarefas atribuídas a ele (e as que ele mesmo criar, que ficam com ele). Vale no calendário, na lista, no arquivo .ics, nos lembretes, no início e na linha do tempo do processo. O usuário comum não escolhe responsável e não passa tarefa a outra pessoa. ATENÇÃO: compromisso SEM responsável só o administrador enxerga (use o filtro "(sem responsável)" para atribuir); compromissos criados antes da v0.8.9 sem responsável somem para os usuários comuns até serem atribuídos.
Calendário: além de Mês e Lista, há Semana e Dia. Setas ‹ › andam um dia, uma semana ou um mês; "Hoje" volta; "+ Compromisso" em cada dia já abre com a data. Os atrasados em aberto aparecem em bloco próprio no topo. "Imprimir / PDF" abre a impressão do navegador (A4; deitada no mês) com o cabeçalho do escritório e quem emitiu.
Envelope (ícone de mensagens): três blocos. (1) Publicações de processos NÃO cadastrados, que chegaram pelos filtros (OAB, CPF/CNPJ, texto): botão "Cadastrar e monitorar". (2) Processos cadastrados mas NÃO monitorados diariamente, com novidade: botão "Monitorar". (3) Processos monitorados com andamento ou publicação nova. Em cada item: "Marcar como visto" (sai da contagem e fica esmaecido); "Marcar todos como vistos" no bloco; "Limpar vistas da lista" (some da lista); a caixa "Mostrar também os já vistos" traz de volta. O "visto" é SÓ SEU: não afeta o envelope dos colegas, e nada é apagado do processo (andamentos e publicações continuam no histórico). Se chegar novidade depois, o item volta a pendente.
Limites: não testado com publicações reais do DJEN nem em celular Android real; só aparecem aqui publicações que citam o filtro cadastrado.

51. TAREFA ABERTA A MAIS PESSOAS E TAREFA CONCLUÍDA (v0.8.9.1)

No evento, o quadro "Quem enxerga esta tarefa" permite abrir a tarefa a "Todos os usuários" e/ou marcar uma ou mais pessoas. O responsável e o administrador sempre enxergam; o administrador vê tudo o que os usuários criam. Quem recebe a tarefa assim só consulta (não edita, conclui nem exclui). Quem altera, conclui, reabre ou exclui: o administrador, o responsável ou quem criou. O responsável continua sendo UMA pessoa (os lembretes por e-mail saem só para ele); passar a tarefa a outra pessoa continua sendo do administrador. Quem não é administrador pode abrir a visibilidade das próprias tarefas.
Tarefa concluída não some: fica no calendário e nas listas com o título riscado e a etiqueta "concluído" (no filtro "Em aberto + concluídos", que é o padrão; "Só em aberto" as esconde). Concluída ou cancelada também pode ser editada (por exemplo, corrigir a observação), reaberta ou excluída (a exclusão vai para a lixeira de 30 dias).


52. RELATÓRIOS, PAUTA E DADOS DO ESCRITÓRIO (v0.8.10)

Configurações > Dados do escritório (só o administrador altera): nome, CNPJ/CPF, OAB, endereço, telefone, e-mail, site e logotipo (PNG ou JPG). Aparecem no cabeçalho dos relatórios impressos e do Excel.
Início > Relatórios. Relatório de processos: marque e ordene as colunas, escolha os filtros (situação, cliente, tipo, tribunal, ajuizamento, dias sem movimentação etc.), clique em Gerar na tela, Baixar Excel ou Imprimir / salvar em PDF (na janela de impressão, escolha "Salvar como PDF"). Os modelos salvos valem para toda a equipe. Não há coluna de "responsável" por processo.
Pauta de audiências e diligências externas: período, só com hora marcada, incluir concluídos e tipos. Por padrão entram os tipos marcados "exige presença" (Audiência e Perícia; o administrador muda em Calendário > Tipos de evento). Mostra modalidade (presencial, virtual, híbrida), local/link e avisos: conflito de horário (considera 1 hora por compromisso), falta de link ou de local, e os sem hora marcada. A pauta respeita quem enxerga cada tarefa.
Dados do processo (Editar dados do processo): data de ajuizamento (vem do DataJud; pode corrigir à mão), valor da causa (sempre manual) e comarca (automática só para o TJRJ, pelo número; se não constar, preencher à mão). Aparecem também os dias sem movimentação.

53. ESTATÍSTICAS E COMARCAS (v0.8.11)

Estatísticas (tela inicial, só administrador): processos por cliente (10 maiores + "Outros"), por tipo/classe e, mês a mês, quantos foram cadastrados e quantos encerrados (arquivados). Escolha ativos, todos ou arquivados e o número de meses. "Cadastrados" é a data em que o processo entrou no programa. "Encerrados" só conta arquivamentos feitos a partir da v0.8.11; os anteriores aparecem como "sem data".
Comarcas (Configurações > Comarcas, só administrador): lista os códigos de foro (J.TR.OOOO) dos processos cadastrados. Digite o nome do foro e clique em Salvar; vale para todos os processos com o mesmo código e tem prioridade sobre a tabela embutida. Abaixo de cada código aparecem pistas: órgãos das publicações do DJEN já coletadas e o órgão do DataJud (clique para copiar para o campo). "Verificar no DJEN agora" consulta o DJEN na hora (até 3 processos do código) e mostra os órgãos informados. São só pistas; confira antes de salvar. "Remover meu nome" volta à tabela embutida.
Dados do escritório e logotipo: continuam em Configurações > Dados do escritório (campos e upload do logotipo, só administrador).
