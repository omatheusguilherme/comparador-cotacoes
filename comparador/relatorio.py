"""Exporta o mapa comparativo para Excel.

O arquivo gerado tem três abas:
- "Mapa": um produto por linha, um fornecedor ao lado do outro.
  Verde = menor preço, vermelho = não cotou, amarelo = confirmar se é o mesmo item.
- "Resumo": mais barata, mais cara, entrega mais rápida e os números de cada um.
- "Alertas": o que vale conferir antes de decidir, e os problemas dos arquivos.

Uso:
    grupos = casar_itens(cotacoes)
    analise = analisar(cotacoes, grupos)
    exportar_mapa(cotacoes, grupos, analise, "mapa.xlsx")

Para testar com as cotações de exemplo:
    python -m comparador.relatorio
"""

from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from comparador.analise import Analise, analisar, precos_comparaveis
from comparador.equivalencia import PENDENTE, Grupo, casar_itens
from comparador.leitura import Cotacao, ler_cotacoes

FORMATO_REAIS = '"R$" #,##0.00'


def _cor(codigo: str) -> PatternFill:
    """Pinta o fundo da célula. O código é a cor em hexadecimal (RRGGBB)."""
    return PatternFill("solid", start_color=codigo)


VERDE = _cor("C6EFCE")
VERMELHO = _cor("FFC7CE")
AMARELO = _cor("FFEB9C")
AZUL = _cor("1F4E78")  # fundo dos títulos
CINZA = _cor("F2F2F2")  # fundo dos totais

LINHA_FINA = Side(style="thin", color="BFBFBF")
BORDA = Border(left=LINHA_FINA, right=LINHA_FINA, top=LINHA_FINA, bottom=LINHA_FINA)


class ErroDeExportacao(Exception):
    """Não foi possível salvar o relatório."""


# ---------------------------------------------------------------------------
# 1. Ajudantes para escrever células
# ---------------------------------------------------------------------------


def _escrever(aba, linha: int, coluna: int, valor, formato=None, fundo=None, negrito=False):
    """Escreve numa célula e já aplica o visual."""
    celula = aba.cell(row=linha, column=coluna, value=valor)
    # Segurança: uma descrição começando com "=" viraria uma fórmula no Excel.
    # Como o texto vem do arquivo do fornecedor, forçamos a ser só texto.
    if isinstance(valor, str):
        celula.data_type = "s"
    celula.border = BORDA
    celula.alignment = Alignment(vertical="center", wrap_text=True)
    if formato:
        celula.number_format = formato
    if fundo:
        celula.fill = fundo
    if negrito:
        celula.font = Font(bold=True)
    return celula


def _titulo(aba, linha: int, coluna: int, texto: str):
    """Célula de cabeçalho: fundo azul e letra branca."""
    celula = _escrever(aba, linha, coluna, texto, fundo=AZUL)
    celula.font = Font(bold=True, color="FFFFFF")
    celula.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    return celula


def _larguras(aba, larguras: list[int]) -> None:
    for coluna, largura in enumerate(larguras, start=1):
        aba.column_dimensions[get_column_letter(coluna)].width = largura


def _para_imprimir(aba) -> None:
    """Folha deitada, com todas as colunas numa página só de largura."""
    aba.page_setup.orientation = "landscape"
    aba.page_setup.paperSize = aba.PAPERSIZE_A4
    aba.sheet_properties.pageSetUpPr.fitToPage = True
    aba.page_setup.fitToHeight = 0  # quantas páginas de altura precisar


def _nomes(analise: Analise, posicoes: list[int]) -> str:
    """[0, 2] -> "Alfa e Gama"."""
    if not posicoes:
        return "Não dá para comparar"
    return " e ".join(analise.fornecedores[i].fornecedor for i in posicoes)


# ---------------------------------------------------------------------------
# 2. Aba "Mapa"
# ---------------------------------------------------------------------------

# Cada fornecedor ocupa 4 colunas.
COLUNAS_POR_FORNECEDOR = ["Como o fornecedor escreveu", "Qtd.", "Preço unit.", "Total"]
LARGURAS_POR_FORNECEDOR = [34, 10, 13, 15]


def _primeira_coluna(posicao: int) -> int:
    """Em que coluna começa o fornecedor. A coluna 1 é o nome do produto."""
    return 2 + posicao * len(COLUNAS_POR_FORNECEDOR)


