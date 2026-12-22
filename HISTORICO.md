# Monitor de Processos — HISTORICO.md

Este arquivo existe para que qualquer sessão nova (ou pessoa) retome o trabalho sem depender de conversa antiga. Não contém dados de clientes nem números de processos reais.

## 1. Cabeçalho
- Programa: Monitor de Processos (DataJud + DJEN/Comunica PJe), painel web com SQLite, para a equipe de 5 pessoas da ASA Advocacia; substitui o Gojur.
- Titular (copyright): Felippe Alvarez de Sá. Licença: proprietária (arquivo LICENSE).
- Onde roda: hoje no PC do titular (`iniciar.bat`, celular na mesma rede: `iniciar-celular.bat`, porta 8765). Plano: computador Windows do escritório, sempre ligado, como servidor único.
- Repositório: github.com/FelippeAlvarez/monitor-processos (público — por isso nada de dados de clientes aqui).
- **Versão atual: 0.8.8** (arquivo `sobre.json`, campo `versao`; também README e MANUAL).

## 2. Como retomar
1. Ler este arquivo, depois `ROTEIRO.md` (decisões e pendências detalhadas) e a seção final do `MANUAL.md`.
2. Testes: `python3 -W ignore -m unittest discover -s tests` (cerca de 350 testes, ~150 s; todos devem passar).
3. Tela: abrir o painel (`iniciar.bat`) e conferir em tela larga e em 360–412 px, com texto 85% e 150% (sem rolagem horizontal, sem erro de JavaScript).
4. Ao publicar versão: mudar `sobre.json`, README, MANUAL, este arquivo e fazer commit único com o código.
5. Limite do ambiente de desenvolvimento: não alcança DataJud/DJEN; validação com dados reais só no PC do titular.
6. Só biblioteca padrão do Python (3.9+). Não há instalador .exe (Windows 11 bloqueia): pasta + `iniciar.bat`.

## 3. Mapa do código
| Arquivo | Função |
|---|---|
| `app.py` | servidor HTTP, rotas (nível pub/usu/adm), sessão, API |
| `db.py` | banco SQLite, migrações, remoção em cascata |
| `datajud.py`, `dje.py` | consulta ao DataJud e ao DJEN |
| `monitor.py` | varredura diária em blocos, filtros de OAB, automação |
| `auth.py` | usuários, perfis, senhas, sessões |
| `agenda.py`, `prazos.py`, `lembretes.py` | calendário, cálculo de prazos (feriados nacionais, cadastrados por tribunal, móveis), avisos por e-mail |
| `historico.py`, `gestao.py`, `risco.py` | linha do tempo, painel de gestão, risco de penhora |
| `vinculos.py` | processos relacionados e sugestões de vínculo |
| `pedidos.py` | pedidos de exclusão com decisão do administrador |
| `lixeira.py` | lixeira de 30 dias (processos e compromissos; cópia por chaves estrangeiras; restaurar, descartar, expirar) |
| `carga.py` | carga de trabalho por usuário: agenda prevista e relatório do passado (+ CSV) |
| `importacao.py`, `partes.py`, `agrupar.py` | planilhas, partes, agrupamento de publicações |
| `migracao.py`, `restaurar.py`, `saude.py` | exportar/restaurar (migração entre computadores), checagem de saúde e aviso |
| `iniciar-servidor.bat`, `instalar-inicio-automatico.bat`, `restaurar.bat` | modo servidor no Windows |
| `config.py`, `mailer.py`, `backup.py`, `janela.py` | configuração (inclui `apps_externos`), e-mail, backup, janela |
| `static/index.html` | todo o painel (HTML+CSS+JS em um arquivo) |
| `tests/` | testes automáticos |

