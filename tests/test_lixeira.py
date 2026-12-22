"""Testes da v0.8.8: lixeira de 30 dias (processos e compromissos) e pergunta ao recadastrar número que está na lixeira."""
import base64
import datetime as dt
import io
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import agenda  # noqa: E402
import app  # noqa: E402
import lixeira  # noqa: E402
from test_equipe import Base  # noqa: E402
from test_vinculos import P1, P2  # noqa: E402

HOJE = dt.date.today()


def dia(n):
    return (HOJE + dt.timedelta(days=n)).isoformat()


class Lixeira(Base):
    def setUp(self):
        super().setUp()
        self.adm = self.admin()
        self.maria = self.comum(self.adm)
        self.b = app.CTX.banco
        self.tipo = self.adm.req("GET", "/api/tipos-evento")[1][0]["id"]

    def cadastrar(self, numero=P1, cli=None):
        st, d, _ = (cli or self.adm).req("POST", "/api/processos", {"numeros": numero, "apelido": "Caso A", "cliente": "Cliente A", "monitorar": False})
        self.assertEqual(st, 200, d)
        return d

    def pid_de(self, numero=P1):
        return next(p["id"] for p in self.adm.req("GET", "/api/processos")[1] if p["numero"] == numero)

    def com_dados(self, pid):
        """Processo com compromisso, anotação e andamento."""
        st, d, _ = self.adm.req("POST", "/api/eventos", {"titulo": "Contestação", "tipo_id": self.tipo, "data": dia(5), "processo_id": pid})
        self.assertEqual(st, 200, d)
        st, d, _ = self.adm.req("POST", f"/api/processos/{pid}/anotacoes", {"texto": "Cliente pediu urgência"})
        self.assertEqual(st, 200, d)
        with self.b.lock:
            self.b.conn.execute("INSERT INTO movimentos(processo_id,chave,nome,data_hora,detectado_em) VALUES(?,?,?,?,?)",
                                (pid, "k1", "Juntada", "2026-01-01T10:00:00", "2026-01-01T10:00:00Z"))
            self.b.conn.commit()
        return d

    def contar(self, tabela, pid):
        return self.b.conn.execute(f"SELECT COUNT(*) FROM {tabela} WHERE processo_id=?", (pid,)).fetchone()[0]

    # ---- processo
    def test_exclusao_guarda_copia_e_restaura_tudo(self):
        self.cadastrar()
        pid = self.pid_de()
        self.com_dados(pid)
        self.assertEqual(self.adm.req("DELETE", f"/api/processos/{pid}")[0], 200)
        self.assertEqual(self.contar("eventos", pid), 0)
        self.assertEqual(self.contar("movimentos", pid), 0)
        itens = self.adm.req("GET", "/api/lixeira")[1]["itens"]
        self.assertEqual(len(itens), 1)
        it = itens[0]
        self.assertEqual((it["tipo"], it["numero"], it["excluido_por"]), ("processo", P1, "Chefe"))
        self.assertEqual((it["resumo"]["eventos"], it["resumo"]["movimentos"], it["resumo"]["anotacoes"]), (1, 1, 1))
        self.assertGreaterEqual(it["dias_restantes"], lixeira.DIAS - 1)
        st, d, _ = self.adm.req("POST", f"/api/lixeira/{it['id']}/restaurar", {})
        self.assertEqual(st, 200, d)
        self.assertEqual(self.pid_de(), pid)   # volta com o mesmo id
        self.assertEqual((self.contar("eventos", pid), self.contar("movimentos", pid), self.contar("anotacoes", pid)), (1, 1, 1))
        self.assertEqual(self.adm.req("GET", "/api/lixeira")[1]["itens"], [])
        ev = self.adm.req("GET", "/api/eventos")[1][0]
        self.assertEqual(ev["titulo"], "Contestação")

    def test_pedido_confirmado_tambem_vai_para_lixeira(self):
        self.cadastrar()
        pid = self.pid_de()
        st, d, _ = self.maria.req("DELETE", f"/api/processos/{pid}", {"motivo": "duplicado"})
        self.assertEqual((st, d.get("pendente")), (200, True))
        self.assertEqual(self.adm.req("GET", "/api/lixeira")[1]["itens"], [])      # só o pedido; nada excluído ainda
        ped = d["pedido"]
        self.assertEqual(self.adm.req("POST", f"/api/pedidos-exclusao/{ped}/decidir", {"acao": "confirmar"})[0], 200)
        it = self.adm.req("GET", "/api/lixeira")[1]["itens"][0]
        self.assertEqual(it["excluido_por"], "Chefe")

    def test_so_admin_ve_e_restaura(self):
        self.cadastrar()
        self.adm.req("DELETE", f"/api/processos/{self.pid_de()}")
        lid = self.adm.req("GET", "/api/lixeira")[1]["itens"][0]["id"]
        self.assertEqual(self.maria.req("GET", "/api/lixeira")[0], 403)
        self.assertEqual(self.maria.req("POST", f"/api/lixeira/{lid}/restaurar", {})[0], 403)
        self.assertEqual(self.maria.req("DELETE", f"/api/lixeira/{lid}")[0], 403)
        self.assertEqual(self.novo().req("GET", "/api/lixeira")[0], 401)

    def test_recadastro_pergunta_em_vez_de_recadastrar(self):
        self.cadastrar()
        pid = self.pid_de()
        self.com_dados(pid)
        self.adm.req("DELETE", f"/api/processos/{pid}")
        # 1) sem decisão: não cadastra e informa o que há na lixeira
        st, d, _ = self.maria.req("POST", "/api/processos", {"numeros": P1 + " " + P2, "monitorar": False})
        self.assertEqual(st, 200, d)
        self.assertEqual(d["adicionados"], [P2])                       # o outro número segue normal
        self.assertEqual([x["numero"] for x in d["na_lixeira"]], [P1])
        self.assertEqual(d["na_lixeira"][0]["resumo"]["eventos"], 1)
        self.assertEqual(d["na_lixeira"][0]["excluido_por"], "Chefe")
        self.assertEqual([p["numero"] for p in self.adm.req("GET", "/api/processos")[1]], [P2])
        # 2) usuário escolhe "recadastrar do zero": entra limpo, sem compromissos nem anotações antigos
        st, d, _ = self.maria.req("POST", "/api/processos", {"numeros": P1, "monitorar": False, "recadastrar_lixeira": [P1]})
        self.assertEqual((st, d["adicionados"], d["na_lixeira"]), (200, [P1], []))
        novo = self.pid_de()
        self.assertNotEqual(novo, pid)
        self.assertEqual((self.contar("eventos", novo), self.contar("anotacoes", novo), self.contar("movimentos", novo)), (0, 0, 0))
        # 3) a cópia antiga continua na lixeira, mas não pode ser restaurada por cima do cadastro novo
        lid = self.adm.req("GET", "/api/lixeira")[1]["itens"][0]["id"]
        st, d, _ = self.adm.req("POST", f"/api/lixeira/{lid}/restaurar", {})
        self.assertEqual(st, 400)
        self.assertIn("já está cadastrado", d["erro"])
        self.assertEqual(self.adm.req("DELETE", f"/api/lixeira/{lid}")[0], 200)
        self.assertEqual(self.adm.req("GET", "/api/lixeira")[1]["itens"], [])

    def test_numero_ja_cadastrado_continua_repetido(self):
        self.cadastrar()
        st, d, _ = self.adm.req("POST", "/api/processos", {"numeros": P1})
        self.assertEqual((d["repetidos"], d["na_lixeira"]), ([P1], []))

    def test_importacao_nao_recadastra_o_que_esta_na_lixeira(self):
        self.cadastrar()
        self.adm.req("DELETE", f"/api/processos/{self.pid_de()}")
        csv = f"numero\n{P1}\n{P2}\n".encode()
        corpo = {"conteudo_b64": base64.b64encode(csv).decode(), "nome": "lista.csv", "simular": True}
        st, d, _ = self.adm.req("POST", "/api/importar", corpo)
        self.assertEqual(st, 200, d)
        self.assertEqual((d["novos"], d["na_lixeira"], d["na_lixeira_ignorados"], d["na_lixeira_amostra"]), (1, 1, 1, [P1]))
        corpo["simular"] = False
        d = self.adm.req("POST", "/api/importar", corpo)[1]
        self.assertEqual(d["adicionados"], 1)
        self.assertEqual([p["numero"] for p in self.adm.req("GET", "/api/processos")[1]], [P2])
        corpo["recadastrar_lixeira"] = True
        d = self.adm.req("POST", "/api/importar", corpo)[1]
        self.assertEqual(d["adicionados"], 1)
        self.assertEqual(sorted(p["numero"] for p in self.adm.req("GET", "/api/processos")[1]), sorted([P1, P2]))

    # ---- compromisso
    def test_compromisso_excluido_vai_para_lixeira_e_volta(self):
        self.cadastrar()
        pid = self.pid_de()
        st, d, _ = self.maria.req("POST", "/api/eventos", {"titulo": "Audiência", "tipo_id": self.tipo, "data": dia(9), "processo_id": pid})
        eid = d["id"]
        self.maria.req("POST", f"/api/eventos/{eid}/situacao", {"situacao": "concluido", "obs": "feito"})
        self.assertEqual(self.maria.req("DELETE", f"/api/eventos/{eid}")[0], 200)
        it = self.adm.req("GET", "/api/lixeira")[1]["itens"][0]
        self.assertEqual((it["tipo"], it["titulo"], it["numero"], it["excluido_por"]), ("evento", "Audiência", P1, "Maria"))
        self.assertEqual(self.adm.req("GET", "/api/eventos?situacao=todos")[1], [])
        self.assertEqual(self.adm.req("POST", f"/api/lixeira/{it['id']}/restaurar", {})[0], 200)
        ev = self.adm.req("GET", f"/api/eventos/{eid}")[1]
        self.assertEqual((ev["titulo"], ev["situacao"]), ("Audiência", "concluido"))
        self.assertTrue(ev["log"])   # o histórico do compromisso voltou junto

    def test_compromisso_sem_o_processo_nao_restaura(self):
        self.cadastrar()
        pid = self.pid_de()
        eid = self.adm.req("POST", "/api/eventos", {"titulo": "X1", "tipo_id": self.tipo, "data": dia(2), "processo_id": pid})[1]["id"]
        self.adm.req("DELETE", f"/api/eventos/{eid}")
        self.adm.req("DELETE", f"/api/processos/{pid}")
        itens = {i["tipo"]: i for i in self.adm.req("GET", "/api/lixeira")[1]["itens"]}
        st, d, _ = self.adm.req("POST", f"/api/lixeira/{itens['evento']['id']}/restaurar", {})
        self.assertEqual(st, 400)
        self.assertIn("Restaure o processo primeiro", d["erro"])
        self.assertEqual(self.adm.req("POST", f"/api/lixeira/{itens['processo']['id']}/restaurar", {})[0], 200)
        self.assertEqual(self.adm.req("POST", f"/api/lixeira/{itens['evento']['id']}/restaurar", {})[0], 200)

    def test_tipo_de_compromisso_removido_nao_impede_restaurar(self):
        self.cadastrar()
        pid = self.pid_de()
        t = self.adm.req("POST", "/api/tipos-evento", {"nome": "Mediação", "cor": "#112233"})[1]["id"]
        eid = self.adm.req("POST", "/api/eventos", {"titulo": "Mediar", "tipo_id": t, "data": dia(2), "processo_id": pid})[1]["id"]
        self.adm.req("DELETE", f"/api/eventos/{eid}")
        self.assertEqual(self.adm.req("DELETE", f"/api/tipos-evento/{t}")[0], 200)   # sem uso, exclui
        lid = self.adm.req("GET", "/api/lixeira")[1]["itens"][0]["id"]
        self.assertEqual(self.adm.req("POST", f"/api/lixeira/{lid}/restaurar", {})[0], 200)
        self.assertEqual(self.adm.req("GET", f"/api/eventos/{eid}")[1]["titulo"], "Mediar")

    # ---- prazo de 30 dias
    def test_purga_so_apaga_o_vencido(self):
        self.cadastrar(P1)
        self.cadastrar(P2)
        for n in (P1, P2):
            self.adm.req("DELETE", f"/api/processos/{self.pid_de(n)}")
        a, b = [i["id"] for i in self.adm.req("GET", "/api/lixeira")[1]["itens"]]
        with self.b.lock:
            self.b.conn.execute("UPDATE lixeira SET expira_em='2020-01-01T00:00:00Z' WHERE id=?", (a,))
            self.b.conn.commit()
        self.assertEqual(lixeira.purgar(self.b), 1)
        self.assertEqual([i["id"] for i in self.adm.req("GET", "/api/lixeira")[1]["itens"]], [b])
        self.assertEqual(lixeira.purgar(self.b), 0)

    def test_expiracao_e_de_30_dias(self):
        self.cadastrar()
        self.adm.req("DELETE", f"/api/processos/{self.pid_de()}")
        r = self.b.conn.execute("SELECT excluido_em, expira_em FROM lixeira").fetchone()
        f = "%Y-%m-%dT%H:%M:%SZ"
        dif = dt.datetime.strptime(r["expira_em"], f) - dt.datetime.strptime(r["excluido_em"], f)
        self.assertEqual(dif.days, 30)

    def test_banco_sem_lixeira_continua_excluindo(self):
        """Bancos isolados (testes) sem a tabela não podem quebrar a exclusão."""
        pid = self.b.adicionar(P1, "".join(c for c in P1 if c.isdigit()), "tjrj")
        with self.b.lock:
            self.b.conn.execute("DROP TABLE lixeira")
            self.b.conn.commit()
        self.b.remover(pid, "Chefe")
        self.assertIsNone(self.b.obter(pid))

    def test_lixeira_entra_no_backup(self):
        self.cadastrar()
        self.adm.req("DELETE", f"/api/processos/{self.pid_de()}")
        import backup
        import sqlite3
        arq = backup.fazer_backup(self.b, Path(self.tmp.name) / "bk", 3)
        c = sqlite3.connect(str(arq))
        self.assertEqual(c.execute("SELECT COUNT(*) FROM lixeira").fetchone()[0], 1)
        c.close()


if __name__ == "__main__":
    unittest.main()
