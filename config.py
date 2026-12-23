"""Configuração local (arquivo JSON na pasta de dados)."""
import copy
import json
import os
import re
import threading
from pathlib import Path

import datajud

PADRAO = {
    "api_key": datajud.CHAVE_PUBLICA_INICIAL,
    "base_url": datajud.BASE_URL_PADRAO,
    "intervalo_horas": 24,   # v0.8.6: padrão diário (antes 6 h)
    "porta": 8765,
    # v0.8.6.2: atalhos do botão "Apps" (abrem em outra aba; cada app tem o seu próprio acesso)
    "apps_externos": [
        {"nome": "Cálculos de Cobrança", "url": "https://felippealvarez.github.io/calculos-cobranca/"},
        {"nome": "Cobrança Condominial", "url": "https://felippealvarez.github.io/cobranca-condominial/"},
        {"nome": "Administração de Locação", "url": "https://felippealvarez.github.io/AdmLoc/"},
    ],
    "endpoints_override": {},
    "dje_ativo": True,
    "janela_propria": True,   # v0.7.4: abre o painel em janela de aplicativo (Chrome/Edge); desligado = navegador padrão
    "dje_base_url": "https://comunicaapi.pje.jus.br",
    # v0.5: varredura diária dos processos em blocos (cada processo consultado 1x por dia, dentro da janela de horário)
    "varredura": {"ativa": True, "bloco": 100, "intervalo_min": 10, "inicio": "02:00"},  # começa de madrugada e vai até consultar tudo (sem horário final)
    # v0.5.2: inclusão/saída automática do monitoramento diário conforme a OAB apareça (ou não) nas publicações do processo
    "monitoramento": {"auto_sem_oab": True, "auto_dias": 180},
    # v0.6: cálculo de prazo (feriados extras: lista de "AAAA-MM-DD nome"; recesso: MM-DD a MM-DD, inclusive)
    "hosts_permitidos": [],   # v0.8.7: em modo servidor, só aceita estes nomes/IPs no endereço (vazio = qualquer)
    "prazos": {"feriados_extras": [], "feriados": [], "recesso": {"ativo": True, "inicio": "12-20", "fim": "01-19"}},
    # v0.8.10: dados do escritório (cabeçalho de relatórios e impressões; modelo do app Cálculos de Cobrança). Vazio até o administrador preencher.
    "escritorio": {"nome": "", "documento": "", "oab": "", "endereco": "", "telefone": "", "email": "", "site": "",
                   "logo": "", "logoL": 0, "logoA": 0},
    "pasta_backup": "",          # vazio = <pasta de dados>/backups (pode ser uma pasta do Dropbox)
    "backup_ativo": True,
    "backup_hora": "02:00",
    "backup_manter": 30,
    # v0.7.2: resumo diário da agenda por e-mail (usa o servidor SMTP da seção "email")
    "agenda": {"email_ativo": True, "hora": "07:00", "geral_recebe_tudo": True},
    "email": {
        "ativo": False,
        "smtp_host": "smtp.gmail.com",
        "smtp_porta": 465,
        "usuario": "",
        "senha": "",
        "remetente": "",
        "destinatario": "",
    },
}


def _mesclar(base, novo):
    for k, v in (novo or {}).items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _mesclar(base[k], v)
        else:
            base[k] = v
    return base


