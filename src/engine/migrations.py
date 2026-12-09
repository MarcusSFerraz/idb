"""
Engine de migrations: proximaversao e scripts da semana (GFSIS-*.sql).

Porta a lógica do idb.sh:
  _data_para_num / _num_para_data  — conversão de datas
  _listar_datas_fonte              — leitura de delimitadores no arquivo-fonte
  _extrair_bloco_data              — extração de bloco por data
  _processar_sql                   — transformação SQL (IF NOT EXISTS, etc.)
  _run_proxima_versao              — orquestração de aplicação por data
  _acao_rodar_scripts_semana       — scripts GFSIS-*.sql
"""
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from src import config, db
from src.engine import postgres
from src.paths import APP_DIR

# ── Constantes de layout ──────────────────────────────────────────────────────

SISTEMA_GFSIS = "gfsis"
SISTEMA_CONTROLE = "controle"

_IDB_DIR = APP_DIR

# Delimitador: linha de >= 10 traços + espaço + DD/MM/AAAA
_RE_DELIM = re.compile(r"^-{10,}\s+(\d{1,2})/(\d{1,2})/(\d{4})\s*$")


# ── Conversão de datas ────────────────────────────────────────────────────────

def data_para_num(data: str) -> str:
    """'DD/MM/AAAA' → 'AAAAMMDD'. Levanta ValueError se formato inválido."""
    m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", data.strip())
    if not m:
        raise ValueError(f"Data inválida: '{data}'. Use DD/MM/AAAA.")
    return f"{m.group(3)}{m.group(2)}{m.group(1)}"


def num_para_data(num: str) -> str:
    """'AAAAMMDD' → 'DD/MM/AAAA'."""
    return f"{num[6:8]}/{num[4:6]}/{num[0:4]}"


# ── Paths por sistema ─────────────────────────────────────────────────────────

@dataclass
class SistemaConfig:
    nome: str
    sql_dir: Path
    sql_prefix: str
    src_bloco: str           # 'baixo' (gfsis) ou 'cima' (controle)
    mig_dir: Path
    script_dir: Path
    proc_dir: Path

    @property
    def ver_file(self) -> Path:    # legado — mantido para compatibilidade
        return self.mig_dir / "database-version.txt"


def config_sistema(sistema: str) -> SistemaConfig:
    if sistema == SISTEMA_GFSIS:
        gfsis = Path(config.gfsis_dir().replace("/c/", "C:/").replace("/", "\\")) if config.gfsis_dir() else Path("C:/gfsis-eclipse")
        return SistemaConfig(
            nome=SISTEMA_GFSIS,
            sql_dir=_gitbash_to_win(config.gfsis_dir()) / "db" / "atualizacao",
            sql_prefix="proximaVersao",
            src_bloco="baixo",
            mig_dir=_IDB_DIR / "data" / "proximaversao" / "gfsis",
            script_dir=_gitbash_to_win(config.gfsis_dir()) / "db" / "script",
            proc_dir=_IDB_DIR / "data" / "scripts" / "gfsis",
        )
    elif sistema == SISTEMA_CONTROLE:
        return SistemaConfig(
            nome=SISTEMA_CONTROLE,
            sql_dir=_gitbash_to_win(config.controle_dir()) / "db" / "atualizacao",
            sql_prefix="atualizacao",
            src_bloco="cima",
            mig_dir=_IDB_DIR / "data" / "proximaversao" / "controle",
            script_dir=_gitbash_to_win(config.controle_dir()) / "db" / "script",
            proc_dir=_IDB_DIR / "data" / "scripts" / "controle",
        )
    else:
        raise ValueError(f"Sistema inválido: '{sistema}'")


def _gitbash_to_win(path: str) -> Path:
    """Converte '/c/foo/bar' (Git Bash) para 'C:\\foo\\bar' (Windows)."""
    if not path:
        return Path(".")
    m = re.match(r"^/([a-zA-Z])/(.+)$", path)
    if m:
        return Path(f"{m.group(1).upper()}:/{m.group(2)}")
    return Path(path)


# ── Identificação de versão (data ou commit) ──────────────────────────────────

def _versao_e_hash(versao: str) -> bool:
    """True se o identificador parece um hash git (hex, 7–40 chars)."""
    return bool(versao and re.fullmatch(r"[0-9a-f]{7,40}", versao.lower()))


