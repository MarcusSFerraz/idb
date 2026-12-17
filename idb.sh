#!/bin/bash

trap '' INT

# ══════════════════════════════════════════════════════════════════════════════
# Auto-elevação para administrador (permite rodar o idb.sh direto, sem o idb.bat)
# ══════════════════════════════════════════════════════════════════════════════
# 'net session' só funciona como administrador. Se falhar, o idb se relança
# elevado via UAC (PowerShell Start-Process -Verb RunAs) abrindo uma nova janela
# do Git Bash (mintty + bash --login) que reexecuta este script, e encerra a
# instância atual não-elevada. Quando aberto pelo idb.bat (que já eleva), o teste
# passa e o fluxo segue normalmente — sem prompt duplo nem loop.
#
# Obs.: usa-se 'mintty + bash --login' (e NÃO 'git-bash.exe -c "..."'), pois o
# git-bash.exe, quando chamado via Start-Process, ignora o comando e abre apenas
# um shell interativo. O 'bash --login' recria o ambiente MSYS (MSYSTEM, PATH);
# os utilitários Windows (net, powershell, psql) vêm do PATH de máquina herdado.
if ! net session >/dev/null 2>&1; then
    _self="$(readlink -f "$0")"
    _mintty_win="$(cygpath -w /usr/bin/mintty.exe 2>/dev/null)"

    if [ -z "$_self" ] || [ ! -f /usr/bin/mintty.exe ]; then
        echo "ERRO: não foi possível localizar o mintty.exe para elevar privilégios." >&2
        echo "Abra o idb como administrador (ou use o idb.bat)." >&2
        exit 1
    fi

    echo "Solicitando privilégios de administrador..."
    powershell.exe -NoProfile -NonInteractive -Command \
        "Start-Process -FilePath '$_mintty_win' -ArgumentList '/usr/bin/bash','--login','$_self' -Verb RunAs"
    exit 0
fi

# ── Definição das variáveis obrigatórias para a entrevista de configuração
# Formato: "VARNAME|Descrição|Exemplo|flag"  — 4º campo (flag):
#   vazio = exibe o exemplo; Enter usa o exemplo
#   "s"   = sensível: sem exemplo, obrigatório digitar
#   "m"   = obrigatório: exibe o exemplo apenas como formato ilustrativo; Enter NÃO usa o exemplo
#   "o"   = opcional: Enter pula (salva vazio e não pergunta mais)
_REQUIRED_VARS=(
    "PG_USER|Usuário do PostgreSQL|postgres|"
    "PG_PASSWORD|Senha do PostgreSQL||s"
    "SSH_HOST|IP do servidor de backup|192.168.0.10|m"
    "SSH_USER|Usuário SSH do servidor|usuario_ssh|m"
    "SSH_PASS|Senha SSH do servidor||s"
    "PLINK_PATH|Caminho do plink.exe — use formato Git Bash|/c/Program Files/PuTTY/plink.exe|"
    "PSCP_PATH|Caminho do pscp.exe — use formato Git Bash|/c/Program Files/PuTTY/pscp.exe|"
    "STANDALONE_GFSIS_WIN|standalone.xml do WildFly GFSIS — use barras normais (/)|C:/Servers/wildfly-22.0.1.GFSIS_ECLIPSE/standalone/configuration/standalone.xml|"
    "STANDALONE_CONTROLE_WIN|standalone.xml do WildFly Controle — use barras normais (/)|C:/Servers/wildfly-22.0.1.GFSISLC_ECLIPSE/standalone/configuration/standalone.xml|"
    "GFSIS_DIR|Diretório raiz do projeto GFSIS — formato Git Bash|/c/gfsis-eclipse|"
    "CONTROLE_DIR|Diretório raiz do projeto GFSISCONTROLE — formato Git Bash|/c/projetos/gfsislc-eclipse|"
    "HOMOLOG_FILE_GFSIS|Caminho completo do arquivo de homologação do GFSIS (certificado) — formato Git Bash|/c/backup/certificado/homg.txt|"
    "HOMOLOG_FILE_CONTROLE|Caminho completo do arquivo de homologação do Controle — formato Git Bash|/c/backup/controle/homgc.txt|"
    "EXCEL_PATH|Planilha de alocação de servidores — use barras normais (/) — Enter para pular|C:/idb/Alocação Servidores.xlsx|o"
)

_entrevista() {
    local _env_file="$1"
    local _changed=false

    for _entry in "${_REQUIRED_VARS[@]}"; do
        local _var="${_entry%%|*}"
        local _rest1="${_entry#*|}"
        local _desc="${_rest1%%|*}"
        local _rest2="${_rest1#*|}"
        local _ex="${_rest2%%|*}"
        local _flag="${_rest2##*|}"

        local _cur
        _cur=$(grep "^${_var}=" "$_env_file" 2>/dev/null | cut -d= -f2-)
        if [ "$_flag" = "o" ]; then
            grep -q "^${_var}=" "$_env_file" 2>/dev/null && continue
        else
            [ -n "$(printf '%s' "$_cur" | tr -d '[:space:]"')" ] && continue
        fi

        if ! $_changed; then
            echo ""
            printf "\e[1;36m══════════════════════════════════════════════\e[0m\n"
            printf "\e[1;36m  Configuração inicial — idb\e[0m\n"
            printf "\e[1;36m══════════════════════════════════════════════\e[0m\n"
            echo ""
            printf "Variáveis não configuradas encontradas.\n"
            echo ""
            _changed=true
        fi

        printf "\e[1;33m%s\e[0m\n" "$_desc"
        if [ "$_flag" = "o" ]; then
            [ -n "$_ex" ] && printf "  \e[0;90mExemplo : %s\e[0m\n" "$_ex"
            printf "  \e[0;90m(Enter para pular)\e[0m\n"
        elif [ "$_flag" = "m" ]; then
            [ -n "$_ex" ] && printf "  \e[0;90mFormato : %s\e[0m\n" "$_ex"
            printf "  \e[0;90m(obrigatório — digite o valor)\e[0m\n"
        elif [ "$_flag" != "s" ] && [ -n "$_ex" ]; then
            printf "  \e[0;90mExemplo : %s\e[0m\n" "$_ex"
            printf "  \e[0;90m(Enter usa o exemplo)\e[0m\n"
        fi

        local _val=""
        while [ -z "$_val" ]; do
            IFS= read -rp "  → " _val
            # trim: remove espaços, tabs e CR do início e do fim do que foi digitado
            _val="${_val#"${_val%%[![:space:]]*}"}"
            _val="${_val%"${_val##*[![:space:]]}"}"
            if [ -z "$_val" ]; then
                if [ "$_flag" = "o" ]; then
                    break
                elif [ "$_flag" != "s" ] && [ "$_flag" != "m" ] && [ -n "$_ex" ]; then
                    _val="$_ex"
                else
                    printf "  \e[1;31mCampo obrigatório — digite o valor:\e[0m\n"
                fi
            fi
        done
        echo ""

        local _tmp
        _tmp=$(mktemp)
        grep -v "^${_var}=" "$_env_file" > "$_tmp" 2>/dev/null || true
        printf '%s="%s"\n' "$_var" "$_val" >> "$_tmp"
        mv "$_tmp" "$_env_file"
    done

    if $_changed; then
        printf "\e[1;32m✔ Configuração salva em: %s\e[0m\n" "$_env_file"
        echo ""
    fi
}

# Garante que valores com espaços no .env estejam entre aspas duplas.
# Corrige .envs criados manualmente ou por versões antigas do script.
_sanitizar_env() {
    local _f="$1"
    local _tmp; _tmp=$(mktemp)
    while IFS= read -r _line || [ -n "$_line" ]; do
        if [[ "$_line" =~ ^([A-Za-z_][A-Za-z0-9_]*)=(.+)$ ]]; then
            local _k="${BASH_REMATCH[1]}"
            local _v="${BASH_REMATCH[2]}"
            if [[ "${_v:0:1}" != '"' ]] && [[ "${_v:0:1}" != "'" ]] && [[ "$_v" == *[[:space:]]* ]]; then
                printf '%s="%s"\n' "$_k" "$_v" >> "$_tmp"
            else
                printf '%s\n' "$_line" >> "$_tmp"
            fi
        else
            printf '%s\n' "$_line" >> "$_tmp"
        fi
    done < "$_f"
    mv "$_tmp" "$_f"
}

# ── Configuração do ambiente
_ENV_FILE="$(dirname "$(readlink -f "$0")")/.env"
[ ! -f "$_ENV_FILE" ] && touch "$_ENV_FILE"
_entrevista "$_ENV_FILE"
_sanitizar_env "$_ENV_FILE"
set -a
source "$_ENV_FILE"
set +a

IDB_DIR="$(dirname "$(readlink -f "$0")")"
export PGPASSWORD="$PG_PASSWORD"
PLINK="$PLINK_PATH"
PSCP="$PSCP_PATH"

# IMPORTANTE: o Git for Windows (/etc/profile.d/aliases.sh) aliasa psql -> "winpty psql.exe".
# O winpty exige um terminal real e aborta com "stdout is not a tty" quando a saída do
# psql é redirecionada para arquivo (ex.: psql ... -f arquivo > saida 2>&1). Como o idb
# sempre roda o psql de forma não-interativa, todas as chamadas usam "command psql" para
# ignorar o alias e executar o binário real. NÃO troque "command psql" por "psql".

SQL_DIR_GFSIS="${GFSIS_DIR}/db/atualizacao"
SQL_DIR_CONTROLE="${CONTROLE_DIR}/db/atualizacao"
SCRIPT_DIR_GFSIS="${GFSIS_DIR}/db/script"
SCRIPT_DIR_CONTROLE="${CONTROLE_DIR}/db/script"

# ── Pastas de backup: sempre dentro de data/ (que é ignorado pelo git), para
#    que os backups baixados nunca sejam commitados por engano.
#    (data/backup/certificado e data/backup/controle). Não são mais
#    perguntadas na entrevista; se não existirem, são criadas aqui.
LOCAL_BACKUP_GFSIS="${IDB_DIR}/data/backup/certificado"
LOCAL_BACKUP_CONTROLE="${IDB_DIR}/data/backup/controle"
for _bdir in "$LOCAL_BACKUP_GFSIS" "$LOCAL_BACKUP_CONTROLE"; do
    if [ ! -d "$_bdir" ]; then
        mkdir -p "$_bdir" && echo "Pasta de backup criada: $_bdir"
    fi
done

menu() {
    local title="$1"; shift
    local options=("$@")
    local selected=0
    local num=${#options[@]}

    echo ""
    echo "$title"
    echo ""

    _menu_draw() {
        local highlight="$1"  # "hover" ou "selected"
        for i in "${!options[@]}"; do
            if [ $i -eq $selected ]; then
                if [ "$highlight" = "selected" ]; then
                    printf "\e[1;33m  ✔ %d) %s\e[0m\n" "$((i+1))" "${options[$i]}"
                else
                    printf "\e[1;36m  ▶ %d) %s\e[0m\n" "$((i+1))" "${options[$i]}"
                fi
            else
                printf "    %d) %s\n" "$((i+1))" "${options[$i]}"
            fi
        done
    }

    _menu_draw hover
    tput civis 2>/dev/null
    # Desativa a quebra automática de linha: opções longas (ex.: com caminhos)
    # passariam de 80 colunas e ocupariam 2 linhas físicas, quebrando a conta do
    # 'tput cuu $num' no redesenho e deixando linhas fantasma. Reativado ao sair.
    tput rmam 2>/dev/null

    while true; do
        IFS= read -rsn1 key
        if [[ "$key" == $'\x1b' ]]; then
            IFS= read -rsn2 -t 0.1 seq
            key="${key}${seq}"
        fi

        case "$key" in
            $'\x1b[A')
                [ $selected -gt 0 ] && ((selected--)) ;;
            $'\x1b[B')
                [ $selected -lt $((num-1)) ] && ((selected++)) ;;
            $'\x1b')
                tput smam 2>/dev/null; tput cnorm 2>/dev/null; echo ""; exit 0 ;;
            [1-9])
                local idx=$(( key - 1 ))
                if [ $idx -lt $num ]; then
                    selected=$idx
                    tput cuu $num 2>/dev/null
                    _menu_draw selected
                    break
                fi ;;
            '') break ;;
        esac

        tput cuu $num 2>/dev/null
        _menu_draw hover
    done

    tput cuu $num 2>/dev/null
    _menu_draw selected
    tput cnorm 2>/dev/null
    tput smam 2>/dev/null
    echo ""
    return $selected
}

