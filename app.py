"""Monitor de Processos (DataJud/CNJ + DJEN) — servidor + agendador, com usuários (v0.4).

Uso:  python app.py
Abre o painel em http://127.0.0.1:8765. Todo acesso exige login (perfis: admin e usuário).
"""
import calendar
import json
import logging
import logging.handlers
import os
import base64
import binascii
import datetime as dt
import re
import secrets
import socket
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import auth
import agenda
import carga
import gestao
import historico
import janela
import lembretes
import partes
import risco
import pedidos
import lixeira
import mensagens
import pauta
import relatorios
import foros
import estatisticas
import xlsx
import vinculos
import prazos
import backup
import migracao
import saude
import datajud
import db
import dje
import importacao
import mailer
from config import Config
from db import Banco
from monitor import Monitor

BASE_DIR = Path(__file__).resolve().parent


def _instalado():
    """True se o programa roda no layout do instalador: <raiz>\\app\\app.py com MonitorProcessos.exe na <raiz>."""
    return BASE_DIR.name.lower() == "app" and (BASE_DIR.parent / "MonitorProcessos.exe").exists()


def resolver_pasta_dados():
    """Onde ficam o banco, a configuração e o log. Prioridade: variável MONITOR_DADOS > arquivo local.json
    ({"pasta_dados": "C:\\Users\\...\\Dropbox\\Monitor"}) > pasta 'dados' ao lado do programa.
    Instalado pelo instalador: o local.json fica na raiz da instalação (não é apagado nas atualizações) e a pasta
    de dados padrão é <raiz>\\dados, fora da pasta 'app' que as atualizações substituem."""
    env = os.environ.get("MONITOR_DADOS")
    if env:
        return Path(env).expanduser()
    pastas = [BASE_DIR] + ([BASE_DIR.parent] if _instalado() else [])
    for pasta in pastas:
        try:
            cfg = json.loads((pasta / "local.json").read_text(encoding="utf-8"))
            if str(cfg.get("pasta_dados") or "").strip():
                return Path(str(cfg["pasta_dados"]).strip()).expanduser()
        except (OSError, ValueError):
            pass
    return (BASE_DIR.parent if _instalado() else BASE_DIR) / "dados"


DADOS = resolver_pasta_dados()
DOCS = {"manual": "MANUAL.md", "termos": "TERMOS_DE_USO.md", "privacidade": "PRIVACIDADE.md"}
HOSTS_LOCAIS = ("127.0.0.1", "localhost")
COOKIE = "sessao"

CTX = SimpleNamespace(banco=None, config=None, monitor=None, auth=None, sobre={}, rede=False, proxy=False,
                      codigo_setup="", trava=None, inicio=time.time(), avisador=saude.Avisador())
LOCAIS = ("127.0.0.1", "::1", "::ffff:127.0.0.1")


