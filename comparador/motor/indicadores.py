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

from comparador.motor.analise import (
    PRECO,
    QUANTIDADE,
    UNIDADE,
    Analise,
    precos_comparaveis,
    reais,
    referencia,
)
from comparador.motor.equivalencia import PENDENTE, Grupo
from comparador.motor.leitura import Cotacao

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
    """O que a pessoa precisa saber antes de seguir a sugestão."""
    frases = []
    if notas and notas[0].cotacao in analise.vencidas:
        frases.append("A proposta sugerida está vencida: peça uma nova antes de fechar.")
    preco = _ressalva_de_preco(notas, analise)
    if preco:
        frases.append(preco)
    return " ".join(frases)


def _ressalva_de_preco(notas: list[Nota], analise: Analise) -> str:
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


def _comprar_de(
    escolhidos: tuple, grupos: list[Grupo], analise: Analise, minimos: dict[int, float]
) -> Compra | None:
    """Quanto custa comprar tudo usando só os fornecedores escolhidos.

    Cada produto vai para o mais barato entre eles. Devolve None se faltar
    algum produto, se algum dos escolhidos ficar sem nada para vender, ou se a
    compra não alcançar o pedido mínimo de algum deles.
    """
    produtos = {i: [] for i in escolhidos}
    gasto = dict.fromkeys(escolhidos, 0)
    total = 0
    for grupo in grupos:
        precos = {i: p for i, p in precos_comparaveis(grupo).items() if i in escolhidos}
        if not precos:
            return None
        melhor = min(precos, key=precos.get)
        valor = precos[melhor] * referencia(grupo)[1]
        total += valor
        gasto[melhor] += valor
        produtos[melhor].append(grupo.descricao)
    if not all(produtos.values()):
        return None
    if any(gasto[i] < minimos.get(i, 0) for i in escolhidos):
        return None
    total += sum(analise.fornecedores[i].frete or 0 for i in escolhidos)
    return Compra(total, produtos)


def planejar_compra(
    grupos: list[Grupo], analise: Analise, minimos: dict[int, float] | None = None
) -> PlanoDeCompra:
    """Testa todas as combinações de fornecedores (com 5, são só 31).

    Assim o frete entra na conta: às vezes um item é mais barato em outro
    lugar, mas pagar um segundo frete não compensa.
    """
    posicoes = range(len(analise.fornecedores))
    opcoes = []
    for tamanho in range(1, len(posicoes) + 1):
        for escolhidos in combinations(posicoes, tamanho):
            compra = _comprar_de(escolhidos, grupos, analise, minimos or {})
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
        garantias = [c.garantia_meses or 0 for c in cotacoes]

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
        if cotacao.garantia_meses and garantias[i] == max(garantias) > min(garantias):
            fortes.append(f"Maior garantia ({cotacao.garantia_meses} meses)")
        if cotacao.desconto_percentual:
            fortes.append(f"Desconto de {cotacao.desconto_percentual:g}% (já no preço)")

        cuidados = [frase for posicao, frase in analise.avisos_condicoes if posicao == i]
        if cotacao.impostos_percentual:
            cuidados.append(
                f"Impostos por fora: {cotacao.impostos_percentual:g}% (já somados no preço)"
            )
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


def destaques(analise: Analise, indicadores: Indicadores) -> list[tuple[str, str, str]]:
    """Quatro respostas rápidas: (pergunta, resposta, detalhe)."""
    fornecedores = analise.fornecedores

    def quem(posicoes):
        return " e ".join(nome_curto(fornecedores[i].fornecedor) for i in posicoes) or "—"

    barata = analise.mais_barata
    rapida = analise.entrega_mais_rapida
    completa = analise.mais_completa
    economia = indicadores.plano.economia
    total_de_itens = len(indicadores.produtos)

    return [
        (
            "MENOR PREÇO",
            quem(barata),
            reais(fornecedores[barata[0]].total_para_comparar) if barata else "",
        ),
        (
            "ENTREGA MAIS RÁPIDA",
            quem(rapida),
            f"{fornecedores[rapida[0]].prazo_entrega_dias} dias" if rapida else "",
        ),
        (
            "MAIS COMPLETA",
            quem(completa),
            f"{total_de_itens - len(fornecedores[completa[0]].faltando)} de "
            f"{total_de_itens} produtos" if completa else "",
        ),
        (
            "DIVIDINDO A COMPRA",
            reais(economia) if economia > 0 else "—",
            "de economia" if economia > 0 else "veja abaixo",
        ),
    ]