ok() {
    printf "\e[1;32m✔ %s\e[0m\n" "$1"
}

finalizar() {
    echo ""
    printf "Pressione \e[1;32mEnter\e[0m para novo processo ou \e[1;31mESC\e[0m para fechar..."
    while true; do
        IFS= read -rsn1 key
        if [[ "$key" == $'\x1b' ]]; then
            echo ""
            exit 0
        elif [[ "$key" == "" ]]; then
            clear
            exec bash "$0"
        fi
    done
}

die() {
    echo ""
    printf "\e[1;31mERRO: %s\e[0m\n" "$1"
    echo ""
    read -p "Deseja tentar novamente? (y/n): " RETRY
    if [[ "$RETRY" =~ ^[Yy]$ ]]; then
        clear
        exec bash "$0"
    else
        echo ""
        finalizar
        exit 1
    fi
}

# Processa um arquivo SQL original para a versão ajustada:
#   - ADD COLUMN: adiciona IF NOT EXISTS em toda instrução ADD COLUMN sem ele
#   - ADD CONSTRAINT: envolve em DO $$ EXCEPTION WHEN duplicate_object OR duplicate_table
#     Quando um ALTER TABLE mistura ADD COLUMN + ADD CONSTRAINT, os blocos são
#     separados: ADD COLUMN vira um ALTER TABLE independente; ADD CONSTRAINT fica no DO $$
#   - CREATE INDEX: adiciona IF NOT EXISTS se ausente (suporta UNIQUE e CONCURRENTLY)
#   - UPDATEs de nível superior: removidos integralmente
_processar_sql() {
    local _in="$1"
    local _out="$2"
    awk '
    BEGIN {
        # IGNORECASE=1: SQL é case-insensitive. Sem isto, palavras-chave em minúsculas
        # (ex.: "add column if not exists") não eram reconhecidas e o idb acabava
        # duplicando o "IF NOT EXISTS". Vale para TODAS as regras abaixo.
        IGNORECASE = 1
        in_constr = 0; in_alter = 0; in_upd = 0; in_do = 0
        buf = ""; alter_header = ""; conname = ""
        n_alter = 0
        print "-- Auto-processado por idb: constraints protegidas, indices com IF NOT EXISTS, UPDATEs removidos"
    }

    # Emite o bloco ALTER TABLE com as linhas acumuladas.
    # fix_comma=1: troca a virgula final da ultima linha por ponto-e-virgula (split ADD COLUMN / ADD CONSTRAINT).
    function flush_alter_cols(fix_comma,    i) {
        if (n_alter == 0) return
        if (fix_comma) sub(/,[[:space:]]*$/, ";", alter_lines[n_alter])
        print alter_header
        for (i = 1; i <= n_alter; i++) print alter_lines[i]
        n_alter = 0
    }

    function emit_do_block() {
        print "DO $$"
        print "BEGIN"
        print buf
        print "EXCEPTION WHEN duplicate_object OR duplicate_table THEN NULL;"
        print "END $$;"
        in_constr = 0; buf = ""; conname = ""
    }

    {
        # ── ADD COLUMN: garantir IF NOT EXISTS (aplica antes de qualquer outra logica)
        if ($0 !~ /^[[:space:]]*--/ && $0 ~ /ADD[[:space:]]+COLUMN[[:space:]]/ && $0 !~ /ADD[[:space:]]+COLUMN[[:space:]]+IF[[:space:]]+NOT[[:space:]]+EXISTS/) {
            sub(/ADD[[:space:]]+COLUMN[[:space:]]+/, "ADD COLUMN IF NOT EXISTS ", $0)
        }

        # ── Bloco DO $$ ... END $$: passar sem transformar o interior
        if (!in_constr && !in_alter && !in_upd && !in_do && $0 ~ /^[[:space:]]*DO[[:space:]]+\$/) {
            in_do = 1
            print; next
        }
        if (in_do) {
            if ($0 ~ /END[[:space:]]+\$[^$]*\$[[:space:]]*;/) in_do = 0
            print; next
        }

        # ── Remover UPDATEs de nivel superior
        if (!in_constr && !in_alter && !in_upd && $0 ~ /^[[:space:]]*UPDATE[[:space:]]/) in_upd = 1
        if (in_upd) {
            if ($0 ~ /;[[:space:]]*$/) in_upd = 0
            next
        }

        # ── CREATE INDEX: adicionar IF NOT EXISTS se ausente
        if (!in_constr && !in_alter && $0 ~ /^[[:space:]]*CREATE[[:space:]]+(UNIQUE[[:space:]]+)?INDEX[[:space:]]/ && $0 !~ /IF[[:space:]]+NOT[[:space:]]+EXISTS/) {
            if ($0 ~ /CONCURRENTLY[[:space:]]+/)
                sub(/CONCURRENTLY[[:space:]]+/, "CONCURRENTLY IF NOT EXISTS ", $0)
            else
                sub(/INDEX[[:space:]]+/, "INDEX IF NOT EXISTS ", $0)
            print; next
        }

        # ── ALTER TABLE + ADD CONSTRAINT na mesma linha
        if (!in_constr && !in_alter && $0 ~ /ALTER[[:space:]]+TABLE/ && $0 ~ /ADD[[:space:]]+CONSTRAINT/) {
            conname = $0
            sub(/.*ADD[[:space:]]+CONSTRAINT[[:space:]]+/, "", conname)
            sub(/[[:space:]].*/, "", conname)
            buf = "    " $0
            in_constr = 1
            if ($0 ~ /;[[:space:]]*$/) emit_do_block()
            next
        }

        # ── ALTER TABLE sem ADD CONSTRAINT: iniciar coleta de linhas
        if (!in_constr && !in_alter && $0 ~ /^[[:space:]]*ALTER[[:space:]]+TABLE[[:space:]]/) {
            in_alter = 1
            alter_header = $0
            n_alter = 0
            if ($0 ~ /;[[:space:]]*$/) { print $0; in_alter = 0; alter_header = "" }
            next
        }

        # ── Dentro de ALTER TABLE: encontrou ADD CONSTRAINT
        if (in_alter && $0 ~ /ADD[[:space:]]+CONSTRAINT/) {
            conname = $0
            sub(/.*ADD[[:space:]]+CONSTRAINT[[:space:]]+/, "", conname)
            sub(/[[:space:]].*/, "", conname)
            saved_header = alter_header
            # Se havia ADD COLUMN (ou outros ops) antes, emiti-los como ALTER TABLE separado
            if (n_alter > 0) { flush_alter_cols(1); print "" }
            buf = "    " saved_header "\n    " $0
            alter_header = ""; in_alter = 0; in_constr = 1
            if ($0 ~ /;[[:space:]]*$/) emit_do_block()
            next
        }

        # ── Dentro de ALTER TABLE: acumular linha ate o fim do bloco
        if (in_alter) {
            alter_lines[++n_alter] = $0
            if ($0 ~ /;[[:space:]]*$/) {
                flush_alter_cols(0)
                in_alter = 0; alter_header = ""
            }
            next
        }

        # ── Dentro de constraint multi-linha: coletar ate o ponto-e-virgula
        if (in_constr) {
            buf = buf "\n    " $0
            if ($0 ~ /;[[:space:]]*$/) emit_do_block()
            next
        }

        print
    }
    ' "$_in" > "$_out"
}

# ══════════════════════════════════════════════════════════════════════════════
# Helpers de data para a atualização "proximaversao" por bloco datado.
# Os arquivos-fonte trazem vários blocos separados por delimitadores no formato:
#   ----...(traços)... DD/MM/AAAA
# Há dois layouts, conforme o sistema:
#   • gfsis (proximaVersao*.sql): a data vem ANTES do SQL daquele dia — o bloco
#     fica ABAIXO do delimitador (captura "baixo").
#   • gfsiscontrole (atualizacao*.sql): o SQL vem primeiro e a data é gravada só
#     DEPOIS do código — o delimitador rotula o bloco ACIMA dele (captura "cima").
# Estes helpers convertem datas e extraem/listam blocos por data. Internamente
# usamos AAAAMMDD (ordenável); o usuário digita DD/MM/AAAA.
# ══════════════════════════════════════════════════════════════════════════════
# Converte "DD/MM/AAAA" -> "AAAAMMDD". Retorna 1 se o formato for inválido.
_data_para_num() {
    local d="$1"
    if [[ ! "$d" =~ ^([0-9]{2})/([0-9]{2})/([0-9]{4})$ ]]; then
        return 1
    fi
    printf '%s%s%s\n' "${BASH_REMATCH[3]}" "${BASH_REMATCH[2]}" "${BASH_REMATCH[1]}"
}

# Converte "AAAAMMDD" -> "DD/MM/AAAA".
_num_para_data() {
    local n="$1"
    printf '%s/%s/%s\n' "${n:6:2}" "${n:4:2}" "${n:0:4}"
}

# Lista as datas (uma por linha, como AAAAMMDD) dos delimitadores de um arquivo-fonte.
# Delimitador tolerante: linha só de traços (>=10) seguida de DD/MM/AAAA.
_listar_datas_fonte() {
    awk '
        match($0, /^-{10,}[[:space:]]+([0-9]{1,2})\/([0-9]{1,2})\/([0-9]{4})[[:space:]]*$/, m) {
            printf "%04d%02d%02d\n", m[3], m[2], m[1]
        }
    ' "$1"
}

