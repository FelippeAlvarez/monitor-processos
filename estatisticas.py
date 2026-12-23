"""v0.8.11 — Estatísticas da carteira (só leitura, só administrador): processos por cliente, por tipo/classe,
cadastrados e encerrados (arquivados) por mês. Os números saem do que o programa já guarda.

Limites honestos: "novos" = data em que o processo foi CADASTRADO no programa (não a data do ajuizamento);
"encerrados" = data em que foi ARQUIVADO no programa, registrada só a partir da v0.8.11 (os arquivados antes disso
aparecem como "sem data")."""
import datetime as dt

TOPO = 10


def migrar(b):
    with b.lock:
        cols = {r["name"] for r in b.conn.execute("PRAGMA table_info(processos)")}
        if "arquivado_em" not in cols:
            b.conn.execute("ALTER TABLE processos ADD COLUMN arquivado_em TEXT DEFAULT ''")
        b.conn.commit()


def _meses(n, hoje):
    out, a, m = [], hoje.year, hoje.month
    for _ in range(n):
        out.append(f"{a:04d}-{m:02d}")
        m -= 1
        if m == 0:
            a, m = a - 1, 12
    return out[::-1]


def _topo(pares):
    """[(rótulo, n)] já ordenado -> até TOPO itens + 'Outros'."""
    itens = [{"rot": r, "v": n} for r, n in pares[:TOPO]]
    resto = sum(n for _, n in pares[TOPO:])
    if resto:
        itens.append({"rot": "Outros", "v": resto})
    return itens


def calcular(b, situacao="ativos", meses=12, hoje=None):
    hoje = hoje or dt.date.today()
    meses = max(3, min(36, int(meses)))
    where = {"ativos": "ativo=1", "arquivados": "ativo=0"}.get(situacao, "1=1")
    with b.lock:
        cli = b.conn.execute(f"SELECT COALESCE(NULLIF(TRIM(cliente),''),'(sem cliente)') c, COUNT(*) n FROM processos WHERE {where} GROUP BY c ORDER BY n DESC, c").fetchall()
        cla = b.conn.execute(f"SELECT COALESCE(NULLIF(TRIM(classe),''),'(sem classe informada)') c, COUNT(*) n FROM processos WHERE {where} GROUP BY c ORDER BY n DESC, c").fetchall()
        novos = b.conn.execute("SELECT substr(criado_em,1,7) m, COUNT(*) n FROM processos GROUP BY m").fetchall()
        enc = b.conn.execute("SELECT substr(arquivado_em,1,7) m, COUNT(*) n FROM processos WHERE ativo=0 AND COALESCE(arquivado_em,'')<>'' GROUP BY m").fetchall()
        sem_data = b.conn.execute("SELECT COUNT(*) FROM processos WHERE ativo=0 AND COALESCE(arquivado_em,'')=''").fetchone()[0]
        total = b.conn.execute(f"SELECT COUNT(*) FROM processos WHERE {where}").fetchone()[0]
    ms = _meses(meses, hoje)
    dn, de = {r["m"]: r["n"] for r in novos}, {r["m"]: r["n"] for r in enc}
    return {
        "situacao": situacao, "total": total,
        "por_cliente": _topo([(r["c"], r["n"]) for r in cli]), "n_clientes": len(cli),
        "por_classe": _topo([(r["c"], r["n"]) for r in cla]), "n_classes": len(cla),
        "meses": ms, "novos": [dn.get(m, 0) for m in ms], "encerrados": [de.get(m, 0) for m in ms],
        "arquivados_sem_data": sem_data,
        "gerado_em": dt.datetime.now().isoformat(timespec="seconds"),
    }
