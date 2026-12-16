"""v0.8.6.3: cadastro de feriados (incluir/editar/excluir), abrangência por tribunal e feriados móveis."""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import datajud  # noqa: E402
import prazos  # noqa: E402
import test_equipe  # noqa: E402
import test_vinculos as tv  # noqa: E402


class Moveis(unittest.TestCase):
    def test_pascoa_conhecida(self):
        for ano, esp in ((2025, "2025-04-20"), (2026, "2026-04-05"), (2027, "2027-03-28"), (2028, "2028-04-16"), (2030, "2030-04-21")):
            self.assertEqual(prazos.pascoa(ano).isoformat(), esp)

    def test_qualquer_das_tres_datas_calcula_as_outras(self):
        for tipo, d in (("pascoa", "2027-03-28"), ("carnaval", "2027-02-09"), ("corpus", "2027-05-27")):
            m = prazos.moveis_a_partir_de(tipo, d)
            self.assertEqual((m["carnaval_segunda"].isoformat(), m["quarta_cinzas"].isoformat(), m["sexta_santa"].isoformat()),
                             ("2027-02-08", "2027-02-10", "2027-03-26"))
            self.assertEqual(m["corpus"].isoformat(), "2027-05-27")

    def test_data_errada_e_recusada(self):
        with self.assertRaises(prazos.ErroPrazo):
            prazos.moveis_a_partir_de("carnaval", "2027-02-08")   # segunda, não terça
        with self.assertRaises(prazos.ErroPrazo):
            prazos.moveis_a_partir_de("pascoa", "2027-03-21")     # domingo, mas não é a Páscoa de 2027
        with self.assertRaises(prazos.ErroPrazo):
            prazos.moveis_a_partir_de("corpus", "2027-05-28")

    def test_escopo_por_tribunal_no_calculo(self):
        extras = [{"data": "2027-02-08", "nome": "Carnaval", "tribunais": ["tjrj"]},
                  {"data": "2027-02-09", "nome": "Carnaval", "tribunais": ["tjrj"]},
                  {"data": "2027-02-10", "nome": "Cinzas", "tribunais": ["tjrj"]}]
        d0 = dt.date(2027, 2, 5)
        self.assertEqual(prazos.calcular(d0, 5, prazos.Calendario(extras, tribunal="tjrj"))["vencimento"], "2027-02-18")
        self.assertEqual(prazos.calcular(d0, 5, prazos.Calendario(extras, tribunal="tjsp"))["vencimento"], "2027-02-15")
        self.assertEqual(prazos.calcular(d0, 5, prazos.Calendario(extras))["vencimento"], "2027-02-15")   # sem tribunal: só nacionais
        # lista antiga em texto continua valendo como nacional
        self.assertEqual(prazos.calcular(d0, 5, prazos.Calendario(["2027-02-08 Carnaval", "2027-02-09 Carnaval", "2027-02-10 Cinzas"]))["vencimento"], "2027-02-18")