# Extrai o bloco de uma data (DD/MM/AAAA) de um arquivo-fonte. Grava em <saida>.
# <dir> define de que lado do delimitador está o SQL daquela data:
#   • "baixo" (padrão, gfsis): as linhas ENTRE o delimitador da data e o próximo
#     delimitador (ou EOF) — a data vem ANTES do código.
#   • "cima" (gfsiscontrole): as linhas ENTRE o delimitador anterior (ou início do
#     arquivo) e o delimitador da data — a data vem DEPOIS do código.
_extrair_bloco_data() {
    local _src="$1" _data="$2" _out="$3" _dir="${4:-baixo}"
    awk -v alvo="$_data" -v dir="$_dir" '
        BEGIN {
            split(alvo, a, "/")
            alvo_norm = sprintf("%02d/%02d/%04d", a[1], a[2], a[3])
            n = 0
        }
        match($0, /^-{10,}[[:space:]]+([0-9]{1,2})\/([0-9]{1,2})\/([0-9]{4})[[:space:]]*$/, m) {
            atual = sprintf("%02d/%02d/%04d", m[1], m[2], m[3])
            if (dir == "cima") {
                # Bloco ACIMA do delimitador: ao achar a data-alvo, emite o buffer
                # acumulado desde o delimitador anterior (ou início do arquivo).
                if (atual == alvo_norm) {
                    for (i = 1; i <= n; i++) print buf[i]
                    exit
                }
                n = 0
                next
            }
            capt = (atual == alvo_norm) ? 1 : 0
            next
        }
        dir == "cima" { buf[++n] = $0; next }
        capt { print }
    ' "$_src" > "$_out"
}

# ══════════════════════════════════════════════════════════════════════════════
# 1. Nome do banco
# ══════════════════════════════════════════════════════════════════════════════
_LAST_DB_FILE="${IDB_DIR}/data/last-db.txt"
_LAST_DB=""
[ -f "$_LAST_DB_FILE" ] && _LAST_DB=$(tr -d '[:space:]' < "$_LAST_DB_FILE")

echo ""
printf "\e[1;36m══════════════════════════════════════════════\e[0m\n"
printf "\e[1;36m  IDB — Instance Database\e[0m\n"
printf "\e[1;36m══════════════════════════════════════════════\e[0m\n"

echo ""
read -e -p $'  Nome do banco: \001\e[1;36m\002' -i "$_LAST_DB" DBNAME
printf "\e[0m"
if [ -z "$DBNAME" ]; then
    die "Nome do banco não pode ser vazio."
fi
printf "\e[1A\e[2K\e[1;33m  ✔ %s\e[0m\n" "$DBNAME"

mkdir -p "${IDB_DIR}/data"
echo "$DBNAME" > "$_LAST_DB_FILE"

FULL_DBNAME="gestaofacil_${DBNAME}"

menu "O que deseja fazer?" \
    "Gerenciar banco de dados" \
    "Limpeza de cache"
ACAO_PRINCIPAL=$(($? + 1))

