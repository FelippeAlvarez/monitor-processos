"""Foro/comarca pelo número CNJ (campo OOOO, "unidade de origem"). v0.8.10.

Só entra aqui o que foi CONFERIDO na fonte oficial: a página "Código das Serventias" do TJRJ
(portaltj.tjrj.jus.br/consultas/cod_serventias/cons_cod_serventias; coluna "Numeração Única"), consultada em 23/12/2026.
A leitura completa da página não foi possível a partir do ambiente de desenvolvimento; por isso a tabela abaixo está
INCOMPLETA de propósito: código que não consta aqui não é adivinhado — fica em branco e a pessoa informa o foro à mão
(campo Comarca do processo) ou completa esta tabela com a página oficial. Só o TJRJ (J=8, TR=19) tem tabela.
"""
import re

TJRJ = {
    "0001": "Comarca da Capital",
    "0002": "Comarca de Niterói",
    "0037": "Comarca de Nova Friburgo",
    "0038": "Comarca de Nova Iguaçu",
    "0039": "Comarca de Paracambi",
    "0040": "Comarca de Paraíba do Sul",
    "0041": "Comarca de Paraty",
    "0079": "Regional de Itaipava",
    "0202": "Regional de Madureira",
    "0203": "Regional de Jacarepaguá",
    "0206": "Regional de Santa Cruz",
    "0207": "Regional da Ilha do Governador",
    "0208": "Regional do Méier",
    "0209": "Regional da Barra da Tijuca",
}
FONTE = "TJRJ, Código das Serventias (Numeração Única), conferido em 23/12/2026; tabela parcial"


def foro_de(numero):
    """Nome do foro para o número CNJ (com ou sem máscara), ou '' se não houver na tabela."""
    s = re.sub(r"\D", "", str(numero or ""))
    if len(s) != 20 or s[13] != "8" or s[14:16] != "19":
        return ""
    return TJRJ.get(s[16:20], "")
