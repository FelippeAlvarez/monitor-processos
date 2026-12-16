"""v0.8.7 — arquivo de migração: exportar tudo (banco + configuração) e restaurar em outro computador.

O arquivo .zip tem: processos.db (cópia consistente via API de backup do SQLite), config.json e manifesto.json.
A senha do e-mail NÃO vai no arquivo (ele pode ser guardado em pasta sincronizada ou enviado a alguém): digite-a de novo no computador novo.
A restauração é feita com o programa FECHADO (restaurar.bat), nunca com o servidor rodando.
"""
import datetime as dt
import io
import json
import os
import shutil
import sqlite3
import tempfile
import time
import zipfile
from pathlib import Path


class ErroMigracao(Exception):
    pass


def _conferir_banco(caminho):
    """Abre o arquivo como SQLite, roda quick_check e confirma que parece o banco do Monitor. Levanta ErroMigracao."""
    try:
        c = sqlite3.connect(f"file:{caminho}?mode=ro", uri=True)
        try:
            r = c.execute("PRAGMA quick_check").fetchone()
            if not r or r[0] != "ok":
                raise ErroMigracao("O banco de dados do arquivo está corrompido.")
            tabelas = {x[0] for x in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "processos" not in tabelas:
                raise ErroMigracao("O arquivo não parece ser um banco do Monitor de Processos (falta a tabela de processos).")
            n = c.execute("SELECT COUNT(*) FROM processos").fetchone()[0]
            u = c.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0] if "usuarios" in tabelas else 0
            return {"processos": n, "usuarios": u}
        finally:
            c.close()
    except sqlite3.Error as e:
        raise ErroMigracao(f"Não foi possível ler o banco de dados do arquivo: {e}") from e


def conferir_arquivo_banco(caminho):
    """Para o backup diário: devolve {'processos': n, 'usuarios': n} ou levanta ErroMigracao."""
    return _conferir_banco(str(caminho))


def exportar(banco, config_dados, versao=""):
    """Devolve (bytes_do_zip, resumo)."""
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "processos.db"
        dst = sqlite3.connect(str(db))
        try:
            with banco.lock:
                banco.conn.backup(dst)
        finally:
            dst.close()
        resumo = _conferir_banco(str(db))
        cfg = json.loads(json.dumps(config_dados))
        if isinstance(cfg.get("email"), dict):
            cfg["email"].pop("senha", None)
        cfg.pop("codigo_acesso", None)
        manifesto = {"programa": "Monitor de Processos", "versao": versao, "gerado_em": dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                     "formato": 1, **resumo, "observacao": "A senha do e-mail não é exportada."}
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(db, "processos.db")
            z.writestr("config.json", json.dumps(cfg, ensure_ascii=False, indent=2))
            z.writestr("manifesto.json", json.dumps(manifesto, ensure_ascii=False, indent=2))
    return buf.getvalue(), manifesto


def restaurar(arquivo_zip, pasta_dados):
    """Restaura o arquivo de migração na pasta de dados. O programa precisa estar FECHADO.
    Guarda antes uma cópia do que existia em <pasta>/antes-da-restauracao-AAAAMMDD-HHMMSS. Devolve um dicionário-resumo."""
    pasta = Path(pasta_dados)
    arquivo_zip = Path(arquivo_zip)
    if not arquivo_zip.is_file():
        raise ErroMigracao(f"Arquivo não encontrado: {arquivo_zip}")
    lock = pasta / "servidor.lock"
    if lock.exists():
        try:
            q = float(json.loads(lock.read_text(encoding="utf-8")).get("quando", 0))
        except (OSError, ValueError):
            q = 0
        if time.time() - q < 120:
            raise ErroMigracao("O Monitor parece estar rodando (servidor.lock recente). Feche o programa e tente de novo.")
    try:
        z = zipfile.ZipFile(arquivo_zip)
    except zipfile.BadZipFile as e:
        raise ErroMigracao("O arquivo não é um .zip válido.") from e
    with z:
        nomes = set(z.namelist())
        if not {"processos.db", "config.json", "manifesto.json"} <= nomes:
            raise ErroMigracao("O .zip não é um arquivo de migração do Monitor (faltam arquivos).")
        try:
            manifesto = json.loads(z.read("manifesto.json").decode("utf-8"))
            cfg_novo = json.loads(z.read("config.json").decode("utf-8"))
        except ValueError as e:
            raise ErroMigracao("Arquivo de migração ilegível (JSON inválido).") from e
        if manifesto.get("programa") != "Monitor de Processos":
            raise ErroMigracao("O .zip não foi gerado pelo Monitor de Processos.")
        pasta.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=str(pasta)) as tmp:
            novo_db = Path(tmp) / "processos.db"
            with z.open("processos.db") as o, open(novo_db, "wb") as d:
                shutil.copyfileobj(o, d)
            resumo = _conferir_banco(str(novo_db))
            # cópia de segurança do que existe agora
            seg = None
            existentes = [pasta / n for n in ("processos.db", "processos.db-wal", "processos.db-shm", "config.json") if (pasta / n).exists()]
            if existentes:
                seg = pasta / ("antes-da-restauracao-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
                seg.mkdir()
                for e in existentes:
                    shutil.copy2(e, seg / e.name)
            # senha do e-mail: mantém a que já existe neste computador (se houver)
            senha_atual = ""
            try:
                senha_atual = json.loads((pasta / "config.json").read_text(encoding="utf-8")).get("email", {}).get("senha", "")
            except (OSError, ValueError, AttributeError):
                pass
            if isinstance(cfg_novo.get("email"), dict):
                cfg_novo["email"]["senha"] = senha_atual
            for n in ("processos.db-wal", "processos.db-shm"):
                try:
                    (pasta / n).unlink()
                except OSError:
                    pass
            os.replace(novo_db, pasta / "processos.db")
            (pasta / "config.json").write_text(json.dumps(cfg_novo, ensure_ascii=False, indent=2), encoding="utf-8")
            try:
                os.chmod(pasta / "config.json", 0o600)
            except OSError:
                pass
    return {**resumo, "versao_origem": manifesto.get("versao", ""), "gerado_em": manifesto.get("gerado_em", ""),
            "copia_anterior": str(seg) if seg else "", "senha_email_mantida": bool(senha_atual)}