class Config:
    def __init__(self, caminho):
        self.caminho = Path(caminho)
        self.lock = threading.Lock()
        self.dados = copy.deepcopy(PADRAO)
        if self.caminho.exists():
            try:
                _mesclar(self.dados, json.loads(self.caminho.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                pass

    def salvar(self):
        with self.lock:
            self.caminho.parent.mkdir(parents=True, exist_ok=True)
            self.caminho.write_text(json.dumps(self.dados, ensure_ascii=False, indent=2), encoding="utf-8")
            try:
                os.chmod(self.caminho, 0o600)
            except OSError:
                pass

    def publico(self):
        """Visão para a interface: nunca devolve a senha do e-mail."""
        d = copy.deepcopy(self.dados)
        d["email"]["senha_definida"] = bool(d["email"].get("senha"))
        d["email"].pop("senha", None)
        d.pop("codigo_acesso", None)
        return d

    def atualizar(self, novo):
        """Aplica alterações vindas da interface (valida e preserva a senha se vier vazia)."""
        with self.lock:
            d = self.dados
            if "api_key" in novo:
                chave = str(novo["api_key"]).strip()
                if not chave:
                    raise ValueError("A chave da API não pode ficar vazia.")
                d["api_key"] = chave
            if "intervalo_horas" in novo:
                h = float(novo["intervalo_horas"])
                if h != 0 and not (1 <= h <= 168):
                    raise ValueError("Intervalo deve ser 0 (desligado) ou entre 1 e 168 horas.")
                d["intervalo_horas"] = h
            if "dje_ativo" in novo:
                d["dje_ativo"] = bool(novo["dje_ativo"])
            if "janela_propria" in novo:
                d["janela_propria"] = bool(novo["janela_propria"])
            v = novo.get("varredura")
            if isinstance(v, dict):
                nv = dict(d["varredura"])
                if "ativa" in v:
                    nv["ativa"] = bool(v["ativa"])
                if "bloco" in v:
                    nv["bloco"] = int(v["bloco"])
                    if not 10 <= nv["bloco"] <= 500:
                        raise ValueError("O tamanho do bloco deve ficar entre 10 e 500 processos.")
                if "intervalo_min" in v:
                    nv["intervalo_min"] = int(v["intervalo_min"])
                    if not 5 <= nv["intervalo_min"] <= 240:
                        raise ValueError("O intervalo entre blocos deve ficar entre 5 e 240 minutos.")
                if "inicio" in v:
                    hora = str(v["inicio"]).strip()
                    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", hora):
                        raise ValueError("Horário de início da varredura inválido (use HH:MM).")
                    nv["inicio"] = hora
                nv.pop("fim", None)  # versão 0.5.0 tinha horário final; a varredura agora vai até consultar tudo
                d["varredura"] = nv
            mo = novo.get("monitoramento")
            if isinstance(mo, dict):
                nm = dict(d["monitoramento"])
                if "auto_sem_oab" in mo:
                    nm["auto_sem_oab"] = bool(mo["auto_sem_oab"])
                if "auto_dias" in mo:
                    nm["auto_dias"] = int(mo["auto_dias"])
                    if not 30 <= nm["auto_dias"] <= 1095:
                        raise ValueError("O prazo de atividade recente deve ficar entre 30 e 1095 dias.")
                d["monitoramento"] = nm
            if "hosts_permitidos" in novo:
                hp = novo["hosts_permitidos"]
                if isinstance(hp, str):
                    hp = hp.replace(",", "\n").splitlines()
                if not isinstance(hp, list) or len(hp) > 20:
                    raise ValueError("Endereços permitidos: lista inválida (até 20).")
                limpos = []
                for x in hp:
                    x = str(x).strip().lower()
                    if not x:
                        continue
                    if not re.fullmatch(r"[a-z0-9._:\-\[\]]{1,100}", x):
                        raise ValueError(f"Endereço inválido: {x!r} (use só o nome ou IP, sem http:// e sem porta).")
                    limpos.append(x)
                d["hosts_permitidos"] = limpos
            pz = novo.get("prazos")
            if isinstance(pz, dict):
                import prazos
                np_ = copy.deepcopy(d["prazos"])
                if "feriados_extras" in pz:
                    extras = pz["feriados_extras"]
                    if isinstance(extras, str):
                        extras = extras.splitlines()
                    if not isinstance(extras, list) or len(extras) > 300:
                        raise ValueError("Feriados extras: lista inválida (até 300 linhas).")
                    limpos = []
                    for linha in extras:
                        linha = str(linha).strip()
                        if not linha:
                            continue
                        prazos.data_de_texto(linha.split()[0])  # levanta ErroPrazo (ValueError) se a data for inválida
                        limpos.append(linha[:80])
                    np_["feriados_extras"] = limpos
                rc = pz.get("recesso")
                if isinstance(rc, dict):
                    nr = dict(np_["recesso"])
                    if "ativo" in rc:
                        nr["ativo"] = bool(rc["ativo"])
                    for campo in ("inicio", "fim"):
                        if campo in rc:
                            prazos._mmdd(rc[campo])
                            nr[campo] = str(rc[campo]).strip()
                    np_["recesso"] = nr
                d["prazos"] = np_
            if "pasta_backup" in novo:
                d["pasta_backup"] = str(novo["pasta_backup"]).strip()[:300]
            if "backup_ativo" in novo:
                d["backup_ativo"] = bool(novo["backup_ativo"])
            if "backup_hora" in novo:
                hora = str(novo["backup_hora"]).strip()
                if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", hora):
                    raise ValueError("Hora do backup inválida (use HH:MM, ex.: 02:00).")
                d["backup_hora"] = hora
            if "backup_manter" in novo:
                n = int(novo["backup_manter"])
                if not 1 <= n <= 365:
                    raise ValueError("Quantidade de backups guardados deve ficar entre 1 e 365.")
                d["backup_manter"] = n
            ag = novo.get("agenda")
            if isinstance(ag, dict):
                na = dict(d.get("agenda") or {})
                for campo in ("email_ativo", "geral_recebe_tudo"):
                    if campo in ag:
                        na[campo] = bool(ag[campo])
                if "hora" in ag:
                    hora = str(ag["hora"]).strip()
                    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", hora):
                        raise ValueError("Hora do resumo da agenda inválida (use HH:MM, ex.: 07:00).")
                    na["hora"] = hora
                d["agenda"] = na
            em = novo.get("email")
            if isinstance(em, dict):
                for campo in ("smtp_host", "usuario", "remetente", "destinatario"):
                    if campo in em:
                        d["email"][campo] = str(em[campo]).strip()
                if "smtp_porta" in em:
                    d["email"]["smtp_porta"] = int(em["smtp_porta"])
                if "ativo" in em:
                    d["email"]["ativo"] = bool(em["ativo"])
                if em.get("senha"):
                    d["email"]["senha"] = str(em["senha"])
        self.salvar()
