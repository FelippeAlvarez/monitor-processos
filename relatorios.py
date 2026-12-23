"""Relatórios de processos personalizáveis (v0.8.10): a pessoa escolhe as colunas, os filtros e a ordem na hora do pedido;
modelos (colunas + filtros) podem ser salvos e reaproveitados pela equipe. Saída: tela (que imprime/salva em PDF pelo navegador)
e .xlsx. Não inclui a coluna 'responsável' (decisão de 23/12/2026: o responsável pelos processos é sempre o administrador)."""
import datetime as dt
import json
import re
import unicodedata

from agenda import ErroAgenda, agora

LIMITE = 5000
SCHEMA = """
CREATE TABLE IF NOT EXISTS relatorio_modelos(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tipo TEXT NOT NULL,
  nome TEXT NOT NULL,
  config TEXT NOT NULL,
  criado_por TEXT NOT NULL DEFAULT '',
  criado_em TEXT NOT NULL DEFAULT '',
  UNIQUE(tipo, nome)
);
"""


def migrar(b):
    with b.lock:
        b.conn.executescript(SCHEMA)
        b.conn.commit()


def _sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "").lower()) if unicodedata.category(c) != "Mn")


def _lado(p, lado):
    return "; ".join(x["nome"] for x in p.get("partes", []) if x.get("lado") == lado)


def _tribunal(p):
    return str(p.get("alias") or "").replace("api_publica_", "").upper()


def _utc_dia(t):
    return str(t or "")[:10]


# chave -> (rótulo, tipo xlsx, largura, função)
COLUNAS = {
    "numero": ("Nº do processo", "s", 27, lambda p: p["numero"]),
    "apelido": ("Apelido", "s", 22, lambda p: p.get("apelido") or ""),
    "cliente": ("Cliente", "s", 26, lambda p: p.get("cliente") or _lado(p, "cliente")),
    "partes_cliente": ("Nosso cliente (partes)", "s", 30, lambda p: _lado(p, "cliente")),
    "parte_contraria": ("Parte contrária", "s", 30, lambda p: _lado(p, "contraria")),
    "advogados": ("Advogados", "s", 34, lambda p: "; ".join(a["nome"] + (f" (OAB {a['oab']})" if a.get("oab") else "") for a in p.get("advogados", []))),
    "tipo": ("Classe / tipo de ação", "s", 28, lambda p: p.get("tipo_exib") or ""),
    "vara": ("Vara / órgão", "s", 30, lambda p: p.get("vara_exib") or ""),
    "foro": ("Foro / comarca", "s", 24, lambda p: p.get("comarca_exib") or ""),
    "tribunal": ("Tribunal", "s", 10, _tribunal),
    "ajuizamento": ("Data do ajuizamento", "data", 14, lambda p: p.get("ajuizamento_exib") or ""),
    "valor_causa": ("Valor da causa", "moeda", 16, lambda p: p.get("valor_causa")),
    "ultimo_andamento": ("Último andamento", "s", 36, lambda p: p.get("ultimo_mov") or ""),
    "data_ultimo_andamento": ("Data do último andamento", "data", 16, lambda p: _utc_dia(p.get("ultimo_mov_data"))),
    "dias_sem_mov": ("Dias sem movimentação", "n", 14, lambda p: p.get("dias_sem_mov")),
    "consultado_em": ("Consultado em (DataJud)", "data", 16, lambda p: _utc_dia(p.get("ultima_consulta"))),
    "pasta": ("Pasta", "s", 12, lambda p: p.get("pasta") or ""),
    "situacao": ("Situação", "s", 12, lambda p: "ativo" if p.get("ativo") else "arquivado"),
    "monitorado": ("Monitorado diariamente", "s", 12, lambda p: "sim" if p.get("monitorar") else "não"),
}
PADRAO = ["numero", "cliente", "parte_contraria", "tipo", "vara", "ajuizamento", "valor_causa", "ultimo_andamento", "data_ultimo_andamento"]


def catalogo():
    return [{"chave": k, "t": v[0], "tipo": v[1], "w": v[2]} for k, v in COLUNAS.items()]


def _data(v, rot):
    s = str(v or "").strip()
    if not s:
        return None
    try:
        return dt.date.fromisoformat(s).isoformat()
    except ValueError:
        raise ErroAgenda(f"{rot}: data inválida.")


