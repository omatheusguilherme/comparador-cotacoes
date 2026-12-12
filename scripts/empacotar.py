"""Gera o executável e o .zip para enviar a quem vai testar.

Rodar (com o ambiente virtual ativo, na pasta do projeto):
    python scripts/empacotar.py

O resultado fica em dist/Comparador-de-Cotacoes-v<versão>.zip

Se o Windows deste computador bloquear programas sem assinatura (Controle
Inteligente de Aplicativos), o teste do .exe não roda. Nesse caso use:
    python scripts/empacotar.py --sem-teste
e teste o .zip num computador que permita.
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from comparador import __version__  # noqa: E402
DIST = RAIZ / "dist"
NOME = "Comparador de Cotacoes"

LEIA_ME = """COMPARADOR DE COTAÇÕES (versão de teste)
Código aberto: https://github.com/omatheusguilherme/comparador-cotacoes

COMO ABRIR
1. No computador, clique com o botão direito no arquivo .zip e escolha "Extrair tudo".
2. Entre na pasta que apareceu.
3. Dê dois cliques em "Comparador de Cotacoes.exe".

Se o Windows mostrar "O Windows protegeu o computador":
clique em "Mais informações" e depois em "Executar assim mesmo".
Isso aparece porque o programa não tem assinatura digital, que é paga.

Se o Windows disser que o "Controle Inteligente de Aplicativos" bloqueou
o programa, não precisa mudar nada no computador: só avise quem te enviou.

COMO TESTAR
1. Escreva seu nome e e-mail (só na primeira vez; ficam só no seu computador).
2. Clique em "Adicionar cotações".
3. Abra a pasta "cotacoes de teste", selecione os 3 arquivos
   (segure Ctrl e clique em cada um) e clique em "Abrir".
4. Veja o resultado e experimente o botão "Exportar".

Ficou com dúvida? Aperte o botão "?" no canto de cima.

As empresas e os preços de teste são inventados.
"""


def main() -> None:
    subprocess.run(
        [
            sys.executable, "-m", "PyInstaller",
            "--noconfirm", "--clean",
            "--onedir",  # uma pasta com o .exe: abre mais rápido que um arquivo só
            "--windowed",  # sem a janela preta do terminal
            "--name", NOME,
            # Bibliotecas que o programa não usa: ficam de fora para o .zip ser menor.
            "--exclude-module", "pandas",
            "--exclude-module", "numpy",
            "--exclude-module", "pytest",
            "--paths", str(RAIZ),
            str(RAIZ / "scripts" / "iniciar.py"),
        ],
        cwd=RAIZ,
        check=True,
    )
    pasta = DIST / NOME
    exemplos = sorted((RAIZ / "dados_exemplo").glob("cotacao_*.xlsx"))

    testado = "--sem-teste" not in sys.argv
    if testado:
        testar(pasta / f"{NOME}.exe", exemplos)

    (pasta / "LEIA-ME.txt").write_text(LEIA_ME, encoding="utf-8-sig")
    destino = pasta / "cotacoes de teste"
    destino.mkdir()
    for arquivo in exemplos:
        shutil.copy(arquivo, destino)

    nome_do_zip = DIST / f"Comparador-de-Cotacoes-v{__version__}"
    zip_pronto = shutil.make_archive(str(nome_do_zip), "zip", DIST, NOME)
    tamanho = Path(zip_pronto).stat().st_size / 1_000_000
    print(f"\nPronto: {zip_pronto} ({tamanho:.0f} MB)")
    if not testado:
        print("ATENÇÃO: o .exe NÃO foi testado.")


def testar(exe: Path, exemplos: list[Path]) -> None:
    """Roda o .exe de verdade e confere se ele compara e exporta."""
    with tempfile.TemporaryDirectory() as temporaria:
        pasta = Path(temporaria)
        for arquivo in exemplos:
            shutil.copy(arquivo, pasta)
        resultado = subprocess.run([str(exe), "--autoteste", str(pasta)], timeout=120)
        faltando = [f for f in ("saida.xlsx", "saida.pdf", "saida.csv")
                    if not (pasta / f).is_file()]
        if resultado.returncode != 0 or faltando:
            erro = pasta / "erro.txt"
            detalhe = erro.read_text(encoding="utf-8") if erro.is_file() else str(faltando)
            raise SystemExit(f"O executável falhou no teste:\n{detalhe}")
        shutil.copy(pasta / "tela.png", DIST / "tela_do_teste.png")
    print("Teste do executável: OK")


if __name__ == "__main__":
    main()
