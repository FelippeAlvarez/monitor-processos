"""Testes da v0.8.10 (A): data de ajuizamento, valor da causa, foro pelo número CNJ, dias sem movimentação."""
import datetime as dt
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import app  # noqa: E402
import datajud  # noqa: E402
import foros  # noqa: E402
from test_equipe import Base  # noqa: E402


class Campos(Base):
    def setUp(self):
        super().setUp()
        self.adm = self.admin()
        self.b = app.CTX.banco
        self.pid = self.b.adicionar("0000001-00.2024.8.19.0203", "00000010020248190203", "tjrj", apelido="A", cliente="C")

    def dp(self):
        st, d, _ = self.adm.req("GET", f"/api/processos/{self.pid}/dados")
        self.assertEqual(st, 200)
        return d["processo"]

    def test_data_ajuizamento_do_datajud(self):
        f = [{"grau": "G1", "dataAjuizamento": "2024-03-05T00:00:00.000Z", "dataHoraUltimaAtualizacao": "2024-04-01T10:00:00", "movimentos": []},
             {"grau": "G2", "dataAjuizamento": "20250110000000", "movimentos": []}]
        n = datajud.normalizar(f)
        self.assertEqual(n["data_ajuizamento"], "2024-03-05")
        self.assertEqual(datajud.normalizar([{"movimentos": []}])["data_ajuizamento"], "")
        self.assertEqual(datajud._data_iso("2024-02-31"), "")
        self.b.registrar_resultado(self.pid, "ok", "", n)
        self.assertEqual(self.dp()["data_ajuizamento"], "2024-03-05")
        # consulta sem data não apaga a que já existe
        self.b.registrar_resultado(self.pid, "ok", "", datajud.normalizar([{"movimentos": []}]))
        self.assertEqual(self.dp()["data_ajuizamento"], "2024-03-05")

    def test_valor_da_causa_e_data_manual(self):
        v = self.dp()["versao"]
        st, d, _ = self.adm.req("POST", f"/api/processos/{self.pid}/dados", {"versao": v, "apelido": "A", "cliente": "C", "valor_causa": "R$ 12.345,67", "data_ajuiz_manual": "2023-05-02"})
        self.assertEqual(st, 200, d)
        p = self.dp()
        self.assertEqual((p["valor_causa"], p["data_ajuiz_manual"]), (12345.67, "2023-05-02"))
        lst = [x for x in self.adm.req("GET", "/api/processos")[1] if x["id"] == self.pid][0]
        self.assertEqual((lst["valor_causa"], lst["ajuizamento_exib"]), (12345.67, "2023-05-02"))
        for ruim in ("abc", "-5", "1e400"):
            st, d, _ = self.adm.req("POST", f"/api/processos/{self.pid}/dados", {"versao": self.dp()["versao"], "valor_causa": ruim})
            self.assertEqual(st, 400, ruim)
        st, d, _ = self.adm.req("POST", f"/api/processos/{self.pid}/dados", {"versao": self.dp()["versao"], "data_ajuiz_manual": "2999-01-01"})
        self.assertEqual(st, 400)
        # vazio limpa
        self.adm.req("POST", f"/api/processos/{self.pid}/dados", {"versao": self.dp()["versao"], "valor_causa": ""})
        self.assertIsNone(self.dp()["valor_causa"])

    def test_foro_pelo_numero(self):
        self.assertEqual(foros.foro_de("0000001-00.2024.8.19.0203"), "Regional de Jacarepaguá")
        self.assertEqual(foros.foro_de("00000010020248190001"), "Comarca da Capital")
        self.assertEqual(foros.foro_de("0000001-00.2024.8.19.9999"), "")      # código fora da tabela: não adivinha
        self.assertEqual(foros.foro_de("0000001-00.2024.8.26.0001"), "")      # outro tribunal: sem tabela
        lst = [x for x in self.adm.req("GET", "/api/processos")[1] if x["id"] == self.pid][0]
        self.assertEqual(lst["comarca_exib"], "Regional de Jacarepaguá")
        v = self.dp()["versao"]
        self.adm.req("POST", f"/api/processos/{self.pid}/dados", {"versao": v, "comarca": "Jacarepaguá (manual)"})
        lst = [x for x in self.adm.req("GET", "/api/processos")[1] if x["id"] == self.pid][0]
        self.assertEqual(lst["comarca_exib"], "Jacarepaguá (manual)")      # manual prevalece

    def test_dias_sem_movimentacao(self):
        ha10 = (dt.date.today() - dt.timedelta(days=10)).isoformat()
        n = datajud.normalizar([{"grau": "G1", "movimentos": [{"codigo": 1, "nome": "X", "dataHora": ha10 + "T10:00:00.000Z"}]}])
        self.b.registrar_resultado(self.pid, "ok", "", n)
        lst = [x for x in self.adm.req("GET", "/api/processos")[1] if x["id"] == self.pid][0]
        self.assertEqual((lst["dias_sem_mov"], lst["ultimo_mov_data"]), (10, ha10))


if __name__ == "__main__":
    unittest.main()
