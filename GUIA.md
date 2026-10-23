# idb — Guia de Uso

> **idb** (*Instance Database*) é uma ferramenta de linha de comando que monta, em poucos passos guiados, uma **cópia local completa de um banco de dados PostgreSQL** na sua máquina — pronta para você desenvolver.

Este guia acompanha você **de ponta a ponta**: desde **baixar o projeto do GitHub**, passando pela **configuração inicial**, até **concluir a criação de uma instância** de banco funcionando localmente.

> 📖 Procurando a referência técnica completa (cada opção de menu, cada fluxo em detalhe)? Veja o [`README.md`](./README.md).

---

## 🎯 O que é o idb?

Quando você precisa desenvolver sobre um banco real, normalmente teria que fazer **vários passos manuais**, um por um:

1. Acessar o servidor de backup por SSH
2. Acionar e baixar o backup do dia
3. Descompactar o arquivo
4. Criar o banco no PostgreSQL local
5. Restaurar o dump
6. Rodar scripts de ajuste de ambiente
7. Configurar o *datasource* no WildFly (`standalone.xml`)
8. Adicionar uma entrada no arquivo `hosts` do Windows

Isso é demorado e fácil de errar. **O idb faz tudo isso para você**, de forma guiada, a partir de um menu interativo. Você informa o nome do banco e responde a algumas perguntas simples — o resto é automático.

---

## ⚙️ O que a ferramenta faz por você

| Recurso | O que faz |
|---|---|
| **Instanciar banco do zero** | Baixa o backup do servidor, restaura no PostgreSQL local e deixa tudo configurado (WildFly + hosts) |
| **Gerenciar banco existente** | Excluir e recriar, ou aplicar ajustes sem refazer tudo |
| **Rodar script de homologação** | Aplica o script de ambiente de homologação sobre o banco |
| **Atualizar "proximaversao"** | Aplica, **por data**, os blocos de *migration* que faltam a partir de uma data base, em ordem cronológica |
| **Rodar scripts da semana** | Executa os scripts de desenvolvimento da semana (`GFSIS-####.sql`) |
| **Configurar WildFly + hosts** | Injeta o *datasource* no `standalone.xml` e adiciona `nome.localhost` no `hosts` |
| **Cache inteligente de SQL** | Processa e reaproveita os SQLs ajustados, acelerando execuções seguintes |

---

## 🗺️ Visão geral — do zero até a instância pronta

O caminho completo tem **4 etapas**. Este guia cobre todas, em ordem:

