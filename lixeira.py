"""Lixeira de 30 dias (v0.8.8).

Antes de excluir um processo (com tudo o que depende dele: andamentos, publicações, compromissos, anotações, partes)
ou um compromisso, o programa guarda uma cópia aqui. Só o administrador vê a lixeira e restaura. Passados 30 dias,
a cópia é apagada sozinha. A cópia fica no mesmo arquivo do banco e, por isso, entra nos backups e no arquivo de migração.

Como funciona por dentro: as tabelas que dependem de `processos` (e as que dependem destas) são descobertas pelas
chaves estrangeiras do próprio banco; assim, uma tabela nova ligada ao processo passa a ser guardada sem mexer aqui.
"""
import datetime as dt
import json
import sqlite3

from agenda import ErroAgenda, agora

DIAS = 30

SCHEMA = """
CREATE TABLE IF NOT EXISTS lixeira(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tipo TEXT NOT NULL,                     -- processo | evento
  ref_id INTEGER NOT NULL,                -- id que o item tinha antes de ser excluído
  numero TEXT NOT NULL DEFAULT '',
  numero_limpo TEXT NOT NULL DEFAULT '',
  titulo TEXT NOT NULL DEFAULT '',
  cliente TEXT NOT NULL DEFAULT '',
  resumo TEXT NOT NULL DEFAULT '{}',
  dados TEXT NOT NULL,
  excluido_por TEXT NOT NULL DEFAULT '',
  excluido_em TEXT NOT NULL,
  expira_em TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_lixeira_num ON lixeira(numero_limpo);
"""


def migrar(b):
    with b.lock:
        b.conn.executescript(SCHEMA)
        b.conn.commit()


def _existe(b):
    return b.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='lixeira'").fetchone() is not None


def _iso(d):
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def _filhas(conn, tabela):
    """(tabela_filha, coluna_na_filha, coluna_referenciada) de todas as tabelas ligadas a `tabela` por chave estrangeira."""
    achadas = []
    for (nome,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall():
        for fk in conn.execute(f'PRAGMA foreign_key_list("{nome}")').fetchall():
            if fk["table"] == tabela:
                achadas.append((nome, fk["from"], fk["to"] or "id"))
    return achadas


def _colher(conn, tabela, coluna, valores, saida):
    """Acrescenta a `saida` as linhas de `tabela` cujo `coluna` está em `valores` e, em seguida, as das tabelas que dependem delas."""
    if not valores:
        return
    marcas = ",".join("?" * len(valores))
    linhas = [dict(r) for r in conn.execute(f'SELECT * FROM "{tabela}" WHERE "{coluna}" IN ({marcas})', list(valores)).fetchall()]
    if not linhas:
        return
    saida.append({"tabela": tabela, "linhas": linhas})
    for filha, col_filha, col_pai in _filhas(conn, tabela):
        _colher(conn, filha, col_filha, [x[col_pai] for x in linhas if x.get(col_pai) is not None], saida)


def _guardar(b, tipo, ref_id, numero, limpo, titulo, cliente, partes, por):
    resumo = {x["tabela"]: len(x["linhas"]) for x in partes if x["tabela"] != ("processos" if tipo == "processo" else "eventos")}
    hoje = dt.datetime.now(dt.timezone.utc)
    cur = b.conn.execute(
        "INSERT INTO lixeira(tipo,ref_id,numero,numero_limpo,titulo,cliente,resumo,dados,excluido_por,excluido_em,expira_em) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        (tipo, ref_id, numero, limpo, titulo, cliente, json.dumps(resumo), json.dumps(partes, default=str, ensure_ascii=False),
         por, agora(), _iso(hoje + dt.timedelta(days=DIAS))))
    return cur.lastrowid


def guardar_processo(b, pid, por=""):
    """Copia o processo e tudo o que depende dele para a lixeira. Não apaga nada (quem chama apaga e confirma em seguida).
    Devolve o id da lixeira, ou None se o processo não existe ou o banco não tem a lixeira (testes isolados)."""
    with b.lock:
        if not _existe(b):
            return None
        p = b.conn.execute("SELECT * FROM processos WHERE id=?", (pid,)).fetchone()
        if not p:
            return None
        partes = []
        _colher(b.conn, "processos", "id", [pid], partes)
        return _guardar(b, "processo", pid, p["numero"], p["numero_limpo"], p["apelido"] or "", p["cliente"] or "", partes, por)


def guardar_evento(b, eid, por=""):
    with b.lock:
        if not _existe(b):
            return None
        e = b.conn.execute("SELECT e.*, p.numero AS pnum, p.numero_limpo AS plimpo, p.cliente AS pcli FROM eventos e "
                           "LEFT JOIN processos p ON p.id=e.processo_id WHERE e.id=?", (eid,)).fetchone()
        if not e:
            return None
        partes = []
        _colher(b.conn, "eventos", "id", [eid], partes)
        return _guardar(b, "evento", eid, e["pnum"] or "", e["plimpo"] or "", e["titulo"], e["pcli"] or "", partes, por)


