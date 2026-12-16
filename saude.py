"""v0.8.7 — verificação de saúde do servidor e aviso por e-mail (no máximo 1 aviso por problema por dia).

Limite honesto: se o programa inteiro (ou o computador) parar, ele não consegue avisar ninguém. Para isso valem o reinício
automático (iniciar-servidor.bat), a tarefa agendada do Windows e a página /saude, que outro computador ou serviço pode consultar.
"""
import calendar
import datetime as dt
import time

import backup


def _idade_horas(ts_epoch, agora):
    return None if ts_epoch is None else max(0.0, (agora - ts_epoch) / 3600.0)


def avaliar(banco, cfg, monitor, pasta_backup, inicio_epoch, agora=None):
    """Devolve {'ok': bool, 'problemas': [{'codigo','texto'}], 'backup_horas': float|None, 'consulta_horas': float|None}."""
    agora = agora or time.time()
    problemas = []
    uptime_h = (agora - inicio_epoch) / 3600.0
    # backup
    bk_h = None
    if cfg.get("backup_ativo", True):
        lista = backup.listar_backups(pasta_backup)
        if lista:
            bk_h = _idade_horas(time.mktime(dt.datetime.strptime(lista[0]["quando"], "%Y-%m-%dT%H:%M:%S").timetuple()), agora)
        if (bk_h is None and uptime_h > 26) or (bk_h is not None and bk_h > 30 and uptime_h > 2):
            problemas.append({"codigo": "backup", "texto": "O backup diário está atrasado" + (f" (último há {bk_h:.0f} h)." if bk_h is not None else " (nenhum backup encontrado).")
                              + " Veja Administração > Configurações > Backup e o log do programa."})
    # consultas
    c_h = None
    ult = banco.ultima_consulta_geral()
    if ult:
        try:
            c_h = _idade_horas(calendar.timegm(time.strptime(ult, "%Y-%m-%dT%H:%M:%SZ")), agora)
        except ValueError:
            c_h = None
    if banco.ativos(so_monitorados=True):
        limite = 36 if (monitor and monitor.varredura_ativa()) else max(36, 3 * float(cfg.get("intervalo_horas") or 0))
        if (c_h is not None and c_h > limite and uptime_h > 2) or (c_h is None and uptime_h > 48):
            problemas.append({"codigo": "consulta", "texto": "Nenhum processo foi consultado " + (f"há {c_h:.0f} h" if c_h is not None else "desde que o programa abriu")
                              + ". Pode ser varredura parada, chave do DataJud inválida ou instabilidade do CNJ; veja o log (Configurações) e a aba Início."})
    return {"ok": not problemas, "problemas": problemas, "backup_horas": bk_h, "consulta_horas": c_h}


class Avisador:
    """Guarda quais problemas já foram avisados hoje."""

    def __init__(self):
        self.avisados = {}

    def pendentes(self, problemas, hoje=None):
        hoje = hoje or time.strftime("%Y-%m-%d")
        return [p for p in problemas if self.avisados.get(p["codigo"]) != hoje]

    def marcar(self, problemas, hoje=None):
        hoje = hoje or time.strftime("%Y-%m-%d")
        for p in problemas:
            self.avisados[p["codigo"]] = hoje
        # esquece o que foi resolvido, para avisar de novo se voltar
        for c in list(self.avisados):
            if c not in {p["codigo"] for p in problemas}:
                self.avisados.pop(c)