| Etapa | O que você faz | Seção |
|---|---|---|
| **1** | Baixar o projeto do GitHub para a sua máquina | [Baixar do GitHub](#1️⃣-baixar-o-projeto-do-github) |
| **2** | Executar o idb pela primeira vez (ele se eleva a admin sozinho) | [Primeira execução](#2️⃣-primeira-execução) |
| **3** | Responder a entrevista de configuração (só na primeira vez) | [Configuração inicial](#3️⃣-configuração-inicial--a-entrevista) |
| **4** | Instanciar um banco — o passo a passo até o final | [Instanciar um banco](#4️⃣-instanciar-um-banco--passo-a-passo) |

---

## 📋 Pré-requisitos

Antes de começar, garanta que estes itens estão instalados na sua máquina:

| Ferramenta | Para que é usada |
|---|---|
| **Git for Windows** (Git Bash) | Baixar o projeto e rodar o script |
| **PuTTY** (`plink` + `pscp`) | Acessar o servidor de backup por SSH e baixar os arquivos |
| **PostgreSQL** | Comandos `psql`, `createdb`, `dropdb`, `pg_restore` disponíveis no `PATH` |
| **WildFly** | Para a configuração automática do *datasource* |
| **Microsoft Excel** *(opcional)* | Apenas para descobrir o número da BD automaticamente via planilha |

---

## 1️⃣ Baixar o projeto do GitHub

O repositório fica em **`https://github.com/MarcusSFerraz/idb`**. Baixe de uma das duas formas:

### Opção A — `git clone` (recomendada)

Abra o **Git Bash** e rode:

```bash
git clone https://github.com/MarcusSFerraz/idb.git /c/idb
```

Isso cria a pasta `C:\idb` com todo o projeto. Usar o `git clone` facilita **atualizar** depois — basta rodar `git pull` dentro de `C:\idb` para pegar as correções mais novas.

### Opção B — baixar o ZIP

1. Acesse a página do repositório no navegador.
2. Clique em **`Code` → `Download ZIP`**.
3. Extraia o conteúdo para **`C:\idb`** (de modo que o `idb.sh` fique em `C:\idb\idb.sh`).

> 💡 **Onde colocar?** `C:\idb` é o local recomendado. O idb funciona a partir de qualquer pasta, e cria as pastas de backup **dentro de `data/`** (ignorado pelo git, para não commitar backups por engano). Ex.: instalado em `C:\idb`, os backups vão para `C:\idb\data\backup\certificado` e `C:\idb\data\backup\controle`.

---

## 2️⃣ Primeira execução

O idb precisa rodar **como administrador** — ele edita o arquivo `hosts` do Windows e o `standalone.xml` do WildFly, que exigem privilégio elevado. Você **não precisa** se preocupar com isso: o próprio script pede a elevação.

### Como executar

Abra o **Git Bash dentro da pasta** `C:\idb` (no Explorer, clique com o botão direito na pasta → **"Git Bash Here"**) e rode:

```bash
./idb.sh
```

> Alternativa: se o Git Bash estiver associado a arquivos `.sh`, você pode dar **duplo-clique** em `idb.sh` no Explorer.

### O que acontece na elevação

- Se você **não** estiver como administrador, o idb exibe `Solicitando privilégios de administrador...`, dispara o **UAC do Windows** (aquela janela pedindo permissão) e **reabre sozinho** em uma nova janela do Git Bash já elevada. A janela antiga se fecha.
- Se você já estiver elevado, ele segue direto, sem prompt.

> 💡 **Dica:** crie um **atalho do `idb.sh`** na Área de Trabalho para abrir com um clique nas próximas vezes.

---

## 3️⃣ Configuração inicial — a Entrevista

Na **primeira vez** que você executa o idb (ou sempre que faltar alguma configuração), ele inicia uma **entrevista**: uma sequência de perguntas para preencher as informações que ele precisa. As respostas ficam salvas no arquivo `C:\idb\.env` e **não são perguntadas de novo** — nas próximas execuções a entrevista é pulada.

> 🔒 **Sobre segurança:** o arquivo `.env` fica **somente na sua máquina** e nunca é enviado para o repositório (está no `.gitignore`). É lá que ficam suas senhas.

### Como responder cada tipo de pergunta

A entrevista tem **4 tipos de campo**. O comportamento da tecla **Enter** muda conforme o tipo:

| Tipo | Como aparece | O que fazer |
|---|---|---|
| 🟢 **Com exemplo** | Mostra `Exemplo : ...` e `(Enter usa o exemplo)` | Pressione **Enter** para aceitar o valor sugerido, ou digite o seu |
| ⌨️ **Obrigatório com formato** | Mostra `Formato : ...` e `(obrigatório — digite o valor)` | O exemplo é só ilustração do formato — o **Enter não preenche**. Você **precisa digitar** o valor real |
| 🔒 **Sensível** | Não mostra exemplo | Campo de senha — **obrigatório digitar** |
| ⚪ **Opcional** | Mostra `(Enter para pular)` | Pressione **Enter** para pular (fica vazio e não pergunta mais) |

### Como a entrevista se parece

```text
══════════════════════════════════════════════
  Configuração inicial — idb
══════════════════════════════════════════════

Variáveis não configuradas encontradas.

Usuário do PostgreSQL
  Exemplo : postgres
  (Enter usa o exemplo)
  → ⏎                       ← Enter aceita "postgres"

Senha do PostgreSQL
  → ********                ← 🔒 sensível: precisa digitar

IP do servidor de backup
  Formato : 192.168.0.10
  (obrigatório — digite o valor)
  → 10.0.0.25               ← ⌨️ Enter NÃO preenche; digite o IP real

...
✔ Configuração salva em: C:\idb\.env
```

### Tabela de configurações (perguntas da entrevista)

| Variável | O que é | Tipo |
|---|---|---|
| `PG_USER` | Usuário do PostgreSQL local | 🟢 Com exemplo (`postgres`) |
| `PG_PASSWORD` | Senha do PostgreSQL local | 🔒 Sensível |
| `SSH_HOST` | IP do servidor de backup | ⌨️ Obrigatório com formato |
| `SSH_USER` | Usuário SSH do servidor | ⌨️ Obrigatório com formato |
| `SSH_PASS` | Senha SSH do servidor | 🔒 Sensível |
| `PLINK_PATH` | Caminho do `plink.exe` (PuTTY) | 🟢 Com exemplo |
| `PSCP_PATH` | Caminho do `pscp.exe` (PuTTY) | 🟢 Com exemplo |
| `STANDALONE_GFSIS_WIN` | `standalone.xml` do WildFly (GFSIS) | 🟢 Com exemplo |
| `STANDALONE_CONTROLE_WIN` | `standalone.xml` do WildFly (Controle) | 🟢 Com exemplo |
| `GFSIS_DIR` | Pasta raiz do projeto GFSIS | 🟢 Com exemplo |
| `CONTROLE_DIR` | Pasta raiz do projeto GFSISCONTROLE | 🟢 Com exemplo |
| `HOMOLOG_FILE_GFSIS` | Caminho completo do arquivo de homologação (gfsis/certificado) | 🟢 Com exemplo (`/c/backup/certificado/homg.txt`) |
| `HOMOLOG_FILE_CONTROLE` | Caminho completo do arquivo de homologação (controle) | 🟢 Com exemplo (`/c/backup/controle/homgc.txt`) |
| `EXCEL_PATH` | Planilha de alocação de servidores | ⚪ Opcional |

### ⚠️ Atenção aos formatos de caminho

Alguns caminhos usam o **formato Git Bash** e outros o **formato Windows**:

- **Formato Git Bash** → use `/c/` no lugar de `C:\`
  Exemplo: `/c/Program Files/PuTTY/plink.exe`
- **Formato Windows** → use barras normais `/`
  Exemplo: `C:/Servers/wildfly/standalone.xml`

Os exemplos sugeridos na entrevista já vêm no formato correto de cada campo — quando em dúvida, siga o padrão do exemplo.

> 💡 **Quer corrigir algo depois?** Basta editar (ou remover a linha) diretamente no arquivo `C:\idb\.env`. Se você apagar uma linha, o idb voltará a perguntar aquele campo na próxima execução.

---

## 4️⃣ Instanciar um banco — passo a passo

Com a configuração pronta, criar uma cópia local do banco é só seguir o fluxo guiado. Vamos usar como exemplo um banco chamado **`meucliente`**.

### Passo 1 — Nome do banco

O idb pergunta o nome do banco. Digite o nome **sem** o prefixo `gestaofacil_` (ele adiciona sozinho):

```text
Nome do banco:
  ▶ meucliente
```

> O idb lembra o último banco usado e o sugere automaticamente na próxima vez.

### Passo 2 — O que deseja fazer

```text
O que deseja fazer?
  1) Instanciar/Gerenciar banco
  2) Limpar arquivos "proxima-versao" manipulados (cache)
  3) Atualizar cache da planilha (Banco)
```

> A opção **3** relê a aba "Banco" da planilha (`EXCEL_PATH`) e regenera o cache usado para sugerir o número da BD. Use quando a planilha for atualizada.

Escolha **`1) Instanciar/Gerenciar banco`**. A partir daí, o idb verifica se `gestaofacil_meucliente` **já existe** no seu PostgreSQL:

- **Não existe** → segue direto para a instanciação completa (é o nosso caso).
- **Já existe** → abre o menu de gerenciamento (veja [Gerenciar um banco existente](#-gerenciar-um-banco-existente)). Para recriar do zero, escolha **"Excluir e recriar o banco"**.

### Passo 3 — Data do backup

```text
Data do backup (dd/MM/yyyy) — Enter para ontem:
```

Informe a data no formato `dd/MM/yyyy`, ou pressione **Enter** para usar **ontem** (o backup mais recente costuma ser o do dia anterior).

### Passo 4 — Sistema

```text
Sistema:
  1) gfsis          (pasta: certificado)
  2) gfsiscontrole  (pasta: controle)
