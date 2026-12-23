"""Testes da v0.8.10 (C e D): relatório de processos personalizável, xlsx, modelos e pauta de diligências."""
import datetime as dt
import io
import json
import sys
import unittest
import xml.dom.minidom
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import app  # noqa: E402
import datajud  # noqa: E402
import xlsx  # noqa: E402
from test_equipe import Base  # noqa: E402

HOJE = dt.date.today()
dia = lambda n: (HOJE + dt.timedelta(days=n)).isoformat()  # noqa: E731


class Cliente(Base):
    def setUp(self):
        super().setUp()
        self.adm = self.admin()
        self.maria = self.comum(self.adm)
        self.b = app.CTX.banco
        eq = {u["nome"]: u["id"] for u in self.adm.req("GET", "/api/equipe")[1]}
        self.uc, self.um = eq["Chefe"], eq["Maria"]
        self.p1 = self.b.adicionar("0000001-00.2024.8.19.0203", "00000010020248190203", "tjrj", apelido="Alfa", cliente="Sicoob Teste")
        self.p2 = self.b.adicionar("0000002-00.2023.8.19.0001", "00000020020238190001", "tjrj", apelido="Beta", cliente="Outro Cliente", monitorar=False)
        self.p3 = self.b.adicionar("0000003-00.2022.8.26.0100", "00000030020228260100", "tjsp", apelido="Gama", cliente="Sicoob Teste")
        ha = lambda n: (HOJE - dt.timedelta(days=n)).isoformat()  # noqa: E731
        self.b.registrar_resultado(self.p1, "ok", "", datajud.normalizar([{"grau": "G1", "dataAjuizamento": "2024-02-10T00:00:00.000Z", "classe": {"nome": "Execução"},
            "movimentos": [{"codigo": 1, "nome": "Juntada", "dataHora": ha(5) + "T10:00:00.000Z"}]}]))
        self.b.registrar_resultado(self.p2, "ok", "", datajud.normalizar([{"grau": "G1", "dataAjuizamento": "2023-06-01T00:00:00.000Z", "classe": {"nome": "Monitória"},
            "movimentos": [{"codigo": 1, "nome": "Sentença", "dataHora": ha(100) + "T10:00:00.000Z"}]}]))
        self.b.arquivar = None

    def rel(self, cli, **cfg):
        st, d, _ = cli.req("POST", "/api/relatorios/processos", cfg)
        self.assertEqual(st, 200, d)
        return d

    def test_colunas_escolhidas_e_filtros(self):
        d = self.rel(self.maria, colunas=["numero", "foro", "ajuizamento", "dias_sem_mov"], filtros={"situacao": "todos"})
        self.assertEqual([c["chave"] for c in d["colunas"]], ["numero", "foro", "ajuizamento", "dias_sem_mov"])
        self.assertEqual(d["total"], 3)
        por = {l[0]: l for l in d["linhas"]}
        self.assertEqual(por["0000001-00.2024.8.19.0203"][1:], ["Regional de Jacarepaguá", "2024-02-10", 5])
        d = self.rel(self.adm, colunas=["numero"], filtros={"cliente": "sicoob"})
        self.assertEqual(d["total"], 2)
        d = self.rel(self.adm, colunas=["numero"], filtros={"monitorado": "nao"})
        self.assertEqual([l[0] for l in d["linhas"]], ["0000002-00.2023.8.19.0001"])
        d = self.rel(self.adm, colunas=["numero"], filtros={"sem_mov_min": 30})
        self.assertEqual([l[0] for l in d["linhas"]], ["0000002-00.2023.8.19.0001"])
        d = self.rel(self.adm, colunas=["numero"], filtros={"ajuiz_de": "2024-01-01"})
        self.assertEqual([l[0] for l in d["linhas"]], ["0000001-00.2024.8.19.0203"])
        d = self.rel(self.adm, colunas=["numero"], filtros={"tribunal": "tjsp"})
        self.assertEqual(d["total"], 1)

    def test_ordem_e_validacoes(self):
        d = self.rel(self.adm, colunas=["numero", "ajuizamento"], ordem="ajuizamento", dir="desc")
        self.assertEqual([l[1] for l in d["linhas"]][:2], ["2024-02-10", "2023-06-01"])   # sem data (p3) por último
        for ruim in ({"colunas": ["responsavel"]}, {"colunas": []}, {"colunas": ["numero"], "filtros": {"ajuiz_de": "xx"}},
                     {"colunas": ["numero"], "filtros": {"sem_mov_min": "abc"}}):
            st, d, _ = self.adm.req("POST", "/api/relatorios/processos", ruim)
            self.assertEqual(st, 400, ruim)
        self.assertNotIn("responsavel", [c["chave"] for c in self.adm.req("GET", "/api/relatorios/colunas")[1]["colunas"]])

    def test_xlsx_valido(self):
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", self.adm.porta, timeout=10)
        c.request("POST", "/api/relatorios/processos", body=json.dumps({"colunas": ["numero", "valor_causa", "ajuizamento"], "formato": "xlsx"}),
                  headers={"Host": f"127.0.0.1:{self.adm.porta}", "Content-Type": "application/json", "Cookie": self.adm.cookie})
        r = c.getresponse(); raw = r.read()
        self.assertEqual(r.status, 200)
        self.assertIn("attachment", r.getheader("Content-Disposition"))
        z = zipfile.ZipFile(io.BytesIO(raw))
        for nome in z.namelist():
            xml.dom.minidom.parseString(z.read(nome))
        self.assertIn("xl/worksheets/sheet1.xml", z.namelist())
        self.assertIn("0000001-00.2024.8.19.0203", z.read("xl/worksheets/sheet1.xml").decode())

    def test_gerador_escapa_e_nao_quebra(self):
        z = zipfile.ZipFile(io.BytesIO(xlsx.gerar([{"nome": "A/B:C", "cabecalho": ["X & <Y>"], "colunas": [{"t": "N"}, {"t": "V", "tipo": "moeda"}],
                                                   "linhas": [["=1+1 \x00 <b>", 5], ["ok", None]]}, {"nome": "A/B:C", "colunas": [{"t": "N"}], "linhas": []}])))
        for nome in z.namelist():
            xml.dom.minidom.parseString(z.read(nome))
        self.assertIn("&lt;b&gt;", z.read("xl/worksheets/sheet1.xml").decode())

    def test_modelos(self):
        cfg = {"colunas": ["numero", "foro"], "filtros": {"cliente": "x"}}
        st, d, _ = self.maria.req("POST", "/api/relatorios/modelos", {"tipo": "processos", "nome": "Meu modelo", "config": cfg})
        self.assertEqual(st, 200, d)
        mid = d["id"]
        lst = self.adm.req("GET", "/api/relatorios/modelos?tipo=processos")[1]
        self.assertEqual([m["nome"] for m in lst], ["Meu modelo"])
        # outro usuário comum não sobrescreve nem exclui o da Maria; o admin pode
        self.assertEqual(self.adm.req("DELETE", f"/api/relatorios/modelos/{mid}")[0], 200)
        self.assertEqual(self.maria.req("POST", "/api/relatorios/modelos", {"tipo": "processos", "nome": "x", "config": cfg})[0], 400)

    def test_pauta(self):
        tipos = {t["nome"]: t for t in self.adm.req("GET", "/api/tipos-evento")[1]}
        self.assertEqual((tipos["Audiência"]["exige_presenca"], tipos["Prazo fatal"]["exige_presenca"]), (1, 0))

        def ev(titulo, tipo, n, hora, resp, **x):
            c = {"titulo": titulo, "tipo_id": tipos[tipo]["id"], "data": dia(n), "hora": hora, "responsavel_id": resp, "processo_id": self.p1}
            c.update(x)
            st, d, _ = self.adm.req("POST", "/api/eventos", c)
            self.assertEqual(st, 200, d)
            return d["id"]
        ev("Audiência A", "Audiência", 2, "14:00", self.um, modalidade="presencial", local="Fórum Central")
        ev("Perícia B", "Perícia", 2, "14:30", self.um, modalidade="virtual")
        ev("Prazo", "Prazo fatal", 2, "10:00", self.um)
        ev("Audiência sem hora", "Audiência", 3, "", self.uc)
        ev("Audiência do chefe", "Audiência", 4, "09:00", self.uc, modalidade="hibrida", local="https://x.example/sala")
        st, d, _ = self.adm.req("POST", "/api/relatorios/pauta", {"de": dia(0), "ate": dia(10)})
        self.assertEqual(st, 200, d)
        tit = [l[4] for l in d["linhas"]]
        self.assertEqual(tit, ["Audiência A", "Perícia B", "Audiência do chefe"])     # só tipos que exigem presença, só com hora
        self.assertEqual(d["sem_hora"], 1)
        self.assertEqual(d["conflitos"], 2)
        self.assertIn("conflito de horário", d["linhas"][0][11])
        self.assertIn("falta o link", d["linhas"][1][11])
        self.assertEqual(d["linhas"][0][1:3], [("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")[(HOJE + dt.timedelta(days=2)).weekday()], "14:00"])
        # usuário comum: só o que enxerga (as dele)
        d = self.maria.req("POST", "/api/relatorios/pauta", {"de": dia(0), "ate": dia(10)})[1]
        self.assertEqual([l[4] for l in d["linhas"]], ["Audiência A", "Perícia B"])
        d = self.adm.req("POST", "/api/relatorios/pauta", {"de": dia(0), "ate": dia(10), "so_com_hora": False})[1]
        self.assertEqual(d["total"], 4)
        # xlsx e validações
        st, raw, _ = self.adm.req("POST", "/api/relatorios/pauta", {"de": dia(0), "ate": dia(10), "formato": "xlsx"})
        self.assertEqual(st, 200)
        self.assertEqual(self.adm.req("POST", "/api/relatorios/pauta", {"de": "xx"})[0], 400)
        self.assertEqual(self.adm.req("POST", "/api/relatorios/pauta", {"de": dia(5), "ate": dia(1)})[0], 400)

    def test_modalidade_valida_e_tipo_presenca(self):
        tipos = {t["nome"]: t["id"] for t in self.adm.req("GET", "/api/tipos-evento")[1]}
        st, d, _ = self.adm.req("POST", "/api/eventos", {"titulo": "Xx", "tipo_id": tipos["Audiência"], "data": dia(1), "modalidade": "teletransporte"})
        self.assertEqual(st, 400)
        st, d, _ = self.adm.req("POST", "/api/tipos-evento", {"nome": "Sessão de julgamento", "cor": "#112233", "exige_presenca": True})
        self.assertEqual(st, 200)
        t = [x for x in self.adm.req("GET", "/api/tipos-evento")[1] if x["nome"] == "Sessão de julgamento"][0]
        self.assertEqual(t["exige_presenca"], 1)
        self.adm.req("POST", f"/api/tipos-evento/{t['id']}", {"exige_presenca": False})
        t = [x for x in self.adm.req("GET", "/api/tipos-evento")[1] if x["nome"] == "Sessão de julgamento"][0]
        self.assertEqual(t["exige_presenca"], 0)


if __name__ == "__main__":
    unittest.main()