## 4. Histórico de versões
| Data | Versão | O que mudou |
|---|---|---|
| 11/11/2026 | 0.3.2–0.3.3 | Monitor DataJud + DJEN, filtros OAB/CPF/CNPJ; modo rede com código de acesso |
| 11/11/2026 | 0.4.0 | Equipe: login por usuário, perfis, auditoria, backup diário |
| 11/11/2026 | 0.5.0–0.5.2 | Varredura diária em blocos, importação de planilhas, OAB, arquivamento, monitorar por processo |
| 16–19/11/2026 | 0.5.3–0.5.4 | Aparência (estilos, claro/escuro); diagnóstico do DJEN |
| 23–24/11/2026 | 0.6.0–0.6.4 | Publicações para a equipe; DJEN separado; página inicial; filtros |
| 24/11/2026 | 0.7.0–0.7.3 | Agenda/calendário, histórico do processo, prazos e lembretes, risco de penhora |
| 25/11/2026 | 0.7.4–0.7.6 | Partes, pesquisa avulsa no DJEN, recesso padrão |
| 26/11/2026 | 0.8.0–0.8.3 | Painel de gestão, links para o histórico, penhora facilitada |
| 27/11/2026 | 0.8.3.1 | CNJ instável não gera erro em massa |
| 30/11/2026 | 0.8.4–0.8.5 | Processos relacionados; sugestões de vínculo e relatório de diagnóstico |
| 01/12/2026 | 0.8.6 | Modo celular; DJEN e filtros diários por padrão |
| 09/12/2026 | 0.8.6.1 | Tamanho do texto (A−/A+) e contador "acompanhar" no risco de penhora |
| 22/12/2026 | 0.8.8 | Lixeira de 30 dias (processos e compromissos; só o administrador restaura; ao cadastrar número que está na lixeira o app pergunta restaurar ou recadastrar do zero); aba "Carga de trabalho": agenda prevista por usuário (7 a 90 dias) e relatório do passado, com CSV e impressão/PDF, cada usuário vendo só a própria carga; LEIA-ME-sem-instalador.txt. Testada só no ambiente de desenvolvimento (397 testes automáticos OK; tela conferida em 1280 e 390 px; impressão só emulada). |
| 16/12/2026 | 0.8.7.1 | Tela do evento mostra nosso cliente e parte contrária do processo; botão "← Voltar" (e voltar do navegador/Android) restaura a tela, o processo e a rolagem; "Servidor e backup" virou item do menu Administração. Testado só em navegador simulado (Chromium), não em celular real |
| 16/12/2026 | 0.8.7 | Modo servidor: iniciar-servidor.bat com reinício, tarefa agendada ao entrar no Windows, /saude e aviso por e-mail (backup atrasado, sem consultas, reinício sem aviso), endereços permitidos, arquivo de migração (exportar/restaurar), backup conferido, ícone/manifesto para instalar como app. Scripts .bat e tarefa agendada: não testados em Windows real |
| 16/12/2026 | 0.8.6.3 | Feriados: cadastro com incluir/editar/excluir gravados na hora, abrangência nacional ou por tribunal, feriados móveis (Carnaval, Cinzas, Sexta Santa, Corpus Christi) a partir de uma data; prazo e risco usam o tribunal do número do processo; correção: o cadastro antigo não tinha botão visível para salvar |
| 16/12/2026 | 0.8.6.2 | Menu reduzido (6 botões + subabas), botão Apps (3 apps do escritório), envelope de mensagens, pedido de exclusão com decisão do administrador, etiqueta "só cadastro"; testes: números de processo fictícios e datas relativas |

## 5. Decisões registradas
- 22/12/2026 — v0.8.8 aprovada pelo titular: "4b e 4d, mais a agenda prevista e o relatório do passado" (editor de URLs dos Apps e vigia externo ficam de fora por ora). Quem vê a carga da equipe: "b" = cada usuário vê a própria carga e o administrador vê todas. Relatório do passado: exportação "os dois" (CSV e PDF). Lixeira: "sim" (processos e compromissos; restauração só pelo administrador); "ao tentarem recadastrar processo que está na lixeira, ao invés de recadastrar automaticamente o app deve alegar disso e perguntar se restaura ou recadastra (sem as informações vinculadas ao cadastro anterior que foi pra lixeira)".
- 17/12/2026 — Servidor na nuvem x PC local: titular perguntou se poderia usar nuvem/pasta do Dropbox. Esclarecido: Dropbox só serve para backup (banco não deve rodar dentro de pasta sincronizada); VPS é possível, mas não testado (Linux, acesso do DataJud/DJEN a partir de datacenter) e exige a segurança da v0.9. Decidiu: "A" = seguir com o PC local e concluir o teste pendente; nuvem fica para depois, se necessário.
- 16/12/2026 — Pedido do titular: a tela do evento "precisa mostrar as partes do processo" (decidiu: sem advogados); "não temos como simplesmente voltar para tela anterior" (decidiu: sim, botão Voltar + voltar do navegador/Android); backup "não achei" (decidiu: item próprio "Servidor e backup" no menu Administração).
- 16/12/2026 — Feriados: "Posso incluir carnaval e outros feriados manualmente… não tem botão para salvar… também precisamos da opção de editar e excluir"; "a inclusão de feriado ser nacional ou atingir um ou mais tribunais, mas não todos"; campo para Carnaval/Páscoa/Corpus Christi em que uma data calcula as outras; "Só há prazos quando o expediente é completo. Quarta de Cinzas entra sempre como feriado para contagem de prazos".
- 01/12/2026 — DJEN diário (pedido do titular: "Djen pode ser diária").
- 09/12/2026 — Botões "A−" e "A+" no cabeçalho; Ctrl+roda já funciona e fica.
- 16/12/2026 — "aprovada redução para 7 botões" (menu agrupado; o 7º será Leads).
- 16/12/2026 — Apps: "todos tem repositório no github… Caso positivo, faça" → verificados os 3 repositórios e páginas; botão Apps abre os três.
- 16/12/2026 — Leads: "todos como regra, mas tem que ter um botão para restringir ao responsável e ao admin" (informação sensível). Será feito DEPOIS do backup (v0.8.7).
- 16/12/2026 — Exclusão: remoção sem arquivamento, com confirmação; se feita por quem não é admin, fica pendente; admin é avisado ao entrar e pode confirmar, recusar ou aguardar.
- 16/12/2026 — Envelope (só desenho, título "mensagens"): pedidos pendentes e novos andamentos.
- Anteriores: vínculos só por ação humana; alerta só do apenso/recurso para o principal; nada de risco de penhora por família; sem instalador .exe.
- 22/12/2026 — Conector do Claude com o programa: titular pediu para registrar a sugestão e decidiu: "O uso será só pelo admin". Fica como proposta para depois do piloto e da v0.9; nada implementado.
- Recusas: ~~sem lixeira de 30 dias por enquanto~~ (feita na v0.8.8, a pedido de 22/12/2026); sem edição dos endereços dos Apps na tela (adiada); vigia externo da página /saude (adiado até a decisão do acesso remoto).
- 16/12/2026 — Servidor: "Iremos gerar o teste em um computador que não será o servidor definitivo… De qualquer modo, temos que ter como mudar o servidor, caso haja troca do PC". Logo a v0.8.7 deve incluir mudança de servidor (exportar e restaurar dados e configuração de forma guiada).
- 16/12/2026 — Repositório: "Processos judiciais são públicos como regra. Só quando estão em segredo de justiça que passam a ser sigilosos… Mantenha o repositório público por enquanto." Decisão do titular; os números antigos ficam no histórico do Git. Ressalva registrada: processos em segredo de justiça, nomes de clientes e dados de acesso nunca devem entrar no repositório.