def _item(r):
    try:
        resumo = json.loads(r["resumo"] or "{}")
    except ValueError:
        resumo = {}
    try:
        exp = dt.datetime.strptime(r["expira_em"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
        dias = max(0, (exp - dt.datetime.now(dt.timezone.utc)).days)
    except ValueError:
        dias = 0
    return {"id": r["id"], "tipo": r["tipo"], "numero": r["numero"], "titulo": r["titulo"], "cliente": r["cliente"],
            "resumo": resumo, "excluido_por": r["excluido_por"], "excluido_em": r["excluido_em"], "expira_em": r["expira_em"],
            "dias_restantes": dias}


_COLUNAS = "id,tipo,ref_id,numero,numero_limpo,titulo,cliente,resumo,excluido_por,excluido_em,expira_em"


def listar(b):
    return [_item(r) for r in b._linhas(f"SELECT {_COLUNAS} FROM lixeira ORDER BY id DESC")]


def por_numeros(b, limpos):
    """{numero_limpo: item mais recente} dos PROCESSOS que estão na lixeira entre os números pedidos."""
    limpos = [x for x in set(limpos) if x]
    if not limpos or not _existe(b):
        return {}
    achado = {}
    for i in range(0, len(limpos), 500):
        lote = limpos[i:i + 500]
        for r in b._linhas(f"SELECT {_COLUNAS} FROM lixeira WHERE tipo='processo' AND numero_limpo IN ({','.join('?' * len(lote))}) "
                           "ORDER BY id", lote):
            achado[r["numero_limpo"]] = _item(r)   # o último (mais recente) prevalece
    return achado


def descartar(b, lid):
    with b.lock:
        cur = b.conn.execute("DELETE FROM lixeira WHERE id=?", (int(lid),))
        b.conn.commit()
        if not cur.rowcount:
            raise ErroAgenda("Item da lixeira não encontrado.")


def purgar(b, agora_iso=None):
    """Apaga o que passou de 30 dias. Devolve quantos itens saíram."""
    with b.lock:
        if not _existe(b):
            return 0
        cur = b.conn.execute("DELETE FROM lixeira WHERE expira_em<?", (agora_iso or agora(),))
        b.conn.commit()
        return cur.rowcount


def _inserir(conn, tabela, linha):
    cols = {r["name"] for r in conn.execute(f'PRAGMA table_info("{tabela}")').fetchall()}
    campos = [c for c in linha if c in cols]
    conn.execute(f'INSERT INTO "{tabela}"({",".join(chr(34) + c + chr(34) for c in campos)}) VALUES({",".join("?" * len(campos))})',
                 [linha[c] for c in campos])


def restaurar(b, lid, por=""):
    """Devolve o item (com tudo o que foi guardado junto). Recusa se o número já foi cadastrado de novo ou se algo conflitar."""
    with b.lock:
        r = b.conn.execute("SELECT * FROM lixeira WHERE id=?", (int(lid),)).fetchone()
        if not r:
            raise ErroAgenda("Item da lixeira não encontrado.")
        partes = json.loads(r["dados"])
        if r["tipo"] == "processo":
            if b.conn.execute("SELECT 1 FROM processos WHERE numero=? OR numero_limpo=?", (r["numero"], r["numero_limpo"])).fetchone():
                raise ErroAgenda("Este processo já está cadastrado de novo, por isso não pode ser restaurado. "
                                 "Exclua o cadastro novo antes ou descarte a cópia da lixeira.")
        else:
            ev = partes[0]["linhas"][0] if partes else {}
            if ev.get("processo_id") and not b.conn.execute("SELECT 1 FROM processos WHERE id=?", (ev["processo_id"],)).fetchone():
                raise ErroAgenda("O processo deste compromisso não existe mais. Restaure o processo primeiro (ele leva junto os seus "
                                 "compromissos) ou descarte esta cópia.")
        try:
            b.conn.execute("SAVEPOINT restaurar_lixeira")
            for grupo in partes:
                for linha in grupo["linhas"]:
                    if grupo["tabela"] == "eventos" and not b.conn.execute("SELECT 1 FROM tipos_evento WHERE id=?", (linha["tipo_id"],)).fetchone():
                        t = b.conn.execute("SELECT id FROM tipos_evento ORDER BY ativo DESC, id LIMIT 1").fetchone()
                        linha = dict(linha, tipo_id=t["id"])   # o tipo foi removido depois da exclusão: usa o primeiro disponível
                    _inserir(b.conn, grupo["tabela"], linha)
            b.conn.execute("DELETE FROM lixeira WHERE id=?", (r["id"],))
            b.conn.execute("RELEASE restaurar_lixeira")
            b.conn.commit()
        except sqlite3.Error as e:
            b.conn.execute("ROLLBACK TO restaurar_lixeira")
            b.conn.execute("RELEASE restaurar_lixeira")
            b.conn.commit()
            raise ErroAgenda(f"Não foi possível restaurar (nada foi alterado): {e}") from e
        return _item(r)
