"""Testes da v0.8.9.1: tarefa visível para várias pessoas/todos; concluída continua na agenda e pode ser editada/excluída."""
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
D = (HOJE + dt.timedelta(days=3)).isoformat()


class Compartilhada(Base):
    def setUp(self):
        super().setUp()
        self.adm = self.admin()
        self.maria = self.comum(self.adm)
        eq = {u["nome"]: u["id"] for u in self.adm.req("GET", "/api/equipe")[1]}
        self.uc, self.um = eq["Chefe"], eq["Maria"]
        self.tipo = {t["nome"]: t["id"] for t in self.adm.req("GET", "/api/tipos-evento")[1]}["Prazo fatal"]
        self.b = app.CTX.banco
        # terceira pessoa
        st, d, _ = self.adm.req("POST", "/api/usuarios", {"usuario": "joao", "nome": "João", "email": "j@e.com", "perfil": "usuario", "senha": "provisoria-123"})
        self.assertEqual(st, 200, d)
        self.uj = {u["nome"]: u["id"] for u in self.adm.req("GET", "/api/equipe")[1]}["João"]

    def tarefa(self, cli, **extra):
        c = {"titulo": "Tarefa X", "tipo_id": self.tipo, "data": D}
        c.update(extra)
        st, d, _ = cli.req("POST", "/api/eventos", c)
        self.assertEqual(st, 200, d)
        return d["id"]

    def titulos(self, cli):
        return [e["titulo"] for e in cli.req("GET", "/api/eventos")[1]]

    def test_admin_ve_tudo_que_o_usuario_cria(self):
        self.tarefa(self.maria, titulo="Da Maria")
        self.assertIn("Da Maria", self.titulos(self.adm))
        self.assertEqual(self.adm.req("GET", "/api/eventos?resp=%d" % self.um)[1][0]["titulo"], "Da Maria")

    def test_visivel_para_pessoas_escolhidas(self):
        eid = self.tarefa(self.adm, responsavel_id=self.uc, titulo="Do chefe")
        self.assertEqual(self.titulos(self.maria), [])
        st, d, _ = self.adm.req("POST", f"/api/eventos/{eid}", {"versao": 1, "visivel_para": [self.um]})
        self.assertEqual(st, 200, d)
        self.assertEqual(self.titulos(self.maria), ["Do chefe"])
        e = self.maria.req("GET", f"/api/eventos/{eid}")[1]
        self.assertEqual([x["id"] for x in e["visivel_para"]], [self.um])
        self.assertFalse(e["pode_mexer"])
        # leitura apenas: não edita, não conclui, não exclui
        self.assertEqual(self.maria.req("POST", f"/api/eventos/{eid}", {"versao": 2, "titulo": "Mudei"})[0], 403)
        self.assertEqual(self.maria.req("POST", f"/api/eventos/{eid}/situacao", {"situacao": "concluido"})[0], 403)
        self.assertEqual(self.maria.req("DELETE", f"/api/eventos/{eid}")[0], 403)
        # tirar a visibilidade
        self.adm.req("POST", f"/api/eventos/{eid}", {"versao": 2, "visivel_para": []})
        self.assertEqual(self.titulos(self.maria), [])
        self.assertEqual(self.maria.req("GET", f"/api/eventos/{eid}")[0], 404)

    def test_visivel_para_todos(self):
        eid = self.tarefa(self.adm, responsavel_id=self.uc, visivel_todos=True, titulo="Geral")
        self.assertEqual(self.titulos(self.maria), ["Geral"])
        e = self.adm.req("GET", f"/api/eventos/{eid}")[1]
        self.assertTrue(e["visivel_todos"])
        self.adm.req("POST", f"/api/eventos/{eid}", {"versao": 1, "visivel_todos": False})
        self.assertEqual(self.titulos(self.maria), [])

    def test_usuario_compartilha_a_propria_tarefa_com_varios(self):
        eid = self.tarefa(self.maria, titulo="Minha", visivel_para=[self.uj, self.uc])
        e = self.adm.req("GET", f"/api/eventos/{eid}")[1]
        self.assertEqual(sorted(x["id"] for x in e["visivel_para"]), sorted([self.uj, self.uc]))
        self.assertEqual(self.maria.req("POST", f"/api/eventos/{eid}", {"versao": 1, "visivel_todos": True})[0], 200)
        # pessoa inexistente
        self.assertEqual(self.maria.req("POST", f"/api/eventos/{eid}", {"versao": 2, "visivel_para": [9999]})[0], 400)

    def test_compartilhada_entra_no_selo_e_na_linha_do_tempo(self):
        pid = self.b.adicionar("0000001-00.2024.8.19.0001", "00000010020248190001", "tjrj")
        self.tarefa(self.adm, responsavel_id=self.uc, visivel_todos=True, titulo="Geral", processo_id=pid, data=HOJE.isoformat())
        self.assertEqual(self.maria.req("GET", "/api/status")[1]["agenda"]["hoje"], 1)
        itens = self.maria.req("GET", f"/api/processos/{pid}/historico?fontes=evento")[1]
        self.assertEqual([i["titulo"] for i in itens["itens"]], ["Geral"])

    def test_concluida_continua_listada_e_pode_ser_editada_e_excluida(self):
        eid = self.tarefa(self.maria, titulo="Feita")
        self.maria.req("POST", f"/api/eventos/{eid}/situacao", {"situacao": "concluido"})
        lst = self.maria.req("GET", "/api/eventos")[1]
        self.assertEqual([(e["titulo"], e["situacao"]) for e in lst], [("Feita", "concluido")])   # filtro padrão mantém concluídas
        st, d, _ = self.maria.req("POST", f"/api/eventos/{eid}", {"versao": 2, "titulo": "Feita (corrigida)"})
        self.assertEqual(st, 200, d)
        self.assertEqual(self.maria.req("GET", f"/api/eventos/{eid}")[1]["situacao"], "concluido")
        self.assertEqual(self.maria.req("DELETE", f"/api/eventos/{eid}")[0], 200)

    def test_lixeira_restaura_visibilidade(self):
        eid = self.tarefa(self.adm, responsavel_id=self.uc, visivel_para=[self.um], titulo="Lixo")
        self.assertEqual(self.adm.req("DELETE", f"/api/eventos/{eid}")[0], 200)
        itens = self.adm.req("GET", "/api/lixeira")[1]
        lid = [i for i in (itens["itens"] if isinstance(itens, dict) else itens) if i["tipo"] == "evento"][0]["id"]
        st, d, _ = self.adm.req("POST", f"/api/lixeira/{lid}/restaurar", {})
        self.assertEqual(st, 200, d)
        self.assertEqual(self.titulos(self.maria), ["Lixo"])


if __name__ == "__main__":
    unittest.main()
