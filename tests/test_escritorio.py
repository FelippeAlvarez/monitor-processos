"""Testes da v0.8.10 (B): dados do escritório."""
import base64
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from test_equipe import Base  # noqa: E402

PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 40).decode()


class Escritorio(Base):
    def setUp(self):
        super().setUp()
        self.adm = self.admin()
        self.maria = self.comum(self.adm)

    def test_so_admin_altera_todos_leem(self):
        c = {"nome": "Escritório Teste", "documento": "00.000.000/0001-00", "oab": "OAB/RJ 0", "endereco": "Rua X", "telefone": "1", "email": "a@b.com", "site": "x.com.br"}
        self.assertEqual(self.maria.req("POST", "/api/escritorio", c)[0], 403)
        st, d, _ = self.adm.req("POST", "/api/escritorio", c)
        self.assertEqual((st, d["nome"]), (200, "Escritório Teste"))
        self.assertEqual(self.maria.req("GET", "/api/escritorio")[1]["nome"], "Escritório Teste")

    def test_logo_validado(self):
        base = {"nome": "E"}
        ok = dict(base, logo="data:image/png;base64," + PNG, logoL=100, logoA=50)
        st, d, _ = self.adm.req("POST", "/api/escritorio", ok)
        self.assertEqual((st, d["logoL"]), (200, 100))
        for ruim in (dict(base, logo="data:image/gif;base64," + PNG, logoL=1, logoA=1),
                     dict(base, logo="data:image/png;base64," + base64.b64encode(b"nao e png").decode(), logoL=1, logoA=1),
                     dict(base, logo="data:image/png;base64," + PNG),
                     dict(base, logo="data:image/png;base64," + PNG, logoL=0, logoA=5),
                     dict(base, nome="x" * 500)):
            self.assertEqual(self.adm.req("POST", "/api/escritorio", ruim)[0], 400)
        # sem logo: apaga
        d = self.adm.req("POST", "/api/escritorio", base)[1]
        self.assertEqual((d["logo"], d["logoL"]), ("", 0))


if __name__ == "__main__":
    unittest.main()
