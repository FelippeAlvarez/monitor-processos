"""Pedidos de exclusão de processo (v0.8.6.2).

Regra: o administrador exclui na hora (depois de confirmar no app). Quem não é administrador só PEDE a exclusão:
o processo continua intacto até o administrador decidir. O administrador pode confirmar (exclui de vez), recusar
(nada muda) ou aguardar (o pedido fica na fila, para o caso de ter de verificar algo antes).
O solicitante vê o resultado na tela de mensagens (envelope) até dar ciência.
"""
from agenda import ErroAgenda, agora

SCHEMA = """
CREATE TABLE IF NOT EXISTS pedidos_exclusao(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  processo_id INTEGER NOT NULL,
  numero TEXT NOT NULL,
  apelido TEXT NOT NULL DEFAULT '',
  cliente TEXT NOT NULL DEFAULT '',
  solicitante TEXT NOT NULL,
  motivo TEXT NOT NULL DEFAULT '',
  criado_em TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pendente',      -- pendente | aguardando | confirmado | recusado
  decidido_por TEXT NOT NULL DEFAULT '',
  decidido_em TEXT NOT NULL DEFAULT '',
  obs TEXT NOT NULL DEFAULT '',
  ciente INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_pedexc_proc ON pedidos_exclusao(processo_id, status);
"""
ABERTOS = ("pendente", "aguardando")
ACOES = {"confirmar": "confirmado", "recusar": "recusado", "aguardar": "aguardando"}
MAX_TEXTO = 300


def migrar(b):
    with b.lock:
        b.conn.executescript(SCHEMA)
        b.conn.commit()


def _txt(v):
    return str(v or "").strip()[:MAX_TEXTO]


def obter(b, pid_pedido):
    r = b._linhas("SELECT * FROM pedidos_exclusao WHERE id=?", (int(pid_pedido),))
    return r[0] if r else None


def criar(b, processo, solicitante, motivo=""):
    """Registra o pedido. Um processo só pode ter um pedido aberto por vez."""
    ja = b._linhas("SELECT id FROM pedidos_exclusao WHERE processo_id=? AND status IN ('pendente','aguardando')", (processo["id"],))
    if ja:
        raise ErroAgenda("Já existe um pedido de exclusão aberto para este processo; aguarde a decisão do administrador.")
    with b.lock:
        cur = b.conn.execute(
            "INSERT INTO pedidos_exclusao(processo_id,numero,apelido,cliente,solicitante,motivo,criado_em) VALUES(?,?,?,?,?,?,?)",
            (processo["id"], processo["numero"], processo.get("apelido") or "", processo.get("cliente") or "", solicitante,
             _txt(motivo), agora()))
        b.conn.commit()
    return obter(b, cur.lastrowid)


def abertos(b):
    return b._linhas("SELECT * FROM pedidos_exclusao WHERE status IN ('pendente','aguardando') ORDER BY id")


def meus(b, nome):
    """Pedidos do usuário: os abertos e os decididos que ele ainda não deu ciência."""
    return b._linhas("SELECT * FROM pedidos_exclusao WHERE solicitante=? AND (status IN ('pendente','aguardando') OR ciente=0) "
                     "ORDER BY id DESC", (nome,))


def decidir(b, pid_pedido, acao, por, obs=""):
    """Aplica a decisão do administrador. 'confirmar' exclui o processo definitivamente."""
    if acao not in ACOES:
        raise ErroAgenda("Ação inválida.")
    p = obter(b, pid_pedido)
    if not p or p["status"] not in ABERTOS:
        raise ErroAgenda("Pedido não encontrado ou já decidido.")
    novo = ACOES[acao]
    if novo == "confirmado":
        b.remover(p["processo_id"], por)
    with b.lock:
        b.conn.execute("UPDATE pedidos_exclusao SET status=?, decidido_por=?, decidido_em=?, obs=?, ciente=? WHERE id=?",
                       (novo, por, agora(), _txt(obs), 0 if novo != "aguardando" else 1, p["id"]))
        if novo == "confirmado":   # qualquer outro pedido aberto do mesmo processo perde o objeto
            b.conn.execute("UPDATE pedidos_exclusao SET status='confirmado', decidido_por=?, decidido_em=?, obs='processo já excluído', ciente=0 "
                           "WHERE processo_id=? AND status IN ('pendente','aguardando')", (por, agora(), p["processo_id"]))
        b.conn.commit()
    return obter(b, p["id"])


def dar_ciencia(b, nome):
    with b.lock:
        b.conn.execute("UPDATE pedidos_exclusao SET ciente=1 WHERE solicitante=? AND status IN ('confirmado','recusado')", (nome,))
        b.conn.commit()


def marcar(b, lista):
    """Acrescenta `excl_status` (pendente/aguardando) aos processos da listagem."""
    m = {r["processo_id"]: r["status"] for r in b._linhas("SELECT processo_id, status FROM pedidos_exclusao WHERE status IN ('pendente','aguardando')")}
    for p in lista:
        p["excl_status"] = m.get(p["id"], "")
    return lista