def _linha_do_produto(aba, linha: int, grupo: Grupo, analise: Analise) -> None:
    pendente = grupo.situacao == PENDENTE
    nome = f"{grupo.descricao} (confirmar)" if pendente else grupo.descricao
    _escrever(aba, linha, 1, nome, fundo=AMARELO if pendente else None)

    precos = precos_comparaveis(grupo)
    # Com um preço só, não existe "o menor".
    menor = min(precos.values()) if len(precos) > 1 else None
    alertas = [alerta for alerta in analise.alertas if alerta.produto == grupo.descricao]

    for posicao in range(len(analise.fornecedores)):
        coluna = _primeira_coluna(posicao)
        item = grupo.itens.get(posicao)

        if item is None:
            for deslocamento, texto in enumerate(["Não cotou", "", "", ""]):
                _escrever(aba, linha, coluna + deslocamento, texto, fundo=VERMELHO)
            continue

        fundo = AMARELO if pendente else None
        e_o_menor = menor is not None and precos.get(posicao) == menor

        _escrever(aba, linha, coluna, item.descricao, fundo=fundo)
        _escrever(aba, linha, coluna + 1, f"{item.quantidade:g} {item.unidade}", fundo=fundo)
        preco = _escrever(
            aba,
            linha,
            coluna + 2,
            item.preco_unitario,
            FORMATO_REAIS,
            # Amarelo tem prioridade: não adianta ser o menor se talvez nem
            # seja o mesmo produto. O negrito continua mostrando o menor.
            fundo=fundo or (VERDE if e_o_menor else None),
            negrito=e_o_menor,
        )
        _escrever(
            aba, linha, coluna + 3, item.quantidade * item.preco_unitario, FORMATO_REAIS, fundo
        )

        # Alerta deste fornecedor vira um comentário na célula do preço.
        mensagens = [alerta.mensagem for alerta in alertas if alerta.cotacao == posicao]
        if mensagens:
            preco.comment = Comment("\n".join(mensagens), "Comparador", width=260, height=90)


def _aba_mapa(aba, cotacoes: list[Cotacao], grupos: list[Grupo], analise: Analise) -> None:
    aba.title = "Mapa"

    # Cabeçalho em duas linhas: nome do fornecedor em cima, colunas embaixo.
    _titulo(aba, 1, 1, "Produto")
    _titulo(aba, 2, 1, "")
    aba.merge_cells(start_row=1, start_column=1, end_row=2, end_column=1)
    for posicao, resumo in enumerate(analise.fornecedores):
        inicio = _primeira_coluna(posicao)
        for deslocamento, nome in enumerate(COLUNAS_POR_FORNECEDOR):
            _titulo(aba, 1, inicio + deslocamento, resumo.fornecedor if not deslocamento else "")
            _titulo(aba, 2, inicio + deslocamento, nome)
        aba.merge_cells(
            start_row=1,
            start_column=inicio,
            end_row=1,
            end_column=inicio + len(COLUNAS_POR_FORNECEDOR) - 1,
        )

    linha = 3
    for grupo in grupos:
        _linha_do_produto(aba, linha, grupo, analise)
        linha += 1

    # Totais e condições, uma informação por linha.
    pares = list(zip(cotacoes, analise.fornecedores))
    rodape = [
        ("Total cotado (sem frete)", [r.total for _, r in pares], FORMATO_REAIS),
        ("Total só dos itens que todos cotaram", [r.total_comum for _, r in pares], FORMATO_REAIS),
        ("Frete", [r.frete for _, r in pares], FORMATO_REAIS),
        (
            "Para comparar (itens em comum + frete)",
            [r.total_para_comparar if analise.itens_em_comum else None for _, r in pares],
            FORMATO_REAIS,
        ),
        ("Prazo de entrega (dias)", [r.prazo_entrega_dias for _, r in pares], "0"),
        ("Condição de pagamento", [c.condicao_pagamento or None for c, _ in pares], None),
        ("Itens cotados", [r.cobertura / 100 for _, r in pares], "0%"),
    ]
    for rotulo, valores, formato in rodape:
        _escrever(aba, linha, 1, rotulo, fundo=CINZA, negrito=True)
        for posicao, valor in enumerate(valores):
            inicio = _primeira_coluna(posicao)
            fim = inicio + len(COLUNAS_POR_FORNECEDOR) - 1
            for coluna in range(inicio, fim + 1):
                _escrever(aba, linha, coluna, None, fundo=CINZA)
            if valor is None:
                _escrever(aba, linha, inicio, "Não informado", fundo=CINZA)
            else:
                _escrever(aba, linha, inicio, valor, formato, fundo=CINZA, negrito=True)
            aba.merge_cells(start_row=linha, start_column=inicio, end_row=linha, end_column=fim)
        linha += 1

    # Legenda das cores.
    linha += 1
    for texto, fundo in [
        ("Menor preço unitário", VERDE),
        ("Não cotou", VERMELHO),
        ("Confirmar se é o mesmo produto", AMARELO),
    ]:
        _escrever(aba, linha, 1, texto, fundo=fundo)
        linha += 1

    _larguras(aba, [40] + LARGURAS_POR_FORNECEDOR * len(analise.fornecedores))
    aba.freeze_panes = "B3"  # o nome do produto e o cabeçalho ficam sempre visíveis
    aba.print_title_rows = "1:2"  # repete o cabeçalho em cada página impressa
    _para_imprimir(aba)


# ---------------------------------------------------------------------------
# 3. Aba "Resumo"
# ---------------------------------------------------------------------------


