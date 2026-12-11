"""Indicadores para comparar os fornecedores a fundo.

Responde ao que a análise básica não responde:
- Quem tem o melhor custo-benefício? (nota de 0 a 100, com as contas à mostra)
- Vale a pena dividir a compra entre fornecedores?
- Em quais produtos o preço varia mais?
- Quais são os pontos fortes e os cuidados de cada fornecedor?

Nada aqui depende do Excel: a tela do programa vai usar as mesmas contas.
"""

import re
from dataclasses import dataclass
from itertools import combinations

from comparador.analise import (
    PRECO,
    QUANTIDADE,
    UNIDADE,
    Analise,
    precos_comparaveis,
    reais,
    referencia,
)
from comparador.equivalencia import PENDENTE, Grupo
from comparador.leitura import Cotacao

# Quanto vale cada critério na nota. A soma é 100.
# O frete não aparece aqui porque já está somado no preço.
PESOS = {"preço": 55, "itens": 20, "prazo": 15, "pagamento": 10}


@dataclass
class Nota:
    """A nota de custo-benefício de um fornecedor."""

    cotacao: int
    pontos: dict[str, float]  # critério -> pontos que ele ganhou

    @property
    def total(self) -> int:
        return round(sum(self.pontos.values()))


@dataclass
class Compra:
    """Um jeito de comprar todos os produtos."""

    total: float  # produtos + fretes
    produtos: dict[int, list[str]]  # fornecedor -> o que comprar dele


@dataclass
class PlanoDeCompra:
    um_so: Compra | None  # o melhor fornecedor que tem tudo (None = ninguém tem)
    melhor: Compra | None  # o jeito mais barato, dividindo se compensar

    @property
    def economia(self) -> float:
        """Quanto se ganha dividindo a compra."""
        if self.um_so is None or self.melhor is None:
            return 0
        return round(self.um_so.total - self.melhor.total, 2)


@dataclass
class Produto:
    """A comparação de um produto entre os fornecedores."""

    nome: str
    mais_baratos: list[int]
    menor_preco: float
    maior_preco: float
    quantidade: float
    unidade: str
    observacoes: list[str]

    @property
    def diferenca(self) -> float:
        """Quanto o mais caro cobra a mais: 0.25 = 25%."""
        return self.maior_preco / self.menor_preco - 1

    @property
    def em_jogo(self) -> float:
        """Dinheiro entre comprar do mais caro e do mais barato."""
        return (self.maior_preco - self.menor_preco) * self.quantidade


@dataclass
class Avaliacao:
    """Os pontos fortes e os cuidados de um fornecedor."""

    fortes: list[str]
    cuidados: list[str]


@dataclass
class Indicadores:
    notas: list[Nota]  # da melhor para a pior
    plano: PlanoDeCompra
    produtos: list[Produto]  # onde há mais dinheiro em jogo primeiro
    avaliacoes: list[Avaliacao]  # mesma ordem das cotações
    ressalva: str  # aviso quando a sugestão não é a mais barata
    pagamentos: list[str]  # condição de pagamento, na ordem das cotações


def nome_curto(nome: str) -> str:
    """"Alfa Materiais de Construção" -> "Alfa Materiais"."""
    return " ".join(nome.split()[:2])


def _contar_itens(quantos: int) -> str:
    return "1 item" if quantos == 1 else f"{quantos} itens"


def dias_para_pagar(condicao: str) -> float | None:
    """Transforma a condição de pagamento em dias.

    "à vista" -> 0 | "30 dias" -> 30 | "30/60/90 dias" -> 60 (a média)
    Devolve None quando não dá para entender.
    """
    # "5% de desconto" não é prazo: tira as porcentagens antes de procurar números.
    texto = re.sub(r"\d+(?:[.,]\d+)?\s*%", " ", condicao.lower())
    if "vista" in texto:
        return 0
    numeros = [int(n) for n in re.findall(r"\d+", texto)]
    if numeros and re.search(r"dia|ddl|/", texto):
        return sum(numeros) / len(numeros)
    return None


# ---------------------------------------------------------------------------
# 1. Nota de custo-benefício
# ---------------------------------------------------------------------------


