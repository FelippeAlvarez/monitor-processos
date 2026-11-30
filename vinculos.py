"""Vínculos entre processos (v0.8.4): apensos, recursos e processos correlatos.

Tipos:
  apenso    - o processo A é apenso/incidente do processo B (B é o principal).
  recurso   - o processo A é recurso (em autos próprios, ex.: agravo de instrumento) do processo B.
  correlato - A e B se relacionam por algum motivo (texto livre e editável); a relação é simétrica.

Regras:
  - Todo vínculo nasce de uma ação de um usuário (manual, ou, a partir da v0.8.5, sugestão aceita por ele).
  - Os processos são guardados pelo NÚMERO CNJ (não pelo id): o vínculo sobrevive se o processo for desativado ou removido
    e um vínculo "pendente" (processo ainda não cadastrado) passa a valer sozinho quando o processo for cadastrado.
  - Só apensos e recursos levam novidades ao principal (e sobem a cadeia até ele). Correlato não troca informação nenhuma:
    só guarda a relação e o atalho para abrir o outro processo.
  - Remover é "soft": o vínculo some das telas mas fica no banco (permite desfazer) e na auditoria.
"""
import datajud
from agenda import ErroAgenda, agora

TIPOS = ("apenso", "recurso", "correlato")
HIERARQUICOS = ("apenso", "recurso")   # os que levam novidades ao principal
ROTULO = {"apenso": "Apenso", "recurso": "Recurso", "correlato": "Correlato"}
MAX_MOTIVO = 300

SCHEMA = """
CREATE TABLE IF NOT EXISTS processo_vinculos(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  a_numero TEXT NOT NULL,
  b_numero TEXT NOT NULL,
  tipo TEXT NOT NULL,
  motivo TEXT NOT NULL DEFAULT '',
  origem TEXT NOT NULL DEFAULT 'manual',
  criado_por TEXT NOT NULL DEFAULT '',
  criado_em TEXT NOT NULL,
  alterado_por TEXT NOT NULL DEFAULT '',
  alterado_em TEXT,
  removido_em TEXT,
  removido_por TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_vinc_a ON processo_vinculos(a_numero);
CREATE INDEX IF NOT EXISTS ix_vinc_b ON processo_vinculos(b_numero);
"""
# Para apenso/recurso: A é o apenso/recurso e B é o principal. Para correlato a ordem é indiferente.


def migrar(b):
    with b.lock:
        b.conn.executescript(SCHEMA)
        b.conn.commit()


def _numero(b, valor):
    """Aceita id do processo (int) ou texto com um número CNJ; devolve o número no formato padrão."""
    if isinstance(valor, int) and not isinstance(valor, bool):
        p = b.obter(valor)
        if not p:
            raise ErroAgenda("Processo não encontrado.")
        return p["numero"]
    texto = str(valor or "").strip()
    achados = datajud.RE_CNJ_BUSCA.findall(texto)
    if len(achados) != 1:
        raise ErroAgenda("Informe um número de processo no padrão CNJ (NNNNNNN-DD.AAAA.J.TR.OOOO).")
    try:
        return datajud.interpretar_numero(achados[0])["numero"]
    except datajud.ErroNumero as e:
        raise ErroAgenda(str(e))


def _motivo(v, tipo):
    m = " ".join(str(v or "").split())
    if len(m) > MAX_MOTIVO:
        raise ErroAgenda(f"Motivo: no máximo {MAX_MOTIVO} caracteres.")
    if tipo == "correlato" and not m:
        raise ErroAgenda("Informe a razão da correlação (ex.: mesma causa de pedir, mesmo contrato, ação conexa).")
    return m


def _ativos(b):
    return [dict(r) for r in b.conn.execute("SELECT * FROM processo_vinculos WHERE removido_em IS NULL ORDER BY id").fetchall()]


def _pais(vs):
    """número -> lista de números dos principais (só vínculos hierárquicos)."""
    m = {}
    for v in vs:
        if v["tipo"] in HIERARQUICOS:
            m.setdefault(v["a_numero"], []).append(v["b_numero"])
    return m


def _sobe(pais, inicio):
    """Todos os ancestrais de um número (sem repetir, à prova de ciclo)."""
    vistos, fila = set(), list(pais.get(inicio, []))
    while fila:
        n = fila.pop()
        if n in vistos:
            continue
        vistos.add(n)
        fila.extend(pais.get(n, []))
    return vistos


def _ordenado(a, b):
    return tuple(sorted((a, b)))


def _checar_novo(vs, a, b, tipo, ignorar_id=None):
    if a == b:
        raise ErroAgenda("Um processo não pode ser vinculado a ele mesmo.")
    par = _ordenado(a, b)
    for v in vs:
        if v["id"] != ignorar_id and _ordenado(v["a_numero"], v["b_numero"]) == par:
            raise ErroAgenda("Já existe um vínculo entre estes dois processos. Edite o vínculo existente (tipo, motivo ou sentido).")
    if tipo in HIERARQUICOS:
        sem = [v for v in vs if v["id"] != ignorar_id]
        if a in _sobe(_pais(sem), b):
            raise ErroAgenda("Este vínculo criaria um ciclo (o principal já seria apenso/recurso do outro).")


