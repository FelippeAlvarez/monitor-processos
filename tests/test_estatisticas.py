import datetime as dt
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import app  # noqa: E402
import estatisticas  # noqa: E402
from test_equipe import Base  # noqa: E402


class Estat(Base):
    def test_numeros_e_permissao(self):
        adm = self.admin(); u = self.comum(adm); b = app.CTX.banco
        ids = []
        for i in range(13):
            ids.append(b.adicionar(f"{i+1:07d}-00.2024.8.19.0001", f"{i+1:07d}002024819{1:04d}", "tjrj", apelido=f"P{i}", cliente=f"Cliente {i}" if i > 1 else "Cliente A"))
        with b.lock:
            b.conn.execute("UPDATE processos SET classe='Execução' WHERE id IN (%s)" % ",".join(map(str, ids[:5])))
            b.conn.execute("UPDATE processos SET criado_em='2026-10-05T10:00:00' WHERE id IN (%s)" % ",".join(map(str, ids[:4])))
            b.conn.commit()
        self.assertEqual(b.definir_ativo(ids[:2], False), 2)
        self.assertEqual(u.req("GET", "/api/estatisticas")[0], 403)
        s, r, _ = adm.req("GET", "/api/estatisticas?situacao=ativos&meses=12")
        self.assertEqual(s, 200, r)
        self.assertEqual(r["total"], 11)
        self.assertEqual(sum(i["v"] for i in r["por_cliente"]), 11)
        self.assertEqual(r["por_cliente"][-1]["rot"], "Outros")  # mais de 10 clientes
        self.assertIn({"rot": "Execução", "v": 3}, r["por_classe"])
        self.assertEqual(len(r["meses"]), 12)
        self.assertEqual(r["novos"][r["meses"].index("2026-10")], 4)
        hoje = dt.date.today().isoformat()[:7]
        self.assertEqual(r["encerrados"][r["meses"].index(hoje)], 2)
        # reativar limpa a data de encerramento
        b.definir_ativo(ids[:1], True)
        r = adm.req("GET", "/api/estatisticas?situacao=todos")[1]
        self.assertEqual(r["total"], 13); self.assertEqual(sum(r["encerrados"]), 1)
        # arquivado antes da v0.8.11 (sem data) é contado à parte
        with b.lock:
            b.conn.execute("UPDATE processos SET arquivado_em='' WHERE id=?", (ids[1],)); b.conn.commit()
        self.assertEqual(adm.req("GET", "/api/estatisticas")[1]["arquivados_sem_data"], 1)

    def test_meses(self):
        self.assertEqual(estatisticas._meses(3, dt.date(2026, 1, 15)), ["2025-11", "2025-12", "2026-01"])

if __name__ == "__main__":
    unittest.main()
