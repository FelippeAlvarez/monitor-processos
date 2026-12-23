# Monitor de Processos

Programa local (Windows/Linux/macOS, Python 3.9+, apenas biblioteca padrão) que acompanha processos judiciais:

- **DataJud (CNJ)**: movimentações dos processos cadastrados (metadados, com defasagem).
- **DJEN / Comunica PJe (CNJ)**: publicações com o texto, por processo.
- **Filtros de pesquisa no DJEN**: OAB, CPF/CNPJ ou trecho de texto, para detectar publicações novas em processos ainda não cadastrados.
- Painel em `http://127.0.0.1:8765`, alertas por e-mail opcionais, dados somente na máquina/servidor do escritório.
- **Página inicial (v0.6.3)**: aba "Início" com cartões, gráfico dos últimos 14 dias, publicações por situação, tribunais, equipe e listas do que é novo (MANUAL, seção 27).
- **Partes, edição e janela própria (v0.7.4)**: nomes das partes e parte contrária nas abas Processos e Publicações, edição de partes/advogados/vara/comarca/tipo de ação, busca por parte e abertura em janela de aplicativo (MANUAL, seção 32).
- **Dados do processo no Histórico e link do ato (v0.8.2)**: quadro de partes, advogados, vara etc. no topo do Histórico; botão "Abrir no tribunal" nas publicações (MANUAL, seção 37).
- **Marcação de penhora facilitada (v0.8.3)**: seletor de um clique, marcação em lote (seleção ou números colados), sugestões pelo polo do cliente e botão Desfazer (MANUAL, seção 38).
- **Consultas mais robustas e registro baixável (v0.8.3.1)**: falha 5xx/timeout do CNJ não vira "erro" em massa (pausa e pendência), reincidentes vão para o fim da fila, registro de 10 MB com download em .txt (MANUAL, seção 39).
- **Processos relacionados (v0.8.4)**: vínculos entre principal, apensos, recursos e correlatos, com quadro no Histórico, alerta ao principal, desfazer e auditoria com data e hora (MANUAL, seção 40).
- **Sugestões de vínculo e diagnóstico (v0.8.5)**: lê andamentos e publicações já guardados, sugere apensos/recursos/correlatos para você aceitar, editar ou recusar, e gera relatório .txt de diagnóstico (MANUAL, seção 41).
- **Modo celular (v0.8.6)**: barra inferior, listas em cartões, janelas em tela cheia; mesma base de dados (ver MANUAL, seção 42).
- **v0.8.6.1**: botões A−/A+ para o tamanho do texto (app inteiro, 85% a 150%) e contador "acompanhar (credor)" com explicação na aba Risco de penhora.
- **v0.8.6.2**: menu reduzido, botão Apps, envelope de mensagens e pedido de exclusão com decisão do administrador (MANUAL, seção 44).
- **v0.8.6.3**: cadastro de feriados com incluir/editar/excluir, abrangência nacional ou por tribunal, feriados móveis (Carnaval, Cinzas, Sexta-feira Santa, Corpus Christi) a partir de uma data (MANUAL, seção 45).
- **v0.8.7**: modo servidor: iniciar-servidor.bat (reinicia sozinho), início automático com o Windows, página /saude e aviso por e-mail, endereços permitidos, arquivo de migração (exportar/restaurar) para trocar de computador, backup conferido, ícone/instalação como app (MANUAL, seção 46).
- **v0.8.11**: estatísticas na tela inicial (só administrador); Configurações > Comarcas (completar/corrigir o foro por código, com pistas do DJEN e DataJud); data de arquivamento registrada.
- **v0.8.10**: campos do processo (ajuizamento, valor da causa, foro/comarca pelo número, dias sem movimentação); Dados do escritório; aba Relatórios (processos personalizável e pauta de audiências/diligências) em tela, Excel e PDF.
- **v0.8.9.1**: tarefa pode ser aberta a todos e/ou a várias pessoas (quem recebe só consulta; altera o responsável, quem criou ou o administrador); o administrador sempre vê tudo o que os usuários criam; tarefa concluída continua na agenda, com o título riscado e etiqueta "concluído", e pode ser editada, reaberta ou excluída.
- **v0.8.9**: a agenda passa a ser por tarefa (o administrador é o responsável pelos processos e passa tarefas; o usuário comum só vê e mexe nas tarefas dele, também no .ics, lembretes, início e linha do tempo); calendário em lista por Dia e por Semana (setas, Hoje, atrasados no topo, impressão/PDF); envelope com publicações de processos NÃO cadastrados (botão Cadastrar e monitorar), processos NÃO monitorados com novidade (botão Monitorar) e "visto"/"limpar" por usuário, sem apagar histórico.
- **v0.8.8**: lixeira de 30 dias (processos e compromissos; só o administrador restaura; ao cadastrar um número que está na lixeira o programa pergunta se restaura ou recadastra do zero); aba "Carga de trabalho" com agenda prevista e relatório do passado por usuário (CSV e impressão/PDF; cada usuário vê a própria carga e o administrador vê todas); `LEIA-ME-sem-instalador.txt`.
- **v0.8.7.1**: partes (cliente e parte contrária) na tela do evento; botão "← Voltar" e voltar do navegador/Android; item "Servidor e backup" no menu Administração (MANUAL, seção 47).
- **Número do processo como link (v0.8.1)**: em todas as abas, clicar no número abre o Histórico do processo (MANUAL, seção 36).
- **Painel de gestão (v0.8.0)**: aba Gestão (só administrador): carga da equipe, carteira, processos parados, risco/alertas e publicações do DJEN (MANUAL, seção 35).
- **Recesso padrão 20/12 a 19/01 (v0.7.6)**: decisão do escritório; o CPC art. 220 vai até 20/01 (MANUAL, seção 34).
- **Pesquisa no DJEN (v0.7.5)**: na aba Publicações, pesquisa avulsa por OAB, número do processo, nome da parte e período (padrão: hoje), sem gravar nada (MANUAL, seção 33).
- **Risco de penhora (v0.7.3)**: aba "Risco de penhora" (grau baixo/médio/alto/crítico para cliente executado; oportunidade para credor), prazo de pagamento aproximado e avisos por e-mail (MANUAL, seção 31).
- **Prazos e lembretes (v0.7.2)**: "Agendar este prazo" a partir do cálculo (data como sugestão, com memória de cálculo guardada), resumo diário da agenda por e-mail e alarmes no .ics (MANUAL, seção 30).
- **Histórico do processo (v0.7.1)**: aba "Histórico" com linha do tempo única (andamentos, publicações, agenda e anotações), filtros e paginação (MANUAL, seção 29).
- **Agenda e Calendário (v0.7.0)**: aba "Calendário" com visões Mês/Lista, eventos editáveis, tipos configuráveis, filtros, exportação .ics e cartão no Início (MANUAL, seção 28).
- **Instalador com atalho (v0.6.1)**: `Instalar-MonitorProcessos-vX.Y.Z.exe` instala em `%LOCALAPPDATA%\MonitorProcessos` com ícone e atalho; as atualizações trocam só a pasta `app` e nunca tocam nos dados nem no atalho (MANUAL, seção 25; código em `instalador/`).
- **Publicações para a equipe (v0.6)**: situação compartilhada (nova, em análise, tratada) com quem e quando; responsável por processo (com e-mail); cópias idênticas agrupadas (×N); botão "Calcular prazo" em dias úteis, com memória de cálculo (ferramenta de apoio).
- **Diagnóstico do DJEN (v0.5.4)**: o administrador consulta um processo no DJEN e vê o JSON bruto, para conferir como as publicações chegam.
- **Aparência (v0.5.3)**: dois estilos (Claro e Clássico ASA), modo claro/escuro e tamanho do texto, escolhidos por cada usuário; logotipo do escritório; confirmações em janelas próprias.
- **Monitorar ou não (v0.5.2)**: marcação por processo (com motivo) para a consulta diária; OAB automática (entra/sai do monitoramento conforme a sua OAB apareça nas publicações do processo); lote parcial do DataJud tratado sem sobrecarregar a API.
- **Carteira grande (v0.5)**: varredura diária em blocos (cada processo 1x/dia), importação de planilhas, descoberta de processos pela OAB e arquivamento de processos parados.
- **Equipe (v0.4)**: login por usuário, perfis administrador e usuário, registro de atividades, backup diário (pasta local ou Dropbox) e pasta de dados configurável.

