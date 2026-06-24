# idb — Guia de Uso

> **idb** (*Instance Database*) é uma ferramenta de linha de comando que monta, em poucos passos guiados, uma **cópia local completa de um banco de dados PostgreSQL** na sua máquina — pronta para você desenvolver.

Este guia explica **o que a ferramenta é**, **o que ela faz por você** e **como configurá-la na primeira vez** para começar a operar.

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
| **Atualizar "proximaversao"** | Aplica as *migrations* SQL incrementais que faltam, em ordem |
| **Rodar scripts da semana** | Executa os scripts de desenvolvimento da semana (`GFSIS-####.sql`) |
| **Configurar WildFly + hosts** | Injeta o *datasource* no `standalone.xml` e adiciona `nome.localhost` no `hosts` |
| **Cache inteligente de SQL** | Processa e reaproveita os SQLs ajustados, acelerando execuções seguintes |

**Resultado final ao instanciar um banco chamado `meucliente`:**

- Um banco `gestaofacil_meucliente` criado e restaurado no seu PostgreSQL local
- Um *datasource* correspondente configurado no WildFly
- Uma entrada `127.0.0.1  meucliente.localhost` no arquivo `hosts`

---

## 📋 Requisitos

Antes de usar, garanta que estes itens estão instalados na sua máquina:

| Ferramenta | Para que é usada |
|---|---|
| **Git Bash** | Ambiente onde o script roda (vem com o Git for Windows) |
| **PuTTY** (`plink` + `pscp`) | Acessar o servidor de backup por SSH e baixar os arquivos |
| **PostgreSQL** | Comandos `psql`, `createdb`, `dropdb`, `pg_restore` disponíveis no `PATH` |
| **WildFly** | Para a configuração automática do *datasource* |
| **Microsoft Excel** *(opcional)* | Apenas para descobrir o número da BD automaticamente via planilha |

---

## 🛠️ Configuração inicial — a Entrevista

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
| `LOCAL_BACKUP_GFSIS` | Pasta local de backups (gfsis) | 🟢 Com exemplo |
| `LOCAL_BACKUP_CONTROLE` | Pasta local de backups (controle) | 🟢 Com exemplo |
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

## 🚀 Primeiros passos

1. **Copie a pasta** `idb` para `C:\idb`.
2. **Execute o `idb.bat`** (ele abre o Git Bash já com permissão de administrador).
   - 💡 Dica: crie um atalho do `idb.bat` na Área de Trabalho para facilitar.
3. Na **primeira execução**, a entrevista de configuração aparece automaticamente — responda às perguntas (veja a seção acima).
4. Em seguida, o idb pergunta o **nome do banco** que você quer trabalhar (ex.: `meucliente`).
5. Escolha no menu **o que deseja fazer**:
   - Se o banco **ainda não existe**, ele segue direto para a instanciação completa (baixa o backup, restaura e configura tudo).
   - Se o banco **já existe**, aparece um menu de gerenciamento (recriar, atualizar, rodar scripts, etc.).
6. Acompanhe o progresso na tela — ✔ verde indica sucesso, mensagens em vermelho indicam erros.

> Pronto! Ao final, seu banco local estará criado, restaurado e configurado para você desenvolver.

### Navegação no menu

| Tecla | Ação |
|---|---|
| ↑ / ↓ | Navegar entre as opções |
| `1`–`9` | Selecionar uma opção diretamente |
| **Enter** | Confirmar |
| **ESC** | Sair / fechar |

---

## ❓ Dúvidas rápidas

**A entrevista apareceu de novo, por quê?**
Provavelmente alguma variável obrigatória ficou em branco ou foi removida do `.env`. O idb só pula a entrevista quando **todas** as variáveis obrigatórias estão preenchidas.

**Onde ficam meus dados de configuração e backups?**
- Configurações: `C:\idb\.env` (só na sua máquina)
- Backups baixados e arquivos de cache: pasta `data/` e as pastas locais de backup que você configurou

**Preciso preencher a planilha do Excel?**
Não é obrigatório. Se você pular o campo `EXCEL_PATH`, o idb apenas perguntará o número da BD manualmente quando precisar.

---

Para o detalhamento completo de **cada opção de menu e fluxo**, consulte o [`README.md`](./README.md).
