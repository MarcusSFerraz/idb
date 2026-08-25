# idb — Instance Database

Ferramenta de linha de comando para automatizar o provisionamento de bancos de dados PostgreSQL em ambiente de desenvolvimento local (Windows + Git Bash).

---

## Requisitos

| Ferramenta | Observação |
|---|---|
| **Git Bash** | Ambiente de execução do script |
| **PuTTY** (plink + pscp) | Acesso SSH e transferência de arquivos do servidor de backup |
| **PostgreSQL** | `psql`, `createdb`, `dropdb`, `pg_restore` no PATH |
| **WildFly** | Para injeção do datasource no `standalone.xml` |
| **Microsoft Excel** | Apenas para gerar o cache de número de BD a partir da planilha (via COM); usado uma vez por cache, depois a busca lê o arquivo em `data/` |

---

## Instalação

1. Clone ou copie a pasta `idb` para `C:\idb`
2. Coloque o atalho `instanciarBD.bat` na Área de Trabalho
3. Execute o idb — na primeira vez, a entrevista de configuração será iniciada automaticamente. Há duas formas de iniciar:
   - **`idb.bat`** — abre o Git Bash já elevado como administrador.
   - **`idb.sh` direto** (pelo Git Bash) — o próprio script solicita a elevação via UAC e reabre em um novo Git Bash já como administrador, dispensando o `.bat`.

---

## Primeira execução — Entrevista de configuração

Na primeira vez que o script é executado (ou sempre que uma variável estiver faltando no `.env`), a entrevista é iniciada:

```
══════════════════════════════════════════════
  Configuração inicial — idb
══════════════════════════════════════════════

Variáveis não configuradas encontradas.

Usuário do PostgreSQL
  Exemplo : postgres
  (Enter usa o exemplo)
  → _

Senha do PostgreSQL
  → _          ← campo sensível: não exibe exemplo, obrigatório digitar
```

- Campos com exemplo: pressione **Enter** para aceitar o valor sugerido
- Campos obrigatórios com formato (`SSH_HOST`, `SSH_USER`): exibem `Formato : ...` apenas como ilustração — o **Enter não preenche**, é obrigatório digitar o valor real do seu ambiente
- Campos sensíveis (`PG_PASSWORD`, `SSH_PASS`): sem exemplo, **obrigatório digitar**
- Campos opcionais (`EXCEL_PATH`): exibem `(Enter para pular)` — Enter salva vazio e não pergunta mais
- As respostas são salvas em `C:\idb\.env`
- Execuções seguintes pulam a entrevista se todas as variáveis estiverem preenchidas
- Para reconfigurar um campo opcional pulado, remova a linha correspondente do `.env`

---

## Menu principal

Após informar o nome do banco (ex: `certificaminas`), o menu oferece duas ações:

```
O que deseja fazer?
  1) Instanciar/Gerenciar banco
  2) Limpar arquivos "proxima-versao" manipulados (cache)
  3) Atualizar cache da planilha (Banco)
```

A opção **1) Instanciar/Gerenciar banco** verifica se o banco já existe no Postgres local:

- **Banco não existe:** segue direto para o fluxo de instanciação completa.
- **Banco já existe:** abre o submenu de gerenciamento:

```
O banco 'gestaofacil_xxx' já existe no Postgres. O que deseja fazer?
  1) Excluir e recriar o banco
  2) Rodar script de ambiente de homologação
  3) Atualizar "proximaversao"
  4) Rodar scripts das demandas semanais
  5) Verificar/configurar standalone.xml e hosts
  6) Cancelar
```

---

### Instanciar banco completo

> Acionado pela opção **1) Instanciar/Gerenciar banco** quando o banco **não existe**, ou pela opção **1) Excluir e recriar o banco** do submenu de gerenciamento.

Fluxo completo de provisionamento de uma instância do zero:

1. **Verifica se o banco já existe** no Postgres local
   - Se já existir, é exibido o submenu de gerenciamento (ver acima); a opção "Excluir e recriar o banco" marca o banco para exclusão e segue este fluxo
2. **Pergunta a data do backup** (formato `dd/MM/yyyy` — Enter = ontem)
3. **Seleciona o sistema**: `gfsis` ou `gfsiscontrole`
   - Para `gfsis`: descobre o número da BD (ex: `bd6`) a partir de um **cache** da planilha `Alocação Servidores.xlsx` (aba "Banco"). O cache é gerado na primeira busca (lendo o Excel uma única vez) e salvo em `data/planilha-banco-cache.txt`; nas próximas vezes a busca é instantânea (sem abrir o Excel). O idb **sugere** a BD da instância digitada — **Enter aceita** a sugestão ou você digita outro número. Se `EXCEL_PATH` não estiver configurado ou não houver correspondência, solicita o número manualmente. Use a opção **3) Atualizar cache da planilha** do menu principal para reconstruir o cache quando a planilha mudar
