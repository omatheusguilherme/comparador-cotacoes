"""Exporta o mapa comparativo para Excel.

O arquivo gerado tem cinco abas:
- "Painel": onde comprar, ranking, pontos fortes e cuidados (veja painel.py).
- "Item a item": cada produto, quem vende mais barato e quanto dá para economizar.
- "Fornecedor x fornecedor": todos lado a lado e cada dupla frente a frente.
- "Mapa": um produto por linha, um fornecedor ao lado do outro.
  Verde = menor preço, vermelho = não cotou, amarelo = confirmar se é o mesmo item.
- "Alertas": o que vale conferir antes de decidir, e os problemas dos arquivos.

Uso:
    grupos = casar_itens(cotacoes)
    analise = analisar(cotacoes, grupos)
    exportar_mapa(cotacoes, grupos, analise, "mapa.xlsx")

Para testar com as cotações de exemplo:
    python -m comparador.saida.relatorio
"""

from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.formatting.rule import DataBarRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from comparador.motor.analise import Analise, analisar, precos_comparaveis
from comparador.motor.equivalencia import PENDENTE, Grupo, casar_itens
from comparador.motor.indicadores import Indicadores, calcular_indicadores
from comparador.motor.leitura import Cotacao, ler_cotacoes
from comparador.saida.painel import montar_painel
from comparador.saida.tabelas import Reais, Tabela, fornecedores_lado_a_lado, um_contra_um
from comparador.saida.temas import TEMA_PADRAO, TEMAS, Tema

FORMATO_REAIS = '"R$" #,##0.00'


def _cor(codigo: str) -> PatternFill:
    """Pinta o fundo da célula. O código é a cor em hexadecimal (RRGGBB)."""
    return PatternFill("solid", start_color=codigo)


VERDE = _cor("C6EFCE")
VERMELHO = _cor("FFC7CE")
AMARELO = _cor("FFEB9C")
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


def _titulo(aba, linha: int, coluna: int, texto: str, tema: Tema):
    """Célula de cabeçalho, nas cores do tema."""
    celula = _escrever(aba, linha, coluna, texto, fundo=_cor(tema.escuro))
    celula.font = Font(bold=True, color=tema.texto_no_escuro)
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
            item.preco_final,
            FORMATO_REAIS,
            # Amarelo tem prioridade: não adianta ser o menor se talvez nem
            # seja o mesmo produto. O negrito continua mostrando o menor.
            fundo=fundo or (VERDE if e_o_menor else None),
            negrito=e_o_menor,
        )
        _escrever(
            aba, linha, coluna + 3, item.quantidade * item.preco_final, FORMATO_REAIS, fundo
        )

        # Alerta deste fornecedor vira um comentário na célula do preço.
        mensagens = [alerta.mensagem for alerta in alertas if alerta.cotacao == posicao]
        if mensagens:
            preco.comment = Comment("\n".join(mensagens), "Comparador", width=260, height=90)


def _aba_mapa(
    aba, cotacoes: list[Cotacao], grupos: list[Grupo], analise: Analise, tema: Tema
) -> None:
    aba.title = "Mapa"

    # Cabeçalho em duas linhas: nome do fornecedor em cima, colunas embaixo.
    _titulo(aba, 1, 1, "Produto", tema)
    _titulo(aba, 2, 1, "", tema)
    aba.merge_cells(start_row=1, start_column=1, end_row=2, end_column=1)
    for posicao, resumo in enumerate(analise.fornecedores):
        inicio = _primeira_coluna(posicao)
        for deslocamento, nome in enumerate(COLUNAS_POR_FORNECEDOR):
            _titulo(aba, 1, inicio + deslocamento, resumo.fornecedor if not deslocamento else "", tema)
            _titulo(aba, 2, inicio + deslocamento, nome, tema)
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
# 3. Aba "Item a item"
# ---------------------------------------------------------------------------


