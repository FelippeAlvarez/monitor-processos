"""Testes da v0.8.9: o administrador é o responsável pelos processos e passa TAREFAS; o usuário comum só vê (e mexe em) as tarefas dele."""
import datetime as dt
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import app  # noqa: E402
from test_equipe import Base  # noqa: E402

HOJE = dt.date.today()


def dia(n):
    return (HOJE + dt.timedelta(days=n)).isoformat()


class Visibilidade(Base):
    def setUp(self):
        super().setUp()
        self.adm = self.admin()
        self.maria = self.comum(self.adm)
        self.b = app.CTX.banco
        eq = {u["nome"]: u["id"] for u in self.adm.req("GET", "/api/equipe")[1]}
        self.uc, self.um = eq["Chefe"], eq["Maria"]
        self.tipo = {t["nome"]: t["id"] for t in self.adm.req("GET", "/api/tipos-evento")[1]}["Prazo fatal"]
        self.pid = self.b.adicionar("0000001-00.2024.8.19.0001", "00000010020248190001", "tjrj", apelido="Caso A", cliente="A")

    def ev(self, titulo, data, resp, cli=None):
        c = {"titulo": titulo, "tipo_id": self.tipo, "data": data, "processo_id": self.pid, "responsavel_id": resp}
        st, d, _ = (cli or self.adm).req("POST", "/api/eventos", c)
        self.assertEqual(st, 200, d)
        return d["id"]

    def monta(self):
        self.da_maria = self.ev("Da Maria", dia(1), self.um)
        self.do_chefe = self.ev("Do chefe", dia(2), self.uc)
        self.sem = self.ev("Sem dono", dia(3), None)

    def titulos(self, cli, rota="/api/eventos"):
        return [e["titulo"] for e in cli.req("GET", rota)[1]]

    def test_lista_so_as_proprias_e_admin_ve_tudo(self):
        self.monta()
        self.assertEqual(self.titulos(self.maria), ["Da Maria"])
        self.assertEqual(self.titulos(self.adm), ["Da Maria", "Do chefe", "Sem dono"])
        # tentar enxergar a dos outros por filtro não adianta
        self.assertEqual(self.titulos(self.maria, f"/api/eventos?resp={self.uc}"), [])
        self.assertEqual(self.titulos(self.maria, "/api/eventos?resp=sem"), [])
        self.assertEqual(self.titulos(self.maria, f"/api/eventos?processo={self.pid}"), ["Da Maria"])
        self.assertEqual(self.titulos(self.maria, "/api/eventos?q=chefe"), [])

    def test_ics_so_as_proprias(self):
        self.monta()
        st, txt, _ = self.maria.req("GET", "/api/eventos.ics")
        self.assertEqual(st, 200)
        self.assertIn("Da Maria", txt)
        self.assertNotIn("Do chefe", txt)
        self.assertNotIn("Sem dono", txt)
        self.assertIn("Do chefe", self.adm.req("GET", "/api/eventos.ics")[1])

    def test_evento_alheio_nao_existe_para_o_usuario(self):
        self.monta()
        for eid in (self.do_chefe, self.sem):
            self.assertEqual(self.maria.req("GET", f"/api/eventos/{eid}")[0], 404)
            self.assertEqual(self.maria.req("POST", f"/api/eventos/{eid}", {"titulo": "Mexi", "versao": 1})[0], 404)
            self.assertEqual(self.maria.req("POST", f"/api/eventos/{eid}/situacao", {"situacao": "concluido"})[0], 404)
            self.assertEqual(self.maria.req("DELETE", f"/api/eventos/{eid}")[0], 404)
            self.assertEqual(self.adm.req("GET", f"/api/eventos/{eid}")[0], 200)   # continua lá, intacto
        self.assertEqual(self.maria.req("GET", f"/api/eventos/{self.da_maria}")[0], 200)

    def test_criar_e_editar(self):
        c = {"titulo": "Minha tarefa", "tipo_id": self.tipo, "data": dia(4), "processo_id": self.pid}
        st, d, _ = self.maria.req("POST", "/api/eventos", c)               # sem responsável: vira dela
        self.assertEqual(st, 200, d)
        e = self.maria.req("GET", f"/api/eventos/{d['id']}")[1]
        self.assertEqual(e["responsavel_id"], self.um)
        st, d2, _ = self.maria.req("POST", "/api/eventos", dict(c, responsavel_id=self.uc))   # passar tarefa a outro: só o administrador
        self.assertEqual(st, 403, d2)
        self.assertIn("administrador", d2["erro"])
        self.assertEqual(self.maria.req("POST", "/api/eventos", dict(c, responsavel_id=self.um))[0], 200)   # para si mesma pode
        st, d3, _ = self.maria.req("POST", f"/api/eventos/{d['id']}", {"versao": e["versao"], "responsavel_id": self.uc})
        self.assertEqual(st, 403, d3)
        st, d4, _ = self.maria.req("POST", f"/api/eventos/{d['id']}", {"versao": e["versao"], "responsavel_id": None})   # não pode largar a tarefa
        self.assertEqual(st, 403, d4)
        self.assertEqual(self.maria.req("POST", f"/api/eventos/{d['id']}", {"versao": e["versao"], "titulo": "Minha tarefa 2"})[0], 200)

    def test_admin_delega_e_o_usuario_passa_a_ver(self):
        self.monta()
        v = self.adm.req("GET", f"/api/eventos/{self.sem}")[1]["versao"]
        self.assertEqual(self.adm.req("POST", f"/api/eventos/{self.sem}", {"versao": v, "responsavel_id": self.um})[0], 200)
        self.assertEqual(self.titulos(self.maria), ["Da Maria", "Sem dono"])
        v = self.adm.req("GET", f"/api/eventos/{self.da_maria}")[1]["versao"]
        self.assertEqual(self.adm.req("POST", f"/api/eventos/{self.da_maria}", {"versao": v, "responsavel_id": self.uc})[0], 200)   # tirou da Maria
        self.assertEqual(self.titulos(self.maria), ["Sem dono"])

    def test_inicio_e_selo_so_do_usuario(self):
        self.ev("Vencida da Maria", dia(-2), self.um)
        self.ev("Vencida do chefe", dia(-3), self.uc)
        self.ev("Hoje do chefe", dia(0), self.uc)
        a = self.maria.req("GET", "/api/dashboard")[1]["agenda"]
        self.assertEqual((a["vencidos"], a["hoje"]), (1, 0))
        self.assertEqual([e["titulo"] for e in a["lista"]], ["Vencida da Maria"])
        a = self.maria.req("GET", f"/api/dashboard?resp={self.uc}")[1]["agenda"]          # filtro do chefe é ignorado
        self.assertEqual([e["titulo"] for e in a["lista"]], ["Vencida da Maria"])
        a = self.adm.req("GET", "/api/dashboard")[1]["agenda"]
        self.assertEqual((a["vencidos"], a["hoje"]), (2, 1))
        self.assertEqual(self.maria.req("GET", "/api/status")[1]["agenda"], {"vencidos": 1, "hoje": 0})
        self.assertEqual(self.adm.req("GET", "/api/status")[1]["agenda"], {"vencidos": 2, "hoje": 1})

    def test_linha_do_tempo_do_processo_so_com_as_tarefas_dele(self):
        self.monta()
        h = self.maria.req("GET", f"/api/processos/{self.pid}/historico?fonte=evento")[1]
        self.assertEqual([i["titulo"] for i in h["itens"]], ["Da Maria"])
        self.assertEqual(h["contagens"]["evento"], 1)
        h = self.adm.req("GET", f"/api/processos/{self.pid}/historico?fonte=evento")[1]
        self.assertEqual(sorted(i["titulo"] for i in h["itens"]), sorted(["Do chefe", "Da Maria", "Sem dono"]))
        self.assertEqual(h["contagens"]["evento"], 3)

    def test_todos_veem_todos_os_processos(self):
        p2 = self.b.adicionar("0000002-00.2024.8.19.0002", "00000020020248190002", "tjrj", apelido="Caso B")
        nums = {p["id"] for p in self.maria.req("GET", "/api/processos")[1]}
        self.assertTrue({self.pid, p2} <= nums)


if __name__ == "__main__":
    unittest.main()