## 6. Pendências do usuário
000. Testar a v0.8.8 (lixeira: excluir e restaurar; recadastrar número da lixeira; aba Carga de trabalho; CSV e impressão em PDF) com dados reais, além do teste abaixo.
00. Testar a v0.8.7 no PC de teste: iniciar-servidor.bat, endereço no celular, instalar-inicio-automatico.bat + reiniciar o PC, backup no Dropbox, exportar e restaurar; dizer o que falhou.
0. Conferir o ato do TJRJ (e dos demais tribunais usados) sobre Carnaval, Cinzas, Sexta Santa e Corpus Christi de 2027 antes de confiar nos prazos; programa não sabe os atos. Sexta Santa e Corpus Christi vêm marcados por padrão no cadastro móvel (podem ser desmarcados).
1. (resolvida em 16/12: plano da v0.8.7 aprovado.)
2. Acesso remoto: usar Tailscale? (preços/HTTPS a confirmar na página oficial).
3. (resolvida em 16/12: repositório continua público.)
4. Rodar o relatório de diagnóstico de vínculos com os 4 pares reais e enviar o resultado.
5. Enviar o log da varredura noturna (valida a pausa de 15 min, que é palpite).
6. Logotipo para fundo claro.
7. Conferir fim do recesso (`01-19`) e Intervalo = 24 em Configurações.
8. Testar no Android real (não testado) e o envelope com andamentos novos reais (não testado).

## 7. Próximas alterações (em ordem)
1. (FEITA em 16/12, aguardando teste no Windows) v0.8.7 — servidor: tarefa agendada ao entrar no Windows (não é no boot sem login), página de saúde + aviso por e-mail, backup diário (API de backup do SQLite) para pasta do Dropbox, Hosts permitidos, ícone/PWA. Ficaram de fora: cookie Secure (já existe via MONITOR_PROXY + HTTPS) e acesso remoto (Tailscale), pendentes para a v0.9; aviso de parada TOTAL do servidor exige algo fora dele. Primeiro em PC provisório de teste; deve permitir trocar o servidor (exportar/restaurar).
2. Piloto de 1–2 semanas.
3. v0.9 — segurança: 2FA, limite de tentativas.
4. Leads, em fases, só após backup: L1 ficha/contatos/origem/casos/linha do tempo/funil; L2 propostas e checklist de documentos (caminho do Dropbox, não arquivos); L3 virar cliente e ligar ao processo pelo CNJ; L4 lembretes de retorno. Exige tabela `clientes`, botão "restringir", texto de privacidade/LGPD atualizado, detecção de duplicados.
5. Opcionais: editor dos endereços dos Apps; vigia externo de /saude ("sinal de vida" a um serviço de terceiros; pesquisar termos e preços só com autorização).
6. Proposta (depois do piloto e da v0.9): Conector de leitura para o Claude (proposta de 22/12/2026, só para o administrador): pequeno conector (MCP) com token próprio, somente leitura (ex.: publicações novas, carga da equipe, vencimentos, resumo de processo). Só depois do piloto e da v0.9 (exige token e acesso seguro). Escrita (criar/alterar compromisso) só com confirmação do administrador e registro na auditoria; nunca excluir. Limitar o escopo por causa do sigilo/LGPD (dados de clientes vão ao Claude). Não testado/não iniciado.
7. Possível: guardar o histórico de quem era o responsável de cada compromisso (hoje o relatório usa o dono atual).