def versao_para_display(versao: str) -> str:
    """Converte identificador de versão para exibição: AAAAMMDD→DD/MM/AAAA, hash→12 chars."""
    if not versao:
        return "—"
    if _versao_e_hash(versao):
        return versao[:12]
    return num_para_data(versao)


# ── Helpers git ───────────────────────────────────────────────────────────────

def _git_run(repo_dir: Path, args: list[str]) -> tuple[int, str]:
    r = subprocess.run(
        ["git", "-C", str(repo_dir)] + args,
        capture_output=True, text=True,
    )
    return r.returncode, r.stdout


def listar_commits_fonte(arquivo: Path, desde: str = "") -> list[tuple[str, int]]:
    """
    Retorna [(hash, unix_timestamp), ...] oldest-first para commits que tocaram `arquivo`.
      desde=""        → todos os commits
      desde=AAAAMMDD  → commits após essa data (via git --after)
      desde=hash      → commits após esse hash (exclusive)
    """
    args = ["log", "--follow", "--format=%H %ct", "--reverse"]
    if desde:
        if _versao_e_hash(desde):
            args.append(f"{desde}..HEAD")
        else:
            data_iso = f"{desde[0:4]}-{desde[4:6]}-{desde[6:8]}"
            args.append(f"--after={data_iso}")
    args += ["--", arquivo.name]

    rc, out = _git_run(arquivo.parent, args)
    if rc != 0:
        return []

    result = []
    for line in out.splitlines():
        parts = line.strip().split()
        if len(parts) == 2:
            try:
                result.append((parts[0], int(parts[1])))
            except ValueError:
                pass
    return result


def extrair_bloco_commit(arquivo: Path, commit_hash: str) -> str:
    """Retorna as linhas adicionadas (+) no commit para o arquivo, sem o prefixo +."""
    repo_dir = arquivo.parent

    rc, out = _git_run(repo_dir, ["diff", f"{commit_hash}^", commit_hash, "--", arquivo.name])
    if rc != 0 or not out.strip():
        # Primeiro commit no repo (sem pai) — usa git show
        rc, out = _git_run(repo_dir, ["show", "--format=", commit_hash, "--", arquivo.name])
        if rc != 0:
            return ""

    linhas = []
    in_diff = False
    for line in out.splitlines():
        if line.startswith("@@"):
            in_diff = True
            continue
        if not in_diff:
            continue
        if line.startswith("+") and not line.startswith("+++"):
            linhas.append(line[1:])
    return "\n".join(linhas)


def _tem_delimitadores(arquivos: list[Path]) -> bool:
    """True se qualquer arquivo-fonte contém ao menos um delimitador de data."""
    for arquivo in arquivos:
        try:
            if listar_datas_fonte(arquivo):
                return True
        except Exception:
            pass
    return False


# ── Parser de blocos do arquivo-fonte ────────────────────────────────────────

def listar_datas_fonte(arquivo: Path) -> list[str]:
    """
    Lê um arquivo-fonte de migrations e retorna todas as datas encontradas
    nos delimitadores, como 'AAAAMMDD', na ordem em que aparecem no arquivo.
    """
    datas = []
    for linha in arquivo.read_text(encoding="utf-8", errors="replace").splitlines():
        m = _RE_DELIM.match(linha)
        if m:
            dia, mes, ano = m.group(1), m.group(2), m.group(3)
            datas.append(f"{ano}{mes.zfill(2)}{dia.zfill(2)}")
    return datas


def extrair_bloco_data(arquivo: Path, data_num: str, direcao: str) -> str:
    """
    Extrai o bloco SQL de uma data específica (AAAAMMDD) do arquivo-fonte.

    direcao='baixo': bloco ABAIXO do delimitador da data até o próximo (gfsis).
    direcao='cima' : bloco ACIMA do delimitador da data desde o anterior (controle).
    """
    alvo_data = num_para_data(data_num)   # DD/MM/AAAA normalizado
    # Normaliza: garante dois dígitos em dia e mês
    partes = alvo_data.split("/")
    alvo_norm = f"{partes[0].zfill(2)}/{partes[1].zfill(2)}/{partes[2]}"

    linhas = arquivo.read_text(encoding="utf-8", errors="replace").splitlines()

    if direcao == "baixo":
        return _extrair_baixo(linhas, alvo_norm)
    else:
        return _extrair_cima(linhas, alvo_norm)