def _aba_resumo(aba, analise: Analise) -> None:
    _titulo(aba, 1, 1, "Destaque")
    _titulo(aba, 1, 2, "Fornecedor")
    destaques = [
        ("Mais barata", analise.mais_barata),
        ("Mais cara", analise.mais_cara),
        ("Mais completa", analise.mais_completa),
        ("Entrega mais rápida", analise.entrega_mais_rapida),
    ]
    for linha, (rotulo, posicoes) in enumerate(destaques, start=2):
        _escrever(aba, linha, 1, rotulo, negrito=True)
        _escrever(aba, linha, 2, _nomes(analise, posicoes))
        aba.merge_cells(start_row=linha, start_column=2, end_row=linha, end_column=5)

    linha = len(destaques) + 2
    _escrever(
        aba,
        linha,
        1,
        '"Mais barata" e "mais cara" comparam só os itens que todos cotaram, mais o frete. '
        "Frete não informado conta como zero.",
    )
    aba.merge_cells(start_row=linha, start_column=1, end_row=linha, end_column=5)
    aba.row_dimensions[linha].height = 32

    linha += 2
    titulos = ["Fornecedor", "Para comparar", "Itens cotados", "Itens que faltaram", "A confirmar"]
    for coluna, texto in enumerate(titulos, start=1):
        _titulo(aba, linha, coluna, texto)
    for resumo in analise.fornecedores:
        linha += 1
        comparar = resumo.total_para_comparar if analise.itens_em_comum else "Não dá para comparar"
        _escrever(aba, linha, 1, resumo.fornecedor, negrito=True)
        _escrever(aba, linha, 2, comparar, FORMATO_REAIS)
        _escrever(aba, linha, 3, resumo.cobertura / 100, "0%")
        _escrever(aba, linha, 4, "\n".join(resumo.faltando) or "Nenhum")
        _escrever(aba, linha, 5, "\n".join(resumo.pendentes) or "Nenhum")

    _larguras(aba, [40, 20, 15, 35, 35])
    _para_imprimir(aba)


# ---------------------------------------------------------------------------
# 4. Aba "Alertas"
# ---------------------------------------------------------------------------


def _aba_alertas(aba, cotacoes: list[Cotacao], analise: Analise) -> None:
    for coluna, texto in enumerate(["Fornecedor", "Onde", "Tipo", "O que conferir"], start=1):
        _titulo(aba, 1, coluna, texto)

    linhas = []
    # Alertas da comparação (preço, unidade, quantidade).
    for alerta in analise.alertas:
        fornecedor = analise.fornecedores[alerta.cotacao].fornecedor
        linhas.append((fornecedor, alerta.produto, alerta.tipo, alerta.mensagem))
    # Problemas encontrados ao ler os arquivos.
    for cotacao in cotacoes:
        for problema in cotacao.problemas:
            onde = f'{cotacao.arquivo.name}, aba "{problema.aba}"'
            if problema.linha:
                onde += f", linha {problema.linha}"
            linhas.append((cotacao.fornecedor, onde, f"{problema.nivel} no arquivo", problema.mensagem))

    if not linhas:
        linhas.append(("", "", "", "Nenhum alerta."))
    for numero, valores in enumerate(linhas, start=2):
        for coluna, valor in enumerate(valores, start=1):
            _escrever(aba, numero, coluna, valor)

    _larguras(aba, [40, 40, 22, 70])
    aba.freeze_panes = "A2"
    _para_imprimir(aba)


# ---------------------------------------------------------------------------
# 5. Função que o resto do programa usa
# ---------------------------------------------------------------------------


def exportar_mapa(
    cotacoes: list[Cotacao], grupos: list[Grupo], analise: Analise, destino: str | Path
) -> Path:
    """Cria o Excel do mapa de cotação e devolve o caminho do arquivo."""
    destino = Path(destino)
    if destino.suffix.lower() != ".xlsx":
        destino = destino.with_name(destino.name + ".xlsx")

    # O programa nunca altera os arquivos originais.
    originais = {cotacao.arquivo.resolve() for cotacao in cotacoes}
    if destino.resolve() in originais:
        raise ErroDeExportacao(
            f"'{destino.name}' é uma das cotações originais. Escolha outro nome."
        )

    planilha = Workbook()
    _aba_mapa(planilha.active, cotacoes, grupos, analise)
    _aba_resumo(planilha.create_sheet("Resumo"), analise)
    _aba_alertas(planilha.create_sheet("Alertas"), cotacoes, analise)

    try:
        planilha.save(destino)
    except PermissionError as erro:
        raise ErroDeExportacao(
            f"Não consegui salvar '{destino.name}'. Se ele estiver aberto no Excel, "
            "feche e tente de novo."
        ) from erro
    except OSError as erro:
        raise ErroDeExportacao(f"Não consegui salvar '{destino.name}': {erro}") from erro
    return destino


if __name__ == "__main__":
    exemplos = Path(__file__).parent.parent / "dados_exemplo"
    lista = ler_cotacoes(sorted(exemplos.glob("cotacao_*.xlsx")))
    grupos = casar_itens(lista)
    caminho = exportar_mapa(lista, grupos, analisar(lista, grupos), "mapa_de_cotacao.xlsx")
    print("Gerado:", caminho.resolve())
