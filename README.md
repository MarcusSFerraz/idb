# IDB — Instance Database

Ferramenta de gerenciamento de instâncias PostgreSQL para ambiente de desenvolvimento local (Windows). Automatiza o provisionamento de bancos, aplicação de migrations e execução de scripts, com interface gráfica e suporte a jobs agendados via Windows Task Scheduler.

---

## O que o IDB faz

O IDB centraliza as operações repetitivas do ciclo de desenvolvimento com bancos PostgreSQL:

- **Instanciar** um banco do zero — baixa o backup do servidor, restaura, aplica homologação e deixa pronto para uso
- **Atualizar** bancos existentes com migrations incrementais (próxima-versão) e scripts de desenvolvimento (GFSIS-*.sql)
- **Configurar** WildFly datasource e entrada no `hosts` do Windows
- **Agendar jobs** automáticos que rodam no horário definido, mesmo com o aplicativo fechado

---

## Qual interface usar?

O IDB tem duas formas de uso que compartilham o mesmo motor — escolha conforme o contexto:

| Situação | Interface recomendada |
|---|---|
| Uso do dia a dia, gerenciar bancos, criar jobs | **GUI** (`dist\idb.exe`) |
| Scripts, automação, CI, rodar em servidor sem tela | **CLI** (`python -m src`) |
| Jobs agendados pelo Task Scheduler | **CLI** (invocado automaticamente pelo `idb.exe run-job`) |

