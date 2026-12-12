"""Gera 3 cotações FICTÍCIAS em Excel para demonstração e testes.

Rodar (com o ambiente virtual ativo):
    python dados_exemplo/gerar_exemplos.py

Cada arquivo tem duas abas:
- "itens": descricao, unidade, quantidade, preco_unitario e marca
- "condicoes": fornecedor, prazo de entrega, frete, pagamento, validade,
  tipo de frete, pedido mínimo e garantia

Os três fornecedores escrevem os mesmos produtos de jeitos diferentes,
de propósito, para o programa aprender a casar os itens equivalentes.
"""

from pathlib import Path

from openpyxl import Workbook

PASTA = Path(__file__).parent

# Marcas inventadas, só para os produtos em que a marca costuma importar.
MARCAS = {
    "cotacao_alfa.xlsx": {"Cimento": "Rocha Forte", "Tubo": "HidroMax"},
    "cotacao_beta.xlsx": {"CIM": "Rocha Forte", "TUBO": "PlastiLar"},
    "cotacao_gama.xlsx": {"Cimento": "Pedra Azul", "Tubo": "HidroMax"},
}

# Cada fornecedor: condições comerciais + lista de itens.
# Item: (descricao, unidade, quantidade, preco_unitario)
COTACOES = {
    "cotacao_alfa.xlsx": {
        # Nomes completos, cotou tudo, preço médio.
        "condicoes": {
            "fornecedor": "Alfa Materiais de Construção (fictício)",
            "prazo_entrega_dias": 7,
            "frete": 0,  # frete incluso (CIF)
            "condicao_pagamento": "30 dias",
            "validade_proposta": "31/12/2030",
            "tipo_frete": "CIF",
            "pedido_minimo": 500,
            "garantia_meses": 12,
        },
        "itens": [
            ("Parafuso sextavado 8x30mm zincado", "UN", 500, 0.42),
            ("Parafuso sextavado 8x40mm zincado", "UN", 500, 0.48),
            ("Cimento CP II-32 saco 50kg", "SC", 120, 36.90),
            ("Tubo PVC soldável 25mm barra 6m", "BR", 40, 21.50),
            ("Joelho 90° PVC soldável 25mm", "UN", 60, 1.35),
            ("Vergalhão CA-50 10mm barra 12m", "BR", 80, 48.70),
            ("Arame recozido 18 BWG", "KG", 25, 19.80),
            ("Areia média lavada", "M3", 15, 135.00),
            ("Brita 1", "M3", 12, 142.00),
            ("Luva de raspa cano curto", "PAR", 20, 12.90),
        ],
    },
    "cotacao_beta.xlsx": {
        # Nomes abreviados, deixou 2 itens de fora, o mais barato.
        "condicoes": {
            "fornecedor": "Beta Distribuidora (fictício)",
            "prazo_entrega_dias": 12,
            "frete": 150.00,
            "condicao_pagamento": "à vista",
            "validade_proposta": "15/12/2030",
            "tipo_frete": "FOB",
            "pedido_minimo": 1000,
            "garantia_meses": 3,
        },
        "itens": [
            ("PARAF SEXT M8X30 ZB", "PC", 500, 0.38),
            ("PARAF SEXT M8X40 ZB", "PC", 500, 0.44),
            ("CIM CPII-32 50KG", "SC", 120, 34.50),
            ("TUBO PVC SOLD 25MM 6M", "BR", 40, 19.90),
            ("JOELHO 90 PVC SOLD 25", "PC", 60, 1.20),
            ("VERG CA50 10,0MM 12M", "BR", 80, 46.30),
            ("ARAME RECOZ 18", "KG", 25, 18.50),
            ("AREIA MEDIA LAV", "M3", 15, 128.00),
            # Não cotou: Brita 1 e Luva de raspa.
        ],
    },
    "cotacao_gama.xlsx": {
        # Mistura de estilos, entrega mais rápida, com pegadinhas:
        # - parafuso 8x30 vendido em caixa com 100 (unidade diferente);
        # - preço do arame digitado errado (10x acima, erro provável).
        "condicoes": {
            "fornecedor": "Gama Comércio de Ferragens (fictício)",
            "prazo_entrega_dias": 3,
            "frete": 80.00,
            "condicao_pagamento": "28 dias",
            "validade_proposta": "20/12/2030",
            "tipo_frete": "FOB",
            "pedido_minimo": 300,
            "garantia_meses": 6,
        },
        "itens": [
            ("Paraf. sext. M8 x 30 zinc. branco - cx c/100", "CX", 5, 40.00),
            ("Parafuso Sextavado M8x40 Zincado", "UN", 500, 0.47),
            ("Cimento Portland CP-II 32 - 50 kg", "SC", 120, 37.50),
            ("Tubo PVC Sold. 25 mm x 6 m", "BR", 40, 22.90),
            ("Joelho PVC 90 graus soldável 25mm", "UN", 60, 1.40),
            ("Vergalhão CA 50 Ø10mm (12 m)", "BR", 80, 49.90),
            ("Arame recozido nº 18", "KG", 25, 198.00),
            ("Pedra britada nº 1", "M3", 12, 139.00),
            ("Luva raspa punho curto", "PAR", 20, 11.50),
            # Não cotou: Areia média.
        ],
    },
}