def _int(v, rot):
    s = str(v if v is not None else "").strip()
    if not s:
        return None
    try:
        n = int(s)
    except ValueError:
        raise ErroAgenda(f"{rot}: informe um número inteiro.")
    if not 0 <= n <= 100000:
        raise ErroAgenda(f"{rot}: valor fora do limite.")
    return n


def validar(cfg):
    cfg = cfg or {}
    cols = cfg.get("colunas") if "colunas" in cfg else PADRAO
    if not isinstance(cols, list) or not 1 <= len(cols) <= len(COLUNAS):
        raise ErroAgenda("Escolha ao menos uma coluna.")
    vistos = []
    for c in cols:
        if c not in COLUNAS:
            raise ErroAgenda(f"Coluna desconhecida: {str(c)[:30]}.")
        if c not in vistos:
            vistos.append(c)
    f = cfg.get("filtros") or {}
    out = {"q": " ".join(str(f.get("q") or "").split())[:80], "cliente": " ".join(str(f.get("cliente") or "").split())[:80],
           "tipo": " ".join(str(f.get("tipo") or "").split())[:80], "tribunal": str(f.get("tribunal") or "").strip().upper()[:10],
           "situacao": f.get("situacao") if f.get("situacao") in ("ativos", "arquivados", "todos") else "ativos",
           "monitorado": f.get("monitorado") if f.get("monitorado") in ("sim", "nao") else "",
           "ajuiz_de": _data(f.get("ajuiz_de"), "Ajuizamento (de)"), "ajuiz_ate": _data(f.get("ajuiz_ate"), "Ajuizamento (até)"),
           "sem_mov_min": _int(f.get("sem_mov_min"), "Dias sem movimentação"), "so_novidades": bool(f.get("so_novidades"))}
    ordem = cfg.get("ordem") if cfg.get("ordem") in COLUNAS else vistos[0]
    return {"colunas": vistos, "filtros": out, "ordem": ordem, "dir": "desc" if cfg.get("dir") == "desc" else "asc"}


def _passa(p, f):
    if f["situacao"] == "ativos" and not p.get("ativo"):
        return False
    if f["situacao"] == "arquivados" and p.get("ativo"):
        return False
    if f["monitorado"] == "sim" and not p.get("monitorar"):
        return False
    if f["monitorado"] == "nao" and p.get("monitorar"):
        return False
    if f["cliente"] and _sem_acento(f["cliente"]) not in _sem_acento((p.get("cliente") or "") + " " + _lado(p, "cliente")):
        return False
    if f["tipo"] and _sem_acento(f["tipo"]) not in _sem_acento((p.get("tipo_exib") or "") + " " + (p.get("classe") or "")):
        return False
    if f["tribunal"] and _tribunal(p) != f["tribunal"]:
        return False
    aj = p.get("ajuizamento_exib") or ""
    if f["ajuiz_de"] and (not aj or aj < f["ajuiz_de"]):
        return False
    if f["ajuiz_ate"] and (not aj or aj > f["ajuiz_ate"]):
        return False
    if f["sem_mov_min"] is not None and (p.get("dias_sem_mov") is None or p["dias_sem_mov"] < f["sem_mov_min"]):
        return False
    if f["so_novidades"] and not (p.get("novos") or p.get("pub_novas")):
        return False
    if f["q"]:
        alvo = " ".join(str(x or "") for x in (p["numero"], p.get("apelido"), p.get("cliente"), p.get("vara_exib"), p.get("tipo_exib"),
                                               _lado(p, "cliente"), _lado(p, "contraria")))
        if _sem_acento(f["q"]) not in _sem_acento(alvo):
            return False
    return True


def descrever(f):
    t = []
    t.append({"ativos": "processos ativos", "arquivados": "processos arquivados", "todos": "ativos e arquivados"}[f["situacao"]])
    if f["monitorado"]:
        t.append("monitorados" if f["monitorado"] == "sim" else "não monitorados")
    for k, r in (("cliente", "cliente contém"), ("tipo", "tipo contém"), ("tribunal", "tribunal"), ("q", "texto")):
        if f[k]:
            t.append(f'{r} "{f[k]}"')
    if f["ajuiz_de"] or f["ajuiz_ate"]:
        t.append("ajuizados " + (f"desde {f['ajuiz_de'][8:]}/{f['ajuiz_de'][5:7]}/{f['ajuiz_de'][:4]} " if f["ajuiz_de"] else "")
                 + (f"até {f['ajuiz_ate'][8:]}/{f['ajuiz_ate'][5:7]}/{f['ajuiz_ate'][:4]}" if f["ajuiz_ate"] else ""))
    if f["sem_mov_min"] is not None:
        t.append(f"parados há {f['sem_mov_min']} dia(s) ou mais")
    if f["so_novidades"]:
        t.append("só com novidades")
    return "; ".join(t)