class Api(test_equipe.Base):
    def setUp(self):
        super().setUp()
        self.adm = self.admin()
        self.maria = self.comum(self.adm)

    def lista(self):
        return self.adm.req("GET", "/api/feriados")[1]["feriados"]

    def test_incluir_editar_excluir(self):
        st, f, _ = self.adm.req("POST", "/api/feriados", {"data": "2027-02-08", "nome": "Carnaval", "abrangencia": "nacional"})
        self.assertEqual(st, 200)
        self.assertEqual(f["tribunais"], [])
        self.assertEqual(self.adm.req("POST", "/api/feriados", {"data": "2027-02-08", "nome": "Carnaval", "abrangencia": "nacional"})[0], 409)
        st, g, _ = self.adm.req("POST", f"/api/feriados/{f['id']}", {"data": "2027-02-08", "nome": "Carnaval (segunda)", "abrangencia": "tribunais", "tribunais": ["tjrj", "trt1"]})
        self.assertEqual((st, g["tribunais"]), (200, ["tjrj", "trt1"]))
        self.assertEqual([x["nome"] for x in self.lista()], ["Carnaval (segunda)"])
        self.assertEqual(self.adm.req("DELETE", f"/api/feriados/{f['id']}")[0], 200)
        self.assertEqual(self.lista(), [])
        self.assertEqual(self.adm.req("DELETE", f"/api/feriados/{f['id']}")[0], 404)

    def test_validacoes_e_permissao(self):
        ruins = ({"data": "xx", "nome": "A", "abrangencia": "nacional"}, {"data": "2027-02-08", "nome": "", "abrangencia": "nacional"},
                 {"data": "2027-02-08", "nome": "A", "abrangencia": "tribunais", "tribunais": []},
                 {"data": "2027-02-08", "nome": "A", "abrangencia": "tribunais", "tribunais": ["tjxx"]})
        for r in ruins:
            self.assertEqual(self.adm.req("POST", "/api/feriados", r)[0], 400, r)
        self.assertEqual(self.maria.req("POST", "/api/feriados", {"data": "2027-02-08", "nome": "A", "abrangencia": "nacional"})[0], 403)
        self.assertEqual(self.maria.req("GET", "/api/feriados")[0], 200)

    def test_moveis_previa_e_inclusao_sem_duplicar(self):
        corpo = {"tipo": "carnaval", "data": "2027-02-09", "abrangencia": "tribunais", "tribunais": ["tjrj"], "incluir": {"carnaval": True, "sexta_santa": True, "corpus": False}}
        st, r, _ = self.adm.req("POST", "/api/feriados/moveis", corpo)
        self.assertEqual((st, r["incluidos"], len(r["dias"])), (200, 0, 4))   # prévia: nada gravado
        self.assertEqual(self.lista(), [])
        self.assertIn("2027-02-10", [d["data"] for d in r["dias"]])          # Quarta de Cinzas sempre
        r = self.adm.req("POST", "/api/feriados/moveis", dict(corpo, salvar=True))[1]
        self.assertEqual(r["incluidos"], 4)
        r = self.adm.req("POST", "/api/feriados/moveis", dict(corpo, salvar=True))[1]
        self.assertEqual(r["incluidos"], 0)
        self.assertEqual(len(self.lista()), 4)
        self.assertEqual(self.adm.req("POST", "/api/feriados/moveis", dict(corpo, data="2027-02-08"))[0], 400)

    def test_prazo_usa_tribunal_do_numero(self):
        self.adm.req("POST", "/api/feriados/moveis", {"tipo": "carnaval", "data": "2027-02-09", "abrangencia": "tribunais", "tribunais": ["tjrj"], "salvar": True,
                                                    "incluir": {"carnaval": True, "sexta_santa": False, "corpus": False}})
        base = {"data": "2027-02-05", "dias": 5}
        rj = self.adm.req("POST", "/api/prazo", dict(base, numero=tv.P1))[1]      # número do TJRJ
        sem = self.adm.req("POST", "/api/prazo", base)[1]
        self.assertEqual((rj["vencimento"], rj["tribunal"]), ("2027-02-18", "tjrj"))
        self.assertEqual(sem["vencimento"], "2027-02-15")
        self.assertIn("Tribunal não identificado", sem["memoria"][-1])
        dias = self.adm.req("GET", "/api/calendario/dias?de=2027-02-07&ate=2027-02-11")[1]
        self.assertTrue(any("TJRJ" in d["feriado"] for d in dias))            # o calendário mostra o escopo

    def test_lista_antiga_vira_cadastro_nacional(self):
        self.adm.req("POST", "/api/config", {"prazos": {"feriados_extras": "2027-02-08 Carnaval"}})
        l = self.lista()
        self.assertEqual([(x["data"], x["nome"], x["tribunais"]) for x in l], [("2027-02-08", "Carnaval", [])])
        self.assertEqual(test_equipe.app.CTX.config.dados["prazos"]["feriados_extras"], [])


if __name__ == "__main__":
    unittest.main()
