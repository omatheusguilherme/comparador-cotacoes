"""Analisa as cotações: totais, cobertura, destaques e alertas.

Recebe os grupos da etapa 4 (cada grupo é um produto, com o que cada
fornecedor cotou) e responde:

- Quanto dá o total de cada fornecedor? E só nos itens que TODOS cotaram?
  (Quem deixa item de fora parece mais barato sem ser.)
- Quantos itens cada um cotou, e quais faltaram?
- Quem é o mais barato, o mais caro e quem entrega mais rápido?
- Tem preço muito fora do padrão? Unidade ou quantidade diferente?

Itens de grupos "pendente" (a pessoa ainda não confirmou que são o mesmo
produto) entram nas contas, mas ficam marcados.

Uso:
    grupos = casar_itens(cotacoes)
    analise = analisar(cotacoes, grupos)
    analise.fornecedores   # um resumo por fornecedor, na ordem das cotações
    analise.mais_barata    # posições das cotações mais baratas
    analise.alertas        # o que vale conferir antes de decidir
"""

from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from statistics import median

from comparador.motor.equivalencia import PENDENTE, Grupo
from comparador.motor.leitura import Cotacao, Item

# Um preço é "fora do padrão" se for 3 vezes maior ou menor que o normal.
LIMITE_PRECO = 3

# Tipos de alerta
PRECO = "preço fora do padrão"
UNIDADE = "unidade diferente"
QUANTIDADE = "quantidade diferente"

# Jeitos diferentes de escrever a mesma unidade.
UNIDADES_IGUAIS = {
    "PC": "UN",
    "PÇ": "UN",
    "PECA": "UN",
    "PEÇA": "UN",
    "UND": "UN",
    "UNID": "UN",
    "UNIDADE": "UN",
    "SACO": "SC",
    "BARRA": "BR",
    "M³": "M3",
    "M²": "M2",
}


@dataclass
class ResumoFornecedor:
    """Os números de um fornecedor."""

    fornecedor: str
    total: float  # soma de tudo o que ele cotou, sem frete
    total_comum: float  # soma só dos itens que todos cotaram, sem frete
    frete: float | None  # None = não informado
    prazo_entrega_dias: int | None  # None = não informado
    cobertura: float  # % dos itens que ele cotou (0 a 100)
    faltando: list[str]  # nomes dos itens que ele não cotou
    pendentes: list[str]  # itens dele que ainda precisam de confirmação
    total_pendente: float  # quanto do total vem desses itens

    @property
    def total_para_comparar(self) -> float:
        """Itens em comum + frete: é o valor usado para dizer quem é mais barato.

        Frete não informado conta como zero (a tela deve avisar).
        """
        return self.total_comum + (self.frete or 0)


@dataclass
class Alerta:
    """Algo que vale conferir antes de decidir a compra."""

    tipo: str  # PRECO, UNIDADE ou QUANTIDADE
    cotacao: int  # posição da cotação (0 = primeira)
    produto: str
    mensagem: str
    pendente: bool  # True se o item é de um grupo ainda não confirmado


@dataclass
class Analise:
    """O resultado completo."""

    fornecedores: list[ResumoFornecedor]  # mesma ordem das cotações
    itens_em_comum: list[Grupo]  # produtos que todos cotaram
    # As três listas abaixo guardam posições de cotações. São listas por causa
    # de empates, e ficam vazias quando não dá para comparar.
    mais_barata: list[int]
    mais_cara: list[int]
    entrega_mais_rapida: list[int]
    mais_completa: list[int]  # quem cotou mais itens
    alertas: list[Alerta]
    # Avisos sobre as condições: (posição da cotação, frase).
    avisos_condicoes: list[tuple[int, str]] = field(default_factory=list)
    vencidas: list[int] = field(default_factory=list)  # propostas fora da validade


# Avisa quando faltam poucos dias para o preço deixar de valer.
DIAS_PARA_VENCER = 3