def _normalizar_delim(linha: str) -> str | None:
    """Retorna a data normalizada 'DD/MM/AAAA' se a linha for um delimitador, senão None."""
    m = _RE_DELIM.match(linha)
    if not m:
        return None
    dia, mes, ano = m.group(1), m.group(2), m.group(3)
    return f"{dia.zfill(2)}/{mes.zfill(2)}/{ano}"


def _extrair_baixo(linhas: list[str], alvo_norm: str) -> str:
    """Captura linhas APÓS o delimitador alvo até o próximo delimitador ou EOF."""
    capturando = False
    bloco = []
    for linha in linhas:
        data_delim = _normalizar_delim(linha)
        if data_delim is not None:
            if capturando:
                break
            if data_delim == alvo_norm:
                capturando = True
            continue
        if capturando:
            bloco.append(linha)
    return "\n".join(bloco)


def _extrair_cima(linhas: list[str], alvo_norm: str) -> str:
    """Captura linhas entre o delimitador anterior e o delimitador alvo."""
    buffer: list[str] = []
    for linha in linhas:
        data_delim = _normalizar_delim(linha)
        if data_delim is not None:
            if data_delim == alvo_norm:
                return "\n".join(buffer)
            buffer = []
            continue
        buffer.append(linha)
    return ""


# ── Processador SQL (porta do AWK _processar_sql) ────────────────────────────

def processar_sql(sql_bruto: str) -> str:
    """
    Transforma SQL de migration para aplicação idempotente:
      - ADD COLUMN: adiciona IF NOT EXISTS se ausente
      - ADD CONSTRAINT: envolve em DO $$ BEGIN ... EXCEPTION ... END $$
      - CREATE INDEX: adiciona IF NOT EXISTS se ausente
      - UPDATE de nível superior: remove
      - Blocos DO $$: passa sem transformar
    """
    linhas = sql_bruto.splitlines(keepends=True)
    saida: list[str] = [
        "-- Auto-processado por idb: constraints protegidas, indices com IF NOT EXISTS, UPDATEs removidos\n"
    ]

    in_constr = False
    in_alter = False
    in_upd = False
    in_do = False
    buf_constr: list[str] = []
    conname = ""
    alter_header = ""
    alter_lines: list[str] = []

    def flush_alter_cols(fix_comma: bool):
        nonlocal alter_lines, alter_header
        if not alter_lines:
            return
        if fix_comma:
            alter_lines[-1] = re.sub(r",\s*$", ";", alter_lines[-1])
        saida.append(alter_header + "\n")
        for al in alter_lines:
            saida.append(al + "\n")
        alter_lines = []

    def emit_do_block():
        nonlocal in_constr, buf_constr, conname
        saida.append("DO $$\n")
        saida.append("BEGIN\n")
        for bl in buf_constr:
            saida.append(bl + "\n")
        saida.append("EXCEPTION WHEN duplicate_object OR duplicate_table THEN NULL;\n")
        saida.append("END $$;\n")
        in_constr = False
        buf_constr = []
        conname = ""

    for linha_raw in linhas:
        linha = linha_raw.rstrip("\n")
        linha_up = linha.upper()
        is_comment = bool(re.match(r"^\s*--", linha))

        # ADD COLUMN IF NOT EXISTS
        if (not is_comment
                and re.search(r"ADD\s+COLUMN\s+", linha, re.I)
                and not re.search(r"ADD\s+COLUMN\s+IF\s+NOT\s+EXISTS", linha, re.I)):
            linha = re.sub(r"(ADD\s+COLUMN\s+)", r"ADD COLUMN IF NOT EXISTS ", linha, count=1, flags=re.I)

        # Bloco DO $$ ... END $$: passa intacto
        if not in_constr and not in_alter and not in_upd and not in_do:
            if re.match(r"^\s*DO\s+\$", linha, re.I):
                in_do = True
                saida.append(linha + "\n")
                continue
        if in_do:
            if re.search(r"END\s+\$[^$]*\$\s*;", linha, re.I):
                in_do = False
            saida.append(linha + "\n")
            continue

        # Remove UPDATEs de nível superior
        if not in_constr and not in_alter and not in_upd:
            if re.match(r"^\s*UPDATE\s+", linha, re.I):
                in_upd = True
        if in_upd:
            if re.search(r";\s*$", linha):
                in_upd = False
            continue

        # CREATE INDEX IF NOT EXISTS
        if not in_constr and not in_alter:
            if re.match(r"^\s*CREATE\s+(UNIQUE\s+)?INDEX\s+", linha, re.I) and not re.search(r"IF\s+NOT\s+EXISTS", linha, re.I):
                if re.search(r"CONCURRENTLY\s+", linha, re.I):
                    linha = re.sub(r"(CONCURRENTLY\s+)", r"CONCURRENTLY IF NOT EXISTS ", linha, count=1, flags=re.I)
                else:
                    linha = re.sub(r"(INDEX\s+)", r"INDEX IF NOT EXISTS ", linha, count=1, flags=re.I)
                saida.append(linha + "\n")
                continue

        # ALTER TABLE + ADD CONSTRAINT na mesma linha
        if not in_constr and not in_alter:
            if re.search(r"ALTER\s+TABLE", linha, re.I) and re.search(r"ADD\s+CONSTRAINT", linha, re.I):
                m_cn = re.search(r"ADD\s+CONSTRAINT\s+(\S+)", linha, re.I)
                conname = m_cn.group(1) if m_cn else ""
                buf_constr = ["    " + linha]
                in_constr = True
                if re.search(r";\s*$", linha):
                    emit_do_block()
                continue

        # ALTER TABLE sem ADD CONSTRAINT
        if not in_constr and not in_alter:
            if re.match(r"^\s*ALTER\s+TABLE\s+", linha, re.I):
                in_alter = True
                alter_header = linha
                alter_lines = []
                if re.search(r";\s*$", linha):
                    saida.append(linha + "\n")
                    in_alter = False
                    alter_header = ""
                continue

        # Dentro de ALTER TABLE: ADD CONSTRAINT
        if in_alter and re.search(r"ADD\s+CONSTRAINT", linha, re.I):
            m_cn = re.search(r"ADD\s+CONSTRAINT\s+(\S+)", linha, re.I)
            conname = m_cn.group(1) if m_cn else ""
            saved_header = alter_header
            if alter_lines:
                flush_alter_cols(True)
                saida.append("\n")
            buf_constr = ["    " + saved_header, "    " + linha]
            alter_header = ""
            in_alter = False
            in_constr = True
            if re.search(r";\s*$", linha):
                emit_do_block()
            continue

        # Dentro de ALTER TABLE: acumular
        if in_alter:
            alter_lines.append(linha)
            if re.search(r";\s*$", linha):
                flush_alter_cols(False)
                in_alter = False
                alter_header = ""
            continue

        # Dentro de constraint multi-linha
        if in_constr:
            buf_constr.append("    " + linha)
            if re.search(r";\s*$", linha):
                emit_do_block()
            continue

        saida.append(linha + "\n")

    return "".join(saida)