def gerar(nome_arquivo: str, dados: dict) -> Path:
    """Cria um arquivo .xlsx com as abas 'itens' e 'condicoes'."""
    planilha = Workbook()

    aba_itens = planilha.active
    aba_itens.title = "itens"
    aba_itens.append(["descricao", "unidade", "quantidade", "preco_unitario", "marca"])
    for item in dados["itens"]:
        primeira_palavra = item[0].split()[0]
        aba_itens.append([*item, MARCAS.get(nome_arquivo, {}).get(primeira_palavra, "")])

    aba_condicoes = planilha.create_sheet("condicoes")
    aba_condicoes.append(["campo", "valor"])
    for campo, valor in dados["condicoes"].items():
        aba_condicoes.append([campo, valor])

    caminho = PASTA / nome_arquivo
    planilha.save(caminho)
    return caminho


# ---------------------------------------------------------------------------
# Extras para testar na mão (pasta "extras"): 4º e 5º fornecedores, com
# imposto por fora, desconto, proposta vencida e um arquivo CSV.
# ---------------------------------------------------------------------------

EXTRAS = {
    "delta.xlsx": {
        "condicoes": {
            "fornecedor": "Delta Atacado (fictício)",
            "prazo_entrega_dias": 5,
            "frete": None,  # FOB sem valor: o programa deve avisar
            "condicao_pagamento": "30/60 dias",
            "validade_proposta": "01/12/2026",  # já vencida
            "tipo_frete": "FOB",
            "impostos_percentual": 5,  # imposto por fora, soma no preço
            "desconto_percentual": 3,
            "garantia_meses": 24,
        },
        "itens": [
            ("Cimento CP II-32 saco 50kg", "SC", 120, 33.80),
            ("Tubo PVC soldável 25mm barra 6m", "BR", 40, 20.40),
            ("Vergalhão CA-50 10mm barra 12m", "BR", 80, 45.90),
            ("Areia média lavada", "M3", 15, 130.00),
            ("Brita 1", "M3", 12, 140.00),
        ],
    },
}

CSV_EPSILON = (
    "descricao;unidade;quantidade;preco_unitario\n"
    "Cimento CP II-32 saco 50kg;SC;120;35,90\n"
    "Tubo PVC soldável 25mm barra 6m;BR;40;20,90\n"
    "Joelho 90° PVC soldável 25mm;UN;60;1,25\n"
    "Areia média lavada;M3;15;1.250,00\n"  # preço com erro de digitação (10x), para o alerta
    "Brita 1;M3;12;138,00\n"
)
CSV_EPSILON_CONDICOES = (
    "campo;valor\n"
    "fornecedor;Épsilon Materiais (fictício)\n"
    "prazo_entrega_dias;6\n"
    "frete;90,00\n"
    "condicao_pagamento;28 dias\n"
    "validade_proposta;31/12/2030\n"
    "tipo_frete;CIF\n"
    "pedido_minimo;800\n"
)


def gerar_extras() -> None:
    pasta = PASTA / "extras"
    pasta.mkdir(exist_ok=True)
    for nome, dados in EXTRAS.items():
        caminho = gerar(nome, {**dados, "itens": [i for i in dados["itens"]]})
        caminho.replace(pasta / nome)
    (pasta / "epsilon.csv").write_text(CSV_EPSILON, encoding="utf-8-sig")
    (pasta / "epsilon_condicoes.csv").write_text(CSV_EPSILON_CONDICOES, encoding="utf-8-sig")


if __name__ == "__main__":
    for nome, dados in COTACOES.items():
        print("Gerado:", gerar(nome, dados).name)
    gerar_extras()
    print("Gerados os extras em dados_exemplo/extras")
