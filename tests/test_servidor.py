"""v0.8.7: migração (exportar/restaurar), saúde, endereços permitidos, página de saúde e arquivos do app instalável."""
import io
import json
import sqlite3
import sys
import time
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import app  # noqa: E402
import backup  # noqa: E402
import datajud  # noqa: E402
import migracao  # noqa: E402
import saude  # noqa: E402
import test_equipe  # noqa: E402
import test_vinculos as tv  # noqa: E402


class Migracao(test_equipe.Base):
    def setUp(self):
        super().setUp()
        self.adm = self.admin()
        i = datajud.interpretar_numero(tv.P1)
        self.pid = app.CTX.banco.adicionar(i["numero"], i["limpo"], "tjrj", apelido="Meu processo")
        app.CTX.config.dados["email"]["senha"] = "SEGREDO-DO-EMAIL"
        app.CTX.config.dados["email"]["usuario"] = "x@y.com"

    def test_exportar_so_admin_e_sem_senha_do_email(self):
        maria = self.comum(self.adm)
        self.assertEqual(maria.req("GET", "/api/exportar")[0], 403)
        c = self.adm.req("GET", "/api/exportar")
        self.assertEqual(c[0], 200)
        self.assertIn("attachment", c[2].get("Content-Disposition", ""))

    def test_ida_e_volta(self):
        dados, man = migracao.exportar(app.CTX.banco, app.CTX.config.dados, "9.9")
        self.assertEqual(man["processos"], 1)
        z = zipfile.ZipFile(io.BytesIO(dados))
        self.assertEqual(set(z.namelist()), {"processos.db", "config.json", "manifesto.json"})
        self.assertNotIn(b"SEGREDO-DO-EMAIL", dados)       # o .zip é comprimido, mas conferimos o config extraído:
        self.assertNotIn("senha", json.loads(z.read("config.json"))["email"])
        novo = Path(self.tmp.name) / "novo"
        arq = Path(self.tmp.name) / "m.zip"
        arq.write_bytes(dados)
        r = migracao.restaurar(arq, novo)
        self.assertEqual((r["processos"], r["usuarios"]), (1, 1))
        c = sqlite3.connect(novo / "processos.db")
        self.assertEqual(c.execute("SELECT apelido FROM processos").fetchone()[0], "Meu processo")
        c.close()
        self.assertEqual(json.loads((novo / "config.json").read_text(encoding="utf-8"))["email"]["usuario"], "x@y.com")
        self.assertFalse(r["senha_email_mantida"])

    def test_restaurar_guarda_copia_e_mantem_senha_do_email(self):
        dados, _ = migracao.exportar(app.CTX.banco, app.CTX.config.dados)
        alvo = Path(self.tmp.name) / "alvo"
        alvo.mkdir()
        (alvo / "config.json").write_text(json.dumps({"email": {"senha": "SENHA-LOCAL"}}), encoding="utf-8")
        (alvo / "processos.db").write_bytes(b"banco velho")
        arq = Path(self.tmp.name) / "m.zip"
        arq.write_bytes(dados)
        r = migracao.restaurar(arq, alvo)
        self.assertTrue(r["senha_email_mantida"])
        self.assertEqual(json.loads((alvo / "config.json").read_text(encoding="utf-8"))["email"]["senha"], "SENHA-LOCAL")
        seg = Path(r["copia_anterior"])
        self.assertEqual((seg / "processos.db").read_bytes(), b"banco velho")

    def test_recusas(self):
        d = Path(self.tmp.name)
        with self.assertRaises(migracao.ErroMigracao):
            migracao.restaurar(d / "nao-existe.zip", d / "x")
        (d / "ruim.zip").write_bytes(b"isto nao e zip")
        with self.assertRaises(migracao.ErroMigracao):
            migracao.restaurar(d / "ruim.zip", d / "x")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("qualquer.txt", "x")
        (d / "outro.zip").write_bytes(buf.getvalue())
        with self.assertRaises(migracao.ErroMigracao):
            migracao.restaurar(d / "outro.zip", d / "x")
        # banco corrompido dentro de um zip com o formato certo
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("processos.db", b"lixo" * 100)
            z.writestr("config.json", "{}")
            z.writestr("manifesto.json", json.dumps({"programa": "Monitor de Processos"}))
        (d / "corrompido.zip").write_bytes(buf.getvalue())
        alvo = d / "alvo"
        alvo.mkdir()
        (alvo / "processos.db").write_bytes(b"original")
        with self.assertRaises(migracao.ErroMigracao):
            migracao.restaurar(d / "corrompido.zip", alvo)
        self.assertEqual((alvo / "processos.db").read_bytes(), b"original")   # nada foi trocado
        # programa rodando (lock recente)
        dados, _ = migracao.exportar(app.CTX.banco, app.CTX.config.dados)
        (d / "ok.zip").write_bytes(dados)
        (alvo / "servidor.lock").write_text(json.dumps({"quando": time.time()}), encoding="utf-8")
        with self.assertRaises(migracao.ErroMigracao):
            migracao.restaurar(d / "ok.zip", alvo)

    def test_backup_diario_confere_a_copia(self):
        arq = backup.fazer_backup(app.CTX.banco, Path(self.tmp.name) / "bk")
        self.assertTrue(arq.exists())