# ══════════════════════════════════════════════════════════════════════════════
# Função: rodar scripts das demandas semanais (GFSIS-XXXX.sql)
# ══════════════════════════════════════════════════════════════════════════════
_acao_rodar_scripts_semana() {
    menu "Sistema:" \
        "gfsis" \
        "gfsiscontrole"
    SIS_SCR=$(($? + 1))

    case "$SIS_SCR" in
        1)
            _SCR_DIR="$SCRIPT_DIR_GFSIS"
            _SCR_PROC_DIR="${IDB_DIR}/data/scripts/gfsis"
            ;;
        2)
            _SCR_DIR="$SCRIPT_DIR_CONTROLE"
            _SCR_PROC_DIR="${IDB_DIR}/data/scripts/controle"
            ;;
        *) die "Opção inválida." ;;
    esac
    mkdir -p "$_SCR_PROC_DIR"

    _PG_TMP_SCR=$(mktemp)
    command psql -U "$PG_USER" -tA -o "$_PG_TMP_SCR" -c "SELECT 1 FROM pg_database WHERE datname='${FULL_DBNAME}'" 2>/dev/null
    _DB_SCR=$(tr -d '[:space:]' < "$_PG_TMP_SCR")
    rm -f "$_PG_TMP_SCR"
    if [ "$_DB_SCR" != "1" ]; then
        die "Banco '${FULL_DBNAME}' não encontrado no Postgres."
    fi

    echo ""
    echo "Buscando scripts GFSIS-*.sql em ${_SCR_DIR}..."

    declare -a SCR_SORTABLE=()
    while IFS= read -r f; do
        filename=$(basename "$f")
        num=$(echo "$filename" | sed -n 's/GFSIS-\([0-9][0-9]*\)\.sql/\1/p')
        [ -z "$num" ] && continue
        SCR_SORTABLE+=("${num}|${f}")
    done < <(find "$_SCR_DIR" -maxdepth 1 -name "GFSIS-*.sql" 2>/dev/null)

    if [ ${#SCR_SORTABLE[@]} -eq 0 ]; then
        echo "Nenhum script GFSIS-*.sql encontrado em ${_SCR_DIR}."
        echo ""
        finalizar
        exit 0
    fi

    IFS=$'\n' SCR_SORTED=($(printf '%s\n' "${SCR_SORTABLE[@]}" | sort -t'|' -k1,1n))
    unset IFS

    printf "\e[1;33mScripts encontrados (%d):\e[0m\n" "${#SCR_SORTED[@]}"
    for item in "${SCR_SORTED[@]}"; do
        printf "  • %s\n" "$(basename "${item#*|}")"
    done

    echo ""
    menu "Confirmar execução em '${FULL_DBNAME}'?" "Sim, executar todos" "Cancelar"
    SCR_CONFIRM=$(($? + 1))
    if [ "$SCR_CONFIRM" != "1" ]; then
        echo "Operação cancelada."
        finalizar
        exit 0
    fi

    echo ""
    for item in "${SCR_SORTED[@]}"; do
        num="${item%%|*}"
        f="${item#*|}"
        filename=$(basename "$f")
        OUT_TMP=$(mktemp)
        PROC_FILE="${_SCR_PROC_DIR}/${filename}"

        if [ ! -f "$PROC_FILE" ]; then
            printf "\e[0;90m  ↳ Processando %s...\e[0m\n" "$filename"
            _processar_sql "$f" "$PROC_FILE"
            printf "\e[0;90m  ↳ Versão ajustada salva em cache\e[0m\n"
        else
            printf "\e[0;90m  ↳ Usando versão ajustada do cache\e[0m\n"
        fi

        echo "Executando ${filename}..."
        command psql -U "$PG_USER" --set ON_ERROR_STOP=1 -d "$FULL_DBNAME" -f "$PROC_FILE" > "$OUT_TMP" 2>&1
        EXIT_CODE=$?

        if [ $EXIT_CODE -eq 0 ]; then
            ok "${filename} — OK"
        else
            ERR_MSG=$(grep -m1 "ERROR:" "$OUT_TMP" 2>/dev/null || head -1 "$OUT_TMP")
            printf "\e[1;31mERRO: %s falhou\e[0m\n" "$filename"
            printf "\e[1;31m  └─ %s\e[0m\n" "$ERR_MSG"
        fi
        echo "Fim da execução de ${filename}"
        rm -f "$OUT_TMP"
    done

    echo ""
    echo "══════════════════════════════════════════════════════════"
    echo ""
    ok "Execução dos scripts da semana concluída para '${FULL_DBNAME}'."
    finalizar
    exit 0
}

# ══════════════════════════════════════════════════════════════════════════════
# Helpers e funções do submenu de Limpeza de cache
# ══════════════════════════════════════════════════════════════════════════════

# Pede uma data limite ao usuário (DD/MM/AAAA). Retorna YYYYMMDD via stdout,
# ou string vazia se o usuário deixar em branco. Repete até formato válido.
_pedir_data_limite() {
    while true; do
        read -e -p $'  Data limite \e[0;90m(DD/MM/AAAA — o que vier antes será excluído; Enter para excluir tudo)\e[0m: ' _dl_input
        if [ -z "$_dl_input" ]; then
            echo ""
            return 0
        fi
        local _dl_num
        if ! _dl_num=$(_data_para_num "$_dl_input" 2>/dev/null); then
            printf "\e[1;31m  Formato inválido. Use DD/MM/AAAA.\e[0m\n"
            continue
        fi
        echo "$_dl_num"
        return 0
    done
}

# Opção 1: limpar cache de proxima-versao/atualizacao.sql (data/proximaversao/)
_acao_limpar_proxima_versao() {
    echo ""
    menu "Sistema:" "gfsis" "controle" "ambos"
    local _sis=$(($? + 1))

    local _dirs=()
    case "$_sis" in
        1) _dirs=("${IDB_DIR}/data/proximaversao/gfsis") ;;
        2) _dirs=("${IDB_DIR}/data/proximaversao/controle") ;;
        3) _dirs=("${IDB_DIR}/data/proximaversao/gfsis" "${IDB_DIR}/data/proximaversao/controle") ;;
    esac

    local _data_limite
    _data_limite=$(_pedir_data_limite)
    echo ""

    local _removed=0
    for _dir in "${_dirs[@]}"; do
        [ -d "$_dir" ] || continue
        for _f in "$_dir"/*.sql; do
            [ -f "$_f" ] || continue
            local _bn
            _bn=$(basename "$_f" .sql)
            # Ignora database-version.txt e qualquer nome não-numérico
            [[ "$_bn" =~ ^[0-9]{8}$ ]] || continue
            if [ -z "$_data_limite" ] || [[ "$_bn" < "$_data_limite" ]]; then
                rm -f "$_f"
                ((_removed++))
            fi
        done
    done

    if [ "$_removed" -eq 0 ]; then
        echo "Nenhum arquivo encontrado para exclusão."
    else
        ok "${_removed} arquivo(s) removido(s) do cache de proxima-versao/atualizacao.sql."
    fi
    finalizar
    exit 0
}

# Opção 2: limpar cache de scripts GFSIS-XXX.sql (data/scripts/)
_acao_limpar_scripts_semana() {
    echo ""
    local _dirs=(
        "${IDB_DIR}/data/scripts/gfsis"
        "${IDB_DIR}/data/scripts/controle"
    )

    local _data_limite
    _data_limite=$(_pedir_data_limite)
    echo ""

    local _removed=0
    if [ -z "$_data_limite" ]; then
        _removed=$(find "${_dirs[@]}" -type f -name "*.sql" 2>/dev/null | wc -l)
        find "${_dirs[@]}" -type f -name "*.sql" -delete 2>/dev/null
    else
        # Cria arquivo de referência com o timestamp da data limite para comparação de mtime
        local _tmp_ref
        _tmp_ref=$(mktemp)
        touch -t "${_data_limite:0:8}0000" "$_tmp_ref"
        while IFS= read -r _f; do
            rm -f "$_f"
            ((_removed++))
        done < <(find "${_dirs[@]}" -type f -name "*.sql" ! -newer "$_tmp_ref" 2>/dev/null)
        rm -f "$_tmp_ref"
    fi

    if [ "$_removed" -eq 0 ]; then
        echo "Nenhum arquivo encontrado para exclusão."
    else
        ok "${_removed} arquivo(s) removido(s) do cache de scripts GFSIS-XXX."
    fi
    finalizar
    exit 0
}

# Opção 3: limpar cache da planilha
_acao_limpar_planilha() {
    echo ""
    if [ ! -f "$_PLANILHA_CACHE" ]; then
        echo "Cache da planilha não encontrado (já estava limpo)."
    else
        rm -f "$_PLANILHA_CACHE"
        ok "Cache da planilha removido."
    fi
    finalizar
    exit 0
}

# Opção 4: limpar backups
_acao_limpar_backups() {
    echo ""
    local _dirs=("$LOCAL_BACKUP_GFSIS" "$LOCAL_BACKUP_CONTROLE")

    local _data_limite
    _data_limite=$(_pedir_data_limite)
    echo ""

    local _removed=0
    for _dir in "${_dirs[@]}"; do
        [ -d "$_dir" ] || continue
        while IFS= read -r _f; do
            local _bn
            _bn=$(basename "$_f")
            if [ -z "$_data_limite" ]; then
                rm -f "$_f"
                ((_removed++))
            else
                # Extrai YYYY-MM-DD do nome do arquivo (ex: gestaofacil_mydb-2026-10-23.dump)
                local _file_date
                _file_date=$(echo "$_bn" | grep -oE '[0-9]{4}-[0-9]{2}-[0-9]{2}' | tail -1)
                if [ -n "$_file_date" ]; then
                    local _file_date_num="${_file_date//-/}"
                    if [[ "$_file_date_num" < "$_data_limite" ]]; then
                        rm -f "$_f"
                        ((_removed++))
                    fi
                fi
            fi
        done < <(find "$_dir" -maxdepth 1 -type f 2>/dev/null)
    done

    if [ "$_removed" -eq 0 ]; then
        echo "Nenhum backup encontrado para exclusão."
    else
        ok "${_removed} backup(s) removido(s)."
    fi
    finalizar
    exit 0
}

# Submenu de Limpeza de cache (opção 2 do menu principal)
_menu_gestao_ferramenta() {
    echo ""
    menu "Limpeza de cache — o que deseja limpar?" \
        "Limpar proxima-versao/atualizacao.sql" \
        "Limpar GFSIS-XXX.sql diário" \
        "Limpar planilha" \
        "Limpar backups"
    local _opcao_gc=$(($? + 1))
    case "$_opcao_gc" in
        1) _acao_limpar_proxima_versao ;;
        2) _acao_limpar_scripts_semana ;;
        3) _acao_limpar_planilha ;;
        4) _acao_limpar_backups ;;
    esac
}

# ══════════════════════════════════════════════════════════════════════════════
# Função: verificar/configurar standalone.xml e hosts
# ══════════════════════════════════════════════════════════════════════════════
_acao_standalone() {
    menu "Sistema:" \
        "gfsis          (GFSIS_ECLIPSE)" \
        "gfsiscontrole  (GFSISLC_ECLIPSE)"
    SIS_STANDALONE=$(($? + 1))
    case "$SIS_STANDALONE" in
        1) STANDALONE_WIN="$STANDALONE_GFSIS_WIN" ;;
        2) STANDALONE_WIN="$STANDALONE_CONTROLE_WIN" ;;
    esac

    echo ""
    echo "Verificando datasource no standalone.xml..."
    cat > /tmp/add_datasource.ps1 << 'PSEOF'
param([string]$StandaloneFile, [string]$DbName, [string]$PgUser, [string]$PgPassword)
if (-not (Test-Path $StandaloneFile)) { Write-Host "ERRO: Arquivo nao encontrado: $StandaloneFile"; exit 1 }
$fullDbName = "gestaofacil_$DbName"
$content = [System.IO.File]::ReadAllText($StandaloneFile, [System.Text.Encoding]::UTF8)
if ($content -match [regex]::Escape($fullDbName)) {
    Write-Host "Datasource ja existe para $fullDbName"
} else {
    $newDS = @"

                <datasource jndi-name="java:/${DbName}_gestaofacil_PostgreSQLDS" pool-name="gestaofacil_${DbName}" enabled="true" use-java-context="true">
                    <connection-url>jdbc:postgresql://localhost/gestaofacil_${DbName}</connection-url>
                    <driver>org.postgresql</driver>
                    <pool>
                        <min-pool-size>0</min-pool-size>
                        <max-pool-size>100</max-pool-size>
                    </pool>
                    <security>
                        <user-name>$PgUser</user-name>
                        <password>$PgPassword</password>
                    </security>
                </datasource>
"@
    $content = $content -replace '</datasources>', ($newDS + "`r`n            </datasources>")
    [System.IO.File]::WriteAllText($StandaloneFile, $content, [System.Text.Encoding]::UTF8)
    Write-Host "ADICIONADO: Datasource criado para $fullDbName no standalone.xml"
}
PSEOF
    powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "$(cygpath -w /tmp/add_datasource.ps1)" \
        -StandaloneFile "$STANDALONE_WIN" -DbName "$DBNAME" -PgUser "$PG_USER" -PgPassword "$PG_PASSWORD"

    echo ""
    echo "Verificando arquivo hosts..."
    cat > /tmp/add_host.ps1 << 'PSEOF'
param([string]$HostName)
$hostsFile = "C:\Windows\System32\drivers\etc\hosts"
$entry = "127.0.0.1`t$HostName.localhost"
$content = [System.IO.File]::ReadAllText($hostsFile, [System.Text.Encoding]::UTF8)
if ($content -match [regex]::Escape("$HostName.localhost")) {
    Write-Host "Entrada ja existe no hosts: $HostName.localhost"
} else {
    [System.IO.File]::AppendAllText($hostsFile, "`r`n$entry", [System.Text.Encoding]::UTF8)
    Write-Host "ADICIONADO: $entry no arquivo hosts"
}
PSEOF
    powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "$(cygpath -w /tmp/add_host.ps1)" \
        -HostName "$DBNAME"

    echo ""
    ok "Verificação concluída para '$FULL_DBNAME'."
    finalizar
    exit 0
}

# ══════════════════════════════════════════════════════════════════════════════
# Helpers de proximaversao / scripts da semana
# ══════════════════════════════════════════════════════════════════════════════
# Define os caminhos por sistema (1=gfsis, 2=gfsiscontrole) e cria os diretórios
# de cache. Reutilizado pela ação de proximaversao, pela ação de scripts da
# semana e pelo fluxo pós-restore.
_definir_paths_sistema() {
    case "$1" in
        1)
            SQL_DIR="$SQL_DIR_GFSIS"
            SQL_PREFIX="proximaVersao"
            SRC_BLOCO="baixo"   # data vem ANTES do código (bloco abaixo do delimitador)
            MIG_DIR="${IDB_DIR}/data/proximaversao/gfsis"
            VER_FILE="${MIG_DIR}/database-version.txt"
            SCRIPT_DIR_SEM="$SCRIPT_DIR_GFSIS"
            PROC_DIR_SCR="${IDB_DIR}/data/scripts/gfsis"
            ;;
        2)
            SQL_DIR="$SQL_DIR_CONTROLE"
            SQL_PREFIX="atualizacao"
            SRC_BLOCO="cima"    # data vem DEPOIS do código (bloco acima do delimitador)
            MIG_DIR="${IDB_DIR}/data/proximaversao/controle"
            VER_FILE="${MIG_DIR}/database-version.txt"
            SCRIPT_DIR_SEM="$SCRIPT_DIR_CONTROLE"
            PROC_DIR_SCR="${IDB_DIR}/data/scripts/controle"
            ;;
        *)
            die "Opção inválida."
            ;;
    esac
    # MIG_DIR guarda tanto os blocos tratados por data (AAAAMMDD.sql) quanto o
    # registro de versão (database-version.txt = última data aplicada por banco).
    mkdir -p "$MIG_DIR"
    mkdir -p "$PROC_DIR_SCR"
}

# ══════════════════════════════════════════════════════════════════════════════
# Worker: aplica os blocos de proximaversao POR DATA no banco. Não pede sistema e
# não chama finalizar/exit (usa return). Assume que _definir_paths_sistema já
# rodou. O usuário informa uma data base (com indicação da última aplicada); são
# aplicados, em ordem cronológica, todos os blocos com data ESTRITAMENTE MAIOR.
# Os candidatos vêm da união do cache de tratados (MIG_DIR/AAAAMMDD.sql) com os
# blocos ainda não tratados nos arquivos-fonte. Define ALL_OK=true quando todos
# os blocos foram aplicados com sucesso.
# ══════════════════════════════════════════════════════════════════════════════
_run_proxima_versao() {
    ALL_OK=false

    # ── Verificar se o banco existe localmente
    _PG_TMP2=$(mktemp)
    command psql -U "$PG_USER" -tA -o "$_PG_TMP2" -c "SELECT 1 FROM pg_database WHERE datname='${FULL_DBNAME}'" 2>/dev/null
    _DB_EXISTS=$(tr -d '[:space:]' < "$_PG_TMP2")
    rm -f "$_PG_TMP2"
    if [ "$_DB_EXISTS" != "1" ]; then
        die "Banco '${FULL_DBNAME}' não encontrado no Postgres. Instancie-o antes de atualizar."
    fi

    # ── Data base: indicação (amarelo) da última data aplicada no registro
    STORED=$(grep "^${DBNAME}=" "$VER_FILE" 2>/dev/null | cut -d= -f2 | tr -d '[:space:]')
    echo ""
    local _default_data=""
    if [[ "$STORED" =~ ^[0-9]{8}$ ]]; then
        _default_data=$(_num_para_data "$STORED")
        printf "\e[1;33m  ⓘ Última data aplicada em '%s': %s\e[0m\n" "$DBNAME" "$_default_data"
        echo "    Enter aplica tudo após essa data, ou informe outra data base (DD/MM/AAAA)."
    else
        printf "Sem histórico para '%s'. Informe a data base (aplica tudo após ela).\e[0m\n" "$DBNAME"
    fi
    echo ""
    printf "\e[1;36m  ▶ "
    read -e -i "$_default_data" DATA_INFORMADA
    printf "\e[0m"

    BASE_NUM=$(_data_para_num "$DATA_INFORMADA") || die "Data inválida. Use o formato DD/MM/AAAA."
    printf "\e[1A\e[2K\e[1;33m  ✔ Data base: %s\e[0m\n" "$(_num_para_data "$BASE_NUM")"

    # ── Coletar datas candidatas (> BASE_NUM) da união cache + arquivos-fonte.
    #    ORIGEM[AAAAMMDD] = "cache" ou o caminho do arquivo-fonte que contém o bloco.
    echo ""
    echo "Buscando blocos de atualização após ${DATA_INFORMADA}..."

    declare -A ORIGEM=()

    # Cache: blocos já tratados por data
    if [ -d "$MIG_DIR" ]; then
        while IFS= read -r _cf; do
            _cd=$(basename "$_cf" .sql)
            [[ "$_cd" =~ ^[0-9]{8}$ ]] || continue
            if [ "$((10#$_cd))" -gt "$((10#$BASE_NUM))" ]; then
                ORIGEM["$_cd"]="cache"
            fi
        done < <(find "$MIG_DIR" -maxdepth 1 -name "*.sql" 2>/dev/null)
    fi

    # Arquivos-fonte: varredura DECRESCENTE por número, com parada antecipada.
    # (assume número do arquivo crescente com a data — igual ao restante do idb).
    declare -a SRC_SORT=()
    while IFS= read -r _sf; do
        _sfn=$(basename "$_sf")
        _sn=$(echo "$_sfn" | sed -n "s/${SQL_PREFIX}\([0-9][0-9]*\).*/\1/p")
        [ -z "$_sn" ] && continue
        SRC_SORT+=("${_sn}|${_sf}")
    done < <(find "$SQL_DIR" -maxdepth 1 -name "${SQL_PREFIX}*.sql" 2>/dev/null)

    if [ ${#SRC_SORT[@]} -gt 0 ]; then
        IFS=$'\n' SRC_DESC=($(printf '%s\n' "${SRC_SORT[@]}" | sort -t'|' -k1,1nr))
        unset IFS
        for _item in "${SRC_DESC[@]}"; do
            _sf="${_item#*|}"
            _achou_futuro=false
            while IFS= read -r _bd; do
                [ -z "$_bd" ] && continue
                if [ "$((10#$_bd))" -gt "$((10#$BASE_NUM))" ]; then
                    _achou_futuro=true
                    # cache e arquivos mais novos (vistos antes) têm prioridade
                    [ -z "${ORIGEM[$_bd]:-}" ] && ORIGEM["$_bd"]="$_sf"
                fi
            done < <(_listar_datas_fonte "$_sf")
            # Nenhuma data futura neste arquivo → os mais antigos também não terão.
            $_achou_futuro || break
        done
    fi

    if [ ${#ORIGEM[@]} -eq 0 ]; then
        echo "Nenhuma atualização à frente de ${DATA_INFORMADA}."
        echo ""
        return 0
    fi

    # ── Ordenar as datas crescente (aplicação cronológica)
    IFS=$'\n' DATAS_ORD=($(printf '%s\n' "${!ORIGEM[@]}" | sort -n))
    unset IFS

    ok "Aplicando ${#DATAS_ORD[@]} bloco(s) em '${FULL_DBNAME}'..."

    declare -a SUCCESS_LIST=()
    declare -a FAILED_LIST=()
    RETRY_EXEC=true
    ALL_OK=false
    while $RETRY_EXEC; do
        RETRY_EXEC=false
        LAST_OK_NUM=""
        FIRST_ERR_FILE=""
        FIRST_ERR_MSG=""
        SUCCESS_LIST=()
        FAILED_LIST=()
        _gap=false   # trava o avanço da versão no primeiro bloco que falhar

        echo ""
        for _data in "${DATAS_ORD[@]}"; do
            _data_fmt=$(_num_para_data "$_data")
            TRATADO="${MIG_DIR}/${_data}.sql"
            OUT_TMP=$(mktemp)

            # Tratar (extrair do fonte + _processar_sql) se ainda não estiver em cache
            if [ ! -f "$TRATADO" ]; then
                _src="${ORIGEM[$_data]}"
                printf "\e[0;90m  ↳ Extraindo e tratando o bloco %s de %s...\e[0m\n" "$_data_fmt" "$(basename "$_src")"
                RAW_TMP=$(mktemp)
                _extrair_bloco_data "$_src" "$_data_fmt" "$RAW_TMP" "$SRC_BLOCO"
                if [ ! -s "$RAW_TMP" ]; then
                    printf "\e[1;31mERRO: bloco %s vazio ou não localizado em %s\e[0m\n" "$_data_fmt" "$(basename "$_src")"
                    FAILED_LIST+=("$_data_fmt")
                    _gap=true
                    if [ -z "$FIRST_ERR_FILE" ]; then
                        FIRST_ERR_FILE="$_data_fmt"
                        FIRST_ERR_MSG="bloco vazio ou não localizado"
                    fi
                    rm -f "$RAW_TMP" "$OUT_TMP"
                    continue
                fi
                _processar_sql "$RAW_TMP" "$TRATADO"
                rm -f "$RAW_TMP"
                printf "\e[0;90m  ↳ Bloco tratado salvo em cache\e[0m\n"
            else
                printf "\e[0;90m  ↳ Usando bloco tratado do cache (%s)\e[0m\n" "$_data_fmt"
            fi

            echo "Executando o bloco ${_data_fmt}..."
            command psql -U "$PG_USER" --set ON_ERROR_STOP=1 -d "$FULL_DBNAME" -f "$TRATADO" > "$OUT_TMP" 2>&1
            EXIT_CODE=$?

            if [ $EXIT_CODE -eq 0 ]; then
                ok "${_data_fmt} — OK"
                $_gap || LAST_OK_NUM="$_data"   # só avança enquanto não houve falha
                SUCCESS_LIST+=("$_data_fmt")
            else
                ERR_MSG=$(grep -m1 "ERROR:" "$OUT_TMP" 2>/dev/null || head -1 "$OUT_TMP")
                printf "\e[1;31mERRO: bloco %s falhou\e[0m\n" "$_data_fmt"
                printf "\e[1;31m  └─ %s\e[0m\n" "$ERR_MSG"
                FAILED_LIST+=("$_data_fmt")
                _gap=true
                if [ -z "$FIRST_ERR_FILE" ]; then
                    FIRST_ERR_FILE="$_data_fmt"
                    FIRST_ERR_MSG="$ERR_MSG"
                fi
            fi
            echo "Fim da execução do bloco ${_data_fmt}"
            rm -f "$OUT_TMP"
        done

        # ── Relatório final
        echo ""
        echo "══════════════════════════════════════════════════════════"

        if [ ${#FAILED_LIST[@]} -gt 0 ]; then
            echo ""
            printf "\e[1;31mPrimeiro erro detectado:\e[0m\n"
            printf "\e[1;31m  Bloco   : %s\e[0m\n" "$FIRST_ERR_FILE"
            printf "\e[1;31m  Mensagem: %s\e[0m\n" "$FIRST_ERR_MSG"
        fi

        echo ""
        if [ -n "$LAST_OK_NUM" ]; then
            if grep -q "^${DBNAME}=" "$VER_FILE" 2>/dev/null; then
                sed -i "s/^${DBNAME}=.*/${DBNAME}=${LAST_OK_NUM}/" "$VER_FILE"
            else
                echo "${DBNAME}=${LAST_OK_NUM}" >> "$VER_FILE"
            fi
            ok "Data de '$DBNAME' atualizada para: $(_num_para_data "$LAST_OK_NUM")"
        else
            printf "\e[1;31mNenhum bloco aplicado com sucesso. Data não alterada.\e[0m\n"
        fi

        echo ""
        if [ ${#FAILED_LIST[@]} -gt 0 ]; then
            printf "Pressione \e[1;32mEnter\e[0m para novo processo, \e[1;31mESC\e[0m para fechar ou \e[0;34mR\e[0m para refazer..."
            while true; do
                IFS= read -rsn1 key
                case "$key" in
                    $'\x1b') echo ""; exit 0 ;;
                    "") clear; exec bash "$0" ;;
                    r|R)
                        echo ""
                        echo ""
                        for _ff in "${FAILED_LIST[@]}"; do
                            _ffn=$(_data_para_num "$_ff")
                            [ -n "$_ffn" ] && rm -f "${MIG_DIR}/${_ffn}.sql"
                        done
                        ok "Refazendo processamento de ${#DATAS_ORD[@]} bloco(s)..."
                        RETRY_EXEC=true
                        break
                        ;;
                esac
            done
        else
            ALL_OK=true
            break
        fi
    done
}

# ══════════════════════════════════════════════════════════════════════════════
# Worker: roda os scripts da semana (GFSIS-*.sql). Não pede sistema e não chama
# finalizar/exit (usa return). Assume que _definir_paths_sistema já rodou.
# ══════════════════════════════════════════════════════════════════════════════
_run_scripts_semana() {
    echo ""
    echo "══════════════════════════════════════════════════════════"
    echo ""
    echo "Rodando scripts da semana de desenvolvimento em '${FULL_DBNAME}'..."
    echo ""

    declare -a _SCR_SORTABLE=()
    while IFS= read -r _scrf; do
        _scrfn=$(basename "$_scrf")
        _scrn=$(echo "$_scrfn" | sed -n 's/GFSIS-\([0-9][0-9]*\)\.sql/\1/p')
        [ -z "$_scrn" ] && continue
        _SCR_SORTABLE+=("${_scrn}|${_scrf}")
    done < <(find "$SCRIPT_DIR_SEM" -maxdepth 1 -name "GFSIS-*.sql" 2>/dev/null)

    if [ ${#_SCR_SORTABLE[@]} -eq 0 ]; then
        echo "Nenhum script GFSIS-*.sql encontrado em ${SCRIPT_DIR_SEM}."
        return 0
    fi

    IFS=$'\n' _SCR_SORTED=($(printf '%s\n' "${_SCR_SORTABLE[@]}" | sort -t'|' -k1,1n))
    unset IFS

    printf "\e[1;33mScripts encontrados (%d):\e[0m\n" "${#_SCR_SORTED[@]}"
    for _scri in "${_SCR_SORTED[@]}"; do
        printf "  • %s\n" "$(basename "${_scri#*|}")"
    done
    echo ""

    for _scri in "${_SCR_SORTED[@]}"; do
        _scrfn=$(basename "${_scri#*|}")
        _scrf="${_scri#*|}"
        _scr_out=$(mktemp)
        _scr_proc="${PROC_DIR_SCR}/${_scrfn}"

        if [ ! -f "$_scr_proc" ]; then
            printf "\e[0;90m  ↳ Processando %s...\e[0m\n" "$_scrfn"
            _processar_sql "$_scrf" "$_scr_proc"
            printf "\e[0;90m  ↳ Versão ajustada salva em cache\e[0m\n"
        else
            printf "\e[0;90m  ↳ Usando versão ajustada do cache\e[0m\n"
        fi

        echo "Executando ${_scrfn}..."
        command psql -U "$PG_USER" --set ON_ERROR_STOP=1 -d "$FULL_DBNAME" -f "$_scr_proc" > "$_scr_out" 2>&1
        _scr_exit=$?

        if [ $_scr_exit -eq 0 ]; then
            ok "${_scrfn} — OK"
        else
            _scr_err=$(grep -m1 "ERROR:" "$_scr_out" 2>/dev/null || head -1 "$_scr_out")
            printf "\e[1;31mERRO: %s falhou\e[0m\n" "$_scrfn"
            printf "\e[1;31m  └─ %s\e[0m\n" "$_scr_err"
        fi
        echo "Fim da execução de ${_scrfn}"
        rm -f "$_scr_out"
    done
}

# ══════════════════════════════════════════════════════════════════════════════
# Ação de menu: atualizar "proximaversao" (pergunta o sistema e, opcionalmente,
# roda os scripts da semana em seguida).
# ══════════════════════════════════════════════════════════════════════════════
_acao_atualizar_proxima_versao() {
    menu "Sistema:" \
        "gfsis" \
        "gfsiscontrole"
    SIS_VER=$(($? + 1))

    _definir_paths_sistema "$SIS_VER"

    echo ""
    menu "Rodar também os scripts da semana de desenvolvimento (GFSIS-XXXX.sql)?" "Sim" "Não"
    RODAR_SCRIPTS_SEM=$(($? + 1))

    _run_proxima_versao

    if $ALL_OK && [ "$RODAR_SCRIPTS_SEM" = "1" ]; then
        _run_scripts_semana
    fi

    finalizar
    exit 0
}

# ══════════════════════════════════════════════════════════════════════════════
# Função: rodar script de ambiente de homologação
# (caminho completo definido no .env — HOMOLOG_FILE_GFSIS / HOMOLOG_FILE_CONTROLE)
# ══════════════════════════════════════════════════════════════════════════════
_acao_rodar_homologacao() {
    menu "Sistema:" "gfsis  (certificado)" "gfsiscontrole  (controle)"
    SIS_HOM=$(($? + 1))
    case "$SIS_HOM" in
        1) HOM_FILE="$HOMOLOG_FILE_GFSIS" ;;
        2) HOM_FILE="$HOMOLOG_FILE_CONTROLE" ;;
        *) echo "Opção inválida."; finalizar; exit 0 ;;
    esac
    if [ -f "$HOM_FILE" ]; then
        echo "Rodando: $HOM_FILE"
        command psql -U "$PG_USER" -d "$FULL_DBNAME" -f "$HOM_FILE"
        [ $? -ne 0 ] && die "Falha ao rodar o arquivo de atualização."
        echo ""
        ok "Atualização concluída para '$FULL_DBNAME'."
    else
        echo "Arquivo não encontrado: $HOM_FILE"
    fi
    echo ""
    finalizar
    exit 0
}

# ══════════════════════════════════════════════════════════════════════════════
# Cache da planilha de servidores (aba "Banco") + sugestão de BD por instância
# ══════════════════════════════════════════════════════════════════════════════
# Arquivo de cache dentro de data/ (ignorado pelo git).
_PLANILHA_CACHE="${IDB_DIR}/data/planilha-banco-cache.txt"

# Reconstrói o cache lendo APENAS a aba "Banco" do Excel (EXCEL_PATH). Gera uma
# linha por BD no formato "N-inst1,inst2,...". Retorna 0 se o cache foi escrito
# e não está vazio.
_construir_cache_planilha() {
    [ -z "$EXCEL_PATH" ] && return 1
    if [ ! -f "$EXCEL_PATH" ]; then
        printf "\e[1;33mPlanilha não encontrada em: %s\e[0m\n" "$EXCEL_PATH"
        return 1
    fi

    mkdir -p "${IDB_DIR}/data"
    local _cache_win
    _cache_win="$(cygpath -w "$_PLANILHA_CACHE")"

    cat > /tmp/idb_dump_banco.ps1 << 'PSEOF'
param([string]$ExcelPath, [string]$OutFile)
$ErrorActionPreference = 'Stop'
$excel = $null; $wb = $null; $sheet = $null
try {
    if (-not (Test-Path -LiteralPath $ExcelPath)) { exit 2 }
    $excel = New-Object -ComObject Excel.Application
    $excel.Visible = $false
    $excel.DisplayAlerts = $false
    # ReadOnly: abre mesmo se o arquivo estiver aberto no Excel; nunca altera.
    $wb = $excel.Workbooks.Open($ExcelPath, 0, $true)

    $sheet = $null
    foreach ($s in $wb.Sheets) { if ($s.Name -eq 'Banco') { $sheet = $s; break } }
    if ($null -eq $sheet) { exit 3 }

    $data = $sheet.UsedRange.Value2            # uma única chamada COM: array 2D
    if ($null -eq $data) { exit 4 }
    if ($data -isnot [array]) {                # UsedRange 1x1 pode voltar escalar
        $t = New-Object 'object[,]' 1,1; $t[0,0] = $data; $data = $t
    }

    $rLo = $data.GetLowerBound(0); $rHi = $data.GetUpperBound(0)
    $cLo = $data.GetLowerBound(1); $cHi = $data.GetUpperBound(1)
    $sb = New-Object System.Text.StringBuilder
    for ($c = $cLo; $c -le $cHi; $c++) {
        $header = $data[$rLo, $c]
        $bdNum = $c                            # fallback: índice da coluna
        if ($header -ne $null -and "$header" -match '^\s*BD\s*([0-9]+)\s*$') { $bdNum = [int]$Matches[1] }
        $insts = New-Object System.Collections.Generic.List[string]
        for ($r = $rLo + 1; $r -le $rHi; $r++) {
            $v = $data[$r, $c]
            if ($v -eq $null) { continue }
            $val = ("$v").Trim()
            if ($val.Length -eq 0) { continue }
            $val = $val -replace ',', ' '       # protege o separador do formato N-csv
            [void]$insts.Add($val)
        }
        if ($insts.Count -gt 0) {
            [void]$sb.Append("$bdNum-")
            [void]$sb.Append([string]::Join(',', $insts))
            [void]$sb.Append("`n")
        }
    }
    # Escreve UTF-8 sem BOM direto no arquivo (o console é ibm850: evita mojibake).
    [System.IO.File]::WriteAllText($OutFile, $sb.ToString(), (New-Object System.Text.UTF8Encoding($false)))
    exit 0
}
catch { exit 1 }
finally {
    if ($wb)    { try { $wb.Close($false) } catch {} }
    if ($excel) { try { $excel.Quit() } catch {} }
    foreach ($o in @($sheet,$wb,$excel)) { if ($o) { try { [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($o) } catch {} } }
    [GC]::Collect(); [GC]::WaitForPendingFinalizers()
}
PSEOF

    echo ""
    echo "Lendo a planilha e construindo o cache (aba 'Banco')..."
    powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "$(cygpath -w /tmp/idb_dump_banco.ps1)" \
        -ExcelPath "$EXCEL_PATH" -OutFile "$_cache_win" >/dev/null 2>&1

    if [ ! -s "$_PLANILHA_CACHE" ]; then
        printf "\e[1;33mNão foi possível construir o cache (Excel ausente, arquivo aberto ou aba vazia).\e[0m\n"
        rm -f "$_PLANILHA_CACHE" 2>/dev/null
        return 1
    fi
    sed -i 's/\r$//' "$_PLANILHA_CACHE" 2>/dev/null   # cinto de segurança CRLF->LF
    ok "Cache da planilha atualizado ($(grep -c '^[0-9]' "$_PLANILHA_CACHE") BD)."
    return 0
}

# Garante que o cache exista (constrói só se ausente). Nunca aborta o fluxo.
_garantir_cache_planilha() {
    [ -s "$_PLANILHA_CACHE" ] && return 0
    [ -z "$EXCEL_PATH" ] && return 1
    _construir_cache_planilha
}

# Procura a instância no cache. Define SUG_BD, SUG_INST, SUG_KIND (exact|guess|none).
_buscar_bd_por_instancia() {
    local _q="$1"
    SUG_BD=""; SUG_INST=""; SUG_KIND="none"
    [ -z "$_q" ] && return 1
    [ ! -s "$_PLANILHA_CACHE" ] && return 1

    local _res
    _res=$(awk -v q="$_q" '
        function lc(s){ return tolower(s) }
        function cplen(a,b,   i,n){ n=0; while(i<length(a) && i<length(b) && substr(a,i+1,1)==substr(b,i+1,1)){i++;n++} return n }
        BEGIN{ ql=lc(q); ex_bd=""; ex_inst=""; best_bd=""; best_inst=""; best_score=-1; best_cp=-1 }
        /^[0-9]+-/ {
            bd = $0 + 0
            rest = $0; sub(/^[0-9]+-/, "", rest)
            n = split(rest, arr, ",")
            for (i=1; i<=n; i++) {
                inst = arr[i]; il = lc(inst)
                if (il == "") continue
                if (il == ql) { if (ex_bd=="" || bd < ex_bd) { ex_bd=bd; ex_inst=inst } continue }
                score = 0
                if (index(il, ql) == 1) score = 4
                else if (index(ql, il) == 1) score = 3
                else if (index(il, ql) > 0) score = 2
                else if (index(ql, il) > 0) score = 1
                cp = cplen(il, ql)
                if (score == 0 && cp >= 3) score = 0.5
                if (score <= 0) continue
                if (score > best_score \
                    || (score == best_score && cp > best_cp) \
                    || (score == best_score && cp == best_cp && best_bd != "" && bd < best_bd)) {
                    best_score=score; best_cp=cp; best_bd=bd; best_inst=inst
                }
            }
        }
        END{
            if (ex_bd != "") printf "exact\t%d\t%s\n", ex_bd, ex_inst
            else if (best_bd != "") printf "guess\t%d\t%s\n", best_bd, best_inst
            else print "none\t\t"
        }
    ' "$_PLANILHA_CACHE")

    SUG_KIND="${_res%%$'\t'*}"
    local _tail="${_res#*$'\t'}"
    SUG_BD="${_tail%%$'\t'*}"
    SUG_INST="${_tail#*$'\t'}"
    [ "$SUG_KIND" = "none" ] && return 1
    return 0
}

# Ação de menu: força a reconstrução do cache da planilha.
_acao_atualizar_cache_planilha() {
    echo ""
    if [ -z "$EXCEL_PATH" ]; then
        printf "\e[1;33mEXCEL_PATH não está configurado no .env — nada a atualizar.\e[0m\n"
        finalizar
        exit 0
    fi
    _construir_cache_planilha || printf "\e[1;31mFalha ao atualizar o cache da planilha.\e[0m\n"
    finalizar
    exit 0
}

# ══════════════════════════════════════════════════════════════════════════════
# Dispatch do menu principal
# ══════════════════════════════════════════════════════════════════════════════
# Opção 2 do menu principal: limpeza de cache (não depende do banco existir)
if [ "$ACAO_PRINCIPAL" = "2" ]; then
    _menu_gestao_ferramenta
fi

# Opção 1 do menu principal: Instanciar/Gerenciar banco
DROP_DB_BEFORE=false
_PG_TMP=$(mktemp)
command psql -U "$PG_USER" -tA -o "$_PG_TMP" -c "SELECT 1 FROM pg_database WHERE datname='${FULL_DBNAME}'" 2>/dev/null
_DB_CHECK=$(tr -d '[:space:]' < "$_PG_TMP")
rm -f "$_PG_TMP"
if [ "$_DB_CHECK" = "1" ]; then
    menu "O banco '$FULL_DBNAME' já existe. O que deseja fazer?" \
        "Recriar" \
        "Aplicar homologação" \
        "Atualizar proximaversao.sql" \
        "Aplicar scripts (GFSIS-XXX.sql)" \
        "Configurar standalone.xml e hosts" \
        "Cancelar"
    DB_ACTION=$(($? + 1))
    case "$DB_ACTION" in
        1) DROP_DB_BEFORE=true ;;
        2) _acao_rodar_homologacao ;;
        3) _acao_atualizar_proxima_versao ;;
        4) _acao_rodar_scripts_semana ;;
        5) _acao_standalone ;;
        *)
            echo "Operação cancelada."
            finalizar
            exit 0
            ;;
    esac
