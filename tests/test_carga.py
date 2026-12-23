"""Testes da v0.8.8: carga de trabalho por usuário (agenda prevista e relatório do passado)."""
import datetime as dt
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import app  # noqa: E402
import carga  # noqa: E402
from test_equipe import Base  # noqa: E402

HOJE = dt.date.today()


def dia(n):
    return (HOJE + dt.timedelta(days=n)).isoformat()


class Carga(Base):
    def setUp(self):
        super().setUp()
        self.adm = self.admin()
        self.maria = self.comum(self.adm)
        self.b = app.CTX.banco
        eq = {u["nome"]: u["id"] for u in self.adm.req("GET", "/api/equipe")[1]}
        self.uc, self.um = eq["Chefe"], eq["Maria"]
        t = {x["nome"]: x["id"] for x in self.adm.req("GET", "/api/tipos-evento")[1]}
        self.fatal, self.aud = t["Prazo fatal"], t["Audiência"]
        self.pid = self.b.adicionar("0000001-00.2024.8.19.0001", "00000010020248190001", "tjrj", apelido="Caso A", cliente="A")

    def ev(self, data, resp, tipo=None, titulo="Compromisso", **kw):
        c = {"titulo": titulo, "tipo_id": tipo or self.fatal, "data": data, "responsavel_id": resp, "processo_id": self.pid}
        c.update(kw)
        st, d, _ = self.adm.req("POST", "/api/eventos", c)
        self.assertEqual(st, 200, d)
        return d["id"]

    def sit(self, eid, s, por="adm"):
        cli = self.adm if por == "adm" else self.maria
        self.assertEqual(cli.req("POST", f"/api/eventos/{eid}/situacao", {"situacao": s})[0], 200)

    def linha(self, d, nome):
        return next(x for x in d["linhas"] if x["nome"] == nome)

    # ---- agenda prevista
    def monta_futuro(self):
        self.ev(dia(-3), self.um, titulo="Atrasado")                       # atrasado
        self.ev(dia(0), self.um, self.aud)                                  # hoje (semana 1)
        self.ev(dia(2), self.um)                                            # semana 1
        self.ev(dia(9), self.uc)                                            # semana 2
        self.ev(dia(40), self.uc)                                           # fora de 30 dias
        self.ev(dia(5), None)                                               # sem responsável
        feito = self.ev(dia(3), self.um)
        self.sit(feito, "concluido")                                        # concluído não conta
        canc = self.ev(dia(4), self.um)
        self.sit(canc, "cancelado")                                         # cancelado não conta

    def test_prevista_admin_ve_todos(self):
        self.monta_futuro()
        st, d, _ = self.adm.req("GET", "/api/carga/prevista?dias=30")
        self.assertEqual(st, 200, d)
        self.assertEqual((d["de"], d["ate"], d["dias"]), (dia(0), dia(29), 30))
        self.assertEqual(len(d["semanas"]), 5)
        m, c, s = self.linha(d, "Maria"), self.linha(d, "Chefe"), self.linha(d, "(sem responsável)")
        self.assertEqual((m["atrasados"], m["semanas"][:2], m["total"]), (1, [2, 0], 2))
        self.assertEqual(m["por_tipo"], {"Audiência": 1, "Prazo fatal": 1})
        self.assertEqual((c["atrasados"], c["semanas"][:2], c["total"]), (0, [0, 1], 1))
        self.assertEqual((s["total"], s["semanas"][0]), (1, 1))
        self.assertEqual((d["total"]["atrasados"], d["total"]["total"]), (1, 4))
        self.assertEqual(d["linhas"][-1]["nome"], "(sem responsável)")      # sem responsável sempre por último
        self.assertEqual(d["linhas"][0]["nome"], "Maria")                    # quem tem atrasado vem primeiro

    def test_prevista_usuario_comum_ve_so_a_propria(self):
        self.monta_futuro()
        d = self.maria.req("GET", "/api/carga/prevista?dias=30")[1]
        self.assertEqual([x["nome"] for x in d["linhas"]], ["Maria"])
        self.assertEqual((d["total"]["atrasados"], d["total"]["total"]), (1, 2))   # o total também só soma o dela

    def test_prevista_periodos(self):
        self.monta_futuro()
        d = self.adm.req("GET", "/api/carga/prevista?dias=7")[1]
        self.assertEqual((len(d["semanas"]), d["total"]["total"]), (1, 3))          # hoje, +2 e +5
        d = self.adm.req("GET", "/api/carga/prevista?dias=60")[1]
        self.assertEqual((len(d["semanas"]), d["total"]["total"]), (9, 5))          # inclui o de +40
        self.assertEqual(d["semanas"][-1]["ate"], dia(59))
        d = self.adm.req("GET", "/api/carga/prevista?dias=15")[1]
        self.assertEqual((d["semanas"][-1]["de"], d["semanas"][-1]["ate"]), (dia(14), dia(14)))   # última semana curta
        for ruim in ("0", "8", "x", "-5"):
            self.assertEqual(self.adm.req("GET", f"/api/carga/prevista?dias={ruim}")[0], 400, ruim)

    def test_exige_login(self):
        for r in ("prevista", "prevista.csv", "passado", "passado.csv"):
            self.assertEqual(self.novo().req("GET", f"/api/carga/{r}")[0], 401, r)

    # ---- relatório do passado
    def monta_passado(self):
        e1 = self.ev(dia(-20), self.um, titulo="No prazo")
        e2 = self.ev(dia(-15), self.um, titulo="Com atraso")
        e3 = self.ev(dia(-10), self.um, titulo="Vencido aberto")
        e4 = self.ev(dia(-8), self.um, titulo="Cancelado")
        e5 = self.ev(dia(5), self.um, titulo="Futuro")
        e6 = self.ev(dia(-12), self.uc, self.aud, titulo="Do chefe")
        e7 = self.ev(dia(-400), self.um, titulo="Fora do período")
        for e in (e1, e2, e7):
            self.sit(e, "concluido", "maria")
        self.sit(e6, "concluido", "adm")   # v0.8.9: a Maria só mexe nas tarefas dela
        self.sit(e4, "cancelado")
        quando = lambda n: (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=n, hours=-0)).strftime("%Y-%m-%dT12:00:00Z")  # noqa: E731
        with self.b.lock:   # datas de conclusão controladas (a API grava "agora")
            self.b.conn.execute("UPDATE eventos SET concluido_em=? WHERE id=?", (quando(-21), e1))   # 1 dia ANTES do prazo
            self.b.conn.execute("UPDATE eventos SET concluido_em=? WHERE id=?", (quando(-10), e2))   # 5 dias DEPOIS
            self.b.conn.execute("UPDATE eventos SET concluido_em=? WHERE id=?", (quando(-12), e6))   # no dia
            self.b.conn.commit()

    def test_passado_contagens(self):
        self.monta_passado()
        d = self.adm.req("GET", f"/api/carga/passado?de={dia(-30)}&ate={dia(10)}")[1]
        m = self.linha(d, "Maria")
        self.assertEqual(m["atribuidos"], 4)                                          # no prazo, atraso, vencido, futuro (cancelado à parte)
        self.assertEqual((m["concluidos_prazo"], m["concluidos_atraso"], m["abertos_vencidos"], m["abertos_a_vencer"], m["cancelados"]),
                         (1, 1, 1, 1, 1))
        self.assertEqual(m["media_atraso"], 5.0)
        self.assertEqual((m["venceram"], m["pct_no_prazo"]), (3, 33))                  # 1 de 3 prazos vencidos foi cumprido
        c = self.linha(d, "Chefe")
        self.assertEqual((c["atribuidos"], c["concluidos_prazo"], c["pct_no_prazo"], c["media_atraso"]), (1, 1, 100, None))
        t = d["total"]
        self.assertEqual((t["atribuidos"], t["concluidos_prazo"], t["concluidos_atraso"], t["cancelados"]), (5, 2, 1, 1))
        self.assertNotIn("Fora do período", str(d))

    def test_passado_default_90_dias_e_validacoes(self):
        self.monta_passado()
        d = self.adm.req("GET", "/api/carga/passado")[1]
        self.assertEqual((d["de"], d["ate"]), (dia(-89), dia(0)))
        for q in (f"de={dia(0)}&ate={dia(-5)}", "de=2026-13-45", "de=2000-01-01&ate=2026-01-01"):
            self.assertEqual(self.adm.req("GET", f"/api/carga/passado?{q}")[0], 400, q)

    def test_passado_usuario_comum_so_o_proprio(self):
        self.monta_passado()
        d = self.maria.req("GET", f"/api/carga/passado?de={dia(-30)}&ate={dia(10)}")[1]
        self.assertEqual([x["nome"] for x in d["linhas"]], ["Maria"])
        self.assertEqual(d["total"]["atribuidos"], 4)
        self.assertNotIn("Do chefe", str(d))

    def test_passado_o_que_cada_um_fez(self):
        self.monta_passado()
        d = self.adm.req("GET", f"/api/carga/passado?de={dia(-1)}&ate={dia(1)}")[1]   # a conclusão e a criação pela API foram "agora"
        m = self.linha(d, "Maria")
        self.assertEqual(m["concluidos_por_ele"], 1)                                   # e7 (os demais tiveram a data trocada para o passado)
        self.assertEqual(self.linha(d, "Chefe")["criados_por_ele"], 7)
        # publicações e anotações
        with self.b.lock:
            for i, g in enumerate(("g1", "g2", "g3")):
                self.b.conn.execute("INSERT INTO publicacoes(processo_id,pub_id,detectado_em,grupo) VALUES(?,?,?,?)",
                                    (self.pid, f"p{i}", "2026-01-01T00:00:00Z", g))
            self.b.conn.commit()
        self.b.definir_situacao(self.pid, "g1", "tratada", "Maria")
        self.b.definir_situacao(self.pid, "g2", "tratada", "Maria")
        self.b.definir_situacao(self.pid, "g3", "analise", "Chefe")
        self.assertEqual(self.maria.req("POST", f"/api/processos/{self.pid}/anotacoes", {"texto": "ligar ao cliente"})[0], 200)
        d = self.adm.req("GET", f"/api/carga/passado?de={dia(-1)}&ate={dia(1)}")[1]
        m, c = self.linha(d, "Maria"), self.linha(d, "Chefe")
        self.assertEqual((m["pub_tratadas"], m["anotacoes"], c["pub_analise"], c["pub_tratadas"]), (2, 1, 1, 0))
        self.assertEqual(d["total"]["pub_tratadas"], 2)

    def test_usuario_inativo_com_historico_aparece_so_para_o_admin(self):
        self.monta_passado()
        with self.b.lock:
            self.b.conn.execute("UPDATE usuarios SET ativo=0 WHERE id=?", (self.um,))
            self.b.conn.commit()
        d = self.adm.req("GET", f"/api/carga/passado?de={dia(-30)}&ate={dia(10)}")[1]
        self.assertIn("Maria (inativo)", [x["nome"] for x in d["linhas"]])
        d = self.adm.req("GET", "/api/carga/prevista?dias=30")[1]
        self.assertNotIn("Maria", [x["nome"].split(" (")[0] for x in d["linhas"] if x["total"] == 0 and x["atrasados"] == 0])

    # ---- exportação
    def test_csv_prevista(self):
        self.monta_futuro()
        st, txt, h = self.adm.req("GET", "/api/carga/prevista.csv?dias=15")
        self.assertEqual(st, 200)
        self.assertIn("text/csv", h["Content-Type"])
        self.assertIn("attachment", h["Content-Disposition"])
        self.assertTrue(txt.startswith("\ufeff"))
        linhas = txt.lstrip("\ufeff").split("\r\n")
        self.assertIn("Agenda prevista", linhas[0])
        self.assertTrue(linhas[1].startswith("Responsável;Atrasados;"))
        self.assertTrue(any(l.startswith("Maria;1;2;0;") for l in linhas), linhas)

    def test_csv_passado(self):
        self.monta_passado()
        st, txt, _ = self.maria.req("GET", f"/api/carga/passado.csv?de={dia(-30)}&ate={dia(10)}")
        self.assertEqual(st, 200)
        self.assertIn("Maria;4;1;1;5,0;1;1;1;33;", txt)
        self.assertNotIn("Chefe", txt)
        with self.b.lock:
            acoes = [r[0] for r in self.b.conn.execute("SELECT acao FROM auditoria").fetchall()]
        self.assertIn("relatorio_carga_exportado", acoes)

    def test_csv_com_erro_devolve_400_e_nao_arquivo(self):
        st, d, _ = self.adm.req("GET", "/api/carga/passado.csv?de=2020-02-31")
        self.assertEqual(st, 400)
        self.assertIn("erro", d)

    def test_dia_local_converte_utc(self):
        self.assertEqual(carga.dia_local("2026-12-22T12:00:00Z"), "2026-12-22")
        self.assertEqual(carga.dia_local(""), "")
        self.assertEqual(carga.dia_local("lixo"), "")


if __name__ == "__main__":
    unittest.main()
