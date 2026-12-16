"""Restaura o arquivo de migração (.zip) neste computador. Uso: python restaurar.py ARQUIVO.zip   (ou use restaurar.bat)."""
import sys

import app
import migracao


def main():
    if len(sys.argv) < 2:
        print("Uso: python restaurar.py ARQUIVO.zip")
        return 2
    arquivo = " ".join(sys.argv[1:]).strip().strip('"')
    print(f"Pasta de dados deste computador: {app.DADOS}")
    try:
        r = migracao.restaurar(arquivo, app.DADOS)
    except migracao.ErroMigracao as e:
        print("NÃO RESTAUROU:", e)
        return 1
    print(f"Restaurado: {r['processos']} processo(s) e {r['usuarios']} usuário(s) (arquivo gerado em {r['gerado_em']}, versão {r['versao_origem']}).")
    if r["copia_anterior"]:
        print("O que existia antes foi guardado em:", r["copia_anterior"])
    if not r["senha_email_mantida"]:
        print("Atenção: a senha do e-mail não vai no arquivo. Digite-a de novo em Administração > Configurações.")
    print("Agora abra o programa normalmente.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