fi

# ══════════════════════════════════════════════════════════════════════════════
# 2. Data do backup
# ══════════════════════════════════════════════════════════════════════════════
echo ""
read -p "Data do backup (dd/MM/yyyy) — Enter para ontem: " DATA_INPUT

if [ -z "$DATA_INPUT" ]; then
    BACKUP_DATE=$(date -d "yesterday" +%Y-%m-%d)
    echo "Usando data de ontem: $(date -d "yesterday" +%d/%m/%Y)"
else
    # Converte dd/MM/yyyy → yyyy-MM-dd
    BACKUP_DATE=$(date -d "$(echo "$DATA_INPUT" | sed 's|\([0-9]*\)/\([0-9]*\)/\([0-9]*\)|\3-\2-\1|')" +%Y-%m-%d 2>/dev/null)
    if [ -z "$BACKUP_DATE" ]; then
        die "Data inválida: '$DATA_INPUT'. Use o formato dd/MM/yyyy."
    fi
fi



# ══════════════════════════════════════════════════════════════════════════════
# 2. Sistema
# ══════════════════════════════════════════════════════════════════════════════
menu "Sistema:" \
    "gfsis          (pasta: certificado)" \
    "gfsiscontrole  (pasta: controle)"
SISTEMA_CHOICE=$(($? + 1))