def calcular_notas(cotacoes: list[Cotacao], analise: Analise) -> list[Nota]:
    """Dá uma nota a cada fornecedor. Em cada critério, o melhor leva tudo."""
    resumos = analise.fornecedores
    if not analise.itens_em_comum:
        return []  # sem nenhum item em comum não dá para comparar preço

    menor_preco = min(r.total_para_comparar for r in resumos)
    prazos = [r.prazo_entrega_dias for r in resumos]
    menor_prazo = min((p for p in prazos if p is not None), default=0)
    pagamentos = [dias_para_pagar(c.condicao_pagamento) for c in cotacoes]
    maior_pagamento = max((p for p in pagamentos if p is not None), default=0)

    notas = []
    for i, resumo in enumerate(resumos):
        # Cada critério vira um número de 0 a 1 (1 = o melhor).
        prazo = pagamento = 0  # quem não informou não ganha pontos
        if prazos[i] is not None:
            prazo = (menor_prazo + 1) / (prazos[i] + 1)  # o +1 evita dividir por zero
        if pagamentos[i] is not None:
            pagamento = pagamentos[i] / maior_pagamento if maior_pagamento else 1
        fracoes = {
            "preço": menor_preco / resumo.total_para_comparar,
            "itens": resumo.cobertura / 100,
            "prazo": prazo,
            "pagamento": pagamento,
        }
        notas.append(Nota(i, {c: PESOS[c] * fracoes[c] for c in PESOS}))

    # Melhor nota primeiro. No empate, o mais barato.
    return sorted(notas, key=lambda n: (-n.total, resumos[n.cotacao].total_para_comparar))


def _ressalva(notas: list[Nota], analise: Analise) -> str:
    if not notas or notas[0].cotacao in analise.mais_barata:
        return ""
    sugerido = analise.fornecedores[notas[0].cotacao]
    barato = analise.fornecedores[analise.mais_barata[0]]
    diferenca = sugerido.total_para_comparar - barato.total_para_comparar
    texto = (
        f"Não é o menor preço: nos itens que todos cotaram, "
        f"{nome_curto(barato.fornecedor)} sai {reais(diferenca)} mais em conta"
    )
    if barato.faltando:
        texto += f", mas não cotou {_contar_itens(len(barato.faltando))}"
    return texto + "."


# ---------------------------------------------------------------------------
# 2. Vale a pena dividir a compra?
# ---------------------------------------------------------------------------


def _comprar_de(escolhidos: tuple, grupos: list[Grupo], analise: Analise) -> Compra | None:
    """Quanto custa comprar tudo usando só os fornecedores escolhidos.

    Cada produto vai para o mais barato entre eles. Devolve None se faltar
    algum produto, ou se algum dos escolhidos ficar sem nada para vender.
    """
    produtos = {i: [] for i in escolhidos}
    total = 0
    for grupo in grupos:
        precos = {i: p for i, p in precos_comparaveis(grupo).items() if i in escolhidos}
        if not precos:
            return None
        melhor = min(precos, key=precos.get)
        total += precos[melhor] * referencia(grupo)[1]
        produtos[melhor].append(grupo.descricao)
    if not all(produtos.values()):
        return None
    total += sum(analise.fornecedores[i].frete or 0 for i in escolhidos)
    return Compra(total, produtos)


def planejar_compra(grupos: list[Grupo], analise: Analise) -> PlanoDeCompra:
    """Testa todas as combinações de fornecedores (com 5, são só 31).

    Assim o frete entra na conta: às vezes um item é mais barato em outro
    lugar, mas pagar um segundo frete não compensa.
    """
    posicoes = range(len(analise.fornecedores))
    opcoes = []
    for tamanho in range(1, len(posicoes) + 1):
        for escolhidos in combinations(posicoes, tamanho):
            compra = _comprar_de(escolhidos, grupos, analise)
            if compra:
                opcoes.append(compra)

    um_so = min((c for c in opcoes if len(c.produtos) == 1), key=lambda c: c.total, default=None)
    # No empate, melhor lidar com menos fornecedores.
    melhor = min(opcoes, key=lambda c: (round(c.total, 2), len(c.produtos)), default=None)
    return PlanoDeCompra(um_so, melhor)


# ---------------------------------------------------------------------------
# 3. Produto por produto
# ---------------------------------------------------------------------------


