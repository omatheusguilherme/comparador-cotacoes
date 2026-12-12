"""Cria uma planilha em branco, no formato que o programa sabe ler.

É só a pessoa preencher (ou pedir ao fornecedor para preencher).
"""

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from comparador.saida.relatorio import salvar_com_aviso
from comparador.saida.temas import TEMA_PADRAO, TEMAS

COLUNAS = ["descricao", "unidade", "quantidade", "preco_unitario", "marca"]

# (campo, obrigatório?, o que escrever)
CONDICOES = [
    ("fornecedor", True, "Nome da empresa"),
    ("prazo_entrega_dias", True, "Número de dias. Ex.: 7"),
    ("frete", True, "Valor em reais. Use 0 se for grátis"),
    ("condicao_pagamento", True, "Ex.: à vista, 30 dias, 30/60 dias"),
    ("validade_proposta", False, "Até quando o preço vale. Ex.: 31/01/2027"),
    ("tipo_frete", False, "CIF (fornecedor entrega) ou FOB (comprador paga o frete)"),
    ("impostos_percentual", False, "Só os impostos que NÃO estão no preço. Ex.: 5%"),
    ("desconto_percentual", False, "Desconto sobre os preços. Ex.: 3%"),
    ("pedido_minimo", False, "Menor valor de compra que o fornecedor aceita"),
    ("garantia_meses", False, "Número de meses. Ex.: 12"),
]


def _cabecalho(aba, titulos: list[str], larguras: list[int]) -> None:
    tema = TEMAS[TEMA_PADRAO]
    aba.append(titulos)
    for celula, largura in zip(aba[1], larguras):
        celula.font = Font(bold=True, color=tema.texto_no_escuro)
        celula.fill = PatternFill("solid", start_color=tema.escuro)
        aba.column_dimensions[celula.column_letter].width = largura
    aba.freeze_panes = "A2"


def criar_modelo(destino: str | Path) -> Path:
    destino = Path(destino)
    if destino.suffix.lower() != ".xlsx":
        destino = destino.with_name(destino.name + ".xlsx")

    planilha = Workbook()
    itens = planilha.active
    itens.title = "itens"
    _cabecalho(itens, COLUNAS, [48, 12, 14, 18, 20])

    condicoes = planilha.create_sheet("condicoes")
    _cabecalho(condicoes, ["campo", "valor"], [26, 36])
    for campo, _, _ in CONDICOES:
        condicoes.append([campo])

    # Esta aba é só para a pessoa ler: o programa não olha para ela.
    ajuda = planilha.create_sheet("como preencher")
    _cabecalho(ajuda, ["Onde", "O que escrever", "Precisa?"], [26, 62, 12])
    ajuda.append(["Aba itens", "Um produto por linha. A coluna marca pode ficar vazia.", "Sim"])
    for campo, obrigatorio, explicacao in CONDICOES:
        ajuda.append([campo, explicacao, "Sim" if obrigatorio else "Opcional"])
    for linha in ajuda.iter_rows(min_row=2):
        for celula in linha:
            celula.alignment = Alignment(wrap_text=True, vertical="top")

    salvar_com_aviso(destino, planilha.save)
    return destino
