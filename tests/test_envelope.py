"""Testes da v0.8.9: envelope — 'visto' por usuário, processos não cadastrados e não monitorados."""
import datetime as dt
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import app  # noqa: E402
import dje  # noqa: E402
from test_equipe import Base  # noqa: E402
from test_link_dados import bruto, URL  # noqa: E402

NC = "00000020020248190002"   # número fictício, fora do cadastro


class Envelope(Base):
    def setUp(self):
        super().setUp()
        self.adm = self.admin()
        self.maria = self.comum(self.adm)
        self.b = app.CTX.banco
        self.b.conn.execute("INSERT INTO oabs(numero,uf,tipo,rotulo,criado_em,desde) VALUES('125449','RJ','oab','Filtro X','x','2026-01-01')")
        self.b.conn.commit()
        self.oid = self.b.conn.execute("SELECT id FROM oabs").fetchone()[0]

    def pub(self, n, numero=NC):
        self.b.registrar_oab_pubs(self.oid, [dje.normalizar_item(dict(bruto(n, URL, texto=f'Texto {n}'), numero_processo=numero))])

    def msg(self, cli):
        st, d, _ = cli.req("GET", "/api/mensagens")
        self.assertEqual(st, 200)
        return d

    def test_lista_nao_cadastrado_e_some_ao_cadastrar(self):
        self.pub(21)
        self.pub(22)
        d = self.msg(self.maria)
        self.assertEqual(d["nao_cadastrados"]["total"], 1)
        it = d["nao_cadastrados"]["itens"][0]
        self.assertEqual((it["limpo"], it["n_pubs"], it["filtros"]), (NC, 2, "Filtro X"))
        self.assertEqual(it["numero"], "0000002-00.2024.8.19.0002")
        self.b.adicionar("0000002-00.2024.8.19.0002", NC, "tjrj")
        self.assertEqual(self.msg(self.adm)["nao_cadastrados"]["total"], 0)

    def test_visto_e_por_usuario_e_volta_com_novidade(self):
        self.pub(31)
        it = self.msg(self.adm)["nao_cadastrados"]["itens"][0]
        st, d, _ = self.adm.req("POST", "/api/mensagens/estado", {"itens": [{"chave": "oab:" + NC, "sig": it["sig"]}], "estado": "visto"})
        self.assertEqual((st, d["alterados"]), (200, 1))
        ea = self.msg(self.adm)["estados"]["oab:" + NC]
        self.assertEqual((ea["estado"], ea["sig"]), ("visto", it["sig"]))
        self.assertNotIn("oab:" + NC, self.msg(self.maria)["estados"])     # outro usuário não é afetado
        self.pub(32)                                                       # novidade: assinatura muda
        it2 = self.msg(self.adm)["nao_cadastrados"]["itens"][0]
        self.assertNotEqual(it2["sig"], it["sig"])
        # voltar a pendente apaga a marca
        self.adm.req("POST", "/api/mensagens/estado", {"itens": [{"chave": "oab:" + NC, "sig": it2["sig"]}], "estado": "oculto"})
        self.adm.req("POST", "/api/mensagens/estado", {"itens": [{"chave": "oab:" + NC, "sig": it2["sig"]}], "estado": "pendente"})
        self.assertNotIn("oab:" + NC, self.msg(self.adm)["estados"])

    def test_nao_apaga_historico(self):
        self.pub(41)
        it = self.msg(self.adm)["nao_cadastrados"]["itens"][0]
        self.adm.req("POST", "/api/mensagens/estado", {"itens": [{"chave": "oab:" + NC, "sig": it["sig"]}], "estado": "oculto"})
        self.assertEqual(len(self.b.oab_publicacoes()), 1)
        self.assertEqual(self.b.oab_publicacoes()[0]["visto"], 0)

    def test_validacoes(self):
        for corpo in ({"itens": [], "estado": "visto"}, {"itens": [{"chave": "x"}], "estado": "visto"},
                      {"itens": [{"chave": "proc:1", "sig": ""}], "estado": "apagar"}):
            st, d, _ = self.adm.req("POST", "/api/mensagens/estado", corpo)
            self.assertEqual(st, 400, corpo)

    def test_processo_com_novidade_tem_assinatura(self):
        pid = self.b.adicionar("0000001-00.2024.8.19.0001", "00000010020248190001", "tjrj", monitorar=False)
        self.b.registrar_publicacoes(pid, [dje.normalizar_item(bruto(51, URL, data=dt.date.today().isoformat()))])
        a = self.msg(self.maria)["assinaturas"]
        self.assertIn(str(pid), a)


if __name__ == "__main__":
    unittest.main()