# ── Resultados de aplicação ───────────────────────────────────────────────────

@dataclass
class ResultadoBloco:
    data_num: str
    ok: bool
    mensagem: str = ""

@dataclass
class ResultadoMigration:
    blocos: list[ResultadoBloco] = field(default_factory=list)
    ultimo_ok: str = ""          # AAAAMMDD da última migration aplicada com sucesso
    primeiro_erro: str = ""      # AAAAMMDD do primeiro bloco que falhou

    @property
    def sucesso_total(self) -> bool:
        return bool(self.blocos) and all(b.ok for b in self.blocos)


# ── Aplicação de proximaversao ────────────────────────────────────────────────

def aplicar_proximaversao(
    dbname: str,
    full_dbname: str,
    sistema: str,
    data_base_num: str,
    log: Callable[[str], None] | None = None,
    log_sql: Callable[[str], None] | None = None,
) -> ResultadoMigration:
    """
    Aplica blocos de migration posteriores a data_base_num no banco full_dbname.
    data_base_num pode ser AAAAMMDD ou um hash git (modo commit).
    Detecta automaticamente o modo: se os arquivos-fonte têm delimitadores de data,
    usa modo data; caso contrário, usa modo commit (git diff por commit).
    """
    cfg = config_sistema(sistema)
    cfg.mig_dir.mkdir(parents=True, exist_ok=True)

    if not postgres.db_exists(full_dbname):
        raise ValueError(f"Banco '{full_dbname}' não encontrado no PostgreSQL.")

    fontes = sorted(
        cfg.sql_dir.glob(f"{cfg.sql_prefix}*.sql"),
        key=lambda f: int(re.search(r"\d+", f.stem).group() or "0"),
    )

    if _tem_delimitadores(fontes):
        return _aplicar_modo_data(dbname, full_dbname, cfg, fontes, data_base_num, log, log_sql)
    else:
        return _aplicar_modo_commit(dbname, full_dbname, cfg, fontes, data_base_num, log, log_sql)