case "$SISTEMA_CHOICE" in
    1)
        LOCAL_FOLDER="$LOCAL_BACKUP_GFSIS"
        UPDATE_SQL="$HOMOLOG_FILE_GFSIS"

        # ── Sugere o número da BD a partir do cache da planilha (ou solicita manualmente)
        echo ""
        if [ -n "$EXCEL_PATH" ]; then
            _garantir_cache_planilha
            _buscar_bd_por_instancia "$DBNAME"
            _BD_DEFAULT=""
            case "$SUG_KIND" in
                exact)
                    printf "\e[1;32mEncontrado na planilha: '%s' → bd%s\e[0m\n" "$SUG_INST" "$SUG_BD"
                    _BD_DEFAULT="$SUG_BD"
                    ;;
                guess)
                    printf "\e[1;33mMais parecido na planilha: '%s' → bd%s (confirme ou ajuste)\e[0m\n" "$SUG_INST" "$SUG_BD"
                    _BD_DEFAULT="$SUG_BD"
                    ;;
                *)
                    printf "\e[1;33mNenhuma correspondência na planilha para '%s'.\e[0m\n" "$DBNAME"
                    ;;
            esac

            if [ -n "$_BD_DEFAULT" ]; then
                echo ""
                read -e -p $'  Número da BD (Enter aceita a sugestão): \001\e[1;36m\002' -i "$_BD_DEFAULT" BD_NUM
                printf "\e[0m"
            fi
        fi

        if [ -z "$BD_NUM" ]; then
            read -p "Informe o número da BD manualmente (ex: 5): " BD_NUM
        fi
        BD_NUM="$(printf '%s' "$BD_NUM" | tr -d '[:space:]')"
        if [ -z "$BD_NUM" ] || ! [[ "$BD_NUM" =~ ^[0-9]+$ ]]; then
            die "Número da BD inválido. Informe apenas números."
        fi

        REMOTE_FOLDER="/backups/atuais/bd${BD_NUM}"
        REMOTE_FOLDER_REQUESTED="/backups/solicitados/bd${BD_NUM}_${BACKUP_DATE}_${FULL_DBNAME}"
        SSH_CMD="getbackup bd${BD_NUM} ${BACKUP_DATE} ${FULL_DBNAME}"
        ;;
    2)
        LOCAL_FOLDER="$LOCAL_BACKUP_CONTROLE"
        UPDATE_SQL="$HOMOLOG_FILE_CONTROLE"
        ;;
    *)
        die "Opção inválida: '$SISTEMA_CHOICE'. Use 1 ou 2."
        ;;
