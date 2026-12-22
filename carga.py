"""v0.8.8 — Carga de trabalho por usuário: agenda prevista (futuro) e relatório do passado.

Só leitura. Tudo sai de consultas sobre o que o programa já guarda (compromissos, publicações, anotações).
Limites (devem aparecer na tela): o compromisso é atribuído ao responsável ATUAL (o banco não guarda quem era o dono em cada data);
contagem não mede esforço nem horas; "concluído por" é quem clicou em concluir, que pode não ser o responsável.
"""
import csv
import datetime as dt
import io

SEM_RESP = "(sem responsável)"
DIAS_PREVISTA = (7, 15, 30, 60, 90)
DIAS_PADRAO = 30
MAX_PERIODO_DIAS = 3660


class ErroCarga(ValueError):
    pass


def _data(txt, campo):
    try:
        return dt.date.fromisoformat(str(txt or "")[:10])
    except ValueError:
        raise ErroCarga(f"{campo} inválida (use AAAA-MM-DD).") from None


def dia_local(z):
    """Data local (AAAA-MM-DD) de um instante gravado em UTC ('2026-12-22T15:04:05Z'). Vazio se não for data válida."""
    try:
        t = dt.datetime.strptime(str(z or "")[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return ""
    return t.astimezone().date().isoformat()


def _usuarios(b):
    """{id: (nome, ativo)} de todos os usuários (a tabela pode não existir em testes isolados)."""
    if not b.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='usuarios'").fetchone():
        return {}
    return {u["id"]: (u["nome"], bool(u["ativo"])) for u in b._linhas("SELECT id, nome, ativo FROM usuarios ORDER BY nome COLLATE NOCASE")}


def _pessoas(todos, ids, incluir_sem):
    """Linhas-base: usuários ATIVOS (filtrados por `ids`, se houver) e, para quem pode ver tudo, '(sem responsável)'.
    Quem foi inativado só aparece se tiver dados no período (ver `_linha`)."""
    linhas = {}
    for uid, (nome, ativo) in todos.items():
        if ativo and (ids is None or uid in ids):
            linhas[uid] = {"id": uid, "nome": nome}
    if incluir_sem:
        linhas[None] = {"id": None, "nome": SEM_RESP}
    return linhas


def _linha(linhas, nova, todos, r, ids, incluir_sem):
    """Linha da pessoa `r`; cria a de um usuário inativado quando houver dados dele e o consultante puder ver tudo."""
    if r in linhas:
        return linhas[r]
    if r is None or ids is not None or not incluir_sem:
        return None
    linhas[r] = nova({"id": r, "nome": (todos[r][0] + " (inativo)") if r in todos else "(usuário removido)"})
    return linhas[r]


def _tipos(b):
    return [r["nome"] for r in b._linhas("SELECT nome FROM tipos_evento ORDER BY ordem, id")]


# ---------------------------------------------------------------- 1. agenda prevista
def prevista(b, hoje, dias=DIAS_PADRAO, ids=None, incluir_sem=True):
    """Compromissos EM ABERTO por responsável: atrasados e, a partir de hoje, semana a semana até hoje+dias-1.
    ids: None = todos; lista = só esses usuários. incluir_sem: mostra '(sem responsável)'."""
    if dias not in DIAS_PREVISTA:
        raise ErroCarga("Período inválido.")
    fim = hoje + dt.timedelta(days=dias - 1)
    n = -(-dias // 7)
    semanas = []
    for i in range(n):
        ini = hoje + dt.timedelta(days=7 * i)
        semanas.append({"de": ini.isoformat(), "ate": min(ini + dt.timedelta(days=6), fim).isoformat()})
    todos = _usuarios(b)

    def nova(p):
        return dict(id=p["id"], nome=p["nome"], atrasados=0, semanas=[0] * n, total=0, por_tipo={})

    linhas = {k: nova(p) for k, p in _pessoas(todos, ids, incluir_sem).items()}
    total = nova({"id": None, "nome": "Total"})
    for e in b._linhas("SELECT e.data, e.responsavel_id AS r, t.nome AS tipo FROM eventos e JOIN tipos_evento t ON t.id=e.tipo_id "
                       "WHERE e.situacao='aberto' AND e.data<=?", (fim.isoformat(),)):
        lin = _linha(linhas, nova, todos, e["r"], ids, incluir_sem)
        if lin is None:   # fora do que o consultante pode ver
            continue
        for alvo in (lin, total):
            if e["data"] < hoje.isoformat():
                alvo["atrasados"] += 1
            else:
                i = (dt.date.fromisoformat(e["data"]) - hoje).days // 7
                alvo["semanas"][i] += 1
                alvo["total"] += 1
                alvo["por_tipo"][e["tipo"]] = alvo["por_tipo"].get(e["tipo"], 0) + 1
    lista = sorted(linhas.values(), key=lambda x: (x["id"] is None, -(x["atrasados"] * 1000 + x["total"]), x["nome"].lower()))
    return {"de": hoje.isoformat(), "ate": fim.isoformat(), "dias": dias, "semanas": semanas, "tipos": _tipos(b),
            "linhas": lista, "total": total}


# ---------------------------------------------------------------- 2. relatório do passado
def passado(b, de, ate, hoje, ids=None, incluir_sem=True):
    """Resumo por pessoa do que aconteceu no período [de, ate] (datas). Os compromissos entram pela DATA DO COMPROMISSO."""
    if de > ate:
        raise ErroCarga("A data inicial é depois da final.")
    if (ate - de).days > MAX_PERIODO_DIAS:
        raise ErroCarga("Período grande demais (máximo de 10 anos).")
    de_s, ate_s, hoje_s = de.isoformat(), ate.isoformat(), hoje.isoformat()
    todos = _usuarios(b)

    def nova(p):
        return dict(id=p["id"], nome=p["nome"], atribuidos=0, concluidos_prazo=0, concluidos_atraso=0, media_atraso=None,
                    abertos_vencidos=0, abertos_a_vencer=0, cancelados=0, venceram=0, pct_no_prazo=None, por_tipo={},
                    concluidos_por_ele=0, criados_por_ele=0, pub_tratadas=0, pub_analise=0, anotacoes=0, processos=0, _atrasos=[])

    linhas = {k: nova(p) for k, p in _pessoas(todos, ids, incluir_sem).items()}
    total = nova({"id": None, "nome": "Total"})

    def alvos(r):
        lin = _linha(linhas, nova, todos, r, ids, incluir_sem)
        return (lin, total) if lin is not None else ()

    for e in b._linhas("SELECT e.data, e.situacao, e.responsavel_id AS r, e.concluido_em, t.nome AS tipo FROM eventos e "
                       "JOIN tipos_evento t ON t.id=e.tipo_id WHERE e.data>=? AND e.data<=?", (de_s, ate_s)):
        for a in alvos(e["r"]):
            if e["situacao"] == "cancelado":
                a["cancelados"] += 1
                continue
            a["atribuidos"] += 1
            a["por_tipo"][e["tipo"]] = a["por_tipo"].get(e["tipo"], 0) + 1
            if e["situacao"] == "concluido":
                d = dia_local(e["concluido_em"]) or e["data"]
                if d <= e["data"]:
                    a["concluidos_prazo"] += 1
                else:
                    a["concluidos_atraso"] += 1
                    a["_atrasos"].append((dt.date.fromisoformat(d) - dt.date.fromisoformat(e["data"])).days)
            elif e["data"] < hoje_s:
                a["abertos_vencidos"] += 1
            else:
                a["abertos_a_vencer"] += 1

    def pessoa_de(nome):
        """Linha de quem tem este nome (os registros de autoria guardam o nome, não o número)."""
        uid = next((k for k, (n, _a) in todos.items() if n == nome), None)
        return _linha(linhas, nova, todos, uid, ids, incluir_sem) if uid is not None else None

    # o que cada pessoa FEZ no período, independentemente de quem é o responsável do compromisso
    for e in b._linhas("SELECT concluido_por, concluido_em, criado_por, criado_em FROM eventos "
                       "WHERE (concluido_em<>'' AND concluido_em>=?) OR criado_em>=?", ((de - dt.timedelta(days=1)).isoformat(), (de - dt.timedelta(days=1)).isoformat())):
        if e["concluido_por"] and de_s <= dia_local(e["concluido_em"]) <= ate_s:
            lin = pessoa_de(e["concluido_por"])
            if lin is not None:
                lin["concluidos_por_ele"] += 1
        if e["criado_por"] and de_s <= dia_local(e["criado_em"]) <= ate_s:
            lin = pessoa_de(e["criado_por"])
            if lin is not None:
                lin["criados_por_ele"] += 1
    for r in b._linhas("SELECT situacao, situacao_por AS por, situacao_em AS em, processo_id, grupo FROM publicacoes "
                       "WHERE situacao IN ('tratada','analise') AND situacao_por<>'' AND situacao_em>=? GROUP BY processo_id, grupo, situacao",
                       ((de - dt.timedelta(days=1)).isoformat(),)):
        lin = pessoa_de(r["por"])
        if lin is not None and de_s <= dia_local(r["em"]) <= ate_s:
            lin["pub_tratadas" if r["situacao"] == "tratada" else "pub_analise"] += 1
    for r in b._linhas("SELECT criado_por AS por, criado_em AS em FROM anotacoes WHERE criado_em>=?", ((de - dt.timedelta(days=1)).isoformat(),)):
        lin = pessoa_de(r["por"])
        if lin is not None and de_s <= dia_local(r["em"]) <= ate_s:
            lin["anotacoes"] += 1
    for r in b._linhas("SELECT responsavel_id AS r, COUNT(*) AS n FROM processos WHERE ativo=1 GROUP BY responsavel_id"):
        lin = linhas.get(r["r"])
        if lin is not None:
            lin["processos"] = r["n"]

    for a in list(linhas.values()) + [total]:
        if a is total:   # os compromissos já foram somados no total; o que vem de outras tabelas soma-se aqui
            for campo in ("concluidos_por_ele", "criados_por_ele", "pub_tratadas", "pub_analise", "anotacoes", "processos"):
                a[campo] = sum(x[campo] for x in linhas.values())
        a["venceram"] = a["concluidos_prazo"] + a["concluidos_atraso"] + a["abertos_vencidos"]
        a["pct_no_prazo"] = round(100 * a["concluidos_prazo"] / a["venceram"]) if a["venceram"] else None
        a["media_atraso"] = round(sum(a["_atrasos"]) / len(a["_atrasos"]), 1) if a["_atrasos"] else None
        del a["_atrasos"]
    lista = sorted(linhas.values(), key=lambda x: (x["id"] is None, -x["atribuidos"], x["nome"].lower()))
    return {"de": de_s, "ate": ate_s, "tipos": _tipos(b), "linhas": lista, "total": total}


# ---------------------------------------------------------------- exportação
def _bom_csv(linhas):
    """CSV com separador ';' e BOM (o Excel em português abre direto, com acentos)."""
    saida = io.StringIO()
    w = csv.writer(saida, delimiter=";", lineterminator="\r\n")
    for l in linhas:
        w.writerow(l)
    return ("\ufeff" + saida.getvalue()).encode("utf-8")


def _br(d):
    return f"{d[8:10]}/{d[5:7]}/{d[0:4]}"


def csv_prevista(r):
    cab = ["Responsável", "Atrasados"] + [f"{_br(s['de'])} a {_br(s['ate'])}" for s in r["semanas"]] + ["Total no período"] + r["tipos"]
    corpo = [[x["nome"], x["atrasados"], *x["semanas"], x["total"], *[x["por_tipo"].get(t, 0) for t in r["tipos"]]] for x in r["linhas"] + [r["total"]]]
    return _bom_csv([[f"Agenda prevista (compromissos em aberto) de {_br(r['de'])} a {_br(r['ate'])}"], cab, *corpo])


def csv_passado(r):
    cab = ["Responsável", "Compromissos no período", "Concluídos no prazo", "Concluídos com atraso", "Atraso médio (dias)", "Em aberto e vencidos",
           "Em aberto a vencer", "Cancelados", "% no prazo (dos que venceram)", "Concluídos por ele", "Criados por ele",
           "Publicações tratadas", "Publicações em análise", "Anotações", "Processos sob responsabilidade (hoje)"] + r["tipos"]
    corpo = [[x["nome"], x["atribuidos"], x["concluidos_prazo"], x["concluidos_atraso"],
              "" if x["media_atraso"] is None else str(x["media_atraso"]).replace(".", ","), x["abertos_vencidos"], x["abertos_a_vencer"],
              x["cancelados"], "" if x["pct_no_prazo"] is None else x["pct_no_prazo"], x["concluidos_por_ele"], x["criados_por_ele"],
              x["pub_tratadas"], x["pub_analise"], x["anotacoes"], x["processos"], *[x["por_tipo"].get(t, 0) for t in r["tipos"]]]
             for x in r["linhas"] + [r["total"]]]
    return _bom_csv([[f"Relatório de carga de {_br(r['de'])} a {_br(r['ate'])} (compromissos pela data do compromisso; atribuídos ao responsável atual)"],
                     cab, *corpo])
