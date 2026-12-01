"""v0.8.5: sugestões de vínculo a partir dos textos guardados, aceitar/recusar e relatório de diagnóstico."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import vinculos  # noqa: E402
from test_equipe import Base  # noqa: E402
from test_vinculos import P1, R1, P2, R2, P3, R3, P4, R4, NAO_CAD, cad  # noqa: E402


class Sug(Base):
    def setUp(self):
        super().setUp()
        self.adm = self.admin()
        self.maria = self.comum(self.adm)
        import app
        self.b = app.CTX.banco
        self.ids = {n: cad(self.b, n) for n in (P1, R1, P2, R2, P3, R3)}

    def pub(self, numero, texto, pub_id="x"):
        self.b.conn.execute("INSERT INTO publicacoes(processo_id,pub_id,data_disp,texto,detectado_em,grupo,situacao) VALUES(?,?,?,?,?,?,?)",
                            (self.ids[numero], pub_id + numero, "2026-11-20", texto, "2026-11-20T10:00:00Z", "g" + pub_id + numero, "nova"))
        self.b.conn.commit()

    def mov(self, numero, nome, compl="", k="m"):
        self.b.conn.execute("INSERT INTO movimentos(processo_id,chave,nome,complementos,data_hora,detectado_em) VALUES(?,?,?,?,?,?)",
                            (self.ids[numero], k + numero, nome, compl, "2026-11-20T10:00:00", "2026-11-20T10:00:00Z"))
        self.b.conn.commit()

    def sugs(self):
        return self.maria.req("GET", "/api/vinculos/sugestoes")[1]

    def test_agravo_cita_processo_de_origem(self):
        self.pub(R1, "Agravo de instrumento. Processo de origem nº %s, 3ª Vara Cível. Intime-se o agravado." % P1)
        d = self.sugs()
        self.assertEqual(len(d["itens"]), 1)
        s = d["itens"][0]
        self.assertEqual((s["a"], s["b"], s["tipo"], s["confianca"]), (R1, P1, "recurso", "alta"))
        self.assertIn("processo de origem", s["evidencias"][0]["pistas"])

    def test_principal_cita_o_agravo_pela_instancia(self):
        self.pub(P1, "Tomem ciência da interposição de agravo de instrumento, autuado sob o nº %s." % R1)
        s = self.sugs()["itens"][0]
        self.assertEqual((s["a"], s["b"], s["tipo"], s["confianca"]), (R1, P1, "recurso", "media"))  # 0000 = 2º grau = o recurso

    def test_sem_pista_vira_correlato_fraco_e_ignora_proprio_e_invalido(self):
        self.mov(P2, "Juntada de petição", "Ver também %s e %s e %s" % (P3, P2, "0000001-00.2024.8.19.0001"))
        d = self.sugs()
        self.assertEqual([(i["tipo"], i["confianca"]) for i in d["itens"]], [("correlato", "baixa")])
        self.assertEqual({d["itens"][0]["a"], d["itens"][0]["b"]}, {P2, P3})

    def test_apenso(self):
        self.pub(P2, "Embargos à execução apensados ao processo principal nº %s." % P1)
        s = self.sugs()["itens"][0]
        self.assertEqual((s["a"], s["b"], s["tipo"]), (P2, P1, "apenso"))

    def test_numero_nao_cadastrado_e_sugerido(self):
        self.pub(P1, "Distribuído por dependência ao processo nº %s." % NAO_CAD)
        s = self.sugs()["itens"][0]
        self.assertEqual(s["b_info"]["situacao"] if s["b"] == NAO_CAD else s["a_info"]["situacao"], "nao_cadastrado")

    def test_aceitar_cria_marcado_como_sugestao_e_some_da_lista(self):
        self.pub(R1, "Processo de origem nº %s. Agravo." % P1)
        s = self.sugs()["itens"][0]
        st, d, _ = self.maria.req("POST", "/api/vinculos/sugestoes/aceitar", {"itens": [{"a": s["a"], "b": s["b"], "tipo": "recurso", "motivo": ""}]})
        self.assertEqual((st, d["criados"], d["erros"]), (200, 1, []))
        v = self.maria.req("GET", f"/api/processos/{self.ids[R1]}/vinculos")[1]["itens"][0]
        self.assertEqual(v["origem"], "sugestao")
        self.assertEqual(self.sugs()["itens"], [])
        aud = self.adm.req("GET", "/api/auditoria")[1]
        itens = aud["itens"] if isinstance(aud, dict) else aud
        self.assertTrue(any("(sugestão aceita)" in x["detalhe"] for x in itens))

    def test_aceitar_correlato_sem_razao_da_erro_sem_derrubar_o_lote(self):
        self.mov(P2, "Juntada", "Ver %s e %s" % (P3, R3))
        itens = [{"a": P2, "b": P3, "tipo": "correlato", "motivo": ""}, {"a": P2, "b": R3, "tipo": "correlato", "motivo": "mesma causa"}]
        d = self.maria.req("POST", "/api/vinculos/sugestoes/aceitar", {"itens": itens})[1]
        self.assertEqual((d["criados"], len(d["erros"])), (1, 1))

    def test_recusar_nao_volta_e_remover_vinculo_tambem_nao_reaparece(self):
        self.pub(R1, "Processo de origem nº %s." % P1)
        s = self.sugs()["itens"][0]
        d = self.maria.req("POST", "/api/vinculos/sugestoes/recusar", {"itens": [{"a": s["a"], "b": s["b"]}]})[1]
        self.assertEqual(d["recusadas"], 1)
        self.assertEqual(self.sugs()["itens"], [])
        # vínculo criado e depois desfeito também não volta a ser sugerido
        self.pub(R2, "Processo de origem nº %s." % P2)
        vid = self.maria.req("POST", "/api/vinculos", {"a": R2, "b": P2, "tipo": "recurso"})[1]["vinculo"]["id"]
        self.maria.req("DELETE", f"/api/vinculos/{vid}")
        self.assertEqual(self.sugs()["itens"], [])

    def test_so_le_processos_ativos(self):
        self.pub(R1, "Processo de origem nº %s." % P1)
        self.b.definir_ativo([self.ids[R1]], False)
        self.assertEqual(self.sugs()["itens"], [])

    def test_relatorio_diagnostico(self):
        self.pub(R1, "Processo de origem nº %s. Agravo." % P1)           # par 1: citado
        self.maria.req("POST", "/api/vinculos", {"a": R1, "b": P1, "tipo": "recurso"})
        self.maria.req("POST", "/api/vinculos", {"a": R2, "b": P2, "tipo": "recurso"})  # par 2: textos não citam
        self.mov(P3, "Despacho", "nada a ver")
        st, corpo, h = self.maria.req("GET", "/api/vinculos/diagnostico")
        txt = corpo if isinstance(corpo, str) else corpo.decode("utf-8") if isinstance(corpo, (bytes, bytearray)) else str(corpo)
        self.assertIn("attachment", h.get("Content-Disposition", ""))
        self.assertIn("SIM, citado 1 vez", txt)
        self.assertIn("NÃO aparece nos textos guardados", txt)
        self.assertIn("SEM TEXTO NENHUM", txt)
        self.assertIn(P1, txt)


if __name__ == "__main__":
    unittest.main()
