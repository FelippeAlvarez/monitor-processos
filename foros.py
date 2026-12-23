"""Foro/comarca pelo número CNJ (campo OOOO, "unidade de origem"). v0.8.10.

Só entra aqui o que foi CONFERIDO na fonte oficial: a página "Código das Serventias" do TJRJ
(portaltj.tjrj.jus.br/consultas/cod_serventias/cons_cod_serventias; coluna "Numeração Única"), consultada em 23/12/2026.
A leitura completa da página não foi possível a partir do ambiente de desenvolvimento; por isso a tabela abaixo está
INCOMPLETA de propósito (o administrador completa em Configurações > Comarcas, com apoio das pistas do DJEN): código que não consta aqui não é adivinhado — fica em branco e a pessoa informa o foro à mão
(campo Comarca do processo) ou completa esta tabela com a página oficial. Só o TJRJ (J=8, TR=19) tem tabela.
"""
import re

TJRJ = {
    "0001": "Comarca da Capital",
    "0002": "Comarca de Niterói",
    "0037": "Comarca de Nova Friburgo",
    "0038": "Comarca de Nova Iguaçu",
    "0039": "Comarca de Paracambi",
    "0040": "Comarca de Paraíba do Sul",
    "0041": "Comarca de Paraty",
    "0079": "Regional de Itaipava",
    "0202": "Regional de Madureira",
    "0203": "Regional de Jacarepaguá",
    "0206": "Regional de Santa Cruz",
    "0207": "Regional da Ilha do Governador",
    "0208": "Regional do Méier",
    "0209": "Regional da Barra da Tijuca",
}
FONTE = "TJRJ, Código das Serventias (Numeração Única), conferido em 23/12/2026; tabela parcial"


MANUAL = {}  # chave "J.TR.OOOO" -> nome informado pelo administrador (carregado do banco)
SCHEMA = """
CREATE TABLE IF NOT EXISTS foros_manual (
  chave TEXT PRIMARY KEY, nome TEXT NOT NULL, atualizado_por TEXT DEFAULT '', atualizado_em TEXT DEFAULT '');
"""
_RE_FORO = re.compile(r"((?:Comarca|Foro|Regional)\s+(?:d[aeo]s?\s+)?[^,;()]+?)\s*$", re.I)


def chave_de(numero):
    """'J.TR.OOOO' do número CNJ (20 dígitos), ou ''."""
    s = re.sub(r"\D", "", str(numero or ""))
    return f"{s[13]}.{s[14:16]}.{s[16:20]}" if len(s) == 20 else ""


def migrar(b):
    with b.lock:
        b.conn.executescript(SCHEMA)
        b.conn.commit()
        MANUAL.clear()
        MANUAL.update({r["chave"]: r["nome"] for r in b.conn.execute("SELECT chave, nome FROM foros_manual")})


def foro_de(numero):
    """Nome do foro: o informado pelo administrador tem prioridade; depois a tabela conferida do TJRJ; senão ''."""
    ch = chave_de(numero)
    if not ch:
        return ""
    if ch in MANUAL:
        return MANUAL[ch]
    return TJRJ.get(ch[5:], "") if ch.startswith("8.19.") else ""


def sugestao_de_orgao(orgao):
    """Trecho final do nome do órgão que parece foro ('... Regional de Jacarepaguá'); só sugestão, a pessoa confere."""
    m = _RE_FORO.search(" ".join(str(orgao or "").split()))
    return m.group(1).strip() if m else ""


def listar(b):
    """Códigos de foro em uso nos processos cadastrados, com o nome atual, a origem e as pistas dos órgãos
    (DJEN = publicações já coletadas; DataJud = órgão julgador da última consulta)."""
    with b.lock:
        procs = [dict(r) for r in b.conn.execute("SELECT id, numero, orgao FROM processos")]
        pubs = [(r["processo_id"], r["orgao"]) for r in b.conn.execute(
            "SELECT processo_id, orgao FROM publicacoes WHERE orgao<>''")]
    por = {}
    for p in procs:
        ch = chave_de(p["numero"])
        if ch:
            por.setdefault(ch, {"chave": ch, "n": 0, "ids": [], "djen": {}, "datajud": {}})
            d = por[ch]; d["n"] += 1; d["ids"].append(p["id"])
            if p["orgao"]:
                d["datajud"][p["orgao"]] = d["datajud"].get(p["orgao"], 0) + 1
    idch = {p["id"]: chave_de(p["numero"]) for p in procs}
    for pid, org in pubs:
        ch = idch.get(pid)
        if ch in por:
            por[ch]["djen"][org] = por[ch]["djen"].get(org, 0) + 1
    out = []
    for ch, d in sorted(por.items()):
        nome = MANUAL.get(ch) or (TJRJ.get(ch[5:]) if ch.startswith("8.19.") else "") or ""
        origem = "manual" if ch in MANUAL else ("oficial" if nome else "")
        topo = lambda m: [{"orgao": k, "n": v, "sugestao": sugestao_de_orgao(k)} for k, v in sorted(m.items(), key=lambda x: -x[1])[:5]]
        out.append({"chave": ch, "n": d["n"], "nome": nome, "origem": origem, "djen": topo(d["djen"]), "datajud": topo(d["datajud"])})
    out.sort(key=lambda x: (x["origem"] != "", x["chave"]))  # os sem nome primeiro
    return out


def salvar(b, chave, nome, usuario=""):
    chave = str(chave or "").strip()
    if not re.fullmatch(r"\d\.\d{2}\.\d{4}", chave):
        raise ValueError("Código inválido (esperado J.TR.OOOO, ex.: 8.19.0203).")
    nome = " ".join(str(nome or "").split())
    if not nome or len(nome) > 80:
        raise ValueError("Informe o nome do foro (até 80 caracteres).")
    with b.lock:
        b.conn.execute("INSERT INTO foros_manual(chave,nome,atualizado_por,atualizado_em) VALUES(?,?,?,datetime('now')) "
                       "ON CONFLICT(chave) DO UPDATE SET nome=excluded.nome, atualizado_por=excluded.atualizado_por, "
                       "atualizado_em=excluded.atualizado_em", (chave, nome, usuario))
        b.conn.commit()
    MANUAL[chave] = nome


def excluir(b, chave):
    with b.lock:
        b.conn.execute("DELETE FROM foros_manual WHERE chave=?", (str(chave),))
        b.conn.commit()
    MANUAL.pop(str(chave), None)


def verificar_djen(b, chave, consultar, maximo=3):
    """Consulta o DJEN agora para até `maximo` processos do código e devolve os órgãos que o tribunal informa
    (só pistas; nada é salvo). `consultar(numero_limpo)` é dje.consultar (injetável nos testes)."""
    achados, erros = {}, []
    with b.lock:
        nums = [r["numero"] for r in b.conn.execute("SELECT numero FROM processos")]
    nums = [re.sub(r"\D", "", n) for n in nums if chave_de(n) == chave][:maximo]
    for n in nums:
        try:
            for it in consultar(n)[:5]:
                if it.get("orgao"):
                    achados[it["orgao"]] = achados.get(it["orgao"], 0) + 1
        except Exception as e:  # rede/DJEN fora do ar não derruba a tela
            erros.append(str(e)[:120])
    return {"consultados": len(nums), "erros": erros,
            "orgaos": [{"orgao": k, "n": v, "sugestao": sugestao_de_orgao(k)} for k, v in sorted(achados.items(), key=lambda x: -x[1])]}