def ip_local():
    """Endereço do computador na rede local (não envia nenhum pacote)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


def carregar_sobre():
    try:
        return json.loads((BASE_DIR / "sobre.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


# ---------------------------------------------------------------- rotas
def r_index(h):
    h.enviar((BASE_DIR / "static" / "index.html").read_bytes(), "text/html; charset=utf-8")


def r_doc(h, nome):
    arq = DOCS.get(nome)
    if not arq or not (BASE_DIR / arq).exists():
        return h.json({"erro": "documento não encontrado"}, 404)
    h.enviar((BASE_DIR / arq).read_bytes(), "text/plain; charset=utf-8")


def r_sobre(h):
    h.json(CTX.sobre)


def _somente(h):
    """v0.8.9: None para o administrador (vê toda a agenda); para os demais, o id do usuário (só as tarefas dele)."""
    return None if h.usuario["perfil"] == "admin" else int(h.usuario["id"])


def r_status(h):
    m = CTX.monitor
    intervalo = CTX.config.dados["intervalo_horas"]
    proximo = (m.ultimo_ciclo + intervalo * 3600) if (m.ultimo_ciclo and intervalo) else None
    ativos = CTX.banco.ativos(so_monitorados=True)
    pausado = m.pausado_ate if m.pausado_ate > time.time() else None
    h.json({"rodando": m.rodando, "progresso": m.progresso, "resumo": m.resumo, "fila": len(m.fila),
            "pendentes": sum(1 for p in ativos if p["status"] in ("pendente", "erro")),
            "monitorados": len(ativos), "avisos": CTX.banco.total_avisos(),
            "pub_novas": CTX.banco.total_pub_novas(), "varredura": m.resumo_varredura(),
            "oab_novas": sum(o["pub_novas"] for o in CTX.banco.oabs()),
            "oab_resumo": m.resumo_oab,
            "pausado_ate": pausado,
            "dje_pausado_ate": m.dje_pausado_ate if m.dje_pausado_ate > time.time() else None,
            "dje_ativo": CTX.config.dados.get("dje_ativo", True),
            "ultimo_ciclo": m.ultimo_ciclo, "proximo_ciclo": proximo,
            "agenda": agenda.contagem(CTX.banco, somente=_somente(h)),
            "penhora": risco.contagem(CTX.banco, CTX.config.dados.get("prazos")),
            "ultima_consulta": CTX.banco.ultima_consulta_geral(), "intervalo_horas": intervalo})


def r_dashboard(h):
    """v0.6.3: números da página inicial (um só pedido)."""
    q = parse_qs(urlparse(h.path).query)
    dias = int((q.get("dias") or ["14"])[0]) if (q.get("dias") or ["14"])[0].isdigit() else 14
    if dias not in (7, 14, 30, 60, 90):
        dias = 14
    resp = (q.get("resp") or [""])[0]
    if resp != "sem" and not resp.isdigit():
        resp = ""
    if _somente(h) is not None:
        resp = str(_somente(h))   # v0.8.9: o usuário comum só enxerga as próprias tarefas
    cliente = (q.get("cliente") or [""])[0].strip()[:120]
    d = CTX.banco.dashboard(dias=dias, resp=resp or None, cliente=cliente or None)
    d["agenda"] = agenda.resumo(CTX.banco, resp=resp or None, cliente=cliente or None)
    d["penhora"] = risco.resumo(CTX.banco, CTX.config.dados.get("prazos"))
    d["filtros_novas"] = sum(o["pub_novas"] for o in CTX.banco.oabs())
    d["filtros_ativos"] = len(CTX.banco.oabs_ativas())
    d["varredura"] = CTX.monitor.resumo_varredura()
    d["dje_ativo"] = CTX.config.dados.get("dje_ativo", True)
    d["rodando"] = CTX.monitor.rodando
    d["progresso"] = CTX.monitor.progresso
    h.json(d)


def r_estatisticas(h):
    q = parse_qs(urlparse(h.path).query)
    sit = (q.get("situacao") or ["ativos"])[0]
    m = (q.get("meses") or ["12"])[0]
    h.json(estatisticas.calcular(CTX.banco, sit if sit in ("ativos", "arquivados", "todos") else "ativos", int(m) if m.isdigit() else 12))


def r_gestao(h):
    """v0.8: painel de gestão (só leitura; só administrador)."""
    q = parse_qs(urlparse(h.path).query)
    v = (q.get("parados") or [""])[0]
    h.json(gestao.painel(CTX.banco, CTX.config.dados.get("prazos"), parados_dias=int(v) if v.isdigit() else gestao.PARADOS_PADRAO))


# ---------------------------------------------------------------- agenda (v0.7.0)
def _erro_agenda(h, e):
    return h.json({"erro": str(e)}, 409 if isinstance(e, agenda.ConflitoVersao) else 400)


def _lista(q, nome):
    return [x for x in (q.get(nome) or [""])[0].split(",") if x.strip()]


def _filtros_eventos(h):
    q = parse_qs(urlparse(h.path).query)
    g = lambda k: (q.get(k) or [""])[0].strip()  # noqa: E731
    return dict(de=g("de") or None, ate=g("ate") or None, processo=int(g("processo")) if g("processo").isdigit() else None,
                tipos=[int(x) for x in _lista(q, "tipo") if x.isdigit()],
                resps=[x if x == "sem" else int(x) for x in _lista(q, "resp") if x == "sem" or x.isdigit()],
                situacao=g("situacao") if g("situacao") in agenda.FILTRO_SIT else "ativos", q=g("q"))


def r_tipos_evento(h):
    h.json(agenda.tipos(CTX.banco))


def r_tipo_evento_add(h):
    c = h.corpo()
    try:
        tid = agenda.criar_tipo(CTX.banco, c.get("nome"), c.get("cor"), bool(c.get("exige_presenca")))
    except agenda.ErroAgenda as e:
        return _erro_agenda(h, e)
    h.auditar("tipo_evento_criado", f"#{tid} {c.get('nome')}")
    h.json({"ok": True, "id": tid})


def r_tipo_evento_edit(h, tid):
    try:
        agenda.editar_tipo(CTX.banco, int(tid), h.corpo())
    except agenda.ErroAgenda as e:
        return _erro_agenda(h, e)
    h.auditar("tipo_evento_alterado", f"#{tid}")
    h.json({"ok": True})


def r_tipo_evento_del(h, tid):
    try:
        agenda.excluir_tipo(CTX.banco, int(tid))
    except agenda.ErroAgenda as e:
        return _erro_agenda(h, e)
    h.auditar("tipo_evento_excluido", f"#{tid}")
    h.json({"ok": True})


def r_eventos(h):
    try:
        h.json(agenda.listar(CTX.banco, somente=_somente(h), **_filtros_eventos(h)))
    except agenda.ErroAgenda as e:
        _erro_agenda(h, e)


def r_eventos_ics(h):
    try:
        evs = agenda.listar(CTX.banco, somente=_somente(h), **_filtros_eventos(h))
    except agenda.ErroAgenda as e:
        return _erro_agenda(h, e)
    h.enviar(agenda.ics(evs), "text/calendar; charset=utf-8")


def r_evento_get(h, eid):
    e = agenda.obter(CTX.banco, int(eid), somente=_somente(h))
    if e:
        e["pode_mexer"] = _pode_mexer(h, e)
        e["pode_excluir"] = e["pode_mexer"]
    h.json(e) if e else h.json({"erro": "Evento não encontrado."}, 404)


# ---------------------------------------------------------------- risco de penhora (v0.6.5)
def r_penhora(h):
    q = parse_qs(urlparse(h.path).query)
    pos = (q.get("posicao") or [""])[0]
    itens = risco.listar(CTX.banco, CTX.config.dados.get("prazos"), pos if pos in ("executado", "exequente") else None, q=(q.get("q") or [""])[0])
    h.json({"itens": itens, "resumo": risco.resumo(CTX.banco, CTX.config.dados.get("prazos")), "aviso": risco.AVISO})


def r_penhora_proc(h, pid):
    """Avaliação de um processo qualquer (marcado ou não); ?posicao=executado|exequente simula a posição sem gravar."""
    p = CTX.banco.obter(int(pid))
    if not p:
        return h.json({"erro": "Processo não encontrado."}, 404)
    pos = (parse_qs(urlparse(h.path).query).get("posicao") or [""])[0]
    if pos in ("executado", "exequente"):
        p["posicao"] = pos
    cfg = CTX.config.dados.get("prazos") or {}
    h.json(risco.avaliar(CTX.banco, p, prazos.calendario_de(cfg)))


def r_posicao(h, pid):
    pos = str(h.corpo().get("posicao") or "").strip()
    try:
        risco.definir_posicao(CTX.banco, int(pid), pos)
    except ValueError as e:
        return h.json({"erro": str(e)}, 400)
    h.auditar("posicao_processo", f"processo {pid}: {pos or 'removido da análise de penhora'}")
    h.json({"ok": True})


def r_penhora_lote(h):
    c = h.corpo()
    try:
        r = risco.definir_lote(CTX.banco, c.get("ids"), c.get("numeros"), str(c.get("posicao") or "").strip(),
                               c.get("restaurar") if isinstance(c.get("restaurar"), dict) else None)
    except (ValueError, TypeError) as e:
        return h.json({"erro": str(e)}, 400)
    h.auditar("posicao_lote", f"{r['alterados']} processo(s)" + (" (desfazer)" if isinstance(c.get("restaurar"), dict) else f": {c.get('posicao') or 'removidos da análise'}"))
    h.json(r)


def r_penhora_sugestoes(h):
    h.json(risco.sugerir(CTX.banco))


def r_penhora_avisar(h):
    r = risco.avisar(CTX.banco, CTX.config.dados, intervalo=0)
    h.auditar("risco_penhora_aviso_manual", f"{r['enviados']} e-mail(s)")
    h.json(r)


def r_agenda_enviar(h):
    """Administrador: envia agora o resumo da agenda (teste do e-mail e dos lembretes devidos)."""
    r = lembretes.enviar_resumos(CTX.banco, CTX.config.dados, forcar=True)
    h.auditar("agenda_resumo_manual", f"{r['enviados']} e-mail(s)")
    h.json(r)


def r_evento_add(h):
    c = h.corpo()
    if _somente(h) is not None:
        outro = c.get("responsavel_id")
        if outro not in (None, "", 0, "0", _somente(h), str(_somente(h))):
            return h.json({"erro": "Só o administrador passa tarefa para outra pessoa."}, 403)
        c["responsavel_id"] = _somente(h)   # a tarefa criada por um usuário comum é dele
    try:
        eid = agenda.criar(CTX.banco, c, h.usuario["nome"], CTX.auth)
    except agenda.ErroAgenda as e:
        return _erro_agenda(h, e)
    h.auditar("evento_criado", f"#{eid} {str(c.get('titulo'))[:60]} em {c.get('data')}")
    h.json({"ok": True, "id": eid})


def _pode_mexer(h, e):
    """v0.8.9.1: editar/concluir/reabrir/cancelar: administrador, o responsável ou quem criou. Quem só recebeu a tarefa como 'visível' apenas lê."""
    return h.usuario["perfil"] == "admin" or e.get("responsavel_id") == h.usuario["id"] or e.get("criado_por") == h.usuario["nome"]


def _checar_mexer(h, eid):
    """None se pode; senão a resposta de erro já enviada."""
    e = agenda.obter(CTX.banco, int(eid), somente=_somente(h))
    if not e:
        h.json({"erro": "Evento não encontrado."}, 404)
        return e
    if not _pode_mexer(h, e):
        h.json({"erro": "Esta tarefa foi compartilhada com você só para consulta. Quem pode alterá-la é o responsável, quem a criou ou o administrador."}, 403)
        return False
    return None


def r_evento_edit(h, eid):
    c = h.corpo()
    if _somente(h) is not None:
        if _checar_mexer(h, eid) is not None:
            return
        if "responsavel_id" in c:
            if c["responsavel_id"] not in (_somente(h), str(_somente(h))):
                return h.json({"erro": "Só o administrador passa tarefa para outra pessoa."}, 403)
    try:
        v = agenda.editar(CTX.banco, int(eid), c, h.usuario["nome"], CTX.auth)
    except agenda.ErroAgenda as e:
        return _erro_agenda(h, e)
    h.auditar("evento_alterado", f"#{eid}")
    h.json({"ok": True, "versao": v})


def r_evento_situacao(h, eid):
    c = h.corpo()
    if _somente(h) is not None and _checar_mexer(h, eid) is not None:
        return
    try:
        agenda.mudar_situacao(CTX.banco, int(eid), c.get("situacao"), h.usuario["nome"], c.get("obs"))
    except agenda.ErroAgenda as e:
        return _erro_agenda(h, e)
    h.auditar("evento_situacao", f"#{eid} -> {c.get('situacao')}")
    h.json({"ok": True})


def r_evento_del(h, eid):
    """Exclusão definitiva: só o administrador ou quem criou o evento. Para só tirar da agenda, use 'cancelar'."""
    e = agenda.obter(CTX.banco, int(eid), somente=_somente(h))
    if not e:
        return h.json({"erro": "Evento não encontrado."}, 404)
    if h.usuario["perfil"] != "admin" and e["criado_por"] != h.usuario["nome"] and e.get("responsavel_id") != h.usuario["id"]:
        return h.json({"erro": "Só o administrador, o responsável ou quem criou o evento pode excluí-lo. Você pode cancelá-lo."}, 403)
    agenda.excluir(CTX.banco, int(eid), h.usuario["nome"])
    h.auditar("evento_excluido", f"#{eid} {e['titulo'][:60]} ({e['data']}, {e['tipo_nome']})")
    h.json({"ok": True})


def r_calendario_dias(h):
    """Feriados nacionais/cadastrados e recesso no intervalo (para sombrear o calendário). No máximo 400 dias."""
    q = parse_qs(urlparse(h.path).query)
    try:
        de = prazos.data_de_texto((q.get("de") or [""])[0])
        ate = prazos.data_de_texto((q.get("ate") or [""])[0])
    except prazos.ErroPrazo as e:
        return h.json({"erro": str(e)}, 400)
    if ate < de or (ate - de).days > 400:
        return h.json({"erro": "Intervalo inválido."}, 400)
    cfg = CTX.config.dados.get("prazos", {})
    cal = prazos.calendario_de(cfg)
    out, d = [], de
    while d <= ate:
        f, r = cal.feriado(d, todos=True), cal.em_recesso(d)
        if f or r:
            out.append({"dia": d.isoformat(), "feriado": f or "", "recesso": r})
        d += dt.timedelta(days=1)
    h.json(out)


# ---- feriados cadastrados (v0.8.6.3)
def _feriados():
    pz = CTX.config.dados.setdefault("prazos", {})
    return pz.setdefault("feriados", [])


def _tribs_validos(lista):
    ok = {a for a, _ in datajud.lista_tribunais()}
    lista = [str(x).lower() for x in (lista or [])]
    ruim = [x for x in lista if x not in ok]
    if ruim:
        raise prazos.ErroPrazo("Tribunal desconhecido: " + ", ".join(ruim))
    return sorted(set(lista))


def _feriado_de(c):
    nome = str(c.get("nome") or "").strip()
    if not 1 <= len(nome) <= 80:
        raise prazos.ErroPrazo("Informe o nome do feriado (até 80 caracteres).")
    data = prazos.data_de_texto(c.get("data")).isoformat()
    if c.get("abrangencia") == "tribunais":
        tribs = _tribs_validos(c.get("tribunais"))
        if not tribs:
            raise prazos.ErroPrazo("Escolha ao menos um tribunal, ou marque “Nacional”.")
    else:
        tribs = []
    return {"data": data, "nome": nome, "tribunais": tribs}


def _escopo_txt(f):
    return ", ".join(x.upper() for x in f["tribunais"]) if f["tribunais"] else "Nacional"


def r_feriados_get(h):
    pz = CTX.config.dados.setdefault("prazos", {})
    if pz.get("feriados_extras"):  # migra a lista antiga (texto livre) para o cadastro novo, como feriados nacionais
        with CTX.config.lock:
            lista = _feriados()
            for x in pz["feriados_extras"]:
                try:
                    d = prazos.data_de_texto(str(x).split()[0]).isoformat()
                except (prazos.ErroPrazo, IndexError):
                    continue
                nome = " ".join(str(x).split()[1:])[:80] or "feriado cadastrado"
                if not any(f["data"] == d and f["nome"] == nome and not f["tribunais"] for f in lista):
                    lista.append({"id": max([f["id"] for f in lista] + [0]) + 1, "data": d, "nome": nome, "tribunais": []})
            pz["feriados_extras"] = []
        CTX.config.salvar()
    lista = sorted(_feriados(), key=lambda f: (f["data"], f["id"]))
    h.json({"feriados": lista,
            "tribunais": [{"alias": a, "grupo": g} for a, g in datajud.lista_tribunais()]})


def r_feriado_novo(h):
    try:
        f = _feriado_de(h.corpo())
    except prazos.ErroPrazo as e:
        return h.json({"erro": str(e)}, 400)
    with CTX.config.lock:
        lista = _feriados()
        if len(lista) >= 500:
            return h.json({"erro": "Limite de 500 feriados cadastrados."}, 400)
        if any(x["data"] == f["data"] and x["nome"] == f["nome"] and x["tribunais"] == f["tribunais"] for x in lista):
            return h.json({"erro": "Esse feriado já está cadastrado."}, 409)
        f["id"] = max([x["id"] for x in lista] + [0]) + 1
        lista.append(f)
    CTX.config.salvar()
    h.auditar("feriado_incluido", f"{f['data']} {f['nome']} ({_escopo_txt(f)})")
    h.json(f)


def r_feriado_editar(h, fid):
    fid = int(fid)
    try:
        novo = _feriado_de(h.corpo())
    except prazos.ErroPrazo as e:
        return h.json({"erro": str(e)}, 400)
    with CTX.config.lock:
        f = next((x for x in _feriados() if x["id"] == fid), None)
        if not f:
            return h.json({"erro": "Feriado não encontrado."}, 404)
        antes = f"{f['data']} {f['nome']} ({_escopo_txt(f)})"
        f.update(novo)
    CTX.config.salvar()
    h.auditar("feriado_editado", f"{antes} -> {novo['data']} {novo['nome']} ({_escopo_txt(novo)})")
    h.json(f)


def r_feriado_excluir(h, fid):
    fid = int(fid)
    with CTX.config.lock:
        lista = _feriados()
        f = next((x for x in lista if x["id"] == fid), None)
        if not f:
            return h.json({"erro": "Feriado não encontrado."}, 404)
        lista.remove(f)
    CTX.config.salvar()
    h.auditar("feriado_excluido", f"{f['data']} {f['nome']} ({_escopo_txt(f)})")
    h.json({"ok": True})


def r_feriados_moveis(h):
    """Calcula Carnaval, Quarta de Cinzas, Sexta-feira Santa e Corpus Christi a partir de UMA data. Com salvar=true, cadastra."""
    c = h.corpo()
    try:
        m = prazos.moveis_a_partir_de(c.get("tipo"), c.get("data"))
        tribs = _tribs_validos(c.get("tribunais")) if c.get("abrangencia") == "tribunais" else []
        if c.get("abrangencia") == "tribunais" and not tribs:
            raise prazos.ErroPrazo("Escolha ao menos um tribunal, ou marque “Nacional”.")
    except prazos.ErroPrazo as e:
        return h.json({"erro": str(e)}, 400)
    inc = c.get("incluir") or {}
    ano = m["ano"]
    itens = []
    if inc.get("carnaval", True):
        itens += [(m["carnaval_segunda"], f"Carnaval (segunda-feira) {ano}"), (m["carnaval_terca"], f"Carnaval (terça-feira) {ano}")]
    itens.append((m["quarta_cinzas"], f"Quarta-feira de Cinzas {ano} (expediente parcial: não conta prazo)"))
    if inc.get("sexta_santa", True):
        itens.append((m["sexta_santa"], f"Sexta-feira Santa {ano}"))
    if inc.get("corpus", True):
        itens.append((m["corpus"], f"Corpus Christi {ano}"))
    prev = [{"data": d.isoformat(), "nome": n, "tribunais": tribs} for d, n in itens]
    novos = 0
    if c.get("salvar"):
        with CTX.config.lock:
            lista = _feriados()
            for f in prev:
                if any(x["data"] == f["data"] and x["nome"] == f["nome"] and x["tribunais"] == f["tribunais"] for x in lista):
                    f["ja_existia"] = True
                    continue
                f["id"] = max([x["id"] for x in lista] + [0]) + 1
                lista.append({k: f[k] for k in ("id", "data", "nome", "tribunais")})
                novos += 1
        CTX.config.salvar()
        h.auditar("feriados_moveis_incluidos", f"{ano}: {novos} dia(s) ({_escopo_txt({'tribunais': tribs})})")
    h.json({"ano": ano, "pascoa": m["pascoa"].isoformat(), "dias": prev, "incluidos": novos})


def _pid_ok(h, pid):
    p = CTX.banco.obter(int(pid))
    if not p:
        h.json({"erro": "Processo não encontrado."}, 404)
    return p


def _dados_quadro(p):
    """v0.8.2: quadro 'Dados do processo' do Histórico (partes, advogados, vara, comarca, tipo de ação, situação do monitoramento)."""
    d = {k: p.get(k) for k in ("id", "numero", "apelido", "cliente", "pasta", "alias", "classe", "orgao", "vara", "comarca", "tipo_acao",
                               "monitorar", "motivo", "motivo_obs", "posicao", "ultima_consulta", "dje_consulta", "ultima_atualizacao",
                               "status", "dje_status", "criado_em", "responsavel_id", "numero_limpo", "data_ajuizamento", "data_ajuiz_manual", "valor_causa_cent")}
    u = CTX.banco._linhas("SELECT nome FROM usuarios WHERE id=?", (p.get("responsavel_id"),)) if p.get("responsavel_id") else []
    d["responsavel_nome"] = u[0]["nome"] if u else ""
    return partes.enriquecer(CTX.banco, [d])[0]


def r_historico(h, pid):
    """v0.7.1: linha do tempo única do processo (andamentos, publicações, eventos, anotações), paginada."""
    p = _pid_ok(h, pid)
    if not p:
        return
    q = parse_qs(urlparse(h.path).query)
    g = lambda k: (q.get(k) or [""])[0].strip()  # noqa: E731
    fontes = [x for x in _lista(q, "fonte") if x in historico.FONTES]
    try:
        limite = int(g("limite") or 40)
        itens, proximo = historico.linha(CTX.banco, int(pid), fontes or None, g("de"), g("ate"), g("q"), g("antes") or None, limite, somente=_somente(h))
    except (ValueError, agenda.ErroAgenda) as e:
        return h.json({"erro": str(e) if isinstance(e, agenda.ErroAgenda) else "Parâmetro inválido."}, 400)
    out = {"itens": itens, "proximo": proximo}
    if not g("antes"):
        out["processo"] = {k: p.get(k) for k in ("id", "numero", "apelido", "cliente", "pasta", "alias", "status", "ativo", "monitorar", "responsavel_id", "ultima_consulta")}
        out["contagens"] = historico.contagens(CTX.banco, int(pid), somente=_somente(h))
        out["dados"] = _dados_quadro(p)
        out["vinculos"] = vinculos.do_processo(CTX.banco, int(pid))
    h.json(out)


def r_anotacao_add(h, pid):
    if not _pid_ok(h, pid):
        return
    try:
        aid = historico.criar_anotacao(CTX.banco, int(pid), h.corpo().get("texto"), h.usuario["nome"])
    except agenda.ErroAgenda as e:
        return _erro_agenda(h, e)
    h.auditar("anotacao_criada", f"#{aid} no processo {pid}")
    h.json({"ok": True, "id": aid})


def r_anotacao_edit(h, aid):
    c = h.corpo()
    a = historico.obter_anotacao(CTX.banco, int(aid))
    if a and h.usuario["perfil"] != "admin" and a["criado_por"] != h.usuario["nome"]:
        return h.json({"erro": "Só o administrador ou quem escreveu a anotação pode editá-la."}, 403)
    try:
        v = historico.editar_anotacao(CTX.banco, int(aid), c.get("texto"), c.get("versao"), h.usuario["nome"])
    except agenda.ErroAgenda as e:
        return _erro_agenda(h, e)
    h.auditar("anotacao_alterada", f"#{aid}")
    h.json({"ok": True, "versao": v})


def r_anotacao_del(h, aid):
    a = historico.obter_anotacao(CTX.banco, int(aid))
    if not a:
        return h.json({"erro": "Anotação não encontrada."}, 404)
    if h.usuario["perfil"] != "admin" and a["criado_por"] != h.usuario["nome"]:
        return h.json({"erro": "Só o administrador ou quem escreveu a anotação pode excluí-la."}, 403)
    historico.excluir_anotacao(CTX.banco, int(aid))
    h.auditar("anotacao_excluida", f"#{aid} (processo {a['processo_id']})")
    h.json({"ok": True})


def r_publicacoes(h):
    q = parse_qs(urlparse(h.path).query)
    pid = int(q["processo"][0]) if q.get("processo") else None
    sit = (q.get("situacao") or [""])[0]
    h.json(partes.enriquecer_publicacoes(CTX.banco, CTX.banco.publicacoes(pid, so_novas=q.get("novas", ["0"])[0] == "1", situacao=sit or None)))


_PESQ_LOCK = threading.Lock()


def r_dje_pesquisar(h):
    """v0.7.5: pesquisa avulsa no DJEN (OAB, número do processo, nome da parte, texto e período). Não grava nada."""
    c = h.corpo()
    try:
        f = dje.validar_pesquisa(c.get("oab"), c.get("uf"), c.get("numero"), c.get("nome"), c.get("texto"), c.get("tribunal"),
                                 c.get("inicio"), c.get("fim"))
    except dje.ErroPesquisa as e:
        return h.json({"erro": str(e)}, 400)
    if not _PESQ_LOCK.acquire(blocking=False):
        return h.json({"erro": "Outra pesquisa no DJEN está em andamento. Aguarde terminar e tente de novo."}, 409)
    try:
        base = CTX.config.dados.get("dje_base_url") or dje.BASE_URL
        try:
            res = dje.pesquisar(f, base_url=base)
        except dje.ErroAPI as e:
            return h.json({"erro": str(e)}, 502)
    finally:
        _PESQ_LOCK.release()
    cad = {p["numero_limpo"]: p["id"] for p in CTX.banco.listar_basico()}
    for it in res["itens"]:
        it["processo_id"] = cad.get(it["numero"])
        it["numero_fmt"] = dje.formatar_cnj(it["numero"]) if len(it["numero"]) == 20 else it["numero"]
    res["filtros"] = f
    res["processos"] = len({i["numero"] for i in res["itens"]})
    filtros_txt = []
    if f["oab"]:
        filtros_txt.append("OAB=%s/%s" % (f["oab"], f["uf"]))
    for rot, chave in (("processo", "numero"), ("parte", "nome"), ("texto", "texto"), ("tribunal", "tribunal")):
        if f[chave]:
            filtros_txt.append("%s=%s" % (rot, f[chave]))
    h.auditar("dje_pesquisa", "%s: %s | %s a %s | %d resultado(s)" % (h.usuario["nome"], "; ".join(filtros_txt), f["inicio"], f["fim"], len(res["itens"])))
    h.json(res)


def r_diag_dje(h):
    """Diagnóstico (admin): mostra o JSON bruto do DJEN de um processo, para comparar com o que o programa guarda."""
    q = parse_qs(urlparse(h.path).query)
    numero = re.sub(r"\D", "", (q.get("numero") or [""])[0])
    if len(numero) != 20:
        return h.json({"erro": "Informe o número CNJ completo (20 dígitos)."}, 400)
    datas = {}
    for campo in ("inicio", "fim"):
        v = (q.get(campo) or [""])[0].strip()
        if v and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            return h.json({"erro": "Datas no formato AAAA-MM-DD."}, 400)
        datas[campo] = v
    try:
        res = dje.consultar_bruto(numero, datas["inicio"], datas["fim"])
    except dje.ErroAPI as e:
        return h.json({"erro": str(e)}, 502)
    h.auditar("diagnostico_dje", numero)
    h.json(res)


def r_pub_visto(h):
    """Tira as publicações novas de 'nova' (passam a 'em análise'). Não marca nada como tratada."""
    corpo = h.corpo()
    pid = corpo.get("processo_id")
    CTX.banco.marcar_pub_vistas(int(pid) if pid else None, por=h.usuario["nome"])
    h.json({"ok": True})


def r_pub_situacao(h):
    """Situação COMPARTILHADA de uma publicação (vale para todas as cópias do grupo): nova, em análise ou tratada."""
    c = h.corpo()
    try:
        pid, grupo, sit = int(c.get("processo_id")), str(c.get("grupo") or ""), str(c.get("situacao") or "")
    except (TypeError, ValueError):
        return h.json({"erro": "Informe a publicação."}, 400)
    if not grupo or sit not in db.SITUACOES:
        return h.json({"erro": "Situação inválida."}, 400)
    n = CTX.banco.definir_situacao(pid, grupo, sit, h.usuario["nome"])
    if n:
        p = CTX.banco.obter(pid)
        h.auditar("publicacao_situacao", f"{p['numero'] if p else pid}: {sit}")
    h.json({"ok": True, "alteradas": n})


def r_responsavel(h):
    c = h.corpo()
    ids = c.get("ids")
    if not isinstance(ids, list) or not ids or len(ids) > 5000:
        return h.json({"erro": "Informe a lista de processos (até 5000)."}, 400)
    uid = c.get("responsavel_id")
    try:
        uid = int(uid) if uid not in (None, "", 0) else None
        n = CTX.banco.definir_responsavel([int(i) for i in ids], uid)
    except (ValueError, TypeError) as e:
        return h.json({"erro": str(e)}, 400)
    h.auditar("responsavel_definido", f"{n} processo(s) → " + (CTX.auth.obter(uid)["nome"] if uid else "(ninguém)"))
    h.json({"ok": True, "alterados": n})


def r_equipe(h):
    """Nomes dos usuários ativos (para escolher o responsável). Sem e-mail."""
    h.json([{"id": u["id"], "nome": u["nome"]} for u in CTX.auth.listar() if u["ativo"]])


def r_prazo(h):
    """Calcula o prazo em dias úteis a partir da data de disponibilização. Não grava nada."""
    c = h.corpo()
    try:
        cfg = CTX.config.dados.get("prazos", {})
        trib = datajud.alias_do_numero(c.get("numero") or "") or (str(c.get("tribunal") or "").lower() or None)
        cal = prazos.calendario_de(cfg, trib)
        dias = c.get("dias")
        if isinstance(dias, str) and dias.strip().isdigit():
            dias = int(dias.strip())
        res = prazos.calcular(prazos.data_de_texto(c.get("data")), dias, cal)
        res["tribunal"] = trib or ""
        res["memoria"].append(f"Tribunal considerado: {trib.upper()} (feriados nacionais e os cadastrados para ele)." if trib
                              else "Tribunal não identificado: só feriados nacionais foram considerados (feriados cadastrados para tribunais específicos NÃO entraram).")
    except prazos.ErroPrazo as e:
        return h.json({"erro": str(e)}, 400)
    h.json(res)


UFS = {"AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA", "PB", "PE", "PI", "PR",
       "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO"}


def r_oabs(h):
    h.json(CTX.banco.oabs())


def r_oab_add(h):
    c = h.corpo()
    tipo = str(c.get("tipo") or "oab").strip().lower()
    bruto = str(c.get("numero") or "").strip()
    rotulo = str(c.get("rotulo") or "").strip()[:80]
    uf = ""
    if tipo == "oab":
        termo = re.sub(r"[.\s]", "", bruto).upper()
        uf = str(c.get("uf") or "").strip().upper()
        if not re.fullmatch(r"\d{1,7}[A-Z]?", termo):
            return h.json({"erro": "Número da OAB inválido (use só dígitos, com letra final opcional, ex.: 123456)."}, 400)
        if uf not in UFS:
            return h.json({"erro": "UF inválida."}, 400)
    elif tipo == "doc":
        termo = dje.so_digitos(bruto)
        if not (dje.cpf_valido(termo) or dje.cnpj_valido(termo)):
            return h.json({"erro": "CPF/CNPJ inválido (dígitos verificadores não conferem)."}, 400)
    elif tipo == "texto":
        termo = " ".join(bruto.split())
        if not 6 <= len(termo) <= 80:
            return h.json({"erro": "O texto deve ter entre 6 e 80 caracteres."}, 400)
    else:
        return h.json({"erro": "Tipo de filtro inválido."}, 400)
    oid = CTX.banco.adicionar_oab(termo, uf, rotulo, tipo)
    if oid is None:
        return h.json({"erro": "Esse filtro já está cadastrado."}, 409)
    CTX.monitor.solicitar_oab({oid}, forcar=True)
    h.auditar("filtro_criado", dje.descrever_filtro(tipo, termo, uf))
    h.json({"ok": True, "id": oid})


def r_oab_del(h, oid):
    o = CTX.banco.obter_oab(int(oid))
    CTX.banco.remover_oab(int(oid))
    if o:
        h.auditar("filtro_removido", dje.descrever_filtro(o.get("tipo", "oab"), o["numero"], o["uf"]))
    h.json({"ok": True})


def r_oab_consultar(h, oid):
    h.json({"ok": True, "enfileiradas": CTX.monitor.solicitar_oab({int(oid)}, forcar=True)})


def r_oab_pubs(h):
    q = parse_qs(urlparse(h.path).query)
    oid = int(q["oab"][0]) if q.get("oab") else None
    h.json(CTX.banco.oab_publicacoes(oid, so_novas=q.get("novas", ["0"])[0] == "1"))


def r_oab_visto(h):
    oid = h.corpo().get("oab_id")
    CTX.banco.marcar_oab_vistas(int(oid) if oid else None)
    h.json({"ok": True})


def _log_completo():
    """Registro inteiro (arquivos rotacionados, do mais antigo ao mais novo)."""
    partes = []
    for i in range(5, 0, -1):
        a = DADOS / f"monitor.log.{i}"
        if a.exists():
            partes.append(a.read_text(encoding="utf-8", errors="replace"))
    a = DADOS / "monitor.log"
    if a.exists():
        partes.append(a.read_text(encoding="utf-8", errors="replace"))
    return "".join(p if p.endswith("\n") or not p else p + "\n" for p in partes)


def r_log(h):
    """Registro de diagnóstico (não contém chave da API nem senha). ?linhas=N (até 5000) ou ?baixar=1 (arquivo .txt completo)."""
    q = parse_qs(urlparse(h.path).query)
    texto = _log_completo()
    if q.get("baixar", ["0"])[0] == "1":
        nome = "monitor-log-" + dt.datetime.now().strftime("%Y%m%d-%H%M") + ".txt"
        return h.enviar(texto.encode("utf-8"), "text/plain; charset=utf-8",
                        cabecalhos={"Content-Disposition": f'attachment; filename="{nome}"'})
    try:
        n = max(50, min(5000, int(q.get("linhas", ["300"])[0])))
    except ValueError:
        n = 300
    h.enviar("\n".join(texto.splitlines()[-n:]).encode("utf-8"), "text/plain; charset=utf-8")


def r_listar(h):
    h.json(pedidos.marcar(CTX.banco, vinculos.enriquecer(CTX.banco, partes.enriquecer(CTX.banco, CTX.banco.listar()))))


def _quando():
    return dt.datetime.now().strftime("%d/%m/%Y %H:%M")


def _desc_vinculo(v):
    """Texto da auditoria: tipo, os dois números, motivo."""
    if v["tipo"] == "correlato":
        base = f"correlato: {v['a_numero']} e {v['b_numero']}"
    else:
        base = f"{v['tipo']}: {v['a_numero']} é {v['tipo']} de {v['b_numero']} (principal)"
    return base + (f" - motivo: {v['motivo']}" if v.get("motivo") else "")


def r_vinc_sugestoes(h):
    h.json(vinculos.sugerir(CTX.banco))


def r_vinc_sug_aceitar(h):
    c = h.corpo()
    itens = c.get("itens") or []
    if not isinstance(itens, list) or not itens or len(itens) > 100:
        return h.json({"erro": "Envie de 1 a 100 sugestões."}, 400)
    criados, erros = [], []
    for it in itens:
        try:
            v = vinculos.criar(CTX.banco, it.get("a"), it.get("b"), str(it.get("tipo") or ""), it.get("motivo"), h.usuario["nome"], origem="sugestao")
        except agenda.ErroAgenda as e:
            erros.append({"a": it.get("a"), "b": it.get("b"), "erro": str(e)})
            continue
        criados.append(v["id"])
        h.auditar("vinculo_criado", f"{_desc_vinculo(v)} (sugestão aceita) | em {_quando()} por {h.usuario['nome']}")
    h.json({"ok": True, "criados": len(criados), "erros": erros})


def r_vinc_sug_recusar(h):
    itens = h.corpo().get("itens") or []
    if not isinstance(itens, list) or not itens or len(itens) > 200:
        return h.json({"erro": "Envie de 1 a 200 sugestões."}, 400)
    n = vinculos.recusar(CTX.banco, itens, h.usuario["nome"])
    h.auditar("vinculo_sugestao_recusada", f"{n} sugestão(ões) recusada(s) | em {_quando()} por {h.usuario['nome']}")
    h.json({"ok": True, "recusadas": n})


def r_vinc_diagnostico(h):
    texto = vinculos.relatorio_diagnostico(CTX.banco, (CTX.sobre or {}).get("versao", ""))
    nome = "diagnostico-vinculos-" + dt.datetime.now().strftime("%Y%m%d-%H%M") + ".txt"
    h.enviar(texto.encode("utf-8"), "text/plain; charset=utf-8", cabecalhos={"Content-Disposition": f'attachment; filename="{nome}"'})


def r_vinculos_proc(h, pid):
    if not _pid_ok(h, pid):
        return
    h.json({"itens": vinculos.do_processo(CTX.banco, int(pid))})


def r_vinculo_add(h):
    c = h.corpo()
    try:
        v = vinculos.criar(CTX.banco, c.get("a"), c.get("b"), str(c.get("tipo") or ""), c.get("motivo"), h.usuario["nome"])
    except agenda.ErroAgenda as e:
        return h.json({"erro": str(e)}, 400)
    h.auditar("vinculo_criado", f"{_desc_vinculo(v)} | em {_quando()} por {h.usuario['nome']}")
    h.json({"ok": True, "vinculo": v})


def r_vinculo_edit(h, vid):
    c = h.corpo()
    try:
        antes, depois = vinculos.editar(CTX.banco, int(vid), c.get("tipo") or None, c.get("motivo") if "motivo" in c else None,
                                        bool(c.get("inverter")), h.usuario["nome"])
    except agenda.ErroAgenda as e:
        return h.json({"erro": str(e)}, 400)
    h.auditar("vinculo_editado", f"antes: {_desc_vinculo(antes)} | depois: {_desc_vinculo(depois)} | em {_quando()} por {h.usuario['nome']}")
    h.json({"ok": True, "vinculo": depois})


def r_vinculo_del(h, vid):
    try:
        v = vinculos.remover(CTX.banco, int(vid), h.usuario["nome"])
    except agenda.ErroAgenda as e:
        return h.json({"erro": str(e)}, 404)
    h.auditar("vinculo_removido", f"{_desc_vinculo(v)} | em {_quando()} por {h.usuario['nome']}")
    h.json({"ok": True, "id": v["id"]})


def r_vinculo_restaurar(h, vid):
    try:
        v = vinculos.restaurar(CTX.banco, int(vid), h.usuario["nome"])
    except agenda.ErroAgenda as e:
        return h.json({"erro": str(e)}, 400)
    h.auditar("vinculo_restaurado", f"{_desc_vinculo(v)} | em {_quando()} por {h.usuario['nome']}")
    h.json({"ok": True, "vinculo": v})


def r_proc_dados(h, pid):
    """v0.7.4: dados editáveis do processo (partes, advogados, vara, comarca, tipo de ação)."""
    d = partes.obter_dados(CTX.banco, int(pid))
    if not d:
        return h.json({"erro": "Processo não encontrado."}, 404)
    h.json(d)


def r_proc_dados_salvar(h, pid):
    if not _pid_ok(h, pid):
        return
    try:
        v = partes.salvar(CTX.banco, int(pid), h.corpo())
    except agenda.ErroAgenda as e:
        return _erro_agenda(h, e)
    p = CTX.banco.obter(int(pid))
    h.auditar("processo_dados_editados", f"{p['numero']} (por {h.usuario['nome']})")
    h.json({"ok": True, "versao": v})


def r_proc_dados_restaurar(h, pid):
    p = _pid_ok(h, pid)
    if not p:
        return
    try:
        v = partes.restaurar_automatico(CTX.banco, int(pid))
    except agenda.ErroAgenda as e:
        return _erro_agenda(h, e)
    h.auditar("processo_dados_restaurados", p["numero"])
    h.json({"ok": True, "versao": v})


def _disparar(ids=None):
    """Põe na fila (nunca descarta o pedido, mesmo com consulta em andamento)."""
    return CTX.monitor.solicitar(ids, forcar=True)


def _motivo(c):
    """(motivo, observação) vindos da interface; motivo desconhecido vira vazio."""
    m = str(c.get("motivo") or "")
    return (m if m in db.MOTIVOS else ""), str(c.get("motivo_obs") or "").strip()[:120]


def _disparar_novos(ids, monitorar):
    """Processos recém-cadastrados: monitorados são consultados já (DataJud + DJEN); os demais só têm a OAB conferida no DJEN
    (rápido). Lotes grandes esperam a varredura em blocos (evita estourar o limite das APIs)."""
    if not ids or (len(ids) > 20 and CTX.monitor.varredura_ativa()):
        return
    if monitorar:
        _disparar(set(ids))
    else:
        CTX.monitor.solicitar_dje(set(ids))


def r_adicionar(h):
    corpo = h.corpo()
    texto = str(corpo.get("numeros") or "")
    apelido = str(corpo.get("apelido") or "").strip()[:120]
    cliente = str(corpo.get("cliente") or "").strip()[:120]
    pasta = str(corpo.get("pasta") or "").strip()[:60]
    monitorar = bool(corpo.get("monitorar", True))
    motivo, motivo_obs = _motivo(corpo)
    numeros = datajud.RE_CNJ_BUSCA.findall(texto)
    if not numeros:
        return h.json({"erro": "Nenhum número CNJ encontrado no texto."}, 400)
    if len(numeros) > 1:
        apelido = ""  # apelido só faz sentido para um processo
    res = {"adicionados": [], "repetidos": [], "invalidos": [], "na_lixeira": []}
    novos_ids = []
    existentes = {p["numero_limpo"] for p in CTX.banco.listar_basico()}
    forcar = {re.sub(r"\D", "", str(x)) for x in (corpo.get("recadastrar_lixeira") or [])}   # números que o usuário mandou recadastrar do zero
    for n in numeros:
        try:
            info = datajud.interpretar_numero(n)
            alias = datajud.alias_tribunal(info["j"], info["tr"])
        except (datajud.ErroNumero, datajud.TribunalNaoSuportado) as e:
            res["invalidos"].append({"numero": n, "motivo": str(e)})
            continue
        if info["limpo"] not in existentes and info["limpo"] not in forcar:
            lx = lixeira.por_numeros(CTX.banco, [info["limpo"]]).get(info["limpo"])
            if lx:   # v0.8.8: o número está na lixeira; quem decide é o usuário (restaurar ou recadastrar do zero)
                res["na_lixeira"].append({"numero": info["numero"], "limpo": info["limpo"], "lixeira_id": lx["id"],
                                          "excluido_por": lx["excluido_por"], "excluido_em": lx["excluido_em"],
                                          "dias_restantes": lx["dias_restantes"], "resumo": lx["resumo"]})
                continue
        pid = CTX.banco.adicionar(info["numero"], info["limpo"], alias, apelido, cliente, pasta, monitorar, motivo, motivo_obs)
        if pid is None:
            res["repetidos"].append(info["numero"])
        else:
            res["adicionados"].append(info["numero"])
            novos_ids.append(pid)
    _disparar_novos(novos_ids, monitorar)
    res["monitorar"] = monitorar
    res["em_varredura"] = bool(novos_ids) and len(novos_ids) > 20 and CTX.monitor.varredura_ativa()
    if res["adicionados"]:
        h.auditar("processo_adicionado", f"{len(res['adicionados'])} processo(s): " + ", ".join(res["adicionados"][:5])
                  + ("…" if len(res["adicionados"]) > 5 else ""))
    h.json(res)


# ---------------------------------------------------------------- carga de trabalho (v0.8.8)
def _carga_escopo(h):
    """Administrador vê todos; os demais veem só a própria carga (decisão do titular, 22/12/2026)."""
    if h.usuario["perfil"] == "admin":
        return None, True
    return [h.usuario["id"]], False


def _carga_param(h, nome, padrao=""):
    return (parse_qs(urlparse(h.path).query).get(nome) or [padrao])[0].strip()


def _carga_prevista(h):
    dias = _carga_param(h, "dias", str(carga.DIAS_PADRAO))
    ids, sem = _carga_escopo(h)
    return carga.prevista(CTX.banco, dt.date.today(), int(dias) if dias.isdigit() else 0, ids, sem)


def _carga_passado(h):
    hoje = dt.date.today()
    ate = carga._data(_carga_param(h, "ate") or hoje.isoformat(), "Data final")
    de = carga._data(_carga_param(h, "de") or (ate - dt.timedelta(days=89)).isoformat(), "Data inicial")
    ids, sem = _carga_escopo(h)
    return carga.passado(CTX.banco, de, ate, hoje, ids, sem)


def r_carga_prevista(h):
    try:
        h.json(_carga_prevista(h))
    except carga.ErroCarga as e:
        h.json({"erro": str(e)}, 400)


def r_carga_passado(h):
    try:
        h.json(_carga_passado(h))
    except carga.ErroCarga as e:
        h.json({"erro": str(e)}, 400)


def _carga_csv(h, fn, gerar, nome):
    try:
        r = fn(h)
    except carga.ErroCarga as e:
        return h.json({"erro": str(e)}, 400)
    h.auditar("relatorio_carga_exportado", f"{nome} ({'todos' if h.usuario['perfil'] == 'admin' else 'só o próprio'})")
    h.enviar(gerar(r), "text/csv; charset=utf-8",
             cabecalhos={"Content-Disposition": f'attachment; filename="{nome}-{dt.date.today():%Y%m%d}.csv"'})


def r_carga_prevista_csv(h):
    _carga_csv(h, _carga_prevista, carga.csv_prevista, "agenda-prevista")


def r_carga_passado_csv(h):
    _carga_csv(h, _carga_passado, carga.csv_passado, "relatorio-de-carga")


def r_lixeira(h):
    h.json({"itens": lixeira.listar(CTX.banco), "dias": lixeira.DIAS})


def r_lixeira_restaurar(h, lid):
    try:
        it = lixeira.restaurar(CTX.banco, int(lid), h.usuario["nome"])
    except agenda.ErroAgenda as e:
        return _erro_agenda(h, e)
    h.auditar("lixeira_restaurada", f"{it['tipo']} {it['numero'] or it['titulo']} | por {h.usuario['nome']}")
    h.json({"ok": True, "tipo": it["tipo"], "numero": it["numero"]})


def r_lixeira_descartar(h, lid):
    try:
        lixeira.descartar(CTX.banco, int(lid))
    except agenda.ErroAgenda as e:
        return _erro_agenda(h, e)
    h.auditar("lixeira_descartada", f"item #{lid} apagado de vez por {h.usuario['nome']}")
    h.json({"ok": True})


def r_remover(h, pid):
    """Administrador: exclui na hora. Demais usuários: só registram um PEDIDO de exclusão (v0.8.6.2)."""
    p = CTX.banco.obter(int(pid))
    if not p:
        return h.json({"ok": True})
    if h.usuario["perfil"] == "admin":
        CTX.banco.remover(int(pid), h.usuario["nome"])
        h.auditar("processo_removido", f"{p['numero']} | em {_quando()} por {h.usuario['nome']} (cópia na lixeira por {lixeira.DIAS} dias)")
        return h.json({"ok": True})
    try:
        ped = pedidos.criar(CTX.banco, p, h.usuario["nome"], h.corpo().get("motivo", ""))
    except agenda.ErroAgenda as e:
        return h.json({"erro": str(e)}, 409)
    h.auditar("exclusao_solicitada", f"{p['numero']} | pedido {ped['id']} em {_quando()} por {h.usuario['nome']}")
    h.json({"ok": True, "pendente": True, "pedido": ped["id"]})


def r_mensagens(h):
    """Envelope: pedidos de exclusão (admin) e resultados dos pedidos do próprio usuário. Os andamentos novos vêm da listagem."""
    adm = h.usuario["perfil"] == "admin"
    ab = pedidos.abertos(CTX.banco) if adm else []
    meus = pedidos.meus(CTX.banco, h.usuario["nome"])
    h.json({"pedidos": ab, "meus": meus, "pendentes": sum(1 for x in ab if x["status"] == "pendente"),
            "resultados": sum(1 for x in meus if x["status"] in ("confirmado", "recusado")),
            # v0.8.9: estado "visto/oculto" desta pessoa, assinatura de cada processo com novidade e publicações de processos não cadastrados
            "estados": mensagens.estados(CTX.banco, h.usuario["id"]),
            "assinaturas": {str(k): v for k, v in mensagens.assinaturas(CTX.banco).items()},
            "nao_cadastrados": mensagens.nao_cadastrados(CTX.banco)})


def r_msg_estado(h):
    """Marca itens do envelope como visto / oculto / pendente SÓ para quem pediu. Não altera processo, andamento nem publicação."""
    c = h.corpo()
    try:
        n = mensagens.definir(CTX.banco, h.usuario["id"], c.get("itens"), str(c.get("estado") or ""))
    except agenda.ErroAgenda as e:
        return h.json({"erro": str(e)}, 400)
    h.json({"ok": True, "alterados": n})


def r_pedido_decidir(h, pid):
    c = h.corpo()
    try:
        ped = pedidos.decidir(CTX.banco, int(pid), str(c.get("acao") or ""), h.usuario["nome"], c.get("obs", ""))
    except agenda.ErroAgenda as e:
        return h.json({"erro": str(e)}, 400)
    h.auditar("exclusao_" + ped["status"], f"{ped['numero']} | pedido {ped['id']} de {ped['solicitante']} | em {_quando()} por {h.usuario['nome']}")
    h.json({"ok": True, "pedido": ped})


def r_pedidos_ciencia(h):
    pedidos.dar_ciencia(CTX.banco, h.usuario["nome"])
    h.json({"ok": True})


def r_movimentos(h, pid):
    h.json(CTX.banco.movimentos(int(pid)))


def r_visto(h, pid):
    CTX.banco.marcar_visto(int(pid))
    h.json({"ok": True})


def r_visto_todos(h):
    CTX.banco.marcar_visto(None)
    h.json({"ok": True})


def r_consultar_todos(h):
    CTX.monitor.solicitar_oab(None, forcar=True)
    h.json({"ok": True, "enfileirados": _disparar()})


def r_consultar_dje(h):
    """v0.6.2: atualiza só as publicações (DJEN) dos monitorados e os filtros de OAB/CPF/texto, sem consultar o DataJud."""
    if not CTX.config.dados.get("dje_ativo", True):
        return h.json({"erro": "A consulta ao DJEN está desligada em Configurações."}, 400)
    CTX.monitor.solicitar_oab(None, forcar=True)
    h.json({"ok": True, "enfileirados": CTX.monitor.solicitar_dje_monitorados()})


def r_consultar_um(h, pid):
    h.json({"ok": True, "enfileirados": _disparar({int(pid)})})


def r_config_get(h):
    h.json(CTX.config.publico())


def r_config_set(h):
    try:
        h._corpo_cache = h.corpo()
        CTX.config.atualizar(h._corpo_cache)
    except (ValueError, TypeError) as e:
        return h.json({"erro": str(e)}, 400)
    h.auditar("config_alterada", "campos: " + ", ".join(sorted(k for k in h._corpo_cache if k != "email"))
              + (" e-mail" if "email" in h._corpo_cache else ""))
    h.json(CTX.config.publico())


ESC_CAMPOS = (("nome", 120), ("documento", 40), ("oab", 40), ("endereco", 200), ("telefone", 60), ("email", 120), ("site", 120))


def r_foros_get(h):
    h.json({"foros": foros.listar(CTX.banco), "fonte": foros.FONTE})


def r_foros_set(h):
    c = h.corpo()
    try:
        foros.salvar(CTX.banco, c.get("chave"), c.get("nome"), h.usuario["nome"])
    except ValueError as e:
        return h.json({"erro": str(e)}, 400)
    h.auditar("foro_salvo", f"{c.get('chave')} = {' '.join(str(c.get('nome')).split())[:80]}")
    h.json({"ok": True})


def r_foros_del(h, chave):
    foros.excluir(CTX.banco, chave)
    h.auditar("foro_removido", chave)
    h.json({"ok": True})


def r_foros_djen(h):
    c = h.corpo()
    ch = str(c.get("chave") or "")
    if not re.fullmatch(r"\d\.\d{2}\.\d{4}", ch):
        return h.json({"erro": "Código inválido."}, 400)
    h.json(foros.verificar_djen(CTX.banco, ch, lambda n: dje.consultar(n, base_url=CTX.config.dados.get("dje_base_url", dje.BASE_URL))))


def r_escritorio_get(h):
    """Dados do escritório (cabeçalho de relatórios e impressões). Qualquer usuário logado lê; só o administrador altera."""
    h.json(CTX.config.dados.get("escritorio") or {})


def r_escritorio_set(h):
    import base64 as _b64
    c = h.corpo(limite=900_000)
    novo = {}
    for k, mx in ESC_CAMPOS:
        v = " ".join(str(c.get(k) or "").split())
        if len(v) > mx:
            return h.json({"erro": f"{k}: no máximo {mx} caracteres."}, 400)
        novo[k] = v
    logo = str(c.get("logo") or "")
    novo["logo"], novo["logoL"], novo["logoA"] = "", 0, 0
    if logo:
        m = re.fullmatch(r"data:image/(png|jpeg);base64,([A-Za-z0-9+/=]+)", logo)
        if not m or len(logo) > 600_000:
            return h.json({"erro": "O logotipo deve ser PNG ou JPG de até cerca de 400 KB."}, 400)
        try:
            raw = _b64.b64decode(m.group(2), validate=True)
        except (binascii.Error, ValueError):
            return h.json({"erro": "Logotipo inválido."}, 400)
        if not (raw.startswith(b"\x89PNG") if m.group(1) == "png" else raw.startswith(b"\xff\xd8")):
            return h.json({"erro": "O arquivo não é uma imagem PNG/JPG válida."}, 400)
        try:
            lw, la = int(c.get("logoL")), int(c.get("logoA"))
        except (TypeError, ValueError):
            return h.json({"erro": "Dimensões do logotipo ausentes."}, 400)
        if not (1 <= lw <= 6000 and 1 <= la <= 6000):
            return h.json({"erro": "Dimensões do logotipo fora do limite."}, 400)
        novo["logo"], novo["logoL"], novo["logoA"] = logo, lw, la
    CTX.config.dados["escritorio"] = novo
    CTX.config.salvar()
    h.auditar("escritorio_alterado", f"nome: {novo['nome'][:40]}" + (" (com logotipo)" if novo["logo"] else ""))
    h.json(novo)


# ---------------------------------------------------------------- relatórios (v0.8.10)
def _procs_relatorio():
    return partes.enriquecer(CTX.banco, CTX.banco.listar())


def _extra_cab(h, rel, titulo):
    return [titulo, f"Emitido em {dt.datetime.now().strftime('%d/%m/%Y %H:%M')} por {h.usuario['nome']}"] + ([f"Filtros: {rel['filtros_txt']}"] if rel.get("filtros_txt") else [])


def r_rel_colunas(h):
    h.json({"colunas": relatorios.catalogo(), "padrao": relatorios.PADRAO})


def r_rel_processos(h):
    c = h.corpo()
    try:
        rel = relatorios.montar(_procs_relatorio(), c)
    except agenda.ErroAgenda as e:
        return h.json({"erro": str(e)}, 400)
    formato = "xlsx" if c.get("formato") == "xlsx" else "json"
    h.auditar("relatorio_processos", f"{rel['total']} linha(s), {len(rel['colunas'])} coluna(s), formato {formato}")
    if formato == "xlsx":
        dados = xlsx.gerar([{"nome": "Processos", "cabecalho": relatorios.cabecalho_planilha(CTX.config.dados.get("escritorio"), _extra_cab(h, rel, "Relatório de processos")[1:]),
                             "titulo": "Relatório de processos", "colunas": rel["colunas"], "linhas": rel["linhas"]}])
        nome = f"Relatorio de processos {dt.date.today().strftime('%Y%m%d')}.xlsx"
        return h.enviar(dados, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        cabecalhos={"Content-Disposition": f'attachment; filename="{nome}"'})
    h.json(rel)


def r_rel_pauta(h):
    c = h.corpo()
    try:
        rel = pauta.montar(CTX.banco, c, {p["id"]: p for p in _procs_relatorio()}, somente=_somente(h))
    except agenda.ErroAgenda as e:
        return h.json({"erro": str(e)}, 400)
    formato = "xlsx" if c.get("formato") == "xlsx" else "json"
    h.auditar("relatorio_pauta", f"{rel['total']} compromisso(s), formato {formato}")
    if formato == "xlsx":
        dados = xlsx.gerar([{"nome": "Pauta", "cabecalho": relatorios.cabecalho_planilha(CTX.config.dados.get("escritorio"), _extra_cab(h, rel, "Pauta de audiências e diligências externas")[1:]),
                             "titulo": "Pauta de audiências e diligências externas", "colunas": rel["colunas"], "linhas": rel["linhas"]}])
        nome = f"Pauta de diligencias {dt.date.today().strftime('%Y%m%d')}.xlsx"
        return h.enviar(dados, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        cabecalhos={"Content-Disposition": f'attachment; filename="{nome}"'})
    h.json(rel)


def r_rel_modelos(h):
    q = parse_qs(urlparse(h.path).query)
    tipo = (q.get("tipo") or ["processos"])[0]
    if tipo not in ("processos", "pauta"):
        return h.json({"erro": "Tipo inválido."}, 400)
    h.json(relatorios.modelos(CTX.banco, tipo))


def r_rel_modelo_salvar(h):
    c = h.corpo()
    tipo = c.get("tipo") if c.get("tipo") in ("processos", "pauta") else "processos"
    try:
        cfg = relatorios.validar(c.get("config")) if tipo == "processos" else pauta.validar(c.get("config"))
        mid = relatorios.salvar_modelo(CTX.banco, tipo, c.get("nome"), cfg, h.usuario["nome"], h.usuario["perfil"] == "admin")
    except agenda.ErroAgenda as e:
        return h.json({"erro": str(e)}, 400)
    h.auditar("relatorio_modelo_salvo", f"{tipo}: {str(c.get('nome'))[:40]}")
    h.json({"ok": True, "id": mid})


def r_rel_modelo_del(h, mid):
    try:
        relatorios.excluir_modelo(CTX.banco, int(mid), h.usuario["nome"], h.usuario["perfil"] == "admin")
    except agenda.ErroAgenda as e:
        return h.json({"erro": str(e)}, 400)
    h.auditar("relatorio_modelo_excluido", f"#{mid}")
    h.json({"ok": True})


def r_email_teste(h):
    try:
        mailer.enviar(CTX.config.dados["email"], "[Monitor de Processos] Teste de e-mail",
                      "Se você recebeu esta mensagem, o envio de alertas está funcionando.")
    except Exception as e:  # noqa: BLE001
        return h.json({"erro": f"Falha no envio: {e}"}, 400)
    h.json({"ok": True})


# ---------------------------------------------------------------- sessão, usuários, auditoria, backup
def _usuario_json(u):
    return {"id": u["id"], "usuario": u["usuario"], "nome": u["nome"], "email": u["email"], "perfil": u["perfil"],
            "trocar_senha": bool(u["trocar_senha"]), "aparencia": auth.aparencia_de_texto(u.get("aparencia"))}


def r_sessao(h):
    """Público: diz se há alguém logado e se o sistema ainda precisa do primeiro administrador."""
    u = h.usuario
    h.json({"usuario": _usuario_json(u) if u else None, "precisa_setup": not CTX.auth.tem_usuarios(),
            "versao": CTX.sobre.get("versao", ""),
            "apps": [x for x in (CTX.config.dados.get("apps_externos") or []) if str(x.get("url", "")).startswith("https://")] if u else []})


def r_setup(h):
    """Cria o primeiro administrador. Exige o código mostrado na janela do programa (ou no log do servidor)."""
    if CTX.auth.tem_usuarios():
        return h.json({"erro": "O sistema já foi configurado."}, 409)
    c = h.corpo()
    if not CTX.codigo_setup or not secrets.compare_digest(str(c.get("codigo") or ""), CTX.codigo_setup):
        return h.json({"erro": "Código de configuração incorreto."}, 403)
    try:
        uid = CTX.auth.criar(c.get("usuario"), c.get("nome"), c.get("email"), "admin", c.get("senha"), trocar_senha=False)
    except auth.ErroAuth as e:
        return h.json({"erro": str(e)}, 400)
    u = CTX.auth.obter(uid)
    CTX.auth.auditar(u, "primeiro_admin", "administrador inicial criado", h.ip())
    CTX.codigo_setup = ""
    h.abrir_sessao(u)
    h.json({"ok": True, "usuario": _usuario_json(u)})


def r_login(h):
    c = h.corpo()
    try:
        u = CTX.auth.autenticar(c.get("usuario"), c.get("senha"), h.ip())
    except auth.ErroAuth as e:
        CTX.auth.auditar(None, "login_falhou", f"usuário informado: {str(c.get('usuario') or '')[:40]}", h.ip())
        return h.json({"erro": str(e)}, 401)
    CTX.auth.auditar(u, "login", "", h.ip())
    h.abrir_sessao(u)
    h.json({"ok": True, "usuario": _usuario_json(u)})


def r_logout(h):
    CTX.auth.auditar(h.usuario, "logout", "", h.ip())
    CTX.auth.encerrar_sessao(h.token())
    h.cookies_extra.append(f"{COOKIE}=; Max-Age=0; Path=/; HttpOnly; SameSite=Strict" + h.sufixo_seguro())
    h.json({"ok": True})


def r_aparencia(h):
    """Cada usuário escolhe o próprio estilo, modo (claro/escuro) e tamanho do texto."""
    c = h.corpo()
    try:
        CTX.auth.definir_aparencia(h.usuario["id"], c.get("estilo"), c.get("modo"), c.get("tam"))
    except auth.ErroAuth as e:
        return h.json({"erro": str(e)}, 400)
    h.json({"ok": True, "aparencia": CTX.auth.aparencia(h.usuario["id"])})


def r_senha_propria(h):
    c = h.corpo()
    try:
        CTX.auth.alterar_propria_senha(h.usuario["id"], c.get("atual"), c.get("nova"), h.token())
    except auth.ErroAuth as e:
        return h.json({"erro": str(e)}, 400)
    h.auditar("senha_alterada", "pelo próprio usuário")
    h.json({"ok": True})


def r_usuarios(h):
    h.json(CTX.auth.listar())


def r_usuario_add(h):
    c = h.corpo()
    try:
        uid = CTX.auth.criar(c.get("usuario"), c.get("nome"), c.get("email"), str(c.get("perfil") or "usuario"),
                             c.get("senha"), trocar_senha=True)
    except auth.ErroAuth as e:
        return h.json({"erro": str(e)}, 400)
    u = CTX.auth.obter(uid)
    h.auditar("usuario_criado", f"{u['usuario']} ({u['perfil']})")
    h.json({"ok": True, "id": uid})


def r_usuario_edit(h, uid):
    c = h.corpo()
    uid = int(uid)
    antes = CTX.auth.obter(uid)
    if not antes:
        return h.json({"erro": "Usuário não encontrado."}, 404)
    if uid == h.usuario["id"] and (c.get("ativo") is False or (c.get("perfil") not in (None, h.usuario["perfil"]))):
        return h.json({"erro": "Você não pode desativar nem rebaixar a própria conta; peça a outro administrador."}, 400)
    try:
        CTX.auth.atualizar(uid, c.get("nome"), c.get("email"), c.get("perfil"), c.get("ativo"))
    except auth.ErroAuth as e:
        return h.json({"erro": str(e)}, 400)
    depois = CTX.auth.obter(uid)
    mud = [k for k in ("nome", "email", "perfil", "ativo") if antes[k] != depois[k]]
    h.auditar("usuario_alterado", f"{antes['usuario']}: " + (", ".join(mud) or "sem mudanças"))
    h.json({"ok": True})


def r_usuario_senha(h, uid):
    c = h.corpo()
    u = CTX.auth.obter(int(uid))
    if not u:
        return h.json({"erro": "Usuário não encontrado."}, 404)
    try:
        CTX.auth.redefinir_senha(int(uid), c.get("senha"), trocar_senha=True)
    except auth.ErroAuth as e:
        return h.json({"erro": str(e)}, 400)
    h.auditar("senha_redefinida", f"{u['usuario']} (deve trocar no próximo acesso)")
    h.json({"ok": True})


def r_auditoria(h):
    q = parse_qs(urlparse(h.path).query)
    h.json(CTX.auth.listar_auditoria(int((q.get("limite") or ["200"])[0]), (q.get("usuario") or [None])[0],
                                      (q.get("antes") or [None])[0]))


# ---- servidor, saúde, migração e instalação como app (v0.8.7)
def _estado_saude():
    return saude.avaliar(CTX.banco, CTX.config.dados, CTX.monitor, _pasta_backup(), CTX.inicio)


def r_saude(h):
    """Página de saúde SEM dados de processos: serve para outro computador ou serviço conferir se o servidor está vivo."""
    s = _estado_saude()
    h.json({"ok": s["ok"], "versao": CTX.sobre.get("versao", ""), "problemas": len(s["problemas"])}, 200 if s["ok"] else 503)


def r_servidor(h):
    s = _estado_saude()
    porta = h.server.server_address[1]
    d = CTX.config.dados
    ultimo = backup.listar_backups(_pasta_backup())[:1]
    h.json({"versao": CTX.sobre.get("versao", ""), "computador": socket.gethostname(), "pasta_dados": str(DADOS), "modo_rede": CTX.rede,
            "enderecos": ([f"http://{ip_local()}:{porta}", f"http://{socket.gethostname()}:{porta}"] if CTX.rede else [f"http://127.0.0.1:{porta}"]),
            "hosts_permitidos": d.get("hosts_permitidos") or [], "ligado_ha_horas": round((time.time() - CTX.inicio) / 3600, 1),
            "ultimo_backup": ultimo[0] if ultimo else None, "ok": s["ok"], "problemas": s["problemas"],
            "consulta_ha_horas": None if s["consulta_horas"] is None else round(s["consulta_horas"], 1),
            "parada_anterior": CTX.trava.anterior if CTX.trava and CTX.trava.anterior else None})


def r_exportar(h):
    dados, man = migracao.exportar(CTX.banco, CTX.config.dados, CTX.sobre.get("versao", ""))
    h.auditar("exportacao_migracao", f"{man['processos']} processo(s), {man['usuarios']} usuário(s)")
    nome = "monitor-migracao-" + time.strftime("%Y%m%d-%H%M%S") + ".zip"
    h.enviar(dados, "application/zip", cabecalhos={"Content-Disposition": f'attachment; filename="{nome}"'})


PWA = {"manifest.webmanifest": "application/manifest+json", "sw.js": "application/javascript",
       "icone-192.png": "image/png", "icone-512.png": "image/png"}


def r_pwa(h, nome):
    arq = BASE_DIR / "static" / nome
    if nome not in PWA or not arq.exists():
        return h.json({"erro": "não encontrado"}, 404)
    h.enviar(arq.read_bytes(), PWA[nome] + ("; charset=utf-8" if PWA[nome].startswith(("application/j", "application/m")) else ""))


def _pasta_backup():
    return backup.pasta_backup(CTX.config.dados, DADOS)


def r_backup_get(h):
    d = CTX.config.dados
    h.json({"pasta": str(_pasta_backup()), "ativo": d.get("backup_ativo", True), "hora": d.get("backup_hora", "02:00"),
            "manter": d.get("backup_manter", 30), "pasta_dados": str(DADOS), "pasta_configurada": d.get("pasta_backup", ""),
            "backups": backup.listar_backups(_pasta_backup())[:30]})


def r_backup_agora(h):
    try:
        arq = backup.fazer_backup(CTX.banco, _pasta_backup(), CTX.config.dados.get("backup_manter", 30))
    except OSError as e:
        return h.json({"erro": f"Não foi possível gravar o backup: {e}"}, 400)
    h.auditar("backup_manual", arq.name)
    h.json({"ok": True, "arquivo": arq.name})


# ---------------------------------------------------------------- v0.5: arquivar, importar, descobrir
def r_proc_ativo(h):
    c = h.corpo()
    ids = c.get("ids")
    if not isinstance(ids, list) or not ids or len(ids) > 5000:
        return h.json({"erro": "Informe a lista de processos (até 5000)."}, 400)
    ativo = bool(c.get("ativo"))
    n = CTX.banco.definir_ativo([int(i) for i in ids], ativo)
    h.auditar("processos_reativados" if ativo else "processos_arquivados", f"{n} processo(s)")
    h.json({"ok": True, "alterados": n})


def r_proc_monitorar(h):
    """Liga/desliga o monitoramento diário de processos (um ou vários), com o motivo."""
    c = h.corpo()
    ids = c.get("ids")
    if not isinstance(ids, list) or not ids or len(ids) > 5000:
        return h.json({"erro": "Informe a lista de processos (até 5000)."}, 400)
    monitorar = bool(c.get("monitorar"))
    motivo, obs = _motivo(c)
    ids = [int(i) for i in ids]
    n = CTX.banco.definir_monitorar(ids, monitorar, motivo, obs)
    if monitorar and len(ids) <= 20:
        _disparar(set(ids))   # poucos: consulta já; muitos: a varredura em blocos cuida
    h.auditar("monitoramento_ligado" if monitorar else "monitoramento_desligado",
              f"{n} processo(s)" + (f" — motivo: {motivo}" if monitorar and motivo else ""))
    h.json({"ok": True, "alterados": n})


def r_avisos_dispensar(h):
    c = h.corpo()
    ids = c.get("ids")
    if not isinstance(ids, list) or not ids or len(ids) > 5000:
        return h.json({"erro": "Informe a lista de processos (até 5000)."}, 400)
    h.json({"ok": True, "dispensados": CTX.banco.dispensar_avisos([int(i) for i in ids])})


def r_proc_inativos(h):
    """Arquiva (ou só simula) os processos sem movimentação nem publicação há mais de N meses."""
    c = h.corpo()
    meses = int(c.get("meses", 12))
    if not 1 <= meses <= 120:
        return h.json({"erro": "Informe de 1 a 120 meses."}, 400)
    corte = (dt.date.today() - dt.timedelta(days=round(meses * 30.4375))).isoformat()
    lista = CTX.banco.sem_andamento(corte)
    if c.get("simular", True):
        return h.json({"total": len(lista), "corte": corte, "amostra": [x["numero"] for x in lista[:8]]})
    n = CTX.banco.definir_ativo([x["id"] for x in lista], False)
    h.auditar("processos_arquivados", f"{n} processo(s) sem andamento desde antes de {corte} ({meses} meses)")
    h.json({"ok": True, "arquivados": n})


def r_importar(h):
    c = h.corpo(limite=14_000_000)
    try:
        dados = base64.b64decode(str(c.get("conteudo_b64") or ""), validate=False)
    except (binascii.Error, ValueError):
        return h.json({"erro": "Arquivo ilegível."}, 400)
    try:
        r = importacao.analisar(dados)
    except importacao.ErroImportacao as e:
        return h.json({"erro": str(e)}, 400)
    monitorar = bool(c.get("monitorar", False))   # importação: por padrão só cadastra; quem monitora é escolha sua
    motivo, motivo_obs = _motivo(c)
    existentes = {p["numero_limpo"] for p in CTX.banco.listar_basico()}
    novos = [v for v in r["validos"] if v["limpo"] not in existentes]
    repetidos = len(r["validos"]) - len(novos)
    na_lixeira = lixeira.por_numeros(CTX.banco, [v["limpo"] for v in novos])
    lixo = [v for v in novos if v["limpo"] in na_lixeira]
    if lixo and not c.get("recadastrar_lixeira"):   # v0.8.8: por padrão não recadastra sobre o que está na lixeira
        ficam = {v["limpo"] for v in lixo}
        novos = [v for v in novos if v["limpo"] not in ficam]
    res = {"encontrados": len(r["validos"]), "novos": len(novos), "repetidos": repetidos,
           "invalidos": r["invalidos"][:50], "invalidos_total": len(r["invalidos"]), "colunas": r["colunas"],
           "amostra": [v["numero"] for v in novos[:5]],
           "na_lixeira": len(lixo), "na_lixeira_ignorados": 0 if c.get("recadastrar_lixeira") else len(lixo),
           "na_lixeira_amostra": [v["numero"] for v in lixo[:5]]}
    if c.get("simular", True):
        res["simulado"] = True
        return h.json(res)
    novos_ids = []
    for v in novos:
        pid = CTX.banco.adicionar(v["numero"], v["limpo"], v["alias"], v["apelido"], v["cliente"], v["pasta"],
                                  monitorar, motivo, motivo_obs)
        if pid:
            novos_ids.append(pid)
    res["adicionados"] = len(novos)
    res["monitorar"] = monitorar
    res["em_varredura"] = bool(novos) and CTX.monitor.varredura_ativa()
    if novos_ids and not CTX.monitor.varredura_ativa():
        _disparar_novos(novos_ids, monitorar)
    h.auditar("processos_importados", f"{len(novos)} novo(s) de {str(c.get('nome') or '')[:60]}")
    h.json(res)


def r_oab_descobrir(h, oid):
    c = h.corpo()
    meses = int(c.get("meses", 12))
    if not 1 <= meses <= 36:
        return h.json({"erro": "Informe de 1 a 36 meses."}, 400)
    o = CTX.banco.obter_oab(int(oid))
    if not o:
        return h.json({"erro": "Filtro não encontrado."}, 404)
    CTX.monitor.solicitar_descoberta(int(oid), round(meses * 30.4375))
    h.auditar("descoberta_iniciada", f"{dje.descrever_filtro(o.get('tipo', 'oab'), o['numero'], o['uf'])} — {meses} meses")
    h.json({"ok": True})


def r_oab_descobertos(h, oid):
    h.json(CTX.banco.descobertos(int(oid)))


# nível: "pub" = sem login; "usu" = qualquer usuário logado; "adm" = só administrador
ROTAS = [
    ("GET", r"/", r_index, "pub"),
    ("GET", r"/doc/(\w+)", r_doc, "pub"),
    ("GET", r"/api/sobre", r_sobre, "pub"),
    ("GET", r"/api/sessao", r_sessao, "pub"),
    ("POST", r"/api/setup", r_setup, "pub"),
    ("POST", r"/api/login", r_login, "pub"),
    ("POST", r"/api/logout", r_logout, "usu"),
    ("POST", r"/api/senha", r_senha_propria, "usu"),
    ("POST", r"/api/aparencia", r_aparencia, "usu"),
    ("GET", r"/api/status", r_status, "usu"),
    ("GET", r"/api/publicacoes", r_publicacoes, "usu"),
    ("POST", r"/api/dje/pesquisar", r_dje_pesquisar, "usu"),
    ("POST", r"/api/publicacoes/visto", r_pub_visto, "usu"),
    ("POST", r"/api/publicacoes/situacao", r_pub_situacao, "usu"),
    ("POST", r"/api/processos/responsavel", r_responsavel, "usu"),
    ("GET", r"/api/equipe", r_equipe, "usu"),
    ("POST", r"/api/prazo", r_prazo, "usu"),
    ("GET", r"/api/feriados", r_feriados_get, "usu"),
    ("POST", r"/api/feriados", r_feriado_novo, "adm"),
    ("POST", r"/api/feriados/moveis", r_feriados_moveis, "adm"),
    ("POST", r"/api/feriados/(\d+)", r_feriado_editar, "adm"),
    ("DELETE", r"/api/feriados/(\d+)", r_feriado_excluir, "adm"),
    ("GET", r"/api/diagnostico/dje", r_diag_dje, "adm"),
    ("GET", r"/api/oabs", r_oabs, "usu"),
    ("POST", r"/api/oabs", r_oab_add, "adm"),
    ("DELETE", r"/api/oabs/(\d+)", r_oab_del, "adm"),
    ("POST", r"/api/oabs/(\d+)/consultar", r_oab_consultar, "usu"),
    ("POST", r"/api/oabs/(\d+)/descobrir", r_oab_descobrir, "usu"),
    ("GET", r"/api/oabs/(\d+)/descobertos", r_oab_descobertos, "usu"),
    ("POST", r"/api/processos/ativo", r_proc_ativo, "usu"),
    ("POST", r"/api/processos/inativos", r_proc_inativos, "usu"),
    ("POST", r"/api/processos/monitorar", r_proc_monitorar, "usu"),
    ("POST", r"/api/mensagens/estado", r_msg_estado, "usu"),
    ("POST", r"/api/processos/avisos/dispensar", r_avisos_dispensar, "usu"),
    ("POST", r"/api/importar", r_importar, "usu"),
    ("GET", r"/api/oab-publicacoes", r_oab_pubs, "usu"),
    ("POST", r"/api/oab-publicacoes/visto", r_oab_visto, "usu"),
    ("GET", r"/api/processos", r_listar, "usu"),
    ("POST", r"/api/processos", r_adicionar, "usu"),
    ("DELETE", r"/api/processos/(\d+)", r_remover, "usu"),
    ("GET", r"/api/mensagens", r_mensagens, "usu"),
    ("POST", r"/api/pedidos-exclusao/(\d+)/decidir", r_pedido_decidir, "adm"),
    ("POST", r"/api/pedidos-exclusao/ciencia", r_pedidos_ciencia, "usu"),
    ("GET", r"/api/processos/(\d+)/movimentos", r_movimentos, "usu"),
    ("POST", r"/api/processos/(\d+)/visto", r_visto, "usu"),
    ("POST", r"/api/processos/(\d+)/consultar", r_consultar_um, "usu"),
    ("POST", r"/api/visto-todos", r_visto_todos, "usu"),
    ("GET", r"/api/dashboard", r_dashboard, "usu"),
    ("GET", r"/api/gestao", r_gestao, "adm"),
    ("GET", r"/api/estatisticas", r_estatisticas, "adm"),
    ("GET", r"/api/carga/prevista", r_carga_prevista, "usu"),
    ("GET", r"/api/carga/prevista\.csv", r_carga_prevista_csv, "usu"),
    ("GET", r"/api/carga/passado", r_carga_passado, "usu"),
    ("GET", r"/api/carga/passado\.csv", r_carga_passado_csv, "usu"),
    ("GET", r"/api/lixeira", r_lixeira, "adm"),
    ("POST", r"/api/lixeira/(\d+)/restaurar", r_lixeira_restaurar, "adm"),
    ("DELETE", r"/api/lixeira/(\d+)", r_lixeira_descartar, "adm"),
    ("GET", r"/api/tipos-evento", r_tipos_evento, "usu"),
    ("POST", r"/api/tipos-evento", r_tipo_evento_add, "adm"),
    ("POST", r"/api/tipos-evento/(\d+)", r_tipo_evento_edit, "adm"),
    ("DELETE", r"/api/tipos-evento/(\d+)", r_tipo_evento_del, "adm"),
    ("GET", r"/api/eventos", r_eventos, "usu"),
    ("GET", r"/api/eventos\.ics", r_eventos_ics, "usu"),
    ("POST", r"/api/eventos", r_evento_add, "usu"),
    ("GET", r"/api/eventos/(\d+)", r_evento_get, "usu"),
    ("POST", r"/api/eventos/(\d+)", r_evento_edit, "usu"),
    ("POST", r"/api/eventos/(\d+)/situacao", r_evento_situacao, "usu"),
    ("DELETE", r"/api/eventos/(\d+)", r_evento_del, "usu"),
    ("GET", r"/api/calendario/dias", r_calendario_dias, "usu"),
    ("POST", r"/api/agenda/enviar-resumo", r_agenda_enviar, "adm"),
    ("GET", r"/api/penhora", r_penhora, "usu"),
    ("GET", r"/api/processos/(\d+)/penhora", r_penhora_proc, "usu"),
    ("POST", r"/api/processos/(\d+)/posicao", r_posicao, "usu"),
    ("POST", r"/api/penhora/avisar", r_penhora_avisar, "adm"),
    ("POST", r"/api/penhora/lote", r_penhora_lote, "usu"),
    ("GET", r"/api/penhora/sugestoes", r_penhora_sugestoes, "usu"),
    ("GET", r"/api/processos/(\d+)/historico", r_historico, "usu"),
    ("GET", r"/api/processos/(\d+)/vinculos", r_vinculos_proc, "usu"),
    ("GET", r"/api/vinculos/sugestoes", r_vinc_sugestoes, "usu"),
    ("POST", r"/api/vinculos/sugestoes/aceitar", r_vinc_sug_aceitar, "usu"),
    ("POST", r"/api/vinculos/sugestoes/recusar", r_vinc_sug_recusar, "usu"),
    ("GET", r"/api/vinculos/diagnostico", r_vinc_diagnostico, "usu"),
    ("POST", r"/api/vinculos", r_vinculo_add, "usu"),
    ("POST", r"/api/vinculos/(\d+)", r_vinculo_edit, "usu"),
    ("DELETE", r"/api/vinculos/(\d+)", r_vinculo_del, "usu"),
    ("POST", r"/api/vinculos/(\d+)/restaurar", r_vinculo_restaurar, "usu"),
    ("GET", r"/api/processos/(\d+)/dados", r_proc_dados, "usu"),
    ("POST", r"/api/processos/(\d+)/dados", r_proc_dados_salvar, "usu"),
    ("POST", r"/api/processos/(\d+)/dados/restaurar", r_proc_dados_restaurar, "usu"),
    ("POST", r"/api/processos/(\d+)/anotacoes", r_anotacao_add, "usu"),
    ("POST", r"/api/anotacoes/(\d+)", r_anotacao_edit, "usu"),
    ("DELETE", r"/api/anotacoes/(\d+)", r_anotacao_del, "usu"),
    ("POST", r"/api/consultar", r_consultar_todos, "usu"),
    ("POST", r"/api/consultar-dje", r_consultar_dje, "usu"),
    ("GET", r"/api/log", r_log, "adm"),
    ("GET", r"/api/relatorios/colunas", r_rel_colunas, "usu"),
    ("POST", r"/api/relatorios/processos", r_rel_processos, "usu"),
    ("POST", r"/api/relatorios/pauta", r_rel_pauta, "usu"),
    ("GET", r"/api/relatorios/modelos", r_rel_modelos, "usu"),
    ("POST", r"/api/relatorios/modelos", r_rel_modelo_salvar, "usu"),
    ("DELETE", r"/api/relatorios/modelos/(\d+)", r_rel_modelo_del, "usu"),
    ("GET", r"/api/foros", r_foros_get, "adm"),
    ("POST", r"/api/foros", r_foros_set, "adm"),
    ("DELETE", r"/api/foros/(\d\.\d{2}\.\d{4})", r_foros_del, "adm"),
    ("POST", r"/api/foros/djen", r_foros_djen, "adm"),
    ("GET", r"/api/escritorio", r_escritorio_get, "usu"),
    ("POST", r"/api/escritorio", r_escritorio_set, "adm"),
    ("GET", r"/api/config", r_config_get, "adm"),
    ("POST", r"/api/config", r_config_set, "adm"),
    ("POST", r"/api/email/teste", r_email_teste, "adm"),
    ("GET", r"/api/usuarios", r_usuarios, "adm"),
    ("POST", r"/api/usuarios", r_usuario_add, "adm"),
    ("POST", r"/api/usuarios/(\d+)", r_usuario_edit, "adm"),
    ("POST", r"/api/usuarios/(\d+)/senha", r_usuario_senha, "adm"),
    ("GET", r"/api/auditoria", r_auditoria, "adm"),
    ("GET", r"/saude", r_saude, "pub"),
    ("GET", r"/api/servidor", r_servidor, "adm"),
    ("GET", r"/api/exportar", r_exportar, "adm"),
    ("GET", r"/(manifest\.webmanifest|sw\.js|icone-192\.png|icone-512\.png)", r_pwa, "pub"),
    ("GET", r"/api/backup", r_backup_get, "adm"),
    ("POST", r"/api/backup", r_backup_agora, "adm"),
]
# quem precisa trocar a senha só pode usar estas rotas
ROTAS_TROCA_SENHA = (r_sessao, r_senha_propria, r_logout, r_index, r_doc, r_sobre)


class Handler(BaseHTTPRequestHandler):
    server_version = "MonitorProcessos"
    usuario = None
    _corpo_cache = {}

    def log_message(self, *args):
        pass

    # ---- utilidades
    def ip(self):
        if CTX.proxy:  # atrás de um proxy confiável (Caddy/nginx): usa o último endereço do X-Forwarded-For
            xff = (self.headers.get("X-Forwarded-For") or "").split(",")[-1].strip()
            if xff:
                return xff[:45]
        return self.client_address[0]

    def https(self):
        return CTX.proxy and (self.headers.get("X-Forwarded-Proto") or "").lower() == "https"

    def sufixo_seguro(self):
        return "; Secure" if self.https() else ""

    def token(self):
        for parte in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = parte.strip().partition("=")
            if k == COOKIE:
                return v
        return ""

    def auditar(self, acao, detalhe=""):
        CTX.auth.auditar(self.usuario, acao, detalhe, self.ip())

    def abrir_sessao(self, u):
        t = CTX.auth.criar_sessao(u["id"], self.ip())
        self.cookies_extra.append(f"{COOKIE}={t}; Max-Age={auth.SESSAO_MAX_SEG}; Path=/; HttpOnly; SameSite=Strict"
                                  + self.sufixo_seguro())

    # ---- respostas
    def enviar(self, dados, tipo, status=200, cabecalhos=None):
        self.send_response(status)
        self.send_header("Content-Type", tipo)
        for k, v in (cabecalhos or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(dados)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        for c in getattr(self, "cookies_extra", []):
            self.send_header("Set-Cookie", c)
        self.end_headers()
        self.wfile.write(dados)

    def json(self, obj, status=200):
        self.enviar(json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", status)

    def corpo(self, limite=1_000_000):
        n = int(self.headers.get("Content-Length") or 0)
        if n > limite:
            raise ValueError("Corpo muito grande.")
        if not n:
            return {}
        return json.loads(self.rfile.read(n).decode("utf-8"))

    # ---- segurança
    def origem_ok(self):
        """Contra ataques vindos de outros sites. Sem modo rede: só aceita Host local (evita DNS rebinding).
        Com modo rede/servidor: qualquer Host, mas a origem das requisições deve ser a própria página."""
        host_completo = self.headers.get("Host") or ""
        host = host_completo.rsplit(":", 1)[0] if not host_completo.startswith("[") else host_completo
        origem = self.headers.get("Origin")
        if CTX.rede:
            permitidos = (CTX.config.dados.get("hosts_permitidos") or []) if CTX.config else []
            if permitidos and host.lower().strip("[]") not in permitidos and host not in HOSTS_LOCAIS:
                return False
            return not origem or urlparse(origem).netloc == host_completo
        if host not in HOSTS_LOCAIS:
            return False
        if origem and urlparse(origem).hostname not in HOSTS_LOCAIS:
            return False
        return True

    def despachar(self, metodo):
        self.cookies_extra = []
        self.usuario = None
        if not self.origem_ok():
            return self.json({"erro": "Origem não permitida."}, 403)
        if metodo == "POST" and "application/json" not in (self.headers.get("Content-Type") or ""):
            return self.json({"erro": "Content-Type deve ser application/json."}, 415)
        caminho = urlparse(self.path).path
        try:
            rota = None
            for m, padrao, fn, nivel in ROTAS:
                if m == metodo:
                    r = re.fullmatch(padrao, caminho)
                    if r:
                        rota = (fn, r.groups(), nivel)
                        break
            if not rota:
                return self.json({"erro": "Rota não encontrada."}, 404)
            fn, args, nivel = rota
            self.usuario = CTX.auth.validar_sessao(self.token())
            if nivel != "pub" and not self.usuario:
                return self.json({"erro": "Faça login para continuar.", "login": True}, 401)
            if self.usuario and self.usuario["trocar_senha"] and fn not in ROTAS_TROCA_SENHA:
                return self.json({"erro": "Defina uma nova senha antes de continuar.", "trocar_senha": True}, 403)
            if nivel == "adm" and self.usuario["perfil"] != "admin":
                return self.json({"erro": "Ação restrita ao administrador."}, 403)
            return fn(self, *args)
        except (ValueError, json.JSONDecodeError) as e:
            self.json({"erro": f"Requisição inválida: {e}"}, 400)
        except Exception as e:  # noqa: BLE001
            print("Erro interno:", repr(e), file=sys.stderr)
            logging.getLogger("monitor").exception("Erro interno: %r", e)
            self.json({"erro": "Erro interno."}, 500)

    def do_GET(self):
        self.despachar("GET")

    def do_POST(self):
        self.despachar("POST")

    def do_DELETE(self):
        self.despachar("DELETE")


def agendador():
    """Dispara um ciclo quando passar o intervalo configurado desde o último; faz o backup diário e o batimento da trava."""
    time.sleep(20)
    voltas = 0
    while True:
        try:
            m = CTX.monitor
            horas = CTX.config.dados["intervalo_horas"]
            if m.varredura_ativa():
                # v0.5: processos em blocos diários; filtros (OAB/CPF/texto) a cada `intervalo_horas`
                m.iniciar_bloco_se_devido()
                if (horas and not m.rodando and CTX.banco.oabs_ativas()
                        and (m.ultimo_filtros is None or time.time() - m.ultimo_filtros >= horas * 3600)):
                    m.solicitar_oab()
            elif horas and not m.rodando:
                if m.ultimo_ciclo is None:
                    ultima = CTX.banco.ultima_consulta_geral()
                    devido = True
                    if ultima:
                        t = calendar.timegm(time.strptime(ultima, "%Y-%m-%dT%H:%M:%SZ"))  # UTC -> epoch
                        devido = (time.time() - t) >= horas * 3600
                else:
                    devido = (time.time() - m.ultimo_ciclo) >= horas * 3600
                if devido and (CTX.banco.ativos() or CTX.banco.oabs_ativas()):
                    m.solicitar()
                    m.solicitar_oab()
            m.agendar_pendentes()  # reenvia à fila o que ficou pendente/com erro (com espera progressiva)
        except Exception as e:  # noqa: BLE001
            logging.getLogger("monitor").exception("Erro no agendador: %r", e)
        try:
            verificar_backup()
        except Exception as e:  # noqa: BLE001
            logging.getLogger("monitor").exception("Falha no backup automático: %r", e)
        try:
            lembretes.enviar_resumos(CTX.banco, CTX.config.dados)
        except Exception as e:  # noqa: BLE001
            logging.getLogger("monitor").exception("Falha no resumo da agenda: %r", e)
        try:
            risco.avisar(CTX.banco, CTX.config.dados)
        except Exception as e:  # noqa: BLE001
            logging.getLogger("monitor").exception("Falha no aviso de risco de penhora: %r", e)
        try:
            verificar_saude()
        except Exception as e:  # noqa: BLE001
            logging.getLogger("monitor").exception("Falha na verificação de saúde: %r", e)
        try:
            if voltas % 120 == 0:   # a cada ~1 hora
                n = lixeira.purgar(CTX.banco)
                if n:
                    logging.getLogger("monitor").info("Lixeira: %d item(ns) com mais de %d dias apagado(s).", n, lixeira.DIAS)
        except Exception as e:  # noqa: BLE001
            logging.getLogger("monitor").exception("Falha ao limpar a lixeira: %r", e)
        if CTX.trava:
            CTX.trava.batimento()
        voltas += 1
        time.sleep(30)


_ultimo_backup_tentado = {"dia": None}
_ultima_saude = {"t": 0.0}


def _avisar_por_email(assunto, corpo):
    cfg = CTX.config.dados.get("email") or {}
    if not cfg.get("ativo"):
        return False
    try:
        mailer.enviar(cfg, "[Monitor de Processos] " + assunto, corpo)
        return True
    except Exception as e:  # noqa: BLE001 — sem rede ou e-mail mal configurado: fica no log
        logging.getLogger("monitor").warning("Aviso por e-mail não enviado (%s): %s", assunto, e)
        return False


def verificar_saude():
    """A cada 10 minutos confere backup e consultas; avisa por e-mail 1 vez por dia por problema."""
    if time.time() - _ultima_saude["t"] < 600:
        return
    _ultima_saude["t"] = time.time()
    s = _estado_saude()
    novos = CTX.avisador.pendentes(s["problemas"])
    if novos:
        for p in novos:
            logging.getLogger("monitor").warning("SAÚDE: %s", p["texto"])
        if _avisar_por_email("atenção: " + "; ".join(p["codigo"] for p in novos),
                             f"Computador: {socket.gethostname()}\n\n" + "\n\n".join(p["texto"] for p in novos)):
            CTX.avisador.marcar(s["problemas"])
    elif not s["problemas"]:
        CTX.avisador.marcar([])


def verificar_backup():
    d = CTX.config.dados
    if not d.get("backup_ativo", True):
        return
    pasta = _pasta_backup()
    hoje = time.strftime("%Y%m%d")
    if _ultimo_backup_tentado["dia"] == hoje:
        return
    if backup.backup_devido(pasta, d.get("backup_hora", "02:00")):
        _ultimo_backup_tentado["dia"] = hoje  # uma tentativa por dia (se falhar, o erro fica no log)
        arq = backup.fazer_backup(CTX.banco, pasta, d.get("backup_manter", 30))
        CTX.auth.auditar(None, "backup_automatico", arq.name)
        logging.getLogger("monitor").info("Backup automático gravado: %s", arq)


def _abrir_painel(url):
    """Abre o painel: janela própria (Chrome/Edge em modo aplicativo) se estiver ligada e disponível; senão, o navegador padrão."""
    try:
        if CTX.config.dados.get("janela_propria", True):
            usado = janela.abrir(url)
            if usado:
                logging.getLogger("monitor").info("painel aberto em janela própria (%s)", usado)
                return
    except Exception:   # noqa: BLE001 — qualquer falha cai no navegador padrão
        logging.getLogger("monitor").exception("janela própria falhou")
    webbrowser.open(url)


def iniciar():
    try:
        DADOS.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        print(f"Não foi possível usar a pasta de dados '{DADOS}': {e}")
        sys.exit(1)
    CTX.trava = backup.TravaInstancia(DADOS)
    motivo = CTX.trava.adquirir(ignorar=bool(os.environ.get("MONITOR_IGNORAR_TRAVA")))
    if motivo:
        print(motivo)
        sys.exit(1)
    manipulador = logging.handlers.RotatingFileHandler(DADOS / "monitor.log", maxBytes=10_000_000,
                                                       backupCount=5, encoding="utf-8")
    manipulador.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logging.getLogger("monitor").addHandler(manipulador)
    logging.getLogger("monitor").setLevel(logging.INFO)
    CTX.config = Config(DADOS / "config.json")
    if not (DADOS / "config.json").exists():
        CTX.config.salvar()
    if "codigo_acesso" in CTX.config.dados:  # código de acesso da v0.3.3: substituído pelo login de usuário
        CTX.config.dados.pop("codigo_acesso")
        CTX.config.salvar()
    CTX.banco = Banco(DADOS / "processos.db")
    CTX.auth = auth.Auth(CTX.banco)
    CTX.monitor = Monitor(CTX.banco, CTX.config)
    CTX.sobre = carregar_sobre()
    porta = int(os.environ.get("MONITOR_PORTA") or CTX.config.dados["porta"])
    CTX.rede = bool(os.environ.get("MONITOR_REDE"))
    CTX.proxy = bool(os.environ.get("MONITOR_PROXY"))
    endereco = os.environ.get("MONITOR_ENDERECO") or ("0.0.0.0" if CTX.rede else "127.0.0.1")
    if not CTX.auth.tem_usuarios():
        CTX.codigo_setup = secrets.token_urlsafe(8)
        logging.getLogger("monitor").info("Sistema sem usuários: aguardando criação do administrador.")
    try:
        servidor = ThreadingHTTPServer((endereco, porta), Handler)
    except OSError:
        CTX.trava.liberar()
        print(f"A porta {porta} já está em uso. Feche outra instância do Monitor e tente de novo.")
        sys.exit(1)
    threading.Thread(target=agendador, daemon=True).start()
    ant = CTX.trava.anterior
    if ant and CTX.rede:  # servidor reiniciou sem ter encerrado normalmente (queda de energia, janela fechada, falha)
        quando = time.strftime("%d/%m/%Y %H:%M", time.localtime(float(ant.get("quando", 0)))) if ant.get("quando") else "desconhecida"
        logging.getLogger("monitor").warning("Início após encerramento sem aviso (última atividade registrada: %s).", quando)
        threading.Thread(target=_avisar_por_email, daemon=True, args=("servidor reiniciado",
                         f"O Monitor foi iniciado em {socket.gethostname()} depois de um encerramento sem aviso. "
                         f"Última atividade registrada antes: {quando}. Se não foi planejado, confira energia, atualizações do Windows e o log."))\
            .start()
    url = f"http://127.0.0.1:{porta}"
    print(f"Monitor de Processos {CTX.sobre.get('versao', '')} rodando em {url}")
    print(f"Pasta de dados: {DADOS}")
    if CTX.rede:
        print()
        print("MODO REDE ATIVO: outros aparelhos podem acessar, com login e senha de usuário.")
        print(f"   Na mesma rede (Wi-Fi/cabo): http://{ip_local()}:{porta}")
        print("Se o Windows perguntar sobre o Firewall, permita em 'Redes privadas'.")
        print("Para acesso pela internet, use HTTPS (veja o Manual, seção 18).")
    if CTX.codigo_setup:
        print()
        print("PRIMEIRO ACESSO: abra o endereço acima e crie o administrador.")
        print(f"   Código de configuração (use uma vez): {CTX.codigo_setup}")
    print()
    print("Para encerrar, feche esta janela ou pressione Ctrl+C.")
    if not os.environ.get("MONITOR_NAO_ABRIR"):
        threading.Timer(1.0, lambda: _abrir_painel(url)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        CTX.trava.liberar()


if __name__ == "__main__":
    iniciar()