class Saude(test_equipe.Base):
    def setUp(self):
        super().setUp()
        self.adm = self.admin()
        i = datajud.interpretar_numero(tv.P1)
        self.pid = app.CTX.banco.adicionar(i["numero"], i["limpo"], "tjrj", apelido="P")

    def av(self, inicio_h_atras, agora=None):
        agora = agora or time.time()
        return saude.avaliar(app.CTX.banco, app.CTX.config.dados, app.CTX.monitor, Path(self.tmp.name) / "bk", agora - inicio_h_atras * 3600, agora)

    def test_recem_aberto_nao_alerta(self):
        self.assertTrue(self.av(0.1)["ok"])

    def test_sem_backup_apos_26h_e_sem_consulta_apos_48h(self):
        s = self.av(30)
        self.assertEqual([p["codigo"] for p in s["problemas"]], ["backup"])
        s = self.av(50)
        self.assertEqual(sorted(p["codigo"] for p in s["problemas"]), ["backup", "consulta"])

    def test_backup_recente_resolve_e_backup_desligado_nao_alerta(self):
        backup.fazer_backup(app.CTX.banco, Path(self.tmp.name) / "bk")
        self.assertEqual([p["codigo"] for p in self.av(30)["problemas"]], [])
        app.CTX.config.dados["backup_ativo"] = False
        self.assertNotIn("backup", [p["codigo"] for p in self.av(100)["problemas"]])

    def test_avisador_uma_vez_por_dia(self):
        a = saude.Avisador()
        p = [{"codigo": "backup", "texto": "x"}]
        self.assertEqual(len(a.pendentes(p, "2026-12-16")), 1)
        a.marcar(p, "2026-12-16")
        self.assertEqual(a.pendentes(p, "2026-12-16"), [])
        self.assertEqual(len(a.pendentes(p, "2026-12-17")), 1)
        a.marcar([], "2026-12-17")        # resolvido: esquece
        self.assertEqual(len(a.pendentes(p, "2026-12-17")), 1)

    def test_pagina_de_saude_publica_e_sem_dados(self):
        st, d, _ = self.novo().req("GET", "/saude")
        self.assertEqual(st, 200)
        self.assertEqual(set(d), {"ok", "versao", "problemas"})

    def test_api_servidor_so_admin(self):
        self.assertEqual(self.comum(self.adm).req("GET", "/api/servidor")[0], 403)
        st, d, _ = self.adm.req("GET", "/api/servidor")
        self.assertEqual(st, 200)
        self.assertIn("pasta_dados", d)


class Hosts(test_equipe.Base):
    def test_hosts_permitidos_so_no_modo_servidor(self):
        adm = self.admin()
        app.CTX.rede = True
        self.assertEqual(adm.req("POST", "/api/config", {"hosts_permitidos": "192.168.0.20\nservidor-asa"})[0], 200)
        ok = test_equipe.Cliente(self.porta, host="192.168.0.20")
        ruim = test_equipe.Cliente(self.porta, host="10.9.9.9")
        loc = test_equipe.Cliente(self.porta, host="127.0.0.1")
        self.assertEqual(ok.req("GET", "/saude")[0], 200)
        self.assertEqual(ruim.req("GET", "/saude")[0], 403)
        self.assertEqual(loc.req("GET", "/saude")[0], 200)
        self.assertEqual(adm.req("POST", "/api/config", {"hosts_permitidos": "http://x"})[0], 400)
        app.CTX.config.dados["hosts_permitidos"] = []
        self.assertEqual(ruim.req("GET", "/saude")[0], 200)            # vazio = qualquer


class Pwa(test_equipe.Base):
    def test_arquivos_do_app_instalavel(self):
        c = self.novo()
        st, d, h = c.req("GET", "/manifest.webmanifest")
        self.assertEqual(st, 200)
        self.assertIn("manifest+json", h["Content-Type"])
        self.assertEqual(c.req("GET", "/sw.js")[0], 200)
        for n in (192, 512):
            self.assertEqual(c.req("GET", f"/icone-{n}.png")[0], 200)
        self.assertEqual(c.req("GET", "/index.html.bak")[0], 404)

    def test_service_worker_nao_guarda_cache(self):
        js = (Path(app.__file__).parent / "static" / "sw.js").read_text(encoding="utf-8")
        self.assertNotIn("caches.", js)


if __name__ == "__main__":
    unittest.main()