def _dados(v):
    return {k: v[k] for k in ("id", "a_numero", "b_numero", "tipo", "motivo", "origem", "criado_por", "criado_em",
                              "alterado_por", "alterado_em")}


def criar(b, a, b_, tipo, motivo="", por="", origem="manual"):
    """a, b_: id (int) ou número CNJ. Para apenso/recurso: a é o apenso/recurso e b_ é o principal."""
    if tipo not in TIPOS:
        raise ErroAgenda("Tipo de vínculo inválido.")
    with b.lock:
        na, nb = _numero(b, a), _numero(b, b_)
        motivo = _motivo(motivo, tipo)
        _checar_novo(_ativos(b), na, nb, tipo)
        cur = b.conn.execute("INSERT INTO processo_vinculos(a_numero,b_numero,tipo,motivo,origem,criado_por,criado_em) "
                             "VALUES(?,?,?,?,?,?,?)", (na, nb, tipo, motivo, origem if origem in ("manual", "sugestao") else "manual",
                                                      por, agora()))
        b.conn.commit()
        return obter(b, cur.lastrowid)


def obter(b, vid):
    r = b.conn.execute("SELECT * FROM processo_vinculos WHERE id=?", (vid,)).fetchone()
    return dict(r) if r else None


def editar(b, vid, tipo=None, motivo=None, inverter=False, por=""):
    """Muda o tipo, o motivo e/ou o sentido (quem é o principal). Devolve (antes, depois)."""
    with b.lock:
        v = obter(b, vid)
        if not v or v["removido_em"]:
            raise ErroAgenda("Vínculo não encontrado.")
        antes = _dados(v)
        novo_tipo = tipo if tipo else v["tipo"]
        if novo_tipo not in TIPOS:
            raise ErroAgenda("Tipo de vínculo inválido.")
        a, b2 = v["a_numero"], v["b_numero"]
        if inverter:
            a, b2 = b2, a
        novo_motivo = _motivo(v["motivo"] if motivo is None else motivo, novo_tipo)
        _checar_novo(_ativos(b), a, b2, novo_tipo, ignorar_id=vid)
        b.conn.execute("UPDATE processo_vinculos SET a_numero=?, b_numero=?, tipo=?, motivo=?, alterado_por=?, alterado_em=? WHERE id=?",
                       (a, b2, novo_tipo, novo_motivo, por, agora(), vid))
        b.conn.commit()
        return antes, _dados(obter(b, vid))


def remover(b, vid, por=""):
    with b.lock:
        v = obter(b, vid)
        if not v or v["removido_em"]:
            raise ErroAgenda("Vínculo não encontrado.")
        b.conn.execute("UPDATE processo_vinculos SET removido_em=?, removido_por=? WHERE id=?", (agora(), por, vid))
        b.conn.commit()
        return _dados(v)


def restaurar(b, vid, por=""):
    """Desfaz uma remoção (se o vínculo ainda for válido: não pode ter surgido outro entre os mesmos processos)."""
    with b.lock:
        v = obter(b, vid)
        if not v or not v["removido_em"]:
            raise ErroAgenda("Vínculo não encontrado.")
        _checar_novo(_ativos(b), v["a_numero"], v["b_numero"], v["tipo"])
        b.conn.execute("UPDATE processo_vinculos SET removido_em=NULL, removido_por='', alterado_por=?, alterado_em=? WHERE id=?",
                       (por, agora(), vid))
        b.conn.commit()
        return _dados(obter(b, vid))


# ---------------------------------------------------------------- leitura
def _mapa_processos(b):
    """número -> dados do processo + contagem de novidades (andamentos não vistos e publicações novas)."""
    sql = """SELECT p.id, p.numero, p.apelido, p.cliente, p.ativo, p.classe,
               (SELECT COUNT(*) FROM movimentos m WHERE m.processo_id=p.id AND m.visto=0) AS novos,
               (SELECT COUNT(DISTINCT x.grupo) FROM publicacoes x WHERE x.processo_id=p.id AND x.situacao='nova' AND x.cancelada=0) AS pub_novas,
               (SELECT m.nome FROM movimentos m WHERE m.processo_id=p.id ORDER BY m.data_hora DESC, m.id DESC LIMIT 1) AS ultimo_mov,
               (SELECT m.data_hora FROM movimentos m WHERE m.processo_id=p.id ORDER BY m.data_hora DESC, m.id DESC LIMIT 1) AS ultimo_mov_data
             FROM processos p"""
    return {r["numero"]: dict(r) for r in b.conn.execute(sql).fetchall()}


def _situacao(p):
    if p is None:
        return "nao_cadastrado"
    return "ativo" if p["ativo"] else "inativo"


