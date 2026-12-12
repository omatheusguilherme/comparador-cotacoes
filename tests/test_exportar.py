import csv
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from openpyxl import load_workbook
from PySide6.QtWidgets import QApplication

from comparador.motor.analise import analisar
from comparador.motor.equivalencia import casar_itens
from comparador.saida.exportar import COMPLETO, FORNECEDORES, ITENS, _para_csv, exportar
from comparador.motor.indicadores import confrontar
from comparador.motor.leitura import ler_cotacoes
from comparador.saida.relatorio import ErroDeExportacao
from comparador.saida.tabelas import item_por_item

EXEMPLOS = sorted((Path(__file__).parent.parent / "dados_exemplo").glob("cotacao_*.xlsx"))


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def dados():
    cotacoes = ler_cotacoes(EXEMPLOS)
    grupos = casar_itens(cotacoes)
    return cotacoes, grupos, analisar(cotacoes, grupos)


def test_confronto_e_igual_dos_dois_lados(dados):
    _, grupos, analise = dados
    ida, volta = confrontar(0, 1, grupos, analise), confrontar(1, 0, grupos, analise)
    assert ida.mais_barato == volta.mais_barato
    assert ida.diferenca == pytest.approx(volta.diferenca)
    assert ida.vitorias_a == volta.vitorias_b


def test_tabela_item_por_item_tem_uma_linha_por_produto_mais_os_totais(dados):
    _, grupos, analise = dados
    tabela = item_por_item(grupos, analise)
    assert len(tabela.linhas) == len(grupos) + 3
    assert all(len(linha) == len(tabela.colunas) for linha in tabela.linhas)


@pytest.mark.parametrize("conteudo", [COMPLETO, ITENS, FORNECEDORES])
@pytest.mark.parametrize("formato", [".xlsx", ".pdf", ".csv"])
def test_exporta_todo_conteudo_em_todo_formato(app, dados, tmp_path, conteudo, formato):
    arquivo = exportar(*dados, tmp_path / f"saida{formato}", conteudo)
    assert arquivo.stat().st_size > 200
    if formato == ".pdf":
        assert arquivo.read_bytes().startswith(b"%PDF")


def test_excel_completo_tem_a_aba_fornecedor_x_fornecedor(dados, tmp_path):
    arquivo = exportar(*dados, tmp_path / "tudo.xlsx")
    assert "Fornecedor x fornecedor" in load_workbook(arquivo).sheetnames


def test_csv_abre_no_excel_em_portugues(dados, tmp_path):
    arquivo = exportar(*dados, tmp_path / "itens.csv", ITENS)
    linhas = list(csv.reader(arquivo.read_text(encoding="utf-8-sig").splitlines(), delimiter=";"))
    assert linhas[0] == ["Item por item"]
    assert "0,42" in linhas[2]  # vírgula no lugar do ponto


def test_csv_nao_deixa_texto_virar_formula():
    assert _para_csv("=1+1") == "'=1+1"
    assert _para_csv("Cimento") == "Cimento"


def test_nao_sobrescreve_cotacao_original(dados):
    with pytest.raises(ErroDeExportacao):
        exportar(*dados, EXEMPLOS[0], ITENS)
