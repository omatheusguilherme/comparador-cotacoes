"""Ponto de partida do executável (.exe).

`--autoteste PASTA` abre o programa, compara as cotações que estão na pasta,
exporta nos três formatos e fecha. O empacotar.py usa isso para conferir se o
.exe saiu funcionando.
"""

import sys
from pathlib import Path

from comparador.app import main


def autoteste(pasta: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from comparador.app import Janela
    from comparador.saida.exportar import exportar

    app = QApplication(sys.argv)
    usuario = pasta / "usuario.json"
    usuario.write_text('{"nome": "Teste", "email": "teste@exemplo.com"}', encoding="utf-8")
    janela = Janela(usuario)
    janela.show()
    tela = janela.principal
    tela.adicionar_arquivos(sorted(pasta.glob("cotacao_*.xlsx")))
    app.processEvents()
    for formato in (".xlsx", ".pdf", ".csv"):
        exportar(tela.cotacoes, *tela.resultado, pasta / f"saida{formato}")
    janela.grab().save(str(pasta / "tela.png"))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--autoteste":
        try:
            autoteste(Path(sys.argv[2]))
        except Exception:
            import traceback

            Path(sys.argv[2], "erro.txt").write_text(traceback.format_exc(), encoding="utf-8")
            sys.exit(1)
    else:
        main()