def _outro(procs, numero):
    p = procs.get(numero)
    o = {"numero": numero, "situacao": _situacao(p), "id": None, "apelido": "", "cliente": "", "classe": "",
         "ultimo_mov": "", "ultimo_mov_data": "", "novos": 0, "pub_novas": 0}
    if p:
        o.update({"id": p["id"], "apelido": p["apelido"] or "", "cliente": p["cliente"] or "", "classe": p["classe"] or "",
                  "ultimo_mov": p["ultimo_mov"] or "", "ultimo_mov_data": p["ultimo_mov_data"] or "",
                  "novos": p["novos"], "pub_novas": p["pub_novas"]})
    return o


def do_processo(b, pid):
    """Vínculos de um processo (nos dois sentidos), com o papel de cada um e os dados do outro processo."""
    with b.lock:
        p = b.obter(pid)
        if not p:
            return []
        procs = _mapa_processos(b)
        out = []
        for v in _ativos(b):
            if p["numero"] not in (v["a_numero"], v["b_numero"]):
                continue
            eh_a = v["a_numero"] == p["numero"]
            outro = v["b_numero"] if eh_a else v["a_numero"]
            if v["tipo"] == "correlato":
                papel = "correlato"
            else:
                papel = "filho" if eh_a else "principal"   # filho: ESTE processo é o apenso/recurso do outro
            item = _dados(v)
            rot = ("Correlato" if papel == "correlato" else
                   f"É {v['tipo']} de" if papel == "filho" else f"Tem como {v['tipo']}")
            item.update({"papel": papel, "outro": _outro(procs, outro), "rotulo": rot})
            out.append(item)
        ordem = {"principal": 0, "filho": 1, "correlato": 2}
        out.sort(key=lambda i: (ordem[i["papel"]], i["tipo"], i["id"]))
        return out


def enriquecer(b, lista):
    """Acrescenta a cada processo da listagem: rel_total (nº de vínculos), rel_novos / rel_pub_novas (novidades de apensos e
    recursos, subindo a cadeia até o principal), rel_de (quais processos geraram a novidade), fam (família) e fam_ordem
    (para listar a família em sequência: principal, apensos, recursos, correlatos)."""
    with b.lock:
        vs = _ativos(b)
        if not vs:
            for p in lista:
                p.update({"rel_total": 0, "rel_novos": 0, "rel_pub_novas": 0, "rel_de": [], "fam": "", "fam_ordem": 0})
            return lista
        procs = _mapa_processos(b)
        pais = _pais(vs)
        filhos = {}
        for a, ps in pais.items():
            for pa in ps:
                filhos.setdefault(pa, []).append(a)
        total = {}
        for v in vs:
            total[v["a_numero"]] = total.get(v["a_numero"], 0) + 1
            total[v["b_numero"]] = total.get(v["b_numero"], 0) + 1
        # famílias (componentes conexos, qualquer tipo)
        viz = {}
        for v in vs:
            viz.setdefault(v["a_numero"], set()).add(v["b_numero"])
            viz.setdefault(v["b_numero"], set()).add(v["a_numero"])
        fam, tipo_da_ponta = {}, {}
        for n in sorted(viz):
            if n in fam:
                continue
            comp, fila = set(), [n]
            while fila:
                x = fila.pop()
                if x in comp:
                    continue
                comp.add(x)
                fila.extend(viz[x] - comp)
            raiz = min(comp)
            for x in comp:
                fam[x] = raiz
        for v in vs:
            tipo_da_ponta.setdefault(v["a_numero"], v["tipo"])
        for p in lista:
            n = p["numero"]
            p["rel_total"] = total.get(n, 0)
            p["fam"] = fam.get(n, "")
            if n in viz:
                nivel = len(_sobe(pais, n))
                sub = {"apenso": 1, "recurso": 2, "correlato": 3}.get(tipo_da_ponta.get(n, ""), 0) if n in pais else 0
                p["fam_ordem"] = nivel * 10 + sub
            else:
                p["fam_ordem"] = 0
            # novidades dos descendentes (apensos/recursos, em qualquer nível)
            desc, fila, de = set(), list(filhos.get(n, [])), []
            while fila:
                x = fila.pop()
                if x in desc:
                    continue
                desc.add(x)
                fila.extend(filhos.get(x, []))
            nv = pn = 0
            for x in sorted(desc):
                q = procs.get(x)
                if q and (q["novos"] or q["pub_novas"]):
                    nv += q["novos"]
                    pn += q["pub_novas"]
                    de.append({"numero": x, "id": q["id"], "apelido": q["apelido"] or "", "novos": q["novos"], "pub_novas": q["pub_novas"]})
            p["rel_novos"], p["rel_pub_novas"], p["rel_de"] = nv, pn, de
    return lista


def principais_de(b, numero):
    """Principais (toda a cadeia até o topo) de um processo, para citar no e-mail: [{numero, apelido}]"""
    with b.lock:
        vs = _ativos(b)
        if not vs:
            return []
        procs = _mapa_processos(b)
        return [{"numero": n, "apelido": (procs.get(n) or {}).get("apelido") or ""} for n in sorted(_sobe(_pais(vs), numero))]