4. **Verifica se o backup já existe localmente** — pergunta se quer usar ou baixar novamente
5. **Acessa o servidor de backup via SSH** (plink) para verificar/acionar o download do arquivo no S3
6. **Baixa o arquivo** via pscp (SFTP) para a pasta local de backup
7. **Descomprime** o `.gz` se necessário
8. **Cria o banco** no Postgres e **restaura** o dump (`.dump` ou `.sql`)
9. **Roda o script de atualização** (arquivo definido no `.env`: `HOMOLOG_FILE_GFSIS` ou `HOMOLOG_FILE_CONTROLE`)
10. **Injeta o datasource** no `standalone.xml` do WildFly (se ainda não existir)
11. **Adiciona a entrada** no arquivo `hosts` do Windows (`127.0.0.1  nome.localhost`)
12. **Oferece aplicar a próxima-versão e os scripts da semana** na base recém-subida — em duas perguntas independentes (Sim/Não cada). Como a base restaurada reflete produção, ela costuma estar sem as migrações ainda não liberadas (próxima-versão) e sem os scripts de teste da semana (`GFSIS-XXXX.sql`); este passo evita erros logo após subir a base. O sistema já é o escolhido no passo 3 (não pergunta de novo).

---

### Rodar script de ambiente de homologação

> Submenu de gerenciamento → opção **2** (disponível apenas quando o banco já existe).

Roda apenas o script de homologação sobre o banco existente, sem baixar ou restaurar nada:

1. Seleciona o sistema (`gfsis` ou `gfsiscontrole`)
2. Executa, via `psql`, o arquivo no caminho completo definido no `.env` (`HOMOLOG_FILE_GFSIS` ou `HOMOLOG_FILE_CONTROLE`)

O caminho completo do arquivo é perguntado uma única vez na entrevista inicial do `.env`; depois disso o sistema nunca mais pergunta. Útil para reaplicar o ajuste de ambiente de homologação sem refazer toda a instanciação.

---

### Atualizar "proximaversao"

> Submenu de gerenciamento → opção **3** (disponível apenas quando o banco já existe).

Aplica migrations SQL incrementais **por data** em um banco já existente. Os arquivos de versão dos projetos trazem vários **blocos datados** (um por semana, delimitados por `----…---- DD/MM/AAAA`); o idb extrai cada bloco, trata o SQL e aplica os blocos em ordem cronológica.

| Sistema | Pasta dos arquivos (fonte) | Padrão de nome |
|---|---|---|
| gfsis | `{GFSIS_DIR}/db/atualizacao` | `proximaVersao###.sql` |
| gfsiscontrole | `{CONTROLE_DIR}/db/atualizacao` | `atualizacao##.sql` |

**Fluxo:**

1. Pergunta o sistema (gfsis / gfsiscontrole) e se deseja também rodar os **scripts da semana** ao final
2. **Data base:** o idb mostra em amarelo a **última data aplicada** no registro (`data/migrations/{gfsis|controle}/database-version.txt`) e pré-preenche o input:
   - **Enter** aceita a data indicada; ou digite outra data base (formato `DD/MM/AAAA`)
   - Se o banco não estiver registrado, pede a data base (aplica tudo o que vier depois dela)
3. Coleta todos os blocos com data **estritamente maior** que a data base, unindo:
   - os blocos já tratados no cache (`data/migrations/{gfsis|controle}/AAAAMMDD.sql`)
   - os blocos ainda não tratados, varrendo os arquivos-fonte em **ordem decrescente** de número (com parada antecipada quando o arquivo já não tem datas futuras)
4. Aplica os blocos em **ordem cronológica crescente**. Para cada bloco:
   - Se não houver versão tratada em cache: extrai o bloco do arquivo-fonte, trata o SQL e salva `data/migrations/{gfsis|controle}/AAAAMMDD.sql`
   - Se já houver: usa direto o cache
5. Exibe, por bloco:
   - `Executando o bloco 14/08/2026...`
   - ✔ verde em caso de sucesso
   - Erro em vermelho com a mensagem do psql em caso de falha — **continua para o próximo**
   - `Fim da execução do bloco 14/08/2026`