esac

mkdir -p "$LOCAL_FOLDER"

# Prefixo do arquivo de backup: inclui data em ambos os sistemas, pois o
# getbackup sempre gera arquivos no formato "${FULL_DBNAME}-${BACKUP_DATE}.*".
BACKUP_PREFIX="${FULL_DBNAME}-${BACKUP_DATE}"

# ══════════════════════════════════════════════════════════════════════════════
# 3. Verificar se arquivo já existe localmente
# ══════════════════════════════════════════════════════════════════════════════
LOCAL_DUMP=$(find "$LOCAL_FOLDER" -maxdepth 1 -name "${BACKUP_PREFIX}*.dump" 2>/dev/null | head -1)
LOCAL_SQL=$(find  "$LOCAL_FOLDER" -maxdepth 1 -name "${BACKUP_PREFIX}*.sql"  2>/dev/null | head -1)
LOCAL_GZ=$(find   "$LOCAL_FOLDER" -maxdepth 1 -name "${BACKUP_PREFIX}*.gz"   2>/dev/null | head -1)

# controle: aceita também um dump custom/diretório SEM extensão (.dump/.sql/.gz),
# colocado manualmente na pasta, nomeado com o prefixo do banco (ex.: gestaofacil_feller).
LOCAL_NOEXT=""
if [ "$SISTEMA_CHOICE" = "2" ]; then
    LOCAL_NOEXT=$(find "$LOCAL_FOLDER" -mindepth 1 -maxdepth 1 -name "${BACKUP_PREFIX}*" \
        ! -name "*.dump" ! -name "*.sql" ! -name "*.gz" 2>/dev/null | head -1)
fi

# controle: fallback sem data — busca só pelo nome do banco caso nenhum arquivo com data seja encontrado.
if [ "$SISTEMA_CHOICE" = "2" ] && [ -z "$LOCAL_DUMP" ] && [ -z "$LOCAL_SQL" ] && [ -z "$LOCAL_GZ" ] && [ -z "$LOCAL_NOEXT" ]; then
    LOCAL_DUMP=$(find "$LOCAL_FOLDER" -maxdepth 1 -name "${FULL_DBNAME}*.dump" 2>/dev/null | head -1)
    LOCAL_SQL=$(find  "$LOCAL_FOLDER" -maxdepth 1 -name "${FULL_DBNAME}*.sql"  2>/dev/null | head -1)
    LOCAL_GZ=$(find   "$LOCAL_FOLDER" -maxdepth 1 -name "${FULL_DBNAME}*.gz"   2>/dev/null | head -1)
    LOCAL_NOEXT=$(find "$LOCAL_FOLDER" -mindepth 1 -maxdepth 1 -name "${FULL_DBNAME}*" \
        ! -name "*.dump" ! -name "*.sql" ! -name "*.gz" 2>/dev/null | head -1)
fi

if [ -n "$LOCAL_DUMP" ] || [ -n "$LOCAL_SQL" ] || [ -n "$LOCAL_GZ" ] || [ -n "$LOCAL_NOEXT" ]; then
    FOUND_FILE="${LOCAL_DUMP:-${LOCAL_SQL:-${LOCAL_GZ:-$LOCAL_NOEXT}}}"
    echo ""
    echo "Arquivo já existe localmente: $FOUND_FILE"
    if [ "$SISTEMA_CHOICE" = "2" ]; then
        ok "gfsis controle: usando arquivo local (backup vem apenas da máquina local)."
        SKIP_DOWNLOAD="S"
    else
        menu "O que deseja fazer?" \
            "Usar arquivo existente e pular o download" \
            "Baixar o backup novamente do servidor"
        LOCAL_CHOICE=$(($? + 1))
        case "$LOCAL_CHOICE" in
            2) SKIP_DOWNLOAD="n" ;;
            *) SKIP_DOWNLOAD="S" ;;
        esac
    fi
else
    if [ "$SISTEMA_CHOICE" = "2" ]; then
        die "Nenhum arquivo de backup encontrado em ${LOCAL_FOLDER}. Para gfsis controle, coloque o backup manualmente nessa pasta e tente novamente."
    fi
    SKIP_DOWNLOAD="n"
fi

# ══════════════════════════════════════════════════════════════════════════════
# 4. SSH: baixar backup no servidor .50 (se necessário)
# ══════════════════════════════════════════════════════════════════════════════
if [[ "$SKIP_DOWNLOAD" =~ ^[Ss]$ ]]; then
    ok "Download pulado. Usando arquivo local existente."
else
    echo ""
    echo "Verificando se backup já existe no servidor..."
    # Função: retorna o caminho completo de 1 arquivo da data buscada no servidor.
    # Usa pscp (SFTP) para listar a pasta — o servidor só aceita SFTP para browse,
    # não comandos shell arbitrários (ls via plink seria rejeitado pelo shell restrito).
    _remote_backup_path() {
        local _folder="${1:-$REMOTE_FOLDER}"
        local _fname
        _fname=$("$PSCP" -pw "$SSH_PASS" -sftp -batch -ls \
            "${SSH_USER}@${SSH_HOST}:${_folder}/" 2>/dev/null \
            | awk '{print $NF}' | grep "^${BACKUP_PREFIX}" | head -1)
        [ -n "$_fname" ] && printf '%s/%s\n' "$_folder" "$_fname"
    }

    REMOTE_FILE=$(_remote_backup_path)
    # Se não estava nos semanais, verifica se já foi solicitado anteriormente.
    if [ -z "$REMOTE_FILE" ]; then
        REMOTE_FILE=$(_remote_backup_path "$REMOTE_FOLDER_REQUESTED")
    fi

    if [ -n "$REMOTE_FILE" ]; then
        ok "Arquivo já existe no servidor: $REMOTE_FILE"
    else
        echo "Arquivo não encontrado no servidor. Iniciando download do backup..."
        echo "Comando: $SSH_CMD"
        # O servidor só aceita o comando getbackup diretamente (sem wrapper bash -l -c).
        # Captura a saída para extrair o caminho "Disponivel via SFTP: ..." que o
        # servidor imprime ao concluir, evitando uma segunda consulta de listagem.
        _GB_OUTPUT=$(echo "$SSH_PASS" | "$PLINK" -ssh -pw "$SSH_PASS" -batch \
            "${SSH_USER}@${SSH_HOST}" "${SSH_CMD}" 2>&1)
        _GB_EXIT=$?
        printf '%s\n' "$_GB_OUTPUT"

        if [ $_GB_EXIT -ne 0 ]; then
            if printf '%s\n' "$_GB_OUTPUT" | grep -qi "host key\|SECURITY BREACH\|Cannot confirm"; then
                echo ""
                printf "\e[1;33m══════════════════════════════════════════════\e[0m\n"
                printf "\e[1;33m  Chave SSH do servidor foi alterada\e[0m\n"
                printf "\e[1;33m══════════════════════════════════════════════\e[0m\n"
                echo ""
                printf "Para resolver, siga os passos abaixo:\n"
                echo ""
                printf "  \e[1;36m1)\e[0m Abra o Git Bash\n"
                printf "  \e[1;36m2)\e[0m Rode o comando:\n"
                echo ""
                printf "       \e[1;32mplink -ssh -pw %s %s@%s\e[0m\n" "$SSH_PASS" "$SSH_USER" "$SSH_HOST"
                echo ""
                printf "       Quando perguntar sobre a nova chave, digite \e[1;32my\e[0m e Enter.\n"
                printf "  \e[1;36m3)\e[0m Volte ao IDB e refaça o processo\n"
                echo ""
                finalizar
                exit 1
            fi
            die "Falha ao executar o comando remoto no servidor ${SSH_HOST}."
        fi

        # Extrai o caminho da linha "Disponivel via SFTP: /caminho/arquivo"
        REMOTE_FILE=$(printf '%s\n' "$_GB_OUTPUT" \
            | grep -i 'Disponivel via SFTP:' \
            | sed 's/.*Disponivel via SFTP:[[:space:]]*//' | tr -d '\r\n')
        # Fallback: caso o servidor não emita a linha com o caminho, consulta via pscp.
        if [ -z "$REMOTE_FILE" ]; then
            REMOTE_FILE=$(_remote_backup_path "$REMOTE_FOLDER_REQUESTED")
        fi
        if [ -z "$REMOTE_FILE" ]; then
            die "Backup da data ${BACKUP_DATE} não encontrado no servidor após o download em ${REMOTE_FOLDER_REQUESTED}."
        fi
    fi

    # ── Limpeza: remove backups antigos deste banco (outras datas) na pasta local,
    #    mantendo apenas o da data buscada. O padrão "${FULL_DBNAME}-*" com o traço
    #    evita apagar backups de outros bancos que compartilhem o prefixo.
    _OLD_BACKUPS=$(find "$LOCAL_FOLDER" -maxdepth 1 -type f -name "${FULL_DBNAME}-*" ! -name "${BACKUP_PREFIX}*" 2>/dev/null)
    if [ -n "$_OLD_BACKUPS" ]; then
        echo ""
        echo "Removendo backups antigos de '${FULL_DBNAME}' (outras datas) em ${LOCAL_FOLDER}:"
        printf '%s\n' "$_OLD_BACKUPS" | while IFS= read -r _ob; do
            [ -z "$_ob" ] && continue
            printf "  • %s\n" "$(basename "$_ob")"
            rm -f "$_ob"
        done
    fi

    # ── pscp: baixar SOMENTE o arquivo exato (1 registro) do servidor para a máquina local
    echo ""
    echo "Baixando arquivo ${REMOTE_FILE} para ${LOCAL_FOLDER}..."

    "$PSCP" -pw "$SSH_PASS" -sftp \
        "${SSH_USER}@${SSH_HOST}:${REMOTE_FILE}" \
        "${LOCAL_FOLDER}/"

    if [ $? -ne 0 ]; then
        die "Falha ao baixar o arquivo via pscp: ${REMOTE_FILE}."
    fi

    # ── descomprimir .gz se necessário
    GZ_FILE=$(find "$LOCAL_FOLDER" -maxdepth 1 -name "${BACKUP_PREFIX}*.gz" 2>/dev/null | head -1)
    if [ -n "$GZ_FILE" ]; then
        echo "Descomprimindo: $GZ_FILE"
        gunzip -f "$GZ_FILE"
        [ $? -ne 0 ] && die "Falha ao descomprimir $GZ_FILE."
    fi