def montar(processos, cfg):
    """processos: lista já enriquecida (db.listar + partes.enriquecer). Devolve {colunas, linhas, total, filtros_txt, truncado}."""
    c = validar(cfg)
    sel = [p for p in processos if _passa(p, c["filtros"])]
    fn = COLUNAS[c["ordem"]][3]

    def chave(p):
        v = fn(p)
        return (v is None or v == "", _sem_acento(v) if isinstance(v, str) else (v if v is not None else 0))
    sel.sort(key=chave, reverse=False)
    if c["dir"] == "desc":
        vazios = [p for p in sel if chave(p)[0]]
        cheios = [p for p in sel if not chave(p)[0]]
        sel = cheios[::-1] + vazios
    truncado = len(sel) > LIMITE
    sel = sel[:LIMITE]
    cols = [{"chave": k, "t": COLUNAS[k][0], "tipo": COLUNAS[k][1], "w": COLUNAS[k][2]} for k in c["colunas"]]
    linhas = [[COLUNAS[k][3](p) for k in c["colunas"]] for p in sel]
    return {"colunas": cols, "linhas": linhas, "total": len(linhas), "truncado": truncado, "filtros_txt": descrever(c["filtros"]), "config": c}


# ---------------------------------------------------------------- modelos salvos
def modelos(b, tipo):
    out = []
    for r in b._linhas("SELECT id, nome, config, criado_por, criado_em FROM relatorio_modelos WHERE tipo=? ORDER BY nome COLLATE NOCASE", (tipo,)):
        try:
            cfg = json.loads(r["config"])
        except ValueError:
            continue
        out.append({"id": r["id"], "nome": r["nome"], "config": cfg, "criado_por": r["criado_por"], "criado_em": r["criado_em"]})
    return out


def salvar_modelo(b, tipo, nome, cfg, por, admin):
    nome = " ".join(str(nome or "").split())
    if not 2 <= len(nome) <= 60:
        raise ErroAgenda("Dê um nome de 2 a 60 caracteres ao modelo.")
    txt = json.dumps(cfg, ensure_ascii=False)
    if len(txt) > 8000:
        raise ErroAgenda("Modelo grande demais.")
    with b.lock:
        r = b.conn.execute("SELECT id, criado_por FROM relatorio_modelos WHERE tipo=? AND nome=? COLLATE NOCASE", (tipo, nome)).fetchone()
        if r:
            if r["criado_por"] != por and not admin:
                raise ErroAgenda(f"Já existe um modelo com esse nome, criado por {r['criado_por']}. Escolha outro nome.")
            b.conn.execute("UPDATE relatorio_modelos SET config=?, criado_em=? WHERE id=?", (txt, agora(), r["id"]))
            mid = r["id"]
        else:
            if b.conn.execute("SELECT COUNT(*) FROM relatorio_modelos WHERE tipo=?", (tipo,)).fetchone()[0] >= 100:
                raise ErroAgenda("Limite de 100 modelos atingido; exclua algum.")
            mid = b.conn.execute("INSERT INTO relatorio_modelos(tipo,nome,config,criado_por,criado_em) VALUES(?,?,?,?,?)", (tipo, nome, txt, por, agora())).lastrowid
        b.conn.commit()
        return mid


def excluir_modelo(b, mid, por, admin):
    with b.lock:
        r = b.conn.execute("SELECT criado_por FROM relatorio_modelos WHERE id=?", (int(mid),)).fetchone()
        if not r:
            raise ErroAgenda("Modelo não encontrado.")
        if r["criado_por"] != por and not admin:
            raise ErroAgenda("Só o administrador ou quem criou o modelo pode excluí-lo.")
        b.conn.execute("DELETE FROM relatorio_modelos WHERE id=?", (int(mid),))
        b.conn.commit()


# ---------------------------------------------------------------- planilha
def cabecalho_planilha(esc, extra=()):
    esc = esc or {}
    l = [esc.get("nome") or "Monitor de Processos"]
    for t in ([" · ".join(x for x in (esc.get("documento"), esc.get("oab")) if x), esc.get("endereco"),
               " · ".join(x for x in (esc.get("telefone"), esc.get("email"), esc.get("site")) if x)]):
        if t:
            l.append(t)
    l.extend(extra)
    return l
