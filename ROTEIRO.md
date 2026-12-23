# Monitor de Processos — roteiro, decisões e adiamentos

Registro mantido para retomar o projeto sem perder o contexto. Última atualização: 01/12/2026 (v0.8.6 modo celular entregue; próxima: v0.8.7 servidor).

## Contexto
- App em Python (só biblioteca padrão) + SQLite + painel web (static/index.html). Consulta DataJud e DJEN (Comunica PJe). Equipe de 5 pessoas; substitui o Gojur.
- Hoje roda no PC do usuário; o plano é um computador Windows do escritório sempre ligado como servidor único, com os demais acessando pelo navegador (PC e celular Android).
- Sem instalador .exe (Windows 11 bloqueia). Distribuição: pasta + iniciar.bat + Python oficial 3.9+.

## Entregue
- v0.8.3 — marcação de penhora facilitada. v0.8.3.1 — CNJ instável não vira erro em massa; reincidentes no fim da fila; log baixável.
- v0.8.4 — processos relacionados (apenso, recurso, correlato): vínculo sempre criado por pessoa; alerta ao principal (apenso/recurso, subindo a cadeia); correlato só guarda relação e link; auditoria com data e hora; vínculo sobrevive a arquivamento/remoção.
- v0.8.11 — estatísticas da carteira (admin), comarcas editáveis com pistas do DJEN.
- v0.8.10 — campos do processo (ajuizamento, valor da causa, foro), Dados do escritório, Relatórios (processos e pauta), Excel/PDF.
- v0.8.9.1 — tarefa visível a todos/várias pessoas, concluída riscada e editável/excluível.
- v0.8.9 — agenda por tarefa (visibilidade no servidor), calendário Dia/Semana, envelope (não cadastrado/não monitorado, visto por usuário). Próxima: v0.8.10.
- v0.8.8 — lixeira de 30 dias (processos e compromissos; pergunta restaurar/recadastrar), aba Carga de trabalho (agenda prevista + relatório do passado, CSV e PDF), LEIA-ME do pacote sem instalador.
- v0.8.7.1 — partes no evento, botão Voltar (+ navegador/Android), aba Servidor e backup.
- v0.8.7 — servidor: iniciar-servidor.bat com reinício, tarefa agendada ao entrar no Windows, /saude + e-mail (backup atrasado, sem consultas, reinício sem aviso), endereços permitidos, migração (exportar/restaurar), conferência do backup, PWA. NÃO testado no Windows real.
- v0.8.6.3 — feriados cadastráveis (salvar/editar/excluir), por tribunal, móveis a partir da Páscoa/Carnaval/Corpus; o cálculo de prazo usa o tribunal do número do processo.
- v0.8.6.2 — menu reduzido (6 botões + Leads quando existir), Apps, envelope de mensagens, pedido de exclusão com decisão do administrador, etiqueta "só cadastro".
- v0.8.6.1 — tamanho do texto (A−/A+, 85–150%) e ajuste de clareza da aba Risco de penhora (contador "acompanhar").
- v0.8.6 — modo celular (barra inferior, cartões, tela cheia); testado só em tela simulada.
- v0.8.5 — sugestões de vínculo a partir dos textos guardados (aceitar/editar/recusar) e relatório de diagnóstico .txt.

## Decisões do usuário
- Vínculos: três tipos (cumprimento de sentença = correlato com razão); nada automático; filtros não ocultam nada (família em sequência só entre os que já casam com o filtro); NÃO haverá risco de penhora por família.
- Alerta cruzado só do apenso/recurso para o principal; nunca o inverso; correlato não troca informação.
- DJEN: frequência diária (padrão 24 h a partir da v0.8.6).
- Celular: Android. Abas prioritárias: 1 Início, 2 Gestão, 5 Calendário, 7 Publicações; 12 Aparência e 13 Sobre (Sobre obrigatória: licença, termos, privacidade, créditos, versão); 3, 4, 6, 8 úteis; 9, 10, 11 só se funcionarem bem no celular.
- Backup automático diário (API de backup do SQLite) para pasta do Dropbox: antecipado para a v0.8.7.