> **Apoio, não substituto.** Este programa não substitui intimações, a conferência da publicação oficial nem o controle de prazos.
> A API do DJEN não tem documentação oficial conferida; o formato foi deduzido de respostas reais.

## Uso (resumo)
1. Instale o Python 3.9+ (marque "Add python.exe to PATH" no Windows).
2. Execute `iniciar.bat` (ou `python app.py`). No primeiro acesso, crie o administrador com o código mostrado na janela (manual, seção 17).
3. Para usar pelo celular na mesma rede, execute `iniciar-celular.bat` (seção 16 do manual); para servidor, Dropbox e backup, veja a seção 18.
4. Veja o manual completo em `MANUAL.md` (também na aba **Sobre** do painel).

## Testes
```
python -m unittest discover -s tests
```
Os testes usam APIs simuladas; não acessam o CNJ.

## Licença
Código **proprietário — todos os direitos reservados** (ver `LICENSE`). Publicado apenas para consulta; não há autorização de uso, cópia, modificação ou distribuição sem permissão escrita do titular.

## Documentos
`MANUAL.md` · `TERMOS_DE_USO.md` · `PRIVACIDADE.md` (minutas, a revisar antes de distribuir a terceiros)

© 2026 Felippe Alvarez de Sá

Roteiro, decisões e adiamentos do projeto: ROTEIRO.md