def _avisos_das_condicoes(
    cotacoes: list[Cotacao], resumos: list, hoje: date
) -> tuple[list[tuple[int, str]], list[int]]:
    avisos, vencidas = [], []
    for i, (cotacao, resumo) in enumerate(zip(cotacoes, resumos)):
        if cotacao.validade:
            quando = cotacao.validade.strftime("%d/%m/%Y")
            if cotacao.validade < hoje:
                vencidas.append(i)
                avisos.append((i, f"Proposta vencida em {quando}"))
            elif (cotacao.validade - hoje).days <= DIAS_PARA_VENCER:
                avisos.append((i, f"Proposta vence em {quando}"))
        if cotacao.tipo_frete == "FOB" and not cotacao.frete:
            avisos.append((i, "Frete FOB sem valor: você paga o frete, e ele não está na conta"))
        if cotacao.pedido_minimo and resumo.total < cotacao.pedido_minimo:
            avisos.append((
                i,
                f"O que cotou ({reais(resumo.total)}) não alcança o pedido mínimo "
                f"de {reais(cotacao.pedido_minimo)}",
            ))
    return avisos, vencidas


def _total_do_item(item: Item) -> float:
    return item.quantidade * item.preco_final


def _unidade(item: Item) -> str:
    """"PC", "Pç" e "UN" são a mesma coisa."""
    unidade = item.unidade.upper().strip(" .")
    return UNIDADES_IGUAIS.get(unidade, unidade)


def referencia(grupo: Grupo) -> tuple[str, float]:
    """A unidade e a quantidade "pedidas" de um produto.

    As cotações não trazem o pedido original, então vale o que a maioria dos
    fornecedores cotou. No empate, vale a primeira cotação.
    """
    contagem = Counter((_unidade(item), item.quantidade) for item in grupo.itens.values())
    return contagem.most_common(1)[0][0]


def _alertas_de_unidade_e_quantidade(grupo: Grupo) -> list[Alerta]:
    unidade, quantidade = referencia(grupo)
    alertas = []
    for posicao, item in grupo.itens.items():
        if _unidade(item) != unidade:
            tipo = UNIDADE
        elif item.quantidade != quantidade:
            tipo = QUANTIDADE
        else:
            continue
        mensagem = (
            f"Cotou {item.quantidade:g} {item.unidade}, "
            f"mas o esperado é {quantidade:g} {unidade}."
        )
        alertas.append(Alerta(tipo, posicao, grupo.descricao, mensagem, grupo.situacao == PENDENTE))
    return alertas


def reais(valor: float) -> str:
    """1234.5 -> "R$ 1.234,50"."""
    texto = f"{valor:,.2f}"  # formato americano: 1,234.50
    return "R$ " + texto.replace(",", "_").replace(".", ",").replace("_", ".")


def _vezes(valor: float) -> str:
    """10.34 -> "10,3"."""
    return f"{valor:.1f}".replace(".", ",")


def precos_comparaveis(grupo: Grupo) -> dict[int, float]:
    """Preço unitário de quem cotou na unidade esperada.

    Só dá para comparar preços da mesma unidade (caixa x unidade não vale).
    """
    unidade, _ = referencia(grupo)
    return {
        posicao: item.preco_final
        for posicao, item in grupo.itens.items()
        if _unidade(item) == unidade
    }