```

Escolha o sistema. Isso define de qual pasta do servidor o backup vem e qual script de homologação será aplicado no final.

- Para **`gfsis`**, o idb descobre o **número da BD** (ex.: `bd7`) a partir de um cache da planilha `Alocação Servidores.xlsx` (aba "Banco"). Na primeira vez ele lê o Excel e grava `data/planilha-banco-cache.txt`; nas próximas a busca é instantânea. Ele **sugere** a BD da instância — pressione **Enter** para aceitar ou digite outro número. Se `EXCEL_PATH` estiver vazio ou não houver correspondência, ele pergunta o número manualmente. (Para forçar a releitura da planilha, use a opção **3** do menu principal.)

### Passo 5 — Verificação e download do backup

O idb agora garante o backup **da data informada** — e **apenas ele**:

1. **Verifica se o arquivo já existe localmente.** Se existir um backup dessa data na sua pasta, ele pergunta se quer **reaproveitar** ou **baixar de novo**.
2. **Verifica no servidor.** Se o backup dessa data ainda não estiver lá, aciona o download do S3 para o servidor (`getbackup`).
3. **Baixa para a sua máquina** via `pscp` (SFTP) — **um único arquivo**, o da data buscada.
4. **Limpa backups antigos** do mesmo banco (de outras datas) na pasta local, para não haver confusão.
5. **Descomprime** o `.gz`, se necessário.

```text
Verificando se backup já existe no servidor...
Arquivo não encontrado no servidor. Iniciando download do backup...
Comando: getbackup bd7 2026-06-30 gestaofacil_meucliente
Backup baixado com sucesso: /backup/gfsis/backup/bd7/gestaofacil_meucliente-2026-06-30.sql.gz

