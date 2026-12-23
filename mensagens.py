"""Envelope de mensagens (v0.8.9): estado "visto"/"limpo" POR USUÁRIO e publicações de processos ainda não cadastrados.

Por que existe: o envelope mostra o que há de novo (andamentos e publicações de processos cadastrados; pedidos de exclusão) e,
desde a v0.8.9, também as publicações que chegaram pelos filtros (OAB, CPF/CNPJ, texto) de processos que AINDA NÃO ESTÃO
cadastrados — para o administrador decidir se cadastra e monitora.

Cada pessoa controla a sua lista: "marcar como visto" (continua listado, esmaecido, e sai da contagem) e "limpar vistas"
(some da lista). Isso NÃO altera o processo nem apaga andamento ou publicação: o histórico continua inteiro. O que cada um
marca não afeta o envelope dos outros.

Se chegar novidade depois de marcado, o item volta a pendente: cada item tem uma "assinatura" (muda quando entra andamento ou
publicação nova) e o estado só vale para a assinatura em que foi marcado.
"""
import re

from agenda import ErroAgenda, agora

SCHEMA = """
CREATE TABLE IF NOT EXISTS msg_estado(
  usuario_id INTEGER NOT NULL,
  chave TEXT NOT NULL,
  sig TEXT NOT NULL DEFAULT '',
  estado TEXT NOT NULL,
  atualizado_em TEXT NOT NULL,
  PRIMARY KEY(usuario_id, chave)
);
"""
ESTADOS = ("visto", "oculto", "pendente")
MAX_ITENS = 500
RE_CHAVE = re.compile(r"^(proc|oab):[0-9A-Za-z]{1,40}$")
RETENCAO_DIAS = 365


def migrar(b):
    with b.lock:
        b.conn.executescript(SCHEMA)
        b.conn.commit()


def estados(b, uid):
    return {r["chave"]: {"sig": r["sig"], "estado": r["estado"]}
            for r in b._linhas("SELECT chave, sig, estado FROM msg_estado WHERE usuario_id=?", (int(uid),))}


def definir(b, uid, itens, estado):
    """itens: lista de {chave, sig}. estado 'pendente' apaga a marca (volta a aparecer como novo)."""
    if estado not in ESTADOS:
        raise ErroAgenda("Estado inválido.")
    if not isinstance(itens, list) or not itens or len(itens) > MAX_ITENS:
        raise ErroAgenda(f"Informe de 1 a {MAX_ITENS} itens.")
    limpos = []
    for it in itens:
        chave = str(it.get("chave") if isinstance(it, dict) else "")
        if not RE_CHAVE.match(chave):
            raise ErroAgenda("Item inválido.")
        limpos.append((chave, str(it.get("sig") or "")[:80]))
    with b.lock:
        for chave, sig in limpos:
            if estado == "pendente":
                b.conn.execute("DELETE FROM msg_estado WHERE usuario_id=? AND chave=?", (int(uid), chave))
            else:
                b.conn.execute("INSERT INTO msg_estado(usuario_id,chave,sig,estado,atualizado_em) VALUES(?,?,?,?,?) "
                               "ON CONFLICT(usuario_id,chave) DO UPDATE SET sig=excluded.sig, estado=excluded.estado, atualizado_em=excluded.atualizado_em",
                               (int(uid), chave, sig, estado, agora()))
        # limpeza simples: marcas muito antigas (o item já deve ter sido resolvido há muito tempo)
        b.conn.execute("DELETE FROM msg_estado WHERE atualizado_em < datetime('now', ?)", (f"-{RETENCAO_DIAS} days",))
        b.conn.commit()
    return len(limpos)


def assinaturas(b):
    """{processo_id: 'mov-pub'}: maior id de andamento não visto e de publicação nova de cada processo ativo (muda com cada novidade)."""
    return {r["id"]: f"{r['mv']}-{r['pb']}" for r in b._linhas(
        "SELECT p.id, "
        "COALESCE((SELECT MAX(m.id) FROM movimentos m WHERE m.processo_id=p.id AND m.visto=0),0) AS mv, "
        "COALESCE((SELECT MAX(x.id) FROM publicacoes x WHERE x.processo_id=p.id AND x.situacao='nova' AND x.cancelada=0),0) AS pb "
        "FROM processos p WHERE p.ativo=1")
        if r["mv"] or r["pb"]}


def nao_cadastrados(b, limite=100):
    """Publicações novas dos filtros (OAB/CPF/texto) de processos que NÃO estão cadastrados (nem arquivados).
    Agrupa por número de processo. Devolve {'itens': [...], 'total': n}."""
    linhas = b._linhas(
        "SELECT x.numero_processo AS limpo, COUNT(*) AS n_pubs, MAX(x.data_disp) AS ultima, MAX(x.id) AS sig, "
        "MAX(x.tribunal) AS tribunal, MAX(x.orgao) AS orgao, MAX(x.classe) AS classe, MAX(x.tipo_com) AS tipo_com, "
        "GROUP_CONCAT(DISTINCT CASE WHEN o.rotulo<>'' THEN o.rotulo ELSE o.numero END) AS filtros "
        "FROM oab_pubs x JOIN oabs o ON o.id=x.oab_id "
        "WHERE x.visto=0 AND x.cancelada=0 AND x.numero_processo<>'' "
        "AND NOT EXISTS (SELECT 1 FROM processos p WHERE p.numero_limpo=x.numero_processo) "
        "GROUP BY x.numero_processo ORDER BY ultima DESC, sig DESC")
    itens = [dict(r, numero=_mascara(r["limpo"]), sig=str(r["sig"])) for r in linhas[:max(1, int(limite))]]
    return {"itens": itens, "total": len(linhas)}


def _mascara(limpo):
    s = re.sub(r"\D", "", str(limpo or ""))
    if len(s) != 20:
        return str(limpo or "")
    return f"{s[:7]}-{s[7:9]}.{s[9:13]}.{s[13]}.{s[14:16]}.{s[16:]}"