def _aba_itens(aba, analise: Analise, indicadores: Indicadores, tema: Tema) -> None:
    titulos = [
        "Produto", "Quem vende mais barato", "Quantidade", "Menor preço unit.",
        "Maior preço unit.", "Diferença", "Dinheiro em jogo", "O que observar",
    ]
    for coluna, texto in enumerate(titulos, start=1):
        _titulo(aba, 1, coluna, texto, tema)

    # Já vem ordenado: onde há mais dinheiro em jogo fica em cima.
    for linha, produto in enumerate(indicadores.produtos, start=2):
        quem = " e ".join(analise.fornecedores[i].fornecedor for i in produto.mais_baratos)
        valores = [
            (produto.nome, None),
            (quem, None),
            (f"{produto.quantidade:g} {produto.unidade}", None),
            (produto.menor_preco, FORMATO_REAIS),
            (produto.maior_preco, FORMATO_REAIS),
            (produto.diferenca, "0%"),
            (produto.em_jogo, FORMATO_REAIS),
            ("\n".join(produto.observacoes) or "✔ Tudo certo", None),
        ]
        for coluna, (valor, formato) in enumerate(valores, start=1):
            _escrever(aba, linha, coluna, valor, formato)
        # Linhas altas: mais fácil de ler.
        aba.row_dimensions[linha].height = 18 * max(1, len(produto.observacoes)) + 8

    ultima = len(indicadores.produtos) + 1
    if indicadores.produtos:
        # Barrinha dentro da célula: dá para ver de longe onde está o dinheiro.
        barra = DataBarRule(start_type="num", start_value=0, end_type="max", color=tema.destaque)
        aba.conditional_formatting.add(f"G2:G{ultima}", barra)
        aba.auto_filter.ref = f"A1:H{ultima}"  # botões para filtrar e ordenar

    explicacao = '"Dinheiro em jogo" é quanto se paga a mais comprando do mais caro.'
    aba.cell(ultima + 2, 1, explicacao).font = Font(italic=True, color="5F5E5A")

    _larguras(aba, [40, 36, 13, 15, 15, 12, 18, 36])
    aba.freeze_panes = "B2"
    _para_imprimir(aba)


# ---------------------------------------------------------------------------
# 4. Aba "Alertas"
# ---------------------------------------------------------------------------


def _aba_alertas(aba, cotacoes: list[Cotacao], analise: Analise, tema: Tema) -> None:
    for coluna, texto in enumerate(["Fornecedor", "Onde", "Tipo", "O que conferir"], start=1):
        _titulo(aba, 1, coluna, texto, tema)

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
# 5. Abas feitas a partir de tabelas prontas (veja tabelas.py)
# ---------------------------------------------------------------------------


def aba_de_tabelas(aba, tabelas: list[Tabela], tema: Tema) -> None:
    """Escreve uma ou mais tabelas, uma embaixo da outra."""
    linha = 1
    for tabela in tabelas:
        aba.cell(linha, 1, tabela.titulo).font = Font(bold=True, size=13)
        linha += 1
        for coluna, texto in enumerate(tabela.colunas, start=1):
            _titulo(aba, linha, coluna, texto, tema)
        linha += 1
        for valores in tabela.linhas:
            for coluna, valor in enumerate(valores, start=1):
                formato = FORMATO_REAIS if isinstance(valor, Reais) else None
                _escrever(aba, linha, coluna, valor, formato)
            linha += 1
        if tabela.nota:
            aba.cell(linha, 1, tabela.nota).font = Font(italic=True, color="5F5E5A")
            linha += 1
        linha += 1

    colunas = max(len(t.colunas) for t in tabelas)
    _larguras(aba, [44] + [22] * (colunas - 1))
    _para_imprimir(aba)


# ---------------------------------------------------------------------------
# 6. Função que o resto do programa usa
# ---------------------------------------------------------------------------


def exportar_mapa(
    cotacoes: list[Cotacao],
    grupos: list[Grupo],
    analise: Analise,
    destino: str | Path,
    tema: str = TEMA_PADRAO,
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
    cores = TEMAS[tema]
    indicadores = calcular_indicadores(cotacoes, grupos, analise)
    montar_painel(planilha.active, grupos, analise, indicadores, cores)
    _aba_itens(planilha.create_sheet("Item a item"), analise, indicadores, cores)
    aba_de_tabelas(
        planilha.create_sheet("Fornecedor x fornecedor"),
        [fornecedores_lado_a_lado(cotacoes, analise, indicadores), um_contra_um(grupos, analise)],
        cores,
    )
    _aba_mapa(planilha.create_sheet("Mapa"), cotacoes, grupos, analise, cores)
    _aba_alertas(planilha.create_sheet("Alertas"), cotacoes, analise, cores)

    salvar_com_aviso(destino, planilha.save)
    return destino


def salvar_com_aviso(destino: Path, salvar) -> None:
    """Chama salvar(destino) e troca erros técnicos por uma frase clara."""
    try:
        salvar(destino)
    except PermissionError as erro:
        raise ErroDeExportacao(
            f"Não consegui salvar '{destino.name}'. Se ele estiver aberto no Excel "
            "ou no leitor de PDF, feche e tente de novo."
        ) from erro
    except OSError as erro:
        raise ErroDeExportacao(f"Não consegui salvar '{destino.name}': {erro}") from erro


if __name__ == "__main__":
    exemplos = Path(__file__).parents[2] / "dados_exemplo"
    lista = ler_cotacoes(sorted(exemplos.glob("cotacao_*.xlsx")))
    grupos = casar_itens(lista)
    analise = analisar(lista, grupos)
    caminho = exportar_mapa(lista, grupos, analise, "mapa_de_cotacao.xlsx")
    print("Gerado:", caminho.resolve())