fi

# ══════════════════════════════════════════════════════════════════════════════
# 5. Postgres: criar banco
# ══════════════════════════════════════════════════════════════════════════════
echo ""
if $DROP_DB_BEFORE; then
    echo "Encerrando conexões ativas em '$FULL_DBNAME'..."
    command psql -U "$PG_USER" -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='${FULL_DBNAME}' AND pid <> pg_backend_pid();" > /dev/null 2>&1
    echo "Excluindo banco '$FULL_DBNAME'..."
    dropdb -U "$PG_USER" "$FULL_DBNAME"
    [ $? -ne 0 ] && die "Falha ao excluir o banco ${FULL_DBNAME}."
fi
echo "Criando banco '$FULL_DBNAME'..."
createdb -U "$PG_USER" "$FULL_DBNAME"
[ $? -ne 0 ] && echo "Aviso: banco pode já existir. Continuando..."

# ══════════════════════════════════════════════════════════════════════════════
# 6. Postgres: restaurar backup
# ══════════════════════════════════════════════════════════════════════════════
DUMP_FILE=$(find "$LOCAL_FOLDER" -maxdepth 1 -name "${BACKUP_PREFIX}*.dump" 2>/dev/null | head -1)
SQL_FILE=$(find  "$LOCAL_FOLDER" -maxdepth 1 -name "${BACKUP_PREFIX}*.sql"  2>/dev/null | head -1)

# controle: dump custom/diretório SEM extensão (.dump/.sql/.gz) colocado manualmente,
# nomeado com o prefixo do banco. Restaurado via pg_restore (não via psql -f).
NOEXT_FILE=""
if [ "$SISTEMA_CHOICE" = "2" ]; then
    NOEXT_FILE=$(find "$LOCAL_FOLDER" -mindepth 1 -maxdepth 1 -name "${BACKUP_PREFIX}*" \
        ! -name "*.dump" ! -name "*.sql" ! -name "*.gz" 2>/dev/null | head -1)
fi

# controle: fallback sem data — se não achou nada com data, busca só pelo nome do banco.
if [ "$SISTEMA_CHOICE" = "2" ] && [ -z "$DUMP_FILE" ] && [ -z "$SQL_FILE" ] && [ -z "$NOEXT_FILE" ]; then
    DUMP_FILE=$(find "$LOCAL_FOLDER" -maxdepth 1 -name "${FULL_DBNAME}*.dump" 2>/dev/null | head -1)
    SQL_FILE=$(find  "$LOCAL_FOLDER" -maxdepth 1 -name "${FULL_DBNAME}*.sql"  2>/dev/null | head -1)
    NOEXT_FILE=$(find "$LOCAL_FOLDER" -mindepth 1 -maxdepth 1 -name "${FULL_DBNAME}*" \
        ! -name "*.dump" ! -name "*.sql" ! -name "*.gz" 2>/dev/null | head -1)
fi

echo ""
if [ -n "$DUMP_FILE" ]; then
    ok "Restaurando dump: $DUMP_FILE"
    pg_restore --clean --if-exists -U "$PG_USER" -d "$FULL_DBNAME" "$DUMP_FILE"
    [ $? -ne 0 ] && die "Falha no pg_restore para o banco '${FULL_DBNAME}'."
elif [ -n "$SQL_FILE" ]; then
    ok "Restaurando SQL: $SQL_FILE"
    command psql -U "$PG_USER" -d "$FULL_DBNAME" -f "$SQL_FILE"
    [ $? -ne 0 ] && die "Falha no psql restore para o banco '${FULL_DBNAME}'."
elif [ -n "$NOEXT_FILE" ]; then
    ok "Restaurando dump (sem extensão) via pg_restore: $NOEXT_FILE"
    pg_restore --clean --if-exists --verbose -U "$PG_USER" -d "$FULL_DBNAME" "$NOEXT_FILE"
    [ $? -ne 0 ] && die "Falha no pg_restore para o banco '${FULL_DBNAME}'."
else
    die "Nenhum arquivo encontrado em '${LOCAL_FOLDER}' para '${DBNAME}'. Verifique se o download foi concluído."
fi

# ══════════════════════════════════════════════════════════════════════════════
# 7. Postgres: rodar atualização (UPDATE_SQL é o caminho completo definido no .env)
# ══════════════════════════════════════════════════════════════════════════════
UPDATE_FILE="${UPDATE_SQL}"
echo ""
if [ -f "$UPDATE_FILE" ]; then
    ok "Rodando atualização: $UPDATE_FILE"
    command psql -U "$PG_USER" -d "$FULL_DBNAME" -f "$UPDATE_FILE"
    [ $? -ne 0 ] && die "Falha ao rodar a atualização '${UPDATE_SQL}'."
else
    die "Arquivo de atualização não encontrado: ${UPDATE_FILE}"
fi

# ══════════════════════════════════════════════════════════════════════════════
# 8. WildFly: verificar/adicionar datasource no standalone.xml
# ══════════════════════════════════════════════════════════════════════════════
case "$SISTEMA_CHOICE" in
    1) STANDALONE_WIN="$STANDALONE_GFSIS_WIN" ;;
    2) STANDALONE_WIN="$STANDALONE_CONTROLE_WIN" ;;
esac

echo ""
echo "Verificando datasource no standalone.xml..."

cat > /tmp/add_datasource.ps1 << 'PSEOF'
param([string]$StandaloneFile, [string]$DbName, [string]$PgUser, [string]$PgPassword)

if (-not (Test-Path $StandaloneFile)) {
    Write-Host "ERRO: Arquivo nao encontrado: $StandaloneFile"
    exit 1
}

$fullDbName = "gestaofacil_$DbName"
$content = [System.IO.File]::ReadAllText($StandaloneFile, [System.Text.Encoding]::UTF8)

if ($content -match [regex]::Escape($fullDbName)) {
    Write-Host "Datasource ja existe para $fullDbName"
} else {
    $newDS = @"

                <datasource jndi-name="java:/${DbName}_gestaofacil_PostgreSQLDS" pool-name="gestaofacil_${DbName}" enabled="true" use-java-context="true">
                    <connection-url>jdbc:postgresql://localhost/gestaofacil_${DbName}</connection-url>
                    <driver>org.postgresql</driver>
                    <pool>
                        <min-pool-size>0</min-pool-size>
                        <max-pool-size>100</max-pool-size>
                    </pool>
                    <security>
                        <user-name>$PgUser</user-name>
                        <password>$PgPassword</password>
                    </security>
                </datasource>
"@
    $content = $content -replace '</datasources>', ($newDS + "`r`n            </datasources>")
    [System.IO.File]::WriteAllText($StandaloneFile, $content, [System.Text.Encoding]::UTF8)
    Write-Host "ADICIONADO: Datasource criado para $fullDbName no standalone.xml"
}
PSEOF

powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "$(cygpath -w /tmp/add_datasource.ps1)" \
    -StandaloneFile "$STANDALONE_WIN" -DbName "$DBNAME" -PgUser "$PG_USER" -PgPassword "$PG_PASSWORD"

[ $? -ne 0 ] && die "Falha ao configurar o standalone.xml."

# ══════════════════════════════════════════════════════════════════════════════
# 9. Hosts: verificar/adicionar entrada para [nome].localhost
# ══════════════════════════════════════════════════════════════════════════════
echo ""
echo "Verificando arquivo hosts..."

cat > /tmp/add_host.ps1 << 'PSEOF'
param([string]$HostName)

$hostsFile = "C:\Windows\System32\drivers\etc\hosts"
$entry = "127.0.0.1`t$HostName.localhost"
$content = [System.IO.File]::ReadAllText($hostsFile, [System.Text.Encoding]::UTF8)

if ($content -match [regex]::Escape("$HostName.localhost")) {
    Write-Host "Entrada ja existe no hosts: $HostName.localhost"
} else {
    [System.IO.File]::AppendAllText($hostsFile, "`r`n$entry", [System.Text.Encoding]::UTF8)
    Write-Host "ADICIONADO: $entry no arquivo hosts"
}
PSEOF

powershell.exe -NoProfile -NonInteractive -File "$(cygpath -w /tmp/add_host.ps1)" \
    -HostName "$DBNAME"

if [ $? -ne 0 ]; then
    echo "AVISO: Falha ao editar o arquivo hosts."
    echo "       Execute o Git Bash como Administrador para que isso funcione automaticamente."
fi

echo ""
ok "Processo concluído com sucesso para o banco '${FULL_DBNAME}'."

# ── Pós-restore: a base recém-subida reflete produção e costuma estar sem a
# próxima-versão mais recente e sem os scripts de teste da semana. Oferecemos
# aplicá-los agora, em dois passos independentes, reaproveitando o sistema já
# escolhido no restore (SISTEMA_CHOICE: 1=gfsis, 2=gfsiscontrole).
_definir_paths_sistema "$SISTEMA_CHOICE"

echo ""
menu "Rodar a próxima-versão agora em '${FULL_DBNAME}'?" "Sim" "Não"
_PV_RESP=$(($? + 1))
if [ "$_PV_RESP" = "1" ]; then
    _run_proxima_versao
fi

echo ""
menu "Rodar os scripts da semana (GFSIS-XXXX.sql) agora em '${FULL_DBNAME}'?" "Sim" "Não"
_SEM_RESP=$(($? + 1))
if [ "$_SEM_RESP" = "1" ]; then
    _run_scripts_semana
fi

finalizar
