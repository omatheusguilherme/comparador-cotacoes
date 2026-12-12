"""Testes da etapa 6: o Excel do mapa de cotação."""

from pathlib import Path

import pytest
from openpyxl import load_workbook

from comparador.motor.analise import analisar
from comparador.motor.equivalencia import CASADO, Grupo, casar_itens
from comparador.motor.leitura import Cotacao, Item, ler_cotacoes
from comparador.saida.relatorio import AMARELO, VERDE, VERMELHO, ErroDeExportacao, exportar_mapa
from comparador.saida.temas import TEMAS

PASTA_EXEMPLOS = Path(__file__).parent.parent / "dados_exemplo"

# Coluna do preço unitário de cada fornecedor na aba "Mapa".
PRECO_ALFA, PRECO_BETA, PRECO_GAMA = "D", "H", "L"


@pytest.fixture
def cotacoes():
    return ler_cotacoes(sorted(PASTA_EXEMPLOS.glob("cotacao_*.xlsx")))


@pytest.fixture
def planilha(cotacoes, tmp_path):
    """O Excel gerado com as cotações de exemplo (tmp_path = pasta temporária)."""
    grupos = casar_itens(cotacoes)
    caminho = exportar_mapa(cotacoes, grupos, analisar(cotacoes, grupos), tmp_path / "mapa.xlsx")
    return load_workbook(caminho)


def linha_de(aba, comeco: str) -> int:
    """Número da linha cuja primeira coluna começa com esse texto."""
    for celula in aba["A"]:
        if str(celula.value).startswith(comeco):
            return celula.row
    raise AssertionError(f"Não achei a linha '{comeco}'")


def cor(celula) -> str:
    return celula.fill.start_color.rgb


def test_tem_as_cinco_abas(planilha):
    assert planilha.sheetnames == ["Painel", "Item a item", "Fornecedor x fornecedor", "Mapa", "Alertas"]


def textos(aba) -> str:
    """Tudo o que está escrito na aba, num texto só."""
    return "\n".join(str(c.value) for linha in aba.iter_rows() for c in linha if c.value)


def test_painel_responde_onde_comprar(planilha):
    painel = textos(planilha["Painel"])
    assert "MELHOR CUSTO-BENEFÍCIO" in painel
    assert "Alfa Materiais de Construção" in painel
    for parte in ["RANKING", "PONTOS FORTES E CUIDADOS", "VALE A PENA DIVIDIR A COMPRA?",
                  "ANTES DE FECHAR, CONFIRA", "COMO A NOTA É CALCULADA", "R$ 580,50"]:
        assert parte in painel


def test_aba_item_a_item(planilha):
    aba = planilha["Item a item"]
    assert aba.max_row >= 11  # cabeçalho + 10 produtos
    assert aba["A2"].value.startswith("Arame")  # onde há mais dinheiro em jogo


@pytest.mark.parametrize("tema", TEMAS)
def test_cada_tema_pinta_o_cabecalho(cotacoes, tmp_path, tema):
    grupos = casar_itens(cotacoes)
    caminho = exportar_mapa(
        cotacoes, grupos, analisar(cotacoes, grupos), tmp_path / "mapa.xlsx", tema
    )
    assert cor(load_workbook(caminho)["Mapa"]["A1"]).endswith(TEMAS[tema].escuro)


def test_menor_preco_em_verde(planilha):
    aba = planilha["Mapa"]
    linha = linha_de(aba, "Cimento")
    assert cor(aba[f"{PRECO_BETA}{linha}"]) == VERDE.start_color.rgb
    assert cor(aba[f"{PRECO_ALFA}{linha}"]) != VERDE.start_color.rgb
    assert aba[f"{PRECO_BETA}{linha}"].value == 34.50


def test_item_faltando_em_vermelho(planilha):
    aba = planilha["Mapa"]
    linha = linha_de(aba, "Areia")
    assert aba[f"J{linha}"].value == "Não cotou"  # Gama não cotou areia
    assert cor(aba[f"J{linha}"]) == VERMELHO.start_color.rgb


def test_pendente_em_amarelo(planilha):
    aba = planilha["Mapa"]
    linha = linha_de(aba, "Arame")
    assert "(confirmar)" in aba[f"A{linha}"].value
    assert cor(aba[f"A{linha}"]) == AMARELO.start_color.rgb


def test_unidade_diferente_nao_ganha_verde_e_tem_comentario(planilha):
    """Gama cotou o parafuso em caixa: o preço da caixa não se compara."""
    aba = planilha["Mapa"]
    celula = aba[f"{PRECO_GAMA}{linha_de(aba, 'Parafuso sextavado 8x30')}"]
    assert cor(celula) != VERDE.start_color.rgb
    assert "CX" in celula.comment.text


def test_totais_no_rodape(planilha):
    aba = planilha["Mapa"]
    linha = linha_de(aba, "Total cotado")
    totais = [aba[f"{coluna}{linha}"].value for coluna in "BFJ"]
    assert totais == pytest.approx([14197.00, 11504.50, 16775.00])


def test_aba_de_alertas(planilha):
    tipos = [celula.value for celula in planilha["Alertas"]["C"]]
    assert "unidade diferente" in tipos
    assert "preço fora do padrão" in tipos


def test_nao_sobrescreve_cotacao_original(cotacoes):
    grupos = casar_itens(cotacoes)
    original = cotacoes[0].arquivo
    antes = original.read_bytes()
    with pytest.raises(ErroDeExportacao):
        exportar_mapa(cotacoes, grupos, analisar(cotacoes, grupos), original)
    assert original.read_bytes() == antes


def test_texto_do_fornecedor_nunca_vira_formula(tmp_path):
    lista = [Cotacao(arquivo=Path("a.xlsx"), fornecedor="=1+1")]
    grupos = [Grupo({0: Item(2, "=HYPERLINK(0)", "UN", 1, 10)}, CASADO, None)]
    caminho = exportar_mapa(lista, grupos, analisar(lista, grupos), tmp_path / "mapa")

    assert caminho.name == "mapa.xlsx"  # a extensão é colocada sozinha
    aba = load_workbook(caminho)["Mapa"]
    assert aba["B1"].data_type == "s"
    assert aba["A3"].data_type == "s"
    assert aba["B3"].data_type == "s"