def _aplicar_modo_data(
    dbname: str,
    full_dbname: str,
    cfg: "SistemaConfig",
    fontes: list[Path],
    data_base_num: str,
    log: Callable[[str], None] | None,
    log_sql: Callable[[str], None] | None = None,
) -> ResultadoMigration:
    """Modo legado: identificação por delimitadores de data (---------- DD/MM/AAAA)."""
    try:
        base_int = int(data_base_num)
    except ValueError:
        # hash armazenado de execução anterior em modo commit — aplica tudo
        base_int = 0

    origem: dict[str, str | Path] = {}

    for f in cfg.mig_dir.glob("*.sql"):
        d = f.stem
        if re.fullmatch(r"\d{8}", d) and int(d) > base_int:
            origem[d] = "cache"

    for fonte in sorted(fontes, key=lambda f: int(re.search(r"\d+", f.stem).group() or "0"), reverse=True):
        achou_futuro = False
        for d in listar_datas_fonte(fonte):
            if int(d) > base_int:
                achou_futuro = True
                if d not in origem:
                    origem[d] = fonte
        if not achou_futuro:
            break

    if not origem:
        if log:
            log(f"Nenhuma atualização após {versao_para_display(data_base_num)}.")
        return ResultadoMigration()

    datas_ord = sorted(origem.keys())
    if log:
        log(f"Aplicando {len(datas_ord)} bloco(s) em '{full_dbname}'...")

    resultado = ResultadoMigration()
    gap = False

    for data_num in datas_ord:
        data_fmt = num_para_data(data_num)
        tratado = cfg.mig_dir / f"{data_num}.sql"

        if not tratado.exists():
            src = origem[data_num]
            if log:
                log(f"  ↳ Extraindo bloco {data_fmt} de {Path(str(src)).name}...")
            raw = extrair_bloco_data(Path(str(src)), data_num, cfg.src_bloco)
            if not raw.strip():
                msg = f"Bloco {data_fmt} vazio ou não localizado"
                if log:
                    log(f"ERRO: {msg}")
                resultado.blocos.append(ResultadoBloco(data_num, False, msg))
                gap = True
                if not resultado.primeiro_erro:
                    resultado.primeiro_erro = data_num
                continue
            processado = processar_sql(raw)
            tratado.write_text(processado, encoding="utf-8")
            if log:
                log(f"  ↳ Bloco tratado salvo em cache")
        else:
            if log:
                log(f"  ↳ Usando bloco do cache ({data_fmt})")

        if log:
            log(f"Executando bloco {data_fmt}...")
        try:
            postgres.run_sql_file(full_dbname, tratado, log=log, log_sql=log_sql, stop_on_error=True)
            if log:
                log(f"{data_fmt} — OK")
            resultado.blocos.append(ResultadoBloco(data_num, True))
            if not gap:
                resultado.ultimo_ok = data_num
        except postgres.PostgresError as e:
            msg = str(e).splitlines()[0]
            if log:
                log(f"ERRO: bloco {data_fmt} falhou — {msg}")
            resultado.blocos.append(ResultadoBloco(data_num, False, msg))
            gap = True
            if not resultado.primeiro_erro:
                resultado.primeiro_erro = data_num

    if resultado.ultimo_ok:
        db.set_versao(dbname, cfg.nome, resultado.ultimo_ok)
        if log:
            log(f"Versão de '{dbname}' atualizada para: {num_para_data(resultado.ultimo_ok)}")

    return resultado