> **Dados separados por ambiente:** em modo dev (`python -m src`) os dados ficam em `C:\idb\data\`. Com o executável (`idb.exe`) ficam em `C:\idb\dist\data\`. Os dois ambientes têm bancos SQLite independentes — configurações e jobs registrados em um não aparecem no outro.

---

## Requisitos

| Ferramenta | Função |
|---|---|
| **PostgreSQL** | `psql`, `createdb`, `dropdb`, `pg_restore` no PATH |
| **PuTTY** (`plink` + `pscp`) | Acesso SSH e download de backups do servidor |
| **Git Bash** | Execução de comandos internos |
| **WildFly** | Para injeção de datasource no `standalone.xml` |

---

## Instalação

1. Coloque a pasta `idb` em `C:\idb`
2. Execute `dist\idb.exe` pela primeira vez
3. Vá em **Configurações** e preencha as variáveis de ambiente (ver seção [Configuração](#configuração))
4. Crie um atalho do `idb.exe` na Área de Trabalho se desejar

> O executável solicita elevação UAC automaticamente ao abrir — necessário para operações no `hosts` do Windows e no WildFly.

---

## Interface

### Opção 1 — Executável com GUI (uso padrão)

Execute `dist\idb.exe`. Requer que a pasta `idb` esteja em `C:\idb`.

Janela com sidebar de navegação:

| Seção | Função |
|---|---|
| **Início** | Buscar banco e abrir tela de gerenciamento |
| **Jobs Agendados** | Criar e gerenciar jobs automáticos |
| **Configurações** | Editar variáveis de ambiente (.env) |

### Opção 2 — Terminal / CLI (desenvolvimento e automação)

Requer Python e as dependências instaladas (`pip install -r requirements.txt`). Use a partir da raiz do repositório:

```bash
python -m src <comando> [opções]
```

Oferece os mesmos fluxos da GUI via linha de comando. Útil para rodar em ambientes sem interface gráfica, integrar em scripts ou depurar sem abrir o executável. Ver seção [CLI](#cli) para a lista completa de comandos.

---

## Fluxos principais (GUI)

### 1. Gerenciar banco

Na tela **Início**, digite o nome do banco (ex: `certificaminas`) e selecione o sistema (`gfsis` ou `controle`). O campo sugere automaticamente o banco com base na planilha de alocação quando configurada.

Clique em **Gerenciar banco →** para abrir as ações disponíveis:

#### Recriar banco
Provisiona o banco do zero:
1. Acessa o servidor via SSH e baixa o backup
2. Cria o banco no PostgreSQL e restaura o dump
3. Aplica o script de homologação
4. Configura WildFly datasource e entrada no `hosts`
5. Oferece aplicar migrations e scripts ao final

#### Aplicar homologação
Executa apenas o script de homologação sobre um banco já existente, sem restaurar nada. Útil para reaplicar ajustes de ambiente.

#### Migrations (próxima-versão)
Aplica blocos SQL incrementais por data em um banco existente.

- Detecta automaticamente a última versão aplicada
- Extrai e processa apenas os blocos **posteriores** à última versão registrada
- Transforma o SQL para idempotência antes de executar:
  - `ADD COLUMN` → `ADD COLUMN IF NOT EXISTS`
  - `ADD CONSTRAINT` → envolto em `DO $$ BEGIN ... EXCEPTION ... END $$`
  - `CREATE INDEX` → `CREATE INDEX IF NOT EXISTS`
  - Instruções `UPDATE` de nível superior são removidas
- Aplica em ordem cronológica, continuando mesmo em caso de erro em algum bloco
- Registra a última versão aplicada com sucesso

#### Scripts da semana (GFSIS-*.sql)
Executa todos os scripts `GFSIS-*.sql` do diretório de scripts do sistema, em ordem numérica. Passa pelo mesmo pipeline de cache e pré-processamento das migrations.

#### Configurar WildFly + hosts
Injeta o datasource no `standalone.xml` do WildFly e adiciona a entrada no arquivo `hosts` do Windows, sem restaurar nada. Útil para bancos restaurados manualmente.

---

### 2. Jobs Agendados

A tela **Jobs Agendados** permite criar tarefas automáticas que rodam no horário configurado, **mesmo com o aplicativo fechado** — integrados ao Windows Task Scheduler.

#### Criar um job

Clique em **+ Novo Job** e preencha:

| Campo | Descrição |
|---|---|
| **Nome** | Identificação do job (ex: "Migrations Noturnas") |
| **Sistemas** | GFSIS e/ou CONTROLE |
| **Modalidades** | Próxima Versão e/ou GFSIS-*.sql |
| **Periodicidade** | Diária ou Semanal (com escolha de Seg a Sex) |
| **Horário** | Hora e minuto de execução |
| **Bancos** | Todos os registrados, ou seleção manual |
| **Ativo ao criar** | Se deve ser registrado imediatamente |

Ao salvar, o IDB registra automaticamente a tarefa no **Agendador de Tarefas do Windows** (`Agendador de Tarefas > IDB > <id-do-job>`).

#### Como o job executa

No horário definido, o Windows Task Scheduler dispara:

```
idb.exe run-job --id <job-id>
```

O IDB inicializa em modo CLI silencioso, lê a configuração do job no banco de dados e executa as migrations/scripts em todos os bancos configurados.

#### Gerenciar jobs

Cada job na lista tem as ações:

| Ação | Efeito |
|---|---|
| **Executar agora** | Roda o job imediatamente, exibindo log em tempo real |
| **Pausar / Ativar** | Desabilita ou habilita a tarefa no Task Scheduler |
| **Editar** | Abre o formulário preenchido para edição |
| **Excluir** | Remove o job do banco de dados e do Task Scheduler |

#### Jobs do sistema

Abaixo dos jobs configuráveis, a tela exibe os jobs internos do APScheduler (ex: reconstrução automática do cache da planilha às 03:00).

---

### 3. Configurações

Edite as variáveis do arquivo `.env` diretamente pela interface. O botão **Processar** ao lado do campo `EXCEL_PATH` reconstrói imediatamente o cache da planilha de alocação de servidores.

---

## Configuração

As variáveis são salvas em `C:\idb\.env`. Configure pela tela **Configurações** do aplicativo ou editando o arquivo diretamente.

### Conexão PostgreSQL

| Variável | Descrição |
|---|---|
| `PG_USER` | Usuário do PostgreSQL |
| `PG_PASSWORD` | Senha do PostgreSQL |

### Acesso SSH (download de backups)

| Variável | Descrição | Formato |
|---|---|---|
| `SSH_HOST` | IP do servidor de backup | — |
| `SSH_USER` | Usuário SSH | — |
| `SSH_PASS` | Senha SSH | — |
| `PLINK_PATH` | Caminho do `plink.exe` | Git Bash (`/c/...`) |
| `PSCP_PATH` | Caminho do `pscp.exe` | Git Bash (`/c/...`) |

### Projetos (repositórios Git)

| Variável | Descrição | Formato |
|---|---|---|
| `GFSIS_DIR` | Raiz do repositório GFSIS | Git Bash (`/c/...`) |
| `CONTROLE_DIR` | Raiz do repositório GFSISCONTROLE | Git Bash (`/c/...`) |

O IDB deriva automaticamente os caminhos de migrations e scripts a partir dessas variáveis:

| Derivado | Caminho |
|---|---|
| SQL GFSIS | `{GFSIS_DIR}/db/atualizacao` |
| SQL CONTROLE | `{CONTROLE_DIR}/db/atualizacao` |
| Scripts GFSIS | `{GFSIS_DIR}/db/script` |
| Scripts CONTROLE | `{CONTROLE_DIR}/db/script` |

### WildFly

| Variável | Descrição | Formato |
|---|---|---|
| `STANDALONE_GFSIS_WIN` | `standalone.xml` do WildFly GFSIS | Windows (`C:/...`) |
| `STANDALONE_CONTROLE_WIN` | `standalone.xml` do WildFly Controle | Windows (`C:/...`) |

### Homologação

| Variável | Descrição | Formato |
|---|---|---|
| `HOMOLOG_FILE_GFSIS` | Script de homologação GFSIS | Git Bash (`/c/...`) |
| `HOMOLOG_FILE_CONTROLE` | Script de homologação CONTROLE | Git Bash (`/c/...`) |

### Planilha de alocação *(opcional)*

| Variável | Descrição | Formato |
|---|---|---|
| `EXCEL_PATH` | Caminho da planilha `Alocação Servidores.xlsx` | Windows (`C:/...`) |

Quando configurada, o IDB lê a aba "Banco" e monta um cache de instância → número de BD para sugestão automática no campo de busca. Clique em **Processar** na tela de Configurações para atualizar o cache após modificar a planilha.

> **Formato de caminhos:** variáveis com formato Git Bash usam `/c/` no lugar de `C:\`. Variáveis com formato Windows usam barras normais (`/`).

---

## CLI

```
python -m src <comando> [opções]
```

Ou, com o executável construído:

```
idb.exe <comando> [opções]
```

### Comandos disponíveis

| Comando | Descrição |
|---|---|
| `restaurar` | Baixa e restaura um banco do zero |
| `migrations` | Aplica migrations de próxima-versão em um banco |
| `scripts` | Aplica scripts GFSIS-*.sql em um banco |
| `batch-migrations` | Aplica migrations em todos os bancos registrados para um sistema |
| `cache-planilha` | Reconstrói o cache da planilha Excel |
| `configurar` | Configura WildFly datasource e entrada no hosts |
| `run-job` | Executa um job configurado pelo ID (usado pelo Task Scheduler) |

### Exemplos

```bash
# Restaurar banco do zero (baixa backup do servidor)
idb.exe restaurar --banco certificaminas --sistema gfsis --bd 6

