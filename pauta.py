"""Pauta de audiências, sessões, perícias e outras diligências externas (v0.8.10): só os compromissos de tipos marcados como
"exige presença" (Configuração dos tipos de evento), por período, em ordem de data e hora, com modalidade, local/link e aviso de
conflito de horário da mesma pessoa. Respeita a visibilidade da agenda (usuário comum só vê o que enxerga na agenda)."""
import datetime as dt

import agenda
from agenda import ErroAgenda

DIAS = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
MODAL = {"": "", "presencial": "presencial", "virtual": "virtual", "hibrida": "híbrida"}
CONFLITO_MIN = 60   # o programa não guarda a duração; considera-se 1 hora para detectar sobreposição
COLUNAS = [
    {"chave": "data", "t": "Data", "tipo": "data", "w": 12}, {"chave": "dia", "t": "Dia", "tipo": "s", "w": 10},
    {"chave": "hora", "t": "Hora", "tipo": "s", "w": 8}, {"chave": "tipo", "t": "Tipo", "tipo": "s", "w": 18},
    {"chave": "titulo", "t": "Compromisso", "tipo": "s", "w": 34}, {"chave": "modalidade", "t": "Modalidade", "tipo": "s", "w": 13},
    {"chave": "local", "t": "Local / link", "tipo": "s", "w": 34}, {"chave": "processo", "t": "Processo", "tipo": "s", "w": 27},
    {"chave": "cliente", "t": "Cliente", "tipo": "s", "w": 24}, {"chave": "vara", "t": "Vara / foro", "tipo": "s", "w": 28},
    {"chave": "quem", "t": "Quem comparece", "tipo": "s", "w": 18}, {"chave": "aviso", "t": "Aviso", "tipo": "s", "w": 34},
]


def _data(v, rot, padrao):
    s = str(v or "").strip() or padrao
    try:
        return dt.date.fromisoformat(s).isoformat()
    except ValueError:
        raise ErroAgenda(f"{rot}: data inválida.")


def validar(cfg):
    cfg = cfg or {}
    hoje = dt.date.today()
    de = _data(cfg.get("de"), "De", hoje.isoformat())
    ate = _data(cfg.get("ate"), "Até", (hoje + dt.timedelta(days=30)).isoformat())
    if ate < de:
        raise ErroAgenda("A data final é anterior à inicial.")
    if (dt.date.fromisoformat(ate) - dt.date.fromisoformat(de)).days > 800:
        raise ErroAgenda("Período muito longo (máximo de cerca de 2 anos).")
    tipos = cfg.get("tipos") or []
    if not isinstance(tipos, list) or len(tipos) > 50:
        raise ErroAgenda("Lista de tipos inválida.")
    try:
        tipos = sorted({int(t) for t in tipos})
    except (TypeError, ValueError):
        raise ErroAgenda("Tipo inválido.")
    return {"de": de, "ate": ate, "tipos": tipos, "so_com_hora": bool(cfg.get("so_com_hora", True)),
            "incluir_concluidos": bool(cfg.get("incluir_concluidos", False))}


def _hm(h):
    return int(h[:2]) * 60 + int(h[3:5])


def montar(b, cfg, procs, somente=None):
    """procs: {id: processo enriquecido}. Devolve {colunas, linhas, total, sem_hora, filtros_txt, config}."""
    c = validar(cfg)
    onde, args = ["e.data>=?", "e.data<=?", "e.situacao<>'cancelado'"], [c["de"], c["ate"]]
    if not c["incluir_concluidos"]:
        onde.append("e.situacao='aberto'")
    if c["tipos"]:
        onde.append("e.tipo_id IN (%s)" % ",".join("?" * len(c["tipos"])))
        args += c["tipos"]
    else:
        onde.append("t.exige_presenca=1")
    if somente is not None:
        t, a = agenda.vis_sql(somente)
        onde.append(t)
        args += a
    sql = (agenda._SEL.format(resp=agenda._nome_resp(b)) + "WHERE " + " AND ".join(onde) + " ORDER BY e.data, e.hora='', e.hora, e.id LIMIT 3000")
    evs = b._linhas(sql, tuple(args))
    sem_hora = sum(1 for e in evs if not e["hora"])
    if c["so_com_hora"]:
        evs = [e for e in evs if e["hora"]]
    avisos = {e["id"]: [] for e in evs}
    por = {}
    for e in evs:
        if e["hora"] and e["responsavel_id"]:
            por.setdefault((e["responsavel_id"], e["data"]), []).append(e)
    for lst in por.values():
        for i, x in enumerate(lst):
            for y in lst[i + 1:]:
                if abs(_hm(x["hora"]) - _hm(y["hora"])) < CONFLITO_MIN:
                    avisos[x["id"]].append(f"conflito de horário com «{y['titulo']}» ({y['hora']})")
                    avisos[y["id"]].append(f"conflito de horário com «{x['titulo']}» ({x['hora']})")
    for e in evs:
        if not e["hora"]:
            avisos[e["id"]].append("sem hora marcada")
        if e["modalidade"] in ("virtual", "hibrida") and not e["local"]:
            avisos[e["id"]].append("falta o link")
        if e["modalidade"] == "presencial" and not e["local"]:
            avisos[e["id"]].append("falta o local")
    linhas = []
    for e in evs:
        p = procs.get(e["processo_id"]) or {}
        d = dt.date.fromisoformat(e["data"])
        cli = p.get("cliente") or ""
        linhas.append([e["data"], DIAS[d.weekday()], e["hora"], e["tipo_nome"], e["titulo"] + (" (concluído)" if e["situacao"] == "concluido" else ""),
                       MODAL.get(e["modalidade"], ""), e["local"], p.get("numero") or "", cli, p.get("vara_exib") or p.get("comarca_exib") or "",
                       e["responsavel_nome"] or "", "; ".join(avisos[e["id"]])])
    txt = f"de {c['de'][8:]}/{c['de'][5:7]}/{c['de'][:4]} a {c['ate'][8:]}/{c['ate'][5:7]}/{c['ate'][:4]}"
    txt += "; só os com hora marcada" if c["so_com_hora"] else "; inclui os sem hora"
    txt += "; inclui concluídos" if c["incluir_concluidos"] else "; só em aberto"
    return {"colunas": COLUNAS, "linhas": linhas, "total": len(linhas), "sem_hora": sem_hora, "filtros_txt": txt, "config": c,
            "conflitos": sum(1 for v in avisos.values() if any(x.startswith("conflito") for x in v))}
