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
import datetime as dt
import re
import unicodedata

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
CREATE TABLE IF NOT EXISTS processo_vinculos_recusas(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  a_numero TEXT NOT NULL,
  b_numero TEXT NOT NULL,
  por TEXT NOT NULL DEFAULT '',
  em TEXT NOT NULL,
  UNIQUE(a_numero, b_numero)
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


# ================================================================ v0.8.5: sugestões a partir dos textos já guardados
# Só LÊ andamentos (DataJud) e publicações (DJEN) que já estão no banco. Nada é vinculado sem a aceitação de uma pessoa.
_FILHO = ("processo de origem", "autos de origem", "originari", "autos principais", "processo principal", "apensad", "apenso ao",
          "por dependencia", "dependencia ao")
_APENSO = ("apensad", "apenso", "incidente", "embargos", "impugnacao")
_RECURSO = ("agravo", "recurso", "apelacao", "instrumento")
MAX_SUGESTOES = 300


def _sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFD", t or "") if unicodedata.category(c) != "Mn").lower()


def _orgao(numero):
    return numero[-4:]


def _analisar(texto, proprio):
    """Números CNJ válidos citados no texto (diferentes do próprio) com o contexto. Devolve lista de dicts."""
    achados = []
    for m in datajud.RE_CNJ_BUSCA.finditer(texto or ""):
        try:
            n = datajud.interpretar_numero(m.group(0))["numero"]
        except datajud.ErroNumero:
            continue
        if n == proprio:
            continue
        ini, fim = max(0, m.start() - 140), min(len(texto), m.end() + 80)
        trecho = " ".join(texto[ini:fim].split())
        ctx = _sem_acento(trecho)
        cues_f = [c for c in _FILHO if c in ctx]
        cues_a = [c for c in _APENSO if c in ctx]
        cues_r = [c for c in _RECURSO if c in ctx]
        if cues_a and not cues_r or any(c in ("apensad", "apenso ao") for c in cues_f):
            tipo = "apenso"
        elif cues_r:
            tipo = "recurso"
        else:
            tipo = "correlato"
        sentido, conf = None, "baixa"
        if tipo != "correlato":
            if cues_f:
                sentido, conf = "este_filho", "alta"
            elif tipo == "recurso" and (_orgao(n) == "0000") != (_orgao(proprio) == "0000"):
                sentido, conf = ("este_principal" if _orgao(n) == "0000" else "este_filho"), "media"
            else:
                conf = "media"
        achados.append({"numero": n, "tipo": tipo, "sentido": sentido, "confianca": conf,
                        "pistas": cues_f + [c for c in cues_a + cues_r if c not in cues_f], "trecho": trecho[:220]})
    return achados


def _textos(b):
    """[(processo_numero, processo_id, fonte, data, texto)] dos processos ativos."""
    out = []
    for r in b.conn.execute("""SELECT p.numero, p.id, m.nome, m.complementos, m.data_hora FROM movimentos m
                               JOIN processos p ON p.id=m.processo_id WHERE p.ativo=1""").fetchall():
        out.append((r["numero"], r["id"], "andamento", r["data_hora"] or "", (r["nome"] or "") + " " + (r["complementos"] or "")))
    for r in b.conn.execute("""SELECT p.numero, p.id, x.texto, x.data_disp FROM publicacoes x
                               JOIN processos p ON p.id=x.processo_id WHERE p.ativo=1 AND x.cancelada=0""").fetchall():
        out.append((r["numero"], r["id"], "publicação", r["data_disp"] or "", r["texto"] or ""))
    return out


def _evidencias(b):
    """Todas as ocorrências, agrupadas por par de processos. Devolve (pares, n_textos, n_processos_com_texto)."""
    pares, usados, com_texto = {}, 0, set()
    for num, pid, fonte, data, texto in _textos(b):
        if not texto.strip():
            continue
        usados += 1
        com_texto.add(num)
        for a in _analisar(texto, num):
            if a["tipo"] != "correlato" and a["sentido"] == "este_principal":
                fa, fb = a["numero"], num
            elif a["tipo"] != "correlato":
                fa, fb = num, a["numero"]          # este é o filho (ou sentido incerto: vira "este é o filho")
            else:
                fa, fb = tuple(sorted((num, a["numero"])))
            chave = tuple(sorted((num, a["numero"])))
            g = pares.setdefault(chave, {"a": fa, "b": fb, "tipo": a["tipo"], "confianca": a["confianca"],
                                         "sentido_incerto": a["tipo"] != "correlato" and a["sentido"] is None, "evid": []})
            ordem = {"baixa": 0, "media": 1, "alta": 2}
            if ordem[a["confianca"]] > ordem[g["confianca"]]:
                g.update({"a": fa, "b": fb, "tipo": a["tipo"], "confianca": a["confianca"],
                          "sentido_incerto": a["tipo"] != "correlato" and a["sentido"] is None})
            g["evid"].append({"em": num, "fonte": fonte, "data": (data or "")[:10], "pistas": a["pistas"], "trecho": a["trecho"]})
    return pares, usados, len(com_texto)


def _decididos(b):
    """Pares já vinculados (ativos ou removidos) ou recusados: não voltam a ser sugeridos."""
    out = set()
    for r in b.conn.execute("SELECT a_numero, b_numero FROM processo_vinculos").fetchall():
        out.add(tuple(sorted((r["a_numero"], r["b_numero"]))))
    for r in b.conn.execute("SELECT a_numero, b_numero FROM processo_vinculos_recusas").fetchall():
        out.add(tuple(sorted((r["a_numero"], r["b_numero"]))))
    return out


def sugerir(b):
    with b.lock:
        pares, n_textos, n_proc = _evidencias(b)
        decididos = _decididos(b)
        procs = _mapa_processos(b)
        itens = []
        for chave, g in pares.items():
            if chave in decididos:
                continue
            itens.append({"a": g["a"], "b": g["b"], "tipo": g["tipo"], "confianca": g["confianca"],
                          "sentido_incerto": g["sentido_incerto"], "ocorrencias": len(g["evid"]),
                          "a_info": _outro(procs, g["a"]), "b_info": _outro(procs, g["b"]),
                          "evidencias": g["evid"][:3]})
        ordem = {"alta": 0, "media": 1, "baixa": 2}
        itens.sort(key=lambda i: (ordem[i["confianca"]], -i["ocorrencias"], i["a"]))
        return {"itens": itens[:MAX_SUGESTOES], "total": len(itens), "textos": n_textos, "processos_com_texto": n_proc}


def recusar(b, pares, por=""):
    n = 0
    with b.lock:
        for p in pares[:200]:
            try:
                x, y = sorted((_numero(b, p.get("a")), _numero(b, p.get("b"))))
            except ErroAgenda:
                continue
            c = b.conn.execute("INSERT OR IGNORE INTO processo_vinculos_recusas(a_numero,b_numero,por,em) VALUES(?,?,?,?)",
                               (x, y, por, agora()))
            n += c.rowcount
        b.conn.commit()
    return n


def relatorio_diagnostico(b, versao=""):
    """Texto para você conferir (e me enviar): o que os textos guardados dizem sobre vínculos. Não grava nada."""
    with b.lock:
        pares, n_textos, n_proc = _evidencias(b)
        procs = _mapa_processos(b)
        ativos = [p for p in procs.values() if p["ativo"]]
        sem_texto = [p for p in ativos if p["numero"] not in {e["em"] for g in pares.values() for e in g["evid"]}]
        cont = {r["processo_id"]: (r["m"], r["pb"]) for r in b.conn.execute(
            "SELECT p.id AS processo_id, (SELECT COUNT(*) FROM movimentos WHERE processo_id=p.id) AS m, "
            "(SELECT COUNT(*) FROM publicacoes WHERE processo_id=p.id AND cancelada=0) AS pb FROM processos p").fetchall()}
        vs = _ativos(b)
        decididos = _decididos(b)
    L = ["RELATÓRIO DE DIAGNÓSTICO DE VÍNCULOS (Monitor de Processos %s)" % versao,
         "Gerado em %s. Lê apenas andamentos e publicações já guardados; não consulta o DJEN nem grava nada." % dt.datetime.now().strftime("%d/%m/%Y %H:%M"),
         "ATENÇÃO: este arquivo contém trechos de publicações. Confira antes de enviar a terceiros.",
         "",
         "RESUMO",
         "- Processos ativos: %d | textos analisados: %d (de %d processos com algum texto)" % (len(ativos), n_textos, n_proc),
         "- Pares de processos citados nos textos: %d | vínculos já cadastrados: %d" % (len(pares), len(vs)),
         "", "1) OS VÍNCULOS QUE VOCÊ JÁ CADASTROU: os textos guardados citam o outro processo?"]
    if not vs:
        L.append("   (nenhum vínculo cadastrado)")
    for v in vs:
        g = pares.get(tuple(sorted((v["a_numero"], v["b_numero"]))))
        L.append("- %s: %s e %s -> %s" % (v["tipo"], v["a_numero"], v["b_numero"],
                 "SIM, citado %d vez(es); sugestão seria: %s (confiança %s)" % (len(g["evid"]), g["tipo"], g["confianca"]) if g else "NÃO aparece nos textos guardados"))
        for e in (g["evid"][:2] if g else []):
            L.append("     [%s %s, em %s] %s" % (e["fonte"], e["data"], e["em"], e["trecho"]))
    L += ["", "2) PARES CITADOS NOS TEXTOS (ainda sem vínculo)"]
    n = 0
    for chave, g in sorted(pares.items(), key=lambda kv: (-len(kv[1]["evid"]), kv[0])):
        if chave in decididos:
            continue
        n += 1
        L.append("- %s e %s | tipo sugerido: %s | confiança: %s%s | citações: %d | %s" % (
            g["a"], g["b"], g["tipo"], g["confianca"], " | sentido incerto" if g["sentido_incerto"] else "", len(g["evid"]),
            "o outro processo ESTÁ cadastrado" if all(x in procs for x in (g["a"], g["b"])) else "um deles NÃO está cadastrado"))
        for e in g["evid"][:2]:
            L.append("     [%s %s, em %s; pistas: %s] %s" % (e["fonte"], e["data"], e["em"], ", ".join(e["pistas"]) or "nenhuma", e["trecho"]))
    if not n:
        L.append("   (nenhum)")
    L += ["", "3) PROCESSOS ATIVOS SEM NENHUM PAR CITADO NOS TEXTOS (andamentos / publicações guardados)"]
    for p in sorted(sem_texto, key=lambda p: p["numero"])[:300]:
        m, pb = cont.get(p["id"], (0, 0))
        L.append("- %s%s: %d andamento(s), %d publicação(ões)%s" % (p["numero"], " (" + p["apelido"] + ")" if p["apelido"] else "", m, pb,
                 "  <- SEM TEXTO NENHUM: não dá para concluir nada" if not m and not pb else ""))
    return "\n".join(L) + "\n"
