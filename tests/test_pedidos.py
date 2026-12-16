"""v0.8.6.2: pedidos de exclusão de processo (não administrador pede; administrador decide)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import datajud  # noqa: E402
import test_equipe  # noqa: E402
import test_vinculos as tv  # noqa: E402


class Pedidos(test_equipe.Base):
    def setUp(self):
        super().setUp()
        self.adm = self.admin()
        self.maria = self.comum(self.adm)
        self.b = test_equipe.app.CTX.banco
        self.pids = []
        for n in (tv.P1, tv.P2, tv.P3):
            i = datajud.interpretar_numero(n)
            self.pids.append(self.b.adicionar(i["numero"], i["limpo"], "tjrj", apelido="Proc " + n[:7]))

    def existe(self, pid):
        return self.b.obter(pid) is not None

    def test_admin_exclui_na_hora(self):
        self.assertEqual(self.adm.req("DELETE", f"/api/processos/{self.pids[0]}")[0], 200)
        self.assertFalse(self.existe(self.pids[0]))

    def test_comum_so_pede_e_processo_continua(self):
        st, d, _ = self.maria.req("DELETE", f"/api/processos/{self.pids[0]}")
        self.assertEqual(st, 200)
        self.assertTrue(d["pendente"])
        self.assertTrue(self.existe(self.pids[0]))
        self.assertEqual(self.maria.req("DELETE", f"/api/processos/{self.pids[0]}")[0], 409)   # pedido duplicado
        lista = self.maria.req("GET", "/api/processos")[1]
        self.assertEqual([p["excl_status"] for p in lista if p["id"] == self.pids[0]], ["pendente"])
        # o admin vê o pedido; o comum não vê pedidos dos outros
        m = self.adm.req("GET", "/api/mensagens")[1]
        self.assertEqual((m["pendentes"], len(m["pedidos"])), (1, 1))
        self.assertEqual(self.maria.req("GET", "/api/mensagens")[1]["pedidos"], [])

    def test_decisoes(self):
        ids = []
        for pid in self.pids:
            ids.append(self.maria.req("DELETE", f"/api/processos/{pid}")[1]["pedido"])
        self.assertEqual(self.maria.req("POST", f"/api/pedidos-exclusao/{ids[0]}/decidir", {"acao": "confirmar"})[0], 403)
        # aguardar: continua na fila, processo intacto
        self.assertEqual(self.adm.req("POST", f"/api/pedidos-exclusao/{ids[0]}/decidir", {"acao": "aguardar", "obs": "ver com a Marina"})[0], 200)
        m = self.adm.req("GET", "/api/mensagens")[1]
        self.assertEqual((m["pendentes"], len(m["pedidos"])), (2, 3))
        self.assertTrue(self.existe(self.pids[0]))
        # recusar: processo intacto e a maria é avisada
        self.assertEqual(self.adm.req("POST", f"/api/pedidos-exclusao/{ids[1]}/decidir", {"acao": "recusar", "obs": "ainda ativo"})[0], 200)
        self.assertTrue(self.existe(self.pids[1]))
        # confirmar: exclui de vez
        self.assertEqual(self.adm.req("POST", f"/api/pedidos-exclusao/{ids[2]}/decidir", {"acao": "confirmar"})[0], 200)
        self.assertFalse(self.existe(self.pids[2]))
        # decidir de novo o que já foi decidido
        self.assertEqual(self.adm.req("POST", f"/api/pedidos-exclusao/{ids[2]}/decidir", {"acao": "recusar"})[0], 400)
        self.assertEqual(self.adm.req("POST", f"/api/pedidos-exclusao/{ids[0]}/decidir", {"acao": "xx"})[0], 400)
        meus = self.maria.req("GET", "/api/mensagens")[1]
        self.assertEqual(meus["resultados"], 2)
        self.assertEqual({x["status"] for x in meus["meus"]}, {"aguardando", "recusado", "confirmado"})
        self.maria.req("POST", "/api/pedidos-exclusao/ciencia", {})
        self.assertEqual(self.maria.req("GET", "/api/mensagens")[1]["resultados"], 0)
        # a recusa permite pedir de novo
        self.assertEqual(self.maria.req("DELETE", f"/api/processos/{self.pids[1]}")[0], 200)

    def test_apps_na_sessao(self):
        d = self.maria.req("GET", "/api/sessao")[1]
        self.assertEqual(len(d["apps"]), 3)
        self.assertTrue(all(a["url"].startswith("https://") for a in d["apps"]))


if __name__ == "__main__":
    unittest.main()
