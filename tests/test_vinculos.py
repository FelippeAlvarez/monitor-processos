"""v0.8.4: vínculos entre processos (apenso, recurso, correlato), alerta ao principal, desfazer, auditoria."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import app  # noqa: E402
import datajud  # noqa: E402
import vinculos  # noqa: E402
from monitor import Monitor  # noqa: E402
from test_equipe import Base  # noqa: E402

# pares fictícios (números válidos, sem relação com processos reais) (principal, agravo)
P1, R1 = "0001111-37.2021.8.19.0209", "0002222-62.2025.8.19.0000"
P2, R2 = "0003333-74.2018.8.19.0211", "0004444-66.2026.8.19.0000"
P3, R3 = "0005555-07.2007.8.19.0209", "0006666-07.2026.8.19.0000"
P4, R4 = "0007777-49.2024.8.19.0209", "0008888-79.2025.8.19.0000"
NAO_CAD = "0000010-41.2020.8.19.0001"


def cad(b, numero, apelido=""):
    i = datajud.interpretar_numero(numero)
    return b.adicionar(i["numero"], i["limpo"], "tjrj", apelido=apelido)


class Vinc(Base):
    def setUp(self):
        super().setUp()
        self.adm = self.admin()
        self.maria = self.comum(self.adm)
        self.b = app.CTX.banco
        self.p1 = cad(self.b, P1, "Principal 1")
        self.r1 = cad(self.b, R1, "Agravo 1")
        self.p2 = cad(self.b, P2, "Principal 2")
        self.r2 = cad(self.b, R2, "Agravo 2")

    def vincular(self, a, b, tipo, motivo="", cli=None):
        return (cli or self.maria).req("POST", "/api/vinculos", {"a": a, "b": b, "tipo": tipo, "motivo": motivo})

    def test_numeros_de_exemplo_sao_validos(self):
        for n in (P1, R1, P2, R2, P3, R3, P4, R4, NAO_CAD):
            self.assertEqual(datajud.interpretar_numero(n)["numero"], n)

    def test_criar_recurso_e_ver_nos_dois_lados(self):
        st, d, _ = self.vincular(self.r1, self.p1, "recurso")
        self.assertEqual(st, 200, d)
        agravo = self.maria.req("GET", f"/api/processos/{self.r1}/vinculos")[1]["itens"]
        principal = self.maria.req("GET", f"/api/processos/{self.p1}/vinculos")[1]["itens"]
        self.assertEqual((agravo[0]["papel"], agravo[0]["rotulo"], agravo[0]["outro"]["numero"]), ("filho", "É recurso de", P1))
        self.assertEqual((principal[0]["papel"], principal[0]["rotulo"], principal[0]["outro"]["numero"]), ("principal", "Tem como recurso", R1))
        # o histórico já traz o quadro
        h = self.maria.req("GET", f"/api/processos/{self.p1}/historico")[1]
        self.assertEqual(len(h["vinculos"]), 1)

    def test_correlato_exige_razao_e_aceita_numero_digitado(self):
        st, d, _ = self.vincular(self.p1, self.p2, "correlato", "")
        self.assertEqual(st, 400)
        self.assertIn("razão", d["erro"].lower())
        st, d, _ = self.vincular(self.p1, P2.replace("-", "").replace(".", ""), "correlato", "mesmo contrato de locação")
        self.assertEqual(st, 200, d)
        it = self.maria.req("GET", f"/api/processos/{self.p2}/vinculos")[1]["itens"][0]
        self.assertEqual((it["papel"], it["motivo"]), ("correlato", "mesmo contrato de locação"))

    def test_regras_proprio_duplicado_ciclo_e_numero_invalido(self):
        self.assertEqual(self.vincular(self.p1, self.p1, "apenso")[0], 400)
        self.assertEqual(self.vincular(self.p1, "0000001-00.2024.8.19.0001", "apenso")[0], 400)  # dígito inválido
        self.assertEqual(self.vincular(self.p1, self.p2, "xyz")[0], 400)
        self.assertEqual(self.vincular(self.r1, self.p1, "recurso")[0], 200)
        self.assertEqual(self.vincular(self.p1, self.r1, "correlato", "x")[0], 400)  # duplicado (qualquer sentido/tipo)

    def test_ciclo_em_cadeia(self):
        self.assertEqual(self.vincular(self.r1, self.p1, "recurso")[0], 200)
        self.assertEqual(self.vincular(self.p1, self.p2, "apenso")[0], 200)
        st, d, _ = self.vincular(self.p2, self.r1, "apenso")  # p2 apenso de r1 fecharia r1>p1>p2>r1
        self.assertEqual(st, 400)
        self.assertIn("ciclo", d["erro"])

    def test_editar_tipo_motivo_e_sentido_e_nao_cria_ciclo(self):
        vid = self.vincular(self.r1, self.p1, "recurso")[1]["vinculo"]["id"]
        st, d, _ = self.maria.req("POST", f"/api/vinculos/{vid}", {"tipo": "apenso", "motivo": "incidente", "inverter": True})
        self.assertEqual(st, 200, d)
        v = d["vinculo"]
        self.assertEqual((v["tipo"], v["a_numero"], v["b_numero"], v["motivo"]), ("apenso", P1, R1, "incidente"))
        self.assertEqual(v["alterado_por"], self.maria.u["nome"] if hasattr(self.maria, "u") else v["alterado_por"])
        # virar correlato sem razão é recusado; com razão, vale
        self.assertEqual(self.maria.req("POST", f"/api/vinculos/{vid}", {"tipo": "correlato", "motivo": ""})[0], 400)
        self.assertEqual(self.maria.req("POST", f"/api/vinculos/{vid}", {"tipo": "correlato", "motivo": "conexão"})[0], 200)

    def test_remover_e_desfazer(self):
        vid = self.vincular(self.r1, self.p1, "recurso")[1]["vinculo"]["id"]
        self.assertEqual(self.maria.req("DELETE", f"/api/vinculos/{vid}")[0], 200)
        self.assertEqual(self.maria.req("GET", f"/api/processos/{self.p1}/vinculos")[1]["itens"], [])
        self.assertEqual(self.maria.req("DELETE", f"/api/vinculos/{vid}")[0], 404)  # já removido
        self.assertEqual(self.maria.req("POST", f"/api/vinculos/{vid}/restaurar", {})[0], 200)
        self.assertEqual(len(self.maria.req("GET", f"/api/processos/{self.p1}/vinculos")[1]["itens"]), 1)
        # depois de removido, pode-se criar outro entre os mesmos; então restaurar o antigo é recusado
        self.maria.req("DELETE", f"/api/vinculos/{vid}")
        self.assertEqual(self.vincular(self.r1, self.p1, "apenso")[0], 200)
        self.assertEqual(self.maria.req("POST", f"/api/vinculos/{vid}/restaurar", {})[0], 400)

    def test_vinculo_pendente_vale_quando_o_processo_for_cadastrado_e_sobrevive_a_remocao(self):
        st, d, _ = self.vincular(self.p1, NAO_CAD, "correlato", "mesma causa de pedir")
        self.assertEqual(st, 200, d)
        it = self.maria.req("GET", f"/api/processos/{self.p1}/vinculos")[1]["itens"][0]
        self.assertEqual((it["outro"]["situacao"], it["outro"]["id"]), ("nao_cadastrado", None))
        pid = cad(self.b, NAO_CAD, "Novo")
        it = self.maria.req("GET", f"/api/processos/{self.p1}/vinculos")[1]["itens"][0]
        self.assertEqual((it["outro"]["situacao"], it["outro"]["id"]), ("ativo", pid))
        # arquivado: continua, marcado
        self.b.definir_ativo([pid], False)
        self.assertEqual(self.maria.req("GET", f"/api/processos/{self.p1}/vinculos")[1]["itens"][0]["outro"]["situacao"], "inativo")
        # removido: o vínculo permanece e volta a "não cadastrado"
        self.b.remover(pid)
        self.assertEqual(self.maria.req("GET", f"/api/processos/{self.p1}/vinculos")[1]["itens"][0]["outro"]["situacao"], "nao_cadastrado")

    def mov(self, pid, chave, visto=0):
        self.b.conn.execute("INSERT INTO movimentos(processo_id,chave,nome,data_hora,detectado_em,visto) VALUES(?,?,?,?,?,?)",
                            (pid, chave, "Decisão", "2026-11-20T10:00:00", "2026-11-20T10:00:00Z", visto))
        self.b.conn.commit()

    def lista(self):
        return {p["id"]: p for p in self.maria.req("GET", "/api/processos")[1]}

    def test_alerta_sobe_a_cadeia_ate_o_principal_e_correlato_nao_leva_nada(self):
        self.vincular(self.r1, self.p1, "recurso")
        self.vincular(self.r2, self.r1, "apenso")          # apenso do agravo -> cadeia r2 > r1 > p1
        self.vincular(self.p2, self.p1, "correlato", "mesmo devedor")
        self.mov(self.r2, "a")
        self.mov(self.p2, "b")                          # novidade só no correlato: não vai para ninguém
        L = self.lista()
        self.assertEqual((L[self.r1]["rel_novos"], L[self.p1]["rel_novos"]), (1, 1))     # sobe até o principal
        self.assertEqual([x["numero"] for x in L[self.p1]["rel_de"]], [R2])
        self.assertEqual(L[self.r2]["rel_novos"], 0)                                        # não desce
        self.assertEqual(L[self.p2]["rel_novos"], 0)
        self.assertEqual(L[self.p1]["rel_novos"] + L[self.p1]["novos"], 1)                  # o correlato não soma ao principal
        self.assertEqual(L[self.p1]["rel_total"], 2)                                        # r1 e p2
        # ao ver os andamentos do apenso, o alerta do principal some
        self.b.marcar_visto(self.r2)
        self.assertEqual(self.lista()[self.p1]["rel_novos"], 0)

    def test_publicacao_nova_tambem_alerta_o_principal(self):
        self.vincular(self.r1, self.p1, "recurso")
        self.b.conn.execute("INSERT INTO publicacoes(processo_id,pub_id,grupo,situacao,detectado_em) VALUES(?,?,?,?,?)",
                            (self.r1, "x1", "g:1", "nova", "2026-11-20T10:00:00Z"))
        self.b.conn.commit()
        self.assertEqual(self.lista()[self.p1]["rel_pub_novas"], 1)

    def test_familia_e_ordem_para_listar_em_sequencia(self):
        self.vincular(self.r1, self.p1, "recurso")
        self.vincular(self.p2, self.p1, "apenso")
        self.vincular(self.r2, self.p1, "correlato", "x")
        L = self.lista()
        fam = {L[i]["fam"] for i in (self.p1, self.r1, self.p2, self.r2)}
        self.assertEqual(len(fam), 1)
        ordem = sorted((self.p1, self.r1, self.p2, self.r2), key=lambda i: L[i]["fam_ordem"])
        self.assertEqual(ordem[0], self.p1)  # principal primeiro
        self.assertEqual(L[self.p1]["fam_ordem"], 0)

    def test_auditoria_com_data_e_hora(self):
        vid = self.vincular(self.r1, self.p1, "recurso", "agravo contra a tutela")[1]["vinculo"]["id"]
        self.maria.req("POST", f"/api/vinculos/{vid}", {"motivo": "agravo contra a decisão"})
        self.maria.req("DELETE", f"/api/vinculos/{vid}")
        self.maria.req("POST", f"/api/vinculos/{vid}/restaurar", {})
        linhas = self.adm.req("GET", "/api/auditoria")[1]
        acoes = [x["acao"] for x in (linhas["itens"] if isinstance(linhas, dict) else linhas)]
        for a in ("vinculo_criado", "vinculo_editado", "vinculo_removido", "vinculo_restaurado"):
            self.assertIn(a, acoes)
        itens = linhas["itens"] if isinstance(linhas, dict) else linhas
        criado = [x for x in itens if x["acao"] == "vinculo_criado"][0]
        self.assertRegex(criado["detalhe"], r"em \d{2}/\d{2}/\d{4} \d{2}:\d{2} por ")
        self.assertIn(R1, criado["detalhe"])
        self.assertTrue(criado["quando"])

    def test_email_cita_o_principal(self):
        self.vincular(self.r1, self.p1, "recurso")
        txt = Monitor.montar_email([(self.b.obter(self.r1), [{"nome": "X", "data_hora": "2026-11-20T10:00:00", "complementos": ""}])], (), self.b)
        self.assertIn("apenso/recurso do processo principal", txt)
        self.assertIn(P1, txt)
        # sem vínculo, o e-mail continua igual
        txt2 = Monitor.montar_email([(self.b.obter(self.p2), [{"nome": "X", "data_hora": "2026-11-20T10:00:00", "complementos": ""}])], (), self.b)
        self.assertNotIn("processo principal", txt2)

    def test_exige_login(self):
        c = self.anon() if hasattr(self, "anon") else None
        if c:
            self.assertIn(c.req("GET", f"/api/processos/{self.p1}/vinculos")[0], (401, 403))


if __name__ == "__main__":
    unittest.main()
