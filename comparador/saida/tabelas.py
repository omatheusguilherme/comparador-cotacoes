"""Monta as tabelas que são exportadas.

Cada tabela é só uma lista de colunas e linhas. Assim o mesmo conteúdo vira
Excel, PDF ou CSV sem repetir as contas.
"""

from dataclasses import dataclass
from itertools import combinations

from comparador.motor.analise import Analise, precos_comparaveis, referencia
from comparador.motor.equivalencia import PENDENTE, Grupo
from comparador.motor.indicadores import (
    Indicadores,
    condicoes_comerciais,
    confrontar,
    nome_curto,
)
from comparador.motor.leitura import Cotacao


class Reais(float):
    """Um número que é dinheiro, para cada formato escrever do seu jeito."""


@dataclass
class Tabela:
    titulo: str
    colunas: list[str]
    linhas: list[list]
    nota: str = ""


def item_por_item(grupos: list[Grupo], analise: Analise) -> Tabela:
    """Um produto por linha, com o preço e o total de cada fornecedor."""
    nomes = [nome_curto(r.fornecedor) for r in analise.fornecedores]
    colunas = ["Produto", "Quantidade"]
    for nome in nomes:
        colunas += [f"{nome} - unitário", f"{nome} - total"]
    # A coluna de marcas só aparece se alguém informou marca.
    tem_marca = any(item.marca for grupo in grupos for item in grupo.itens.values())
    colunas += ["Mais barato"] + (["Marcas"] if tem_marca else []) + ["Observações"]

    linhas = []
    for grupo in grupos:
        unidade, quantidade = referencia(grupo)
        precos = precos_comparaveis(grupo)
        linha = [grupo.descricao, f"{quantidade:g} {unidade}"]
        observacoes = []
        for posicao, nome in enumerate(nomes):
            item = grupo.itens.get(posicao)
            if item is None:
                linha += ["Não cotou", "—"]
                continue
            linha += [Reais(item.preco_final), Reais(item.preco_final * item.quantidade)]
            if posicao not in precos:
                observacoes.append(f"{nome} cotou por {item.unidade}")
            elif item.quantidade != quantidade:
                observacoes.append(f"{nome} cotou {item.quantidade:g} {item.unidade}")
        if len(precos) > 1:
            menor = min(precos.values())
            linha.append(" e ".join(nomes[i] for i, p in precos.items() if p == menor))
        else:
            linha.append("—")
        if tem_marca:
            linha.append("; ".join(
                f"{nomes[i]}: {item.marca}" for i, item in grupo.itens.items() if item.marca
            ) or "—")
        if grupo.situacao == PENDENTE:
            observacoes.append("Confirmar se é o mesmo produto")
        linha.append("; ".join(observacoes))
        linhas.append(linha)

    def rodape(rotulo, valores):
        linha = [rotulo, ""]
        for valor in valores:
            linha += ["", valor]
        return linha + [""] * (len(colunas) - len(linha))

    resumos = analise.fornecedores
    linhas.append(rodape("Total dos produtos cotados", [Reais(r.total) for r in resumos]))
    linhas.append(rodape(
        "Frete", [Reais(r.frete) if r.frete is not None else "Não informado" for r in resumos]
    ))
    linhas.append(rodape("Total com frete", [Reais(r.total + (r.frete or 0)) for r in resumos]))
    return Tabela(
        "Item por item",
        colunas,
        linhas,
        "Preços já com desconto e impostos. Os totais somam o que cada um cotou: "
        "quem cotou menos itens tem total menor.",
    )


def fornecedores_lado_a_lado(
    cotacoes: list[Cotacao], analise: Analise, indicadores: Indicadores
) -> Tabela:
    """Um fornecedor por coluna, com tudo sobre ele."""
    resumos = analise.fornecedores
    notas = {n.cotacao: n.total for n in indicadores.notas}
    total_de_itens = len(indicadores.produtos)

    def linha(rotulo, valor):
        return [rotulo] + [valor(i, r) for i, r in enumerate(resumos)]

    linhas = [
        linha("Nota de custo-benefício (0 a 100)", lambda i, r: notas.get(i, "—")),
        linha("Total dos produtos cotados", lambda i, r: Reais(r.total)),
        linha("Frete", lambda i, r: Reais(r.frete) if r.frete is not None else "Não informado"),
        linha("Total com frete", lambda i, r: Reais(r.total + (r.frete or 0))),
        linha(
            "Preço para comparar (itens que todos cotaram + frete)",
            lambda i, r: Reais(r.total_para_comparar) if analise.itens_em_comum else "—",
        ),
        linha("Itens cotados", lambda i, r: f"{total_de_itens - len(r.faltando)} de {total_de_itens}"),
        linha(
            "Prazo de entrega",
            lambda i, r: f"{r.prazo_entrega_dias} dias"
            if r.prazo_entrega_dias is not None else "Não informado",
        ),
        linha("Pagamento", lambda i, r: cotacoes[i].condicao_pagamento or "Não informado"),
        linha("Não cotou", lambda i, r: ", ".join(r.faltando) or "Cotou tudo"),
        linha("Pontos fortes", lambda i, r: "; ".join(indicadores.avaliacoes[i].fortes) or "—"),
        linha("Cuidados", lambda i, r: "; ".join(indicadores.avaliacoes[i].cuidados) or "—"),
    ]
    # Validade, tipo de frete, impostos, desconto, pedido mínimo e garantia.
    condicoes = [condicoes_comerciais(c) for c in cotacoes]
    for numero, (rotulo, _) in enumerate(condicoes[0]):
        linhas.insert(
            -3, [rotulo] + [de_um_fornecedor[numero][1] for de_um_fornecedor in condicoes]
        )

    return Tabela(
        "Fornecedores lado a lado",
        ["O que comparar"] + [nome_curto(r.fornecedor) for r in resumos],
        linhas,
    )


def um_contra_um(grupos: list[Grupo], analise: Analise) -> Tabela:
    """Cada dupla de fornecedores, frente a frente."""
    nomes = [nome_curto(r.fornecedor) for r in analise.fornecedores]
    linhas = []
    for a, b in combinations(range(len(nomes)), 2):
        c = confrontar(a, b, grupos, analise)
        if c.mais_barato is None:
            vencedor = "Empate" if c.produtos_em_comum else "Nada em comum"
        else:
            vencedor = nomes[c.mais_barato]
        linhas.append([
            nomes[a], nomes[b], c.produtos_em_comum, Reais(c.total_a), Reais(c.total_b),
            vencedor, Reais(c.diferenca), c.vitorias_a, c.vitorias_b,
        ])
    return Tabela(
        "Um contra o outro",
        ["Fornecedor A", "Fornecedor B", "Produtos em comum", "Total A", "Total B",
         "Mais em conta", "Diferença", "A mais barato em", "B mais barato em"],
        linhas,
        "Considera só os produtos que os dois cotaram, mais o frete de cada um.",
    )
