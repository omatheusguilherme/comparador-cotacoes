"""Teste da etapa 1: as bibliotecas instalam e as cotações de exemplo existem."""

from pathlib import Path

import pandas as pd

PASTA_EXEMPLOS = Path(__file__).parent.parent / "dados_exemplo"


def test_tres_cotacoes_de_exemplo_existem():
    arquivos = sorted(PASTA_EXEMPLOS.glob("cotacao_*.xlsx"))
    assert len(arquivos) == 3


def test_cotacoes_tem_as_colunas_esperadas():
    for arquivo in PASTA_EXEMPLOS.glob("cotacao_*.xlsx"):
        itens = pd.read_excel(arquivo, sheet_name="itens")
        assert list(itens.columns) == ["descricao", "unidade", "quantidade", "preco_unitario", "marca"]
        assert len(itens) > 0