def _aplicar_modo_commit(
    dbname: str,
    full_dbname: str,
    cfg: "SistemaConfig",
    fontes: list[Path],
    versao_base: str,
    log: Callable[[str], None] | None,
    log_sql: Callable[[str], None] | None = None,
) -> ResultadoMigration:
    """
    Modo commit: identifica blocos pelo diff de cada commit git que tocou os arquivos-fonte.
    O git diff garante que apenas as linhas ADICIONADAS no commit são aplicadas,
    mesmo que o arquivo seja cumulativo (commit N tem X+Y, diff mostra só Y).
    """
    # Coleta commits de todos os arquivos-fonte, ordenados por timestamp
    todos: list[tuple[int, str, Path]] = []  # (timestamp, hash, arquivo)
    seen: set[str] = set()

    for fonte in fontes:
        for h, ts in listar_commits_fonte(fonte, versao_base):
            if h not in seen:
                seen.add(h)
                todos.append((ts, h, fonte))

    todos.sort(key=lambda x: x[0])

    if not todos:
        if log:
            log(f"Nenhuma atualização após {versao_para_display(versao_base)}.")
        return ResultadoMigration()

    if log:
        log(f"Modo commit: {len(todos)} commit(s) a aplicar em '{full_dbname}'...")

    commits_dir = cfg.mig_dir / "commits"
    commits_dir.mkdir(parents=True, exist_ok=True)

    resultado = ResultadoMigration()
    gap = False

    for _ts, commit_hash, fonte in todos:
        display = commit_hash[:12]
        tratado = commits_dir / f"{commit_hash}.sql"

        if not tratado.exists():
            if log:
                log(f"  ↳ Extraindo diff do commit {display} ({fonte.name})...")
            raw = extrair_bloco_commit(fonte, commit_hash)
            if not raw.strip():
                if log:
                    log(f"  ↳ Commit {display} sem SQL adicionado — pulando")
                continue
            processado = processar_sql(raw)
            tratado.write_text(processado, encoding="utf-8")
        else:
            if log:
                log(f"  ↳ Usando bloco do cache ({display})")

        if log:
            log(f"Executando commit {display}...")
        try:
            postgres.run_sql_file(full_dbname, tratado, log=log, log_sql=log_sql, stop_on_error=True)
            if log:
                log(f"{display} — OK")
            resultado.blocos.append(ResultadoBloco(commit_hash, True))
            if not gap:
                resultado.ultimo_ok = commit_hash
        except postgres.PostgresError as e:
            msg = str(e).splitlines()[0]
            if log:
                log(f"ERRO: commit {display} falhou — {msg}")
            resultado.blocos.append(ResultadoBloco(commit_hash, False, msg))
            gap = True
            if not resultado.primeiro_erro:
                resultado.primeiro_erro = commit_hash

    if resultado.ultimo_ok:
        db.set_versao(dbname, cfg.nome, resultado.ultimo_ok)
        if log:
            log(f"Versão de '{dbname}' atualizada para: {resultado.ultimo_ok[:12]}")

    return resultado


# ── Scripts da semana (GFSIS-*.sql) ──────────────────────────────────────────

@dataclass
class ResultadoScript:
    nome: str
    ok: bool
    mensagem: str = ""

def aplicar_scripts_semana(
    full_dbname: str,
    sistema: str,
    log: Callable[[str], None] | None = None,
    log_sql: Callable[[str], None] | None = None,
) -> list[ResultadoScript]:
    """
    Aplica todos os scripts GFSIS-*.sql do diretório do sistema, em ordem numérica.
    Retorna lista de ResultadoScript.
    """
    cfg = config_sistema(sistema)
    cfg.proc_dir.mkdir(parents=True, exist_ok=True)

    if not postgres.db_exists(full_dbname):
        raise ValueError(f"Banco '{full_dbname}' não encontrado no PostgreSQL.")

    # Coleta e ordena por número
    scripts = sorted(
        cfg.script_dir.glob("GFSIS-*.sql"),
        key=lambda f: int(re.search(r"\d+", f.stem).group() or "0"),
    )
    if not scripts:
        if log:
            log(f"Nenhum script GFSIS-*.sql encontrado em {cfg.script_dir}")
        return []

    if log:
        log(f"Scripts encontrados ({len(scripts)}):")
        for s in scripts:
            log(f"  • {s.name}")

    resultados: list[ResultadoScript] = []
    for src in scripts:
        proc = cfg.proc_dir / src.name
        if not proc.exists():
            if log:
                log(f"  ↳ Processando {src.name}...")
            proc.write_text(processar_sql(src.read_text(encoding="utf-8", errors="replace")), encoding="utf-8")

        if log:
            log(f"Executando {src.name}...")
        try:
            postgres.run_sql_file(full_dbname, proc, log=log, log_sql=log_sql, stop_on_error=True)
            if log:
                log(f"{src.name} — OK")
            resultados.append(ResultadoScript(src.name, True))
        except postgres.PostgresError as e:
            msg = str(e).splitlines()[0]
            if log:
                log(f"ERRO: {src.name} — {msg}")
            resultados.append(ResultadoScript(src.name, False, msg))

    return resultados
