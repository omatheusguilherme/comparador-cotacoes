"""Testes da etapa 3: padronização das descrições."""

from pathlib import Path

import pytest

from comparador.motor.leitura import ler_cotacao
from comparador.motor.normalizacao import normalizar_descricao

PASTA_EXEMPLOS = Path(__file__).parent.parent / "dados_exemplo"


@pytest.mark.parametrize(
    "escrito, esperado",
    [
        # Maiúsculas, acentos e espaços
        ("  Areia   média lavada ", "AREIA MEDIA LAVADA"),
        ("Vergalhão", "VERGALHAO"),
        # Abreviações
        ("PARAF SEXT ZB", "PARAFUSO SEXTAVADO ZINCADO BRANCO"),
        ("Tubo Sold. Galv.", "TUBO SOLDAVEL GALVANIZADO"),
        ("cx c/100", "CAIXA COM 100"),
        # Medidas
        ("50 kg", "50KG"),
        ("10,0MM", "10MM"),
        ("2,50 m", "2.5M"),
        ("Ø10mm (12 m)", "10MM 12M"),
        ("25 mm x 6 m", "25MM 6M"),
        ("M8 x 30", "8X30MM"),
        ("8x30mm", "8X30MM"),
        ('Registro 3/4"', "REGISTRO 3/4POL"),
        ("Registro 1.1/2 pol", "REGISTRO 1 1/2POL"),
        ("Registro 1½”", "REGISTRO 1 1/2POL"),
        ("Tubo DN 50", "TUBO DN50"),
        ("Caixa 1.000 L", "CAIXA 1000L"),
        # Códigos e símbolos
        ("CPII-32", "CP II 32"),
        ("CP-II 32", "CP II 32"),
        ("CA-50", "CA50"),
        ("Arame nº 18", "ARAME 18"),
        ("Joelho 90°", "JOELHO 90 GRAUS"),
        ("JOELHO 90", "JOELHO 90 GRAUS"),
        # Vazio não quebra
        ("", ""),
    ],
)
def test_padroniza(escrito, esperado):
    assert normalizar_descricao(escrito) == esperado


@pytest.mark.parametrize(
    "um_jeito, outro_jeito",
    [
        ("PARAF SEXT M8X30 ZB", "Paraf. sext. M8 x 30 zinc. branco"),
        ("Parafuso sextavado 8x40mm zincado", "Parafuso Sextavado M8x40 Zincado"),
        ("TUBO PVC SOLD 25MM 6M", "Tubo PVC Sold. 25 mm x 6 m"),
        ("Joelho 90 graus PVC soldável 25mm", "Joelho 90° PVC soldável 25 mm"),
    ],
)
def test_jeitos_diferentes_ficam_iguais(um_jeito, outro_jeito):
    assert normalizar_descricao(um_jeito) == normalizar_descricao(outro_jeito)


@pytest.mark.parametrize(
    "um_item, outro_item",
    [
        ("Parafuso M8x30", "Parafuso M8x40"),
        ("Tubo 25mm", "Tubo 32mm"),
        ("Joelho 90°", "Joelho 45°"),
        ("Cimento CP II-32", "Cimento CP IV-32"),
        ("Vergalhão 10mm", "Vergalhão 12,5mm"),
    ],
)
def test_itens_diferentes_continuam_diferentes(um_item, outro_item):
    assert normalizar_descricao(um_item) != normalizar_descricao(outro_item)


def test_padronizar_duas_vezes_nao_muda_nada():
    """Vale para todos os itens das cotações de exemplo."""
    for arquivo in PASTA_EXEMPLOS.glob("*.xlsx"):
        for item in ler_cotacao(arquivo).itens:
            uma_vez = normalizar_descricao(item.descricao)
            assert normalizar_descricao(uma_vez) == uma_vez
