import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import app  # noqa: E402
import foros  # noqa: E402
from test_equipe import Base  # noqa: E402


class TestForos(Base):
    def test_manual_djen_e_permissao(self):
        adm = self.admin(); u = self.comum(adm)
        b = app.CTX.banco
        # número fictício TJRJ 8.19.0777 (código fora da tabela oficial parcial)
        num = "0001234-56.2024.8.19.0777"
        pid = b.adicionar(num, "00012345620248190777", "tjrj", apelido="X", cliente="Cli X")
        self.assertEqual(foros.foro_de(num), "")
        with b.lock:
            b.conn.execute("UPDATE processos SET orgao=? WHERE id=?", ("3ª Vara Cível da Comarca de Itaboraí", pid))
            b.conn.execute("INSERT INTO publicacoes(processo_id,pub_id,data_disp,orgao,hash,detectado_em) VALUES(?,?,?,?,?,?)",
                           (pid, "x1", "2026-12-01", "1ª Vara Cível Regional de Bangu", "h1", "2026-12-01T10:00:00"))
            b.conn.commit()
        s, r, _ = adm.req("GET", "/api/foros")
        l = [f for f in r["foros"] if f["chave"] == "8.19.0777"][0]
        self.assertEqual(l["nome"], ""); self.assertEqual(l["djen"][0]["sugestao"], "Regional de Bangu")
        self.assertEqual(l["datajud"][0]["sugestao"], "Comarca de Itaboraí")
        # só admin
        self.assertEqual(u.req("GET", "/api/foros")[0], 403)
        self.assertEqual(u.req("POST", "/api/foros", {"chave": "8.19.0777", "nome": "x"})[0], 403)
        # salvar, validar, aparecer no processo e no relatório
        self.assertEqual(adm.req("POST", "/api/foros", {"chave": "8.19", "nome": "x"})[0], 400)
        self.assertEqual(adm.req("POST", "/api/foros", {"chave": "8.19.0777", "nome": " "})[0], 400)
        self.assertEqual(adm.req("POST", "/api/foros", {"chave": "8.19.0777", "nome": "Comarca de Itaboraí"})[0], 200)
        self.assertEqual(foros.foro_de(num), "Comarca de Itaboraí")
        # sobrepõe a oficial e remover volta à oficial
        adm.req("POST", "/api/foros", {"chave": "8.19.0203", "nome": "Outro"})
        self.assertEqual(foros.foro_de("0000001-00.2020.8.19.0203"), "Outro")
        self.assertEqual(adm.req("DELETE", "/api/foros/8.19.0203")[0], 200)
        self.assertEqual(foros.foro_de("0000001-00.2020.8.19.0203"), "Regional de Jacarepaguá")
        # persiste após recarregar do banco
        foros.MANUAL.clear(); foros.migrar(b)
        self.assertEqual(foros.foro_de(num), "Comarca de Itaboraí")
        adm.req("DELETE", "/api/foros/8.19.0777")

    def test_verificar_djen_injetado(self):
        b = app.CTX.banco; adm = self.admin()
        b.adicionar("0002345-67.2024.8.19.0778", "00023456720248190778", "tjrj", apelido="Y", cliente="Cli Y")
        r = foros.verificar_djen(b, "8.19.0778", lambda n: [{"orgao": "2ª Vara Cível do Foro Regional de Campo Grande"}])
        self.assertEqual(r["consultados"], 1); self.assertEqual(r["orgaos"][0]["sugestao"], "Foro Regional de Campo Grande")
        def falha(n): raise RuntimeError("DJEN fora do ar")
        r = foros.verificar_djen(b, "8.19.0778", falha)
        self.assertEqual(r["orgaos"], []); self.assertTrue(r["erros"])
        r = foros.verificar_djen(b, "8.19.9999", falha); self.assertEqual(r["consultados"], 0)

if __name__ == "__main__":
    unittest.main()