# Aplicar migrations a partir de uma data base
idb.exe migrations --banco certificaminas --sistema gfsis --data-base 01/01/2025

# Aplicar scripts da semana
idb.exe scripts --banco certificaminas --sistema gfsis

# Atualizar todos os bancos registrados do GFSIS
idb.exe batch-migrations --sistema gfsis

# Reconstruir cache da planilha
idb.exe cache-planilha

# Executar um job agendado manualmente
idb.exe run-job --id job-a1b2c3
```

---

## Estrutura de dados

```
C:\idb\
├── dist\
│   └── idb.exe                   ← executável principal
├── src\                          ← código-fonte
├── data\
│   ├── idb.db                    ← banco SQLite (versões, jobs, cache)
│   ├── proximaversao\
│   │   ├── gfsis\                ← blocos SQL de migration tratados (cache)
│   │   └── controle\
│   ├── scripts\
│   │   ├── gfsis\                ← scripts GFSIS-*.sql processados (cache)
│   │   └── controle\
│   └── backup\
│       ├── certificado\          ← backups baixados do GFSIS
│       └── controle\             ← backups baixados do CONTROLE
├── .env                          ← variáveis de ambiente (não versionado)
├── .env.example                  ← template de configuração
└── build.spec                    ← spec do PyInstaller
```

### Banco de dados (`data/idb.db`)

O SQLite centraliza toda a persistência do IDB:

| Tabela | Conteúdo |
|---|---|
| `versoes_banco` | Última migration aplicada por banco e sistema |
| `jobs` | Jobs configuráveis (sistemas, modalidades, horário, bancos) |
| `cache_planilha` | Mapeamento instância → número de BD (gerado da planilha) |
| `estado` | Estado geral da aplicação (ex: último banco utilizado) |
| `apscheduler_jobs` | Jobs internos do APScheduler (gerado automaticamente) |

---

## Build

Para gerar o `idb.exe` a partir do código-fonte:

```bash
python -m PyInstaller build.spec
```

O executável é gerado em `dist\idb.exe`. O `build.spec` já inclui todos os `hiddenimports` necessários (APScheduler, SQLAlchemy, CustomTkinter, openpyxl) e configura UAC automático (`uac_admin=True`).