Baixando arquivo .../gestaofacil_meucliente-2026-06-30.sql.gz para C:/idb/data/backup/certificado...
Descomprimindo: C:/idb/data/backup/certificado/gestaofacil_meucliente-2026-06-30.sql.gz
```

### Passo 6 — Criar e restaurar o banco

```text
Criando banco 'gestaofacil_meucliente'...
✔ Restaurando SQL: .../gestaofacil_meucliente-2026-06-30.sql
```

O idb cria o banco `gestaofacil_meucliente` no PostgreSQL local e restaura o backup (via `pg_restore` para `.dump` ou `psql` para `.sql`). Se você escolheu **recriar**, ele antes encerra as conexões ativas e exclui o banco antigo.

> 💡 **Controle — dump sem extensão:** no sistema **gfsiscontrole**, se você tiver colocado manualmente na pasta `data/backup/controle` um dump **sem extensão** (`.dump`/`.sql`/`.gz`) — um dump em formato *custom* ou *diretório*, nomeado com o prefixo do banco (ex.: `gestaofacil_meucliente`) — o idb reconhece esse arquivo no passo anterior (oferecendo pular o download) e o restaura via `pg_restore --clean --if-exists --verbose`. Quando existir também um `.dump`, ele tem prioridade.

### Passo 7 — Script de homologação

```text
✔ Rodando atualização: /c/backup/certificado/homg.txt
```

Aplica automaticamente o script de ambiente de homologação (o caminho definido no `.env`), deixando o banco pronto para uso local.

### Passo 8 — WildFly e hosts

```text
Verificando datasource no standalone.xml...
ADICIONADO: Datasource criado para gestaofacil_meucliente no standalone.xml

Verificando arquivo hosts...
ADICIONADO: 127.0.0.1  meucliente.localhost no arquivo hosts
```

- Injeta o **datasource** correspondente no `standalone.xml` do WildFly (se ainda não existir).
- Adiciona a entrada **`127.0.0.1  meucliente.localhost`** no arquivo `hosts` do Windows (se ainda não existir).

### Passo 9 — Próxima-versão e scripts da semana (opcional)

```text
Rodar a próxima-versão agora em 'gestaofacil_meucliente'?
  > Sim
    Não

  ⓘ Sem histórico para 'meucliente'. Informe a data base (aplica tudo após ela).
  ▶ 31/07/2026
```

A base recém-subida reflete o estado de **produção**, que costuma estar **atrás** das migrações ainda não liberadas (a **próxima-versão**) e **sem** os scripts de teste da semana. Para evitar erros logo após subir a base, o idb pergunta — em **dois passos independentes** — se você quer aplicá-los agora:

- **Próxima-versão**: aplica, **por data**, os blocos que ainda faltam. O idb mostra em amarelo a última data aplicada (registrada em `data/migrations/<sistema>/database-version.txt`) e aplica tudo o que vier **depois** dela; você pode digitar outra data base (`DD/MM/AAAA`). Sem histórico, ele pergunta a data base.
- **Scripts da semana**: roda os `GFSIS-XXXX.sql`. Rodam independentemente da próxima-versão — se você responder Não à primeira e Sim à segunda, só os scripts da semana são aplicados.

O sistema (gfsis/gfsiscontrole) é o mesmo já escolhido no Passo 4, sem perguntar de novo.

### Passo 10 — Conclusão

```text
✔ Processo concluído com sucesso para o banco 'gestaofacil_meucliente'.