## Próximas versões (ordem)
1. v0.8.6 — modo celular (layout; teste em aparelho real é do usuário).
2. v0.8.7 — servidor: tarefa agendada ao iniciar o Windows, página de saúde e aviso por e-mail, backup diário, lista de Hosts permitidos, cookie Secure com HTTPS, ícone/instalação como app (PWA), instruções passo a passo.
3. Piloto de 1 a 2 semanas com a equipe.
4. Plano aprovado em 23/12/2026 (ordem de implementação; ver decisões em 23/12 no HISTORICO):
   ETAPA 1 (v0.8.9) — ver e controlar o dia a dia:
   0) Regra de visibilidade: o Admin é responsável por todos os processos e delega TAREFAS; todos veem todos os processos, mas na agenda o usuário comum só vê as tarefas que lhe competem (valer no servidor: calendário, lista, .ics, lembretes, início, processo).
   1) Calendário em lista por Dia e por Semana (setas ‹ ›, Hoje, atrasados no topo, imprimir).
   2) Envelope: "não monitorado" (botão Monitorar) e "não cadastrado" (botão Cadastrar); marcar visto (individual e todas); ocultar vistas sem apagar o histórico; "visto" POR USUÁRIO; separar por tipo.
   ETAPA 2 (v0.8.10) — base de dados e relatórios: 3) guardar data de ajuizamento (DataJud) e reconsultar; valor da causa manual; foro/comarca derivado do número CNJ (tabela de fonte oficial); "consultado em" e dias sem movimentação. 4) Dados do escritório (EXIGIR o modelo de cabeçalho dos apps de vistoria/cálculos antes de começar). 5) Relatório de processos personalizável (colunas escolhidas, filtros, modelos salvos; sem coluna "responsável"). 6) Pauta de audiências/diligências externas (tipos que exigem presença, modalidade e link, conflito de horário). 7) Saída em .xlsx (sem biblioteca) e PDF pela impressão do navegador, com cabeçalho do escritório e auditoria.
   ETAPA 3 (v0.8.11) — estatísticas na página inicial, SÓ ADMIN (gráficos em SVG): por cliente (padronizar nomes), por tipo/classe (famílias editáveis), novos por mês (data de ajuizamento), encerrados por mês (registrar data de arquivamento daqui em diante).
   ETAPA 4 (com a v0.9 e depois do piloto): painel "A delegar" do Admin; modelos de compromissos (SÓ SUGERE O PRÓXIMO PASSO, ver decisão); captura por CPF/CNPJ do cliente (campo no cadastro gera os filtros; resultados vão para "descobertos"; só acha publicação que cita o número; taxa de acerto não testada); alerta de possível audiência em publicação sem compromisso; agenda assinável (Google/Outlook, depende de acesso remoto); relatório periódico por e-mail ao cliente.
   ETAPA 5 (já previstas): v0.9 segurança; Leads L1–L4; conector do Claude só admin; histórico de responsável; editor de URLs dos Apps; vigia /saude.
   Financeiro de honorários/êxito/custas/repasses NÃO entra no Monitor (será desenvolvido no app de locações ou no de Cálculos de Cobrança).
   Dentro da etapa 4: v0.9 — segurança: 2FA, limite de tentativas de login, cookies seguros.
5. Proposta (depois do piloto e da v0.9): Conector de leitura para o Claude (proposta de 22/12/2026, só para o administrador): pequeno conector (MCP) com token próprio, somente leitura (ex.: publicações novas, carga da equipe, vencimentos, resumo de processo). Só depois do piloto e da v0.9 (exige token e acesso seguro). Escrita (criar/alterar compromisso) só com confirmação do administrador e registro na auditoria; nunca excluir. Limitar o escopo por causa do sigilo/LGPD (dados de clientes vão ao Claude). Não testado/não iniciado.
6. Depois do piloto (nenhuma decisão tomada): correções da aba Risco de penhora, CPF/CNPJ por cliente na penhora, sugestão de retirada por encerramento, regra "cliente sempre exequente", portal do cliente, IA local.

## Em aberto
- Qual computador será o servidor; acesso remoto (recomendação: Tailscale; preços/limites e HTTPS no plano gratuito a confirmar na página oficial).
- Diagnóstico "risco atual não aparece" na aba Risco de penhora (aguarda print do usuário).
- Resultado do relatório de diagnóstico de vínculos com os 4 pares reais (decide se as palavras-chave da v0.8.5 precisam de ajuste).
- Log da varredura noturna com a v0.8.3.1 (valida a pausa de 15 min, que é palpite).
- Logotipo para fundo claro (ícone do app); fim do recesso `01-19` em Configurações > Cálculo de prazo; ordem da família na lista (recurso colado ao principal).

## Limites conhecidos
- O ambiente de desenvolvimento não alcança DataJud/DJEN: tudo é testado com dados fictícios; validação real é no PC do usuário.
- Tarefa agendada, rede privada e reinício só se validam no computador do usuário.
- O app é de apoio: não substitui a conferência no tribunal nem o controle de prazos.


## Decisões de 16/12/2026 (Leads e outras)
- Leads (a fazer, DEPOIS da v0.8.7: servidor e backup): todos da equipe veem todos os leads por regra, mas cada lead terá um botão "restringir" (só o responsável e o administrador). Entra como 7º botão do menu.
- Exclusão de processo: administrador exclui após digitar EXCLUIR; demais pedem e o administrador confirma, recusa ou aguarda.
- Envelope de mensagens reúne pedidos de exclusão e novos andamentos/publicações.
- Pendências: tela para editar os endereços dos Apps; lixeira com recuperação por 30 dias (FEITA na v0.8.8); backup diário (v0.8.7); cadastro de clientes (para Leads e futuros dados do cliente).
