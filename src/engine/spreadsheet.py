"""
Leitura da planilha Excel (aba 'Banco') via openpyxl.
Substitui o script PowerShell + COM que o idb.sh usava.

Formato da aba 'Banco':
  - Linha 1: cabeçalhos "BD 1", "BD 2", ... (ou só o número)
  - Linhas 2+: nomes de instâncias em cada coluna
  - Cada coluna representa um número de BD (servidor)
"""
import re
from pathlib import Path
from typing import Callable

from src import config, db as idb_db


class SpreadsheetError(Exception):
    pass


def construir_cache(log: Callable[[str], None] | None = None) -> int:
    """
    Lê a planilha Excel e reconstrói cache_planilha no SQLite.
    Retorna o número de entradas salvas.
    """
    excel_path = config.excel_path()
    if not excel_path:
        raise SpreadsheetError("EXCEL_PATH não configurado no .env.")

    xlsx = Path(excel_path)
    if not xlsx.exists():
        raise SpreadsheetError(f"Planilha não encontrada: {xlsx}")

    try:
        import openpyxl
    except ImportError:
        raise SpreadsheetError("openpyxl não instalado. Execute: pip install openpyxl")

    try:
        wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
    except Exception as e:
        raise SpreadsheetError(f"Erro ao abrir a planilha: {e}")

    if "Banco" not in wb.sheetnames:
        wb.close()
        raise SpreadsheetError("Aba 'Banco' não encontrada na planilha.")

    ws = wb["Banco"]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()

    if not rows:
        raise SpreadsheetError("Aba 'Banco' está vazia.")

    cabecalho = rows[0]
    entradas: list[dict] = []

    for col_idx, header in enumerate(cabecalho):
        # Extrai número do BD do cabeçalho ("BD 5" → 5, "5" → 5)
        bd_num = col_idx + 1
        if header:
            m = re.search(r"(\d+)", str(header))
            if m:
                bd_num = int(m.group(1))

        for row in rows[1:]:
            if col_idx >= len(row):
                continue
            val = row[col_idx]
            if val is None:
                continue
            inst = str(val).strip().replace(",", " ")
            if not inst:
                continue

            # Sistema inferido pelo BD: padrão gfsis; ajuste se necessário
            # (a planilha não diferencia — mantemos gfsis como padrão)
            entradas.append({
                "instancia": inst,
                "banco": str(bd_num),
                "sistema": "gfsis",
            })

    idb_db.rebuild_cache_planilha(entradas)

    if log:
        log(f"Cache da planilha atualizado ({len(entradas)} instâncias).")
    return len(entradas)


def buscar_sugestao(query: str) -> dict | None:
    """
    Busca instância no cache por similaridade com o query.
    Retorna dict {instancia, banco, sistema, tipo} onde tipo é 'exact' ou 'guess', ou None.

    Prioridade (igual ao AWK original):
      1. Match exato (case-insensitive)
      2. query é prefixo da instância
      3. instância é prefixo do query
      4. query contido na instância
      5. instância contida no query
      6. prefixo comum >= 3 chars
    """
    if not query:
        return None

    entradas = idb_db.get_cache_planilha()
    if not entradas:
        return None

    q = query.lower().strip()

    exact: dict | None = None
    best: dict | None = None
    best_score = -1
    best_cp = -1
    best_bd = float("inf")

    for e in entradas:
        inst = e["instancia"]
        il = inst.lower()
        bd_num = int(e["banco"]) if e["banco"].isdigit() else 999

        if il == q:
            if exact is None or bd_num < int(exact["banco"]):
                exact = {**e, "tipo": "exact"}
            continue

        # Calcula score
        score = 0.0
        if il.startswith(q):
            score = 4
        elif q.startswith(il):
            score = 3
        elif q in il:
            score = 2
        elif il in q:
            score = 1
        else:
            # prefixo comum
            cp = _common_prefix_len(il, q)
            if cp >= 3:
                score = 0.5

        if score <= 0:
            continue

        cp = _common_prefix_len(il, q)
        if (score > best_score
                or (score == best_score and cp > best_cp)
                or (score == best_score and cp == best_cp and bd_num < best_bd)):
            best_score = score
            best_cp = cp
            best_bd = bd_num
            best = {**e, "tipo": "guess"}

    if exact:
        return exact
    return best


def _common_prefix_len(a: str, b: str) -> int:
    n = 0
    for ca, cb in zip(a, b):
        if ca != cb:
            break
        n += 1
    return n