Pressione Enter para novo processo ou ESC para fechar...
```

Ao final, você escolhe:
- **Enter** → recomeça o idb para instanciar/gerenciar outro banco.
- **ESC** → fecha.

### ✅ O que você tem ao final

Ao instanciar o banco `meucliente`, o resultado é:

- Um banco **`gestaofacil_meucliente`** criado e restaurado no seu PostgreSQL local
- Um **datasource** correspondente configurado no WildFly (`standalone.xml`)
- Uma entrada **`127.0.0.1  meucliente.localhost`** no arquivo `hosts`

Pronto para subir o WildFly e desenvolver. 🎉

---

## 🔧 Gerenciar um banco existente

Se o banco **já existe** no PostgreSQL, ao escolher `1) Instanciar/Gerenciar banco` aparece este submenu:

```text
O banco 'gestaofacil_meucliente' já existe no Postgres. O que deseja fazer?
  1) Excluir e recriar o banco
  2) Rodar script de ambiente de homologação
  3) Atualizar "proximaversao"
  4) Rodar scripts das demandas semanais
  5) Verificar/configurar standalone.xml e hosts
  6) Cancelar
```

| Opção | Para que serve |
|---|---|
| **1) Excluir e recriar** | Refaz a instância do zero (baixa, restaura e configura tudo de novo) |
| **2) Script de homologação** | Reaplica só o script de ambiente de homologação |
| **3) Atualizar "proximaversao"** | Aplica, **por data**, os blocos de *migration* que faltam a partir de uma data base, em ordem cronológica |
| **4) Scripts da semana** | Roda os scripts de desenvolvimento da semana (`GFSIS-####.sql`) |
| **5) Configurar standalone.xml e hosts** | Só reconfigura WildFly + hosts, sem baixar/restaurar |

> Cada uma dessas ações está documentada em detalhe no [`README.md`](./README.md).

---

## ⌨️ Navegação no menu

| Tecla | Ação |
|---|---|
| ↑ / ↓ | Navegar entre as opções |
| `1`–`9` | Selecionar uma opção diretamente |
| **Enter** | Confirmar |
| **ESC** | Sair / fechar |
| **R** *(ao fim, com erro)* | Refazer o processamento invalidando o cache dos que falharam |

> Ctrl+C está desabilitado para evitar fechamento acidental durante um processo.

---

## ❓ Dúvidas rápidas

**Como atualizo o idb depois de baixado?**
Se você usou `git clone`, abra o Git Bash em `C:\idb` e rode `git pull`. Se baixou o ZIP, baixe novamente e substitua os arquivos (seu `.env` e a pasta `data/` não são afetados por não estarem no repositório).

**A entrevista apareceu de novo, por quê?**
Provavelmente alguma variável obrigatória ficou em branco ou foi removida do `.env`. O idb só pula a entrevista quando **todas** as variáveis obrigatórias estão preenchidas.

**Apareceu o UAC pedindo permissão de administrador. É normal?**
Sim. O idb precisa de privilégio elevado para editar o `hosts` e o `standalone.xml`. Ele reabre sozinho em uma janela já elevada.

**Onde ficam meus dados de configuração e backups?**
- Configurações: `C:\idb\.env` (só na sua máquina)
- Backups baixados: `C:\backup\certificado` e `C:\backup\controle` (na raiz da unidade do idb)
- Cache de SQLs processados: pasta `C:\idb\data\`

**Ele baixou o backup errado / dois backups. Como assim?**
Isso foi corrigido: o idb agora se limita a **um único arquivo, o da data informada**, tanto no download do servidor quanto para a sua máquina, e remove backups antigos do mesmo banco na pasta local antes de baixar.

**Preciso preencher a planilha do Excel?**
Não é obrigatório. Se você pular o campo `EXCEL_PATH`, o idb apenas perguntará o número da BD manualmente quando precisar. Se preencher, o idb lê a planilha uma vez, monta um cache em `data/planilha-banco-cache.txt` e passa a sugerir a BD da instância (Enter aceita a sugestão) — bem mais rápido que abrir o Excel toda vez.

---

Para o detalhamento completo de **cada opção de menu e fluxo**, consulte o [`README.md`](./README.md).