def comparar_produtos(grupos: list[Grupo], analise: Analise) -> list[Produto]:
    produtos = []
    for grupo in grupos:
        precos = precos_comparaveis(grupo)
        menor = min(precos.values())
        unidade, quantidade = referencia(grupo)
        alertas = {a.tipo for a in analise.alertas if a.produto == grupo.descricao}
        faltam = len(analise.fornecedores) - len(grupo.itens)

        observacoes = []
        if PRECO in alertas:
            observacoes.append("! Preço suspeito, confira")
        if UNIDADE in alertas:
            observacoes.append("! Alguém cotou em outra unidade")
        if QUANTIDADE in alertas:
            observacoes.append("! Quantidades diferentes")
        if grupo.situacao == PENDENTE:
            observacoes.append("? Confirmar se é o mesmo produto")
        if len(grupo.itens) == 1:
            observacoes.append("Só um fornecedor cotou")
        elif faltam:
            observacoes.append(f"{faltam} não cotou" if faltam == 1 else f"{faltam} não cotaram")

        produtos.append(
            Produto(
                nome=grupo.descricao,
                mais_baratos=[i for i, preco in precos.items() if preco == menor],
                menor_preco=menor,
                maior_preco=max(precos.values()),
                quantidade=quantidade,
                unidade=unidade,
                observacoes=observacoes,
            )
        )
    return sorted(produtos, key=lambda p: -p.em_jogo)


# ---------------------------------------------------------------------------
# 4. Pontos fortes e cuidados
# ---------------------------------------------------------------------------


def avaliar_fornecedores(
    cotacoes: list[Cotacao], grupos: list[Grupo], analise: Analise
) -> list[Avaliacao]:
    resumos = analise.fornecedores
    prazos = [r.prazo_entrega_dias for r in resumos if r.prazo_entrega_dias is not None]
    avaliacoes = []
    for i, (cotacao, resumo) in enumerate(zip(cotacoes, resumos)):
        vitorias = 0
        for grupo in grupos:
            precos = precos_comparaveis(grupo)
            if len(precos) > 1 and precos.get(i) == min(precos.values()):
                vitorias += 1
        dias = dias_para_pagar(cotacao.condicao_pagamento)

        fortes = []
        if i in analise.mais_barata:
            fortes.append("Menor preço total")
        if vitorias:
            fortes.append(f"Mais barato em {_contar_itens(vitorias)}")
        if not resumo.faltando:
            fortes.append("Cotou tudo")
        if i in analise.entrega_mais_rapida:
            fortes.append(f"Entrega mais rápida ({resumo.prazo_entrega_dias} dias)")
        if resumo.frete == 0:
            fortes.append("Frete grátis")
        if dias:
            fortes.append(f"Dá prazo para pagar ({cotacao.condicao_pagamento})")

        cuidados = []
        if resumo.faltando:
            cuidados.append("Não cotou: " + ", ".join(resumo.faltando))
        if i in analise.mais_cara and i not in analise.mais_barata:
            cuidados.append("Preço total mais alto")
        if resumo.frete is None:
            cuidados.append("Não informou o frete")
        elif resumo.frete:
            cuidados.append(f"Cobra frete de {reais(resumo.frete)}")
        if resumo.prazo_entrega_dias is None:
            cuidados.append("Não informou o prazo de entrega")
        elif resumo.prazo_entrega_dias == max(prazos) > min(prazos):
            cuidados.append(f"Entrega mais demorada ({resumo.prazo_entrega_dias} dias)")
        if dias == 0:
            cuidados.append("Pagamento à vista")
        elif dias is None:
            cuidados.append("Condição de pagamento não está clara")
        if any(a.cotacao == i for a in analise.alertas):
            cuidados.append("Tem preço ou unidade para conferir")

        avaliacoes.append(Avaliacao(fortes, cuidados))
    return avaliacoes


def calcular_indicadores(
    cotacoes: list[Cotacao], grupos: list[Grupo], analise: Analise
) -> Indicadores:
    """Faz todas as contas de uma vez."""
    notas = calcular_notas(cotacoes, analise)
    return Indicadores(
        notas=notas,
        plano=planejar_compra(grupos, analise),
        produtos=comparar_produtos(grupos, analise),
        avaliacoes=avaliar_fornecedores(cotacoes, grupos, analise),
        ressalva=_ressalva(notas, analise),
        pagamentos=[cotacao.condicao_pagamento for cotacao in cotacoes],
    )