6. Ao final, exibe o **primeiro erro detectado** (bloco + mensagem) e atualiza o registro com a **última data aplicada com sucesso de forma contígua** (não avança para além de um bloco que falhou)
7. Se houver falhas: aparece o botão **R (azul)** para **refazer o processamento** — ao pressionar R, o cache dos blocos que falharam é invalidado, permitindo que correções sejam reprocessadas
8. Se não houver falhas e os scripts da semana foram solicitados: executa-os em sequência antes de finalizar

**Registro de versões (por data):**

```
# data/migrations/gfsis/database-version.txt
dualcert=20260807
certificaminas=20260814
arvt=20260802
```

> O valor é a última data aplicada no formato `AAAAMMDD`. O usuário digita a data como `DD/MM/AAAA`.

**Pré-processamento de SQL (cache):**

Cada bloco é transformado antes de executar:
- `ADD COLUMN`: recebe `IF NOT EXISTS` automaticamente quando ausente
- `ADD CONSTRAINT`: envolvido em `DO $$ BEGIN ... EXCEPTION WHEN duplicate_object OR duplicate_table THEN NULL; END $$;` — evita erro quando a constraint já existe
  - Se o `ALTER TABLE` mistura `ADD COLUMN` e `ADD CONSTRAINT`, o bloco é dividido em dois: um `ALTER TABLE` com apenas as colunas, e um `DO $$` com apenas a constraint
- `CREATE INDEX`: recebe `IF NOT EXISTS` quando ausente
- Instruções `UPDATE` de nível superior são removidas — evita sobrescrever dados locais

Cada bloco tratado fica em `data/migrations/{gfsis|controle}/AAAAMMDD.sql` e é reutilizado nas execuções seguintes. Ao pressionar **R** após uma falha, apenas o cache dos blocos que falharam é apagado.

---

### Rodar scripts das demandas semanais (GFSIS-XXXX.sql)

> Submenu de gerenciamento → opção **4** (disponível apenas quando o banco já existe).

Executa os scripts de desenvolvimento da semana em um banco já existente:

| Sistema | Pasta dos arquivos | Padrão de nome |
|---|---|---|
| gfsis | `{GFSIS_DIR}/db/script` | `GFSIS-####.sql` |
| gfsiscontrole | `{CONTROLE_DIR}/db/script` | `GFSIS-####.sql` |

**Fluxo:**

1. Seleciona o sistema
2. Verifica se o banco existe no Postgres
3. Lista todos os arquivos `GFSIS-*.sql` encontrados, ordenados numericamente
4. Pede confirmação antes de executar
5. Processa e executa cada arquivo (mesmo pipeline de cache da opção 2)
6. Exibe resultado por arquivo — continua mesmo em caso de erro

> Esta opção também está disponível como etapa opcional ao final da ação **Atualizar "proximaversao"**.

---

### Limpar arquivos "proxima-versao" manipulados (cache)

> Menu principal → opção **2** (sempre disponível, não depende do banco existir).

Remove os blocos SQL tratados em `data/migrations/` e o cache dos scripts da semana em `data/proximaversao/scripts/`, forçando que sejam reprocessados na próxima execução. O registro de versão (`database-version.txt`) é **preservado**.

**Quando usar:** após atualizar a lógica de pré-processamento do idb, ou se um bloco tratado estiver corrompido.

**Fluxo:**

1. Lista todos os arquivos em cache com o caminho relativo
2. Pede confirmação antes de deletar
3. Remove todos os `.sql` de `data/migrations/` (blocos por data) e de `data/proximaversao/scripts/` — sem tocar nos `database-version.txt`
4. Exibe quantos arquivos foram removidos

> Para invalidar apenas os arquivos que falharam sem limpar o cache inteiro, use o botão **R** ao final da ação **Atualizar "proximaversao"**.

---

### Atualizar cache da planilha (Banco)

> Menu principal → opção **3** (sempre disponível, não depende do banco existir).

Lê a aba **"Banco"** da planilha em `EXCEL_PATH` e (re)gera o cache `data/planilha-banco-cache.txt`, usado para descobrir/sugerir o número da BD de cada instância no fluxo `gfsis`. O cache também é criado automaticamente na primeira busca; use esta opção para forçar a atualização depois que a planilha mudar. Formato do cache: uma linha por BD, `N-instancia1,instancia2,...`. Se `EXCEL_PATH` estiver vazio, apenas avisa.

---

### Verificar/configurar standalone.xml e hosts

> Submenu de gerenciamento → opção **5** (disponível apenas quando o banco já existe).

Executa somente as etapas 10 e 11 do fluxo completo, sem baixar ou restaurar nada:

- Injeta o datasource no `standalone.xml` do WildFly (se não existir)
- Adiciona a entrada no `hosts` (se não existir)

Útil para configurar um banco que já foi restaurado manualmente.

---

## Navegação

O script usa um menu interativo com setas e teclado:

| Tecla | Ação |
|---|---|
| ↑ / ↓ | Navegar entre opções |
| `1`–`9` | Selecionar opção diretamente |
| Enter | Confirmar seleção |
| Enter (fim) | Iniciar novo processo |
| ESC (fim) | Fechar o terminal |
| R (fim com erro) | Invalidar cache dos erros e refazer o processamento |

> Ctrl+C está desabilitado para evitar fechamento acidental.

---

## Estrutura de arquivos

```
C:\idb\
├── idb.sh                    ← script principal (auto-eleva como admin se rodado direto)
├── idb.bat                   ← atalho que abre o Git Bash já como administrador
├── .env                      ← variáveis de ambiente (não commitado)
├── .env.example              ← template de configuração
├── .gitignore
├── Alocação Servidores.xlsx  ← planilha de alocação de BDs por cliente
└── data/
    ├── migrations/
    │   ├── gfsis/
    │   │   ├── AAAAMMDD.sql          ← blocos por data tratados (cache) (gfsis)
    │   │   └── database-version.txt  ← última data aplicada por banco (gfsis)
    │   └── controle/
    │       ├── AAAAMMDD.sql          ← blocos por data tratados (cache) (controle)
    │       └── database-version.txt  ← última data aplicada por banco (controle)
    ├── planilha-banco-cache.txt ← cache instância→BD gerado da aba "Banco"
    └── proximaversao/
        └── scripts/
            ├── gfsis/      ← cache dos scripts GFSIS-*.sql processados
            └── controle/

C:\Users\...\Desktop\
└── instanciarBD.bat          ← atalho com elevação de admin
```

---

## Configuração — variáveis do `.env`

| Variável | Descrição | Formato | Sensível |
|---|---|---|---|
| `PG_USER` | Usuário do PostgreSQL | — | |
| `PG_PASSWORD` | Senha do PostgreSQL | — | ✔ |
| `SSH_HOST` | IP do servidor de backup | — | |
| `SSH_USER` | Usuário SSH | — | |
| `SSH_PASS` | Senha SSH | — | ✔ |
| `PLINK_PATH` | Caminho do `plink.exe` | Git Bash | |
| `PSCP_PATH` | Caminho do `pscp.exe` | Git Bash | |
| `STANDALONE_GFSIS_WIN` | `standalone.xml` do WildFly GFSIS | Windows (`/`) | |
| `STANDALONE_CONTROLE_WIN` | `standalone.xml` do WildFly Controle | Windows (`/`) | |
| `GFSIS_DIR` | Diretório raiz do projeto GFSIS | Git Bash | |
| `CONTROLE_DIR` | Diretório raiz do projeto GFSISCONTROLE | Git Bash | |
| `HOMOLOG_FILE_GFSIS` | Caminho completo do arquivo de homologação gfsis | Git Bash | |
| `HOMOLOG_FILE_CONTROLE` | Caminho completo do arquivo de homologação controle | Git Bash | |
| `EXCEL_PATH` | Planilha de alocação de servidores *(opcional)* | Windows (`/`) | |

**Caminhos Git Bash:** use `/c/` no lugar de `C:\` — ex: `/c/Program Files/PuTTY/plink.exe`

**Caminhos Windows:** use barras normais (`/`) — ex: `C:/Servers/wildfly/standalone.xml`

**Variáveis derivadas automaticamente** (não precisam ser configuradas):

| Variável derivada | Caminho |
|---|---|
| `SQL_DIR_GFSIS` | `{GFSIS_DIR}/db/atualizacao` |
| `SQL_DIR_CONTROLE` | `{CONTROLE_DIR}/db/atualizacao` |
| `SCRIPT_DIR_GFSIS` | `{GFSIS_DIR}/db/script` |
| `SCRIPT_DIR_CONTROLE` | `{CONTROLE_DIR}/db/script` |
| `LOCAL_BACKUP_GFSIS` | `{IDB_DIR}/data/backup/certificado` |
| `LOCAL_BACKUP_CONTROLE` | `{IDB_DIR}/data/backup/controle` |

As pastas de backup ficam dentro de **`data/`** (que é ignorado pelo git), garantindo que os backups baixados nunca sejam commitados por engano (ex.: `data/backup/certificado` e `data/backup/controle`). São **criadas automaticamente** caso não existam — não são mais perguntadas na entrevista.