def o_que_conferir(grupos: list[Grupo], analise: Analise) -> list[str]:
    """Avisos para olhar antes de fechar a compra."""
    avisos = [
        f"!  {nome_curto(analise.fornecedores[i].fornecedor)}: {frase}."
        for i, frase in analise.avisos_condicoes
    ]
    avisos += [
        f"!  {nome_curto(analise.fornecedores[a.cotacao].fornecedor)} — {a.produto}: {a.mensagem}"
        for a in analise.alertas
    ]
    for grupo in grupos:
        if grupo.situacao == PENDENTE:
            escritas = "  /  ".join(dict.fromkeys(item.descricao for item in grupo.itens.values()))
            avisos.append(f"?  É o mesmo produto?  {escritas}")
    return avisos


def condicoes_comerciais(cotacao: Cotacao) -> list[tuple[str, str]]:
    """As condições de um fornecedor, prontas para mostrar: (nome, valor)."""
    sem = "Não informado"
    frete = {"CIF": "CIF (fornecedor entrega)", "FOB": "FOB (você paga o frete)"}
    impostos = cotacao.impostos_percentual
    desconto = cotacao.desconto_percentual
    return [
        ("Validade da proposta",
         cotacao.validade.strftime("%d/%m/%Y") if cotacao.validade else sem),
        ("Tipo de frete", frete.get(cotacao.tipo_frete, sem)),
        ("Impostos por fora", f"{impostos:g}%" if impostos else "Nenhum informado"),
        ("Desconto", f"{desconto:g}%" if desconto else "Nenhum informado"),
        ("Pedido mínimo",
         reais(cotacao.pedido_minimo) if cotacao.pedido_minimo is not None else sem),
        ("Garantia",
         f"{cotacao.garantia_meses} meses" if cotacao.garantia_meses is not None else sem),
    ]


@dataclass
class Confronto:
    """Dois fornecedores frente a frente, só nos produtos que os dois cotaram."""

    a: int
    b: int
    produtos_em_comum: int
    total_a: float  # esses produtos + frete
    total_b: float
    vitorias_a: int  # em quantos produtos A é mais barato
    vitorias_b: int

    @property
    def mais_barato(self) -> int | None:
        """Quem sai mais em conta. None = empate ou nada em comum."""
        if not self.produtos_em_comum or round(self.total_a, 2) == round(self.total_b, 2):
            return None
        return self.a if self.total_a < self.total_b else self.b

    @property
    def diferenca(self) -> float:
        return abs(self.total_a - self.total_b)


def confrontar(a: int, b: int, grupos: list[Grupo], analise: Analise) -> Confronto:
    em_comum = vitorias_a = vitorias_b = 0
    total_a = total_b = 0
    for grupo in grupos:
        precos = precos_comparaveis(grupo)
        if a not in precos or b not in precos:
            continue
        quantidade = referencia(grupo)[1]
        em_comum += 1
        total_a += precos[a] * quantidade
        total_b += precos[b] * quantidade
        vitorias_a += precos[a] < precos[b]
        vitorias_b += precos[b] < precos[a]
    if em_comum:
        total_a += analise.fornecedores[a].frete or 0
        total_b += analise.fornecedores[b].frete or 0
    return Confronto(a, b, em_comum, total_a, total_b, vitorias_a, vitorias_b)


def calcular_indicadores(
    cotacoes: list[Cotacao], grupos: list[Grupo], analise: Analise
) -> Indicadores:
    """Faz todas as contas de uma vez."""
    notas = calcular_notas(cotacoes, analise)
    return Indicadores(
        notas=notas,
        plano=planejar_compra(
            grupos, analise, {i: c.pedido_minimo or 0 for i, c in enumerate(cotacoes)}
        ),
        produtos=comparar_produtos(grupos, analise),
        avaliacoes=avaliar_fornecedores(cotacoes, grupos, analise),
        ressalva=_ressalva(notas, analise),
        pagamentos=[cotacao.condicao_pagamento for cotacao in cotacoes],
    )