def _alertas_de_preco(grupo: Grupo) -> list[Alerta]:
    """Procura preços muito diferentes dos outros.

    Usamos a MEDIANA (o preço do meio) e não a média, porque um preço errado
    puxa a média para cima e acaba se escondendo:
        19,80  18,50  198,00  ->  média 78,77  |  mediana 19,80
    """
    precos = precos_comparaveis(grupo)
    if len(precos) < 2:
        return []

    pendente = grupo.situacao == PENDENTE

    # Com só dois preços não dá para saber qual está errado: avisa no maior.
    if len(precos) == 2:
        menor, maior = sorted(precos, key=precos.get)
        vezes = precos[maior] / precos[menor]
        if vezes < LIMITE_PRECO:
            return []
        mensagem = (
            f"{reais(precos[maior])} é {_vezes(vezes)} vezes o outro preço "
            f"({reais(precos[menor])}). Confira os dois."
        )
        return [Alerta(PRECO, maior, grupo.descricao, mensagem, pendente)]

    normal = median(precos.values())
    alertas = []
    for posicao, preco in precos.items():
        if preco >= normal * LIMITE_PRECO:
            comparacao = f"{_vezes(preco / normal)} vezes acima"
        elif preco <= normal / LIMITE_PRECO:
            comparacao = f"{_vezes(normal / preco)} vezes abaixo"
        else:
            continue
        mensagem = f"{reais(preco)} está {comparacao} do preço normal ({reais(normal)})."
        alertas.append(Alerta(PRECO, posicao, grupo.descricao, mensagem, pendente))
    return alertas


def _resumir(
    posicao: int, cotacao: Cotacao, grupos: list[Grupo], em_comum: list[Grupo]
) -> ResumoFornecedor:
    cotados = [grupo for grupo in grupos if posicao in grupo.itens]
    pendentes = [grupo for grupo in cotados if grupo.situacao == PENDENTE]

    def somar(lista):
        return sum(_total_do_item(grupo.itens[posicao]) for grupo in lista)

    return ResumoFornecedor(
        fornecedor=cotacao.fornecedor,
        total=somar(cotados),
        total_comum=somar(em_comum),
        frete=cotacao.frete,
        prazo_entrega_dias=cotacao.prazo_entrega_dias,
        cobertura=100 * len(cotados) / len(grupos) if grupos else 0,
        faltando=[grupo.descricao for grupo in grupos if posicao not in grupo.itens],
        pendentes=[grupo.descricao for grupo in pendentes],
        total_pendente=somar(pendentes),
    )


def analisar(cotacoes: list[Cotacao], grupos: list[Grupo], hoje: date | None = None) -> Analise:
    """Faz a análise completa. `grupos` é o que casar_itens(cotacoes) devolveu.

    `hoje` serve para conferir a validade das propostas (os testes usam uma data fixa).
    """
    em_comum = [grupo for grupo in grupos if len(grupo.itens) == len(cotacoes)]
    resumos = [_resumir(i, cotacao, grupos, em_comum) for i, cotacao in enumerate(cotacoes)]

    mais_barata, mais_cara = [], []
    if em_comum:  # sem nenhum item em comum, não há comparação justa
        # round: evita que 0.1 + 0.2 != 0.3 atrapalhe um empate.
        valores = [round(resumo.total_para_comparar, 2) for resumo in resumos]
        mais_barata = [i for i, valor in enumerate(valores) if valor == min(valores)]
        mais_cara = [i for i, valor in enumerate(valores) if valor == max(valores)]

    prazos = {
        i: resumo.prazo_entrega_dias
        for i, resumo in enumerate(resumos)
        if resumo.prazo_entrega_dias is not None
    }
    entrega_mais_rapida = [i for i, prazo in prazos.items() if prazo == min(prazos.values())]

    maior_cobertura = max((resumo.cobertura for resumo in resumos), default=0)
    mais_completa = [
        i for i, resumo in enumerate(resumos) if grupos and resumo.cobertura == maior_cobertura
    ]

    alertas = []
    for grupo in grupos:
        alertas += _alertas_de_unidade_e_quantidade(grupo)
        alertas += _alertas_de_preco(grupo)

    avisos, vencidas = _avisos_das_condicoes(cotacoes, resumos, hoje or date.today())

    return Analise(
        resumos, em_comum, mais_barata, mais_cara, entrega_mais_rapida, mais_completa, alertas,
        avisos, vencidas,
    )
