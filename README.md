# Comparador Inteligente de Cotações

[![Testes](https://github.com/omatheusguilherme/comparador-cotacoes/actions/workflows/ci.yml/badge.svg)](https://github.com/omatheusguilherme/comparador-cotacoes/actions/workflows/ci.yml)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green.svg)](LICENSE)
[![Última versão](https://img.shields.io/github/v/release/omatheusguilherme/comparador-cotacoes?include_prereleases&label=vers%C3%A3o)](https://github.com/omatheusguilherme/comparador-cotacoes/releases)

Programa para Windows que compara de **2 a 5 cotações de fornecedores** lado a lado e mostra onde vale mais a pena comprar: o mais barato, o melhor custo-benefício, quem cotou tudo, quem deixou itens de fora e quem entrega mais rápido. **Funciona offline**: nada sai do seu computador.

Nasceu de um problema real de orçamento de obra: cada fornecedor escreve o mesmo produto de um jeito (`PARAF SEXT M8X30 ZB` e `Parafuso sextavado 8x30mm zincado`), e comparar tudo na mão dá trabalho e erro.

![Resumo da comparação](docs/img/resumo.png)

## Baixar e testar

1. Vá em [**Releases**](https://github.com/omatheusguilherme/comparador-cotacoes/releases/latest) e baixe o arquivo `Comparador-de-Cotacoes-v….zip`.
2. Clique com o botão direito → **Extrair tudo**.
3. Abra a pasta e dê dois cliques em `Comparador de Cotacoes.exe`.
4. Use os 3 arquivos da pasta `cotacoes de teste` (empresas e preços **inventados**).

> **Aviso do Windows.** O programa ainda não tem assinatura digital (que é paga). Se aparecer "O Windows protegeu o computador", clique em **Mais informações → Executar assim mesmo**.
> Se o seu Windows estiver com o **Controle Inteligente de Aplicativos** ativado, ele bloqueia o programa sem opção de liberar. Nesse caso, rode pelo código-fonte (abaixo).

## O que ele faz

- **Casa produtos equivalentes** mesmo com nomes diferentes: abreviações, acentos, medidas (`M8x30` nunca casa com `M8x40`) e similaridade de texto.
- **Compara com justiça:** o total considera só os itens que todos cotaram, mais o frete. Quem deixa item de fora não parece mais barato sem ser.
- **Nota de custo-benefício** de 0 a 100 (preço, itens cotados, prazo e pagamento), com as contas à mostra.
- **Fornecedor x fornecedor:** escolha dois e veja quem ganha, produto por produto.
- **Vale dividir a compra?** Testa as combinações de fornecedores, com frete e pedido mínimo.
- **Alertas:** preço fora do padrão, unidade ou quantidade diferente, proposta vencida, frete FOB sem valor e pedido mínimo não alcançado.
- **Campos opcionais:** validade, frete CIF/FOB, impostos por fora, desconto, pedido mínimo, garantia e marca. Desconto e impostos entram no preço comparado.
- **Exporta** em Excel, PDF ou CSV (completo, item por item ou fornecedor x fornecedor).
- **Ajuda passo a passo** dentro do programa e **modelo de planilha** em branco.

<table>
  <tr>
    <td><img src="docs/img/produto-por-produto.png" alt="Produto por produto"></td>
    <td><img src="docs/img/fornecedor-x-fornecedor.png" alt="Fornecedor x fornecedor"></td>
  </tr>
  <tr>
    <td><img src="docs/img/exportar.png" alt="Exportar"></td>
    <td><img src="docs/img/ajuda.png" alt="Ajuda passo a passo"></td>
  </tr>
</table>

## Como preparar uma cotação

Cada fornecedor vira um arquivo `.xlsx` (ou `.csv`) com duas abas:

- **`itens`:** `descricao`, `unidade`, `quantidade`, `preco_unitario` e, se quiser, `marca`.
- **`condicoes`:** colunas `campo` e `valor`, com `fornecedor`, `prazo_entrega_dias`, `frete` e `condicao_pagamento`. Opcionais: `validade_proposta`, `tipo_frete`, `impostos_percentual`, `desconto_percentual`, `pedido_minimo` e `garantia_meses`.

No programa, o botão **Baixar modelo de planilha** gera um arquivo em branco já no formato certo. Os arquivos originais nunca são alterados: o programa só lê.

## Rodar pelo código-fonte

Precisa do [Python 3.14](https://www.python.org/downloads/). No PowerShell, dentro da pasta do projeto:

```powershell
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m comparador
```

Depois da instalação, também dá para abrir com dois cliques em `Abrir Comparador.bat`.

Para rodar os testes:

```powershell
python -m pytest
```

Para gerar o executável (usa PyInstaller):

```powershell
python scripts/empacotar.py
```

## Como o código está organizado

| Pasta | O que faz |
|---|---|
| `comparador/motor/` | Lê as cotações, casa os itens e faz as contas |
| `comparador/saida/` | Gera os arquivos: Excel, PDF, CSV e o modelo |
| `comparador/interface/` | As janelas do programa (PySide6) |
| `tests/` | Testes automáticos (Pytest) |
| `dados_exemplo/` | Cotações **fictícias** para demonstração e teste |
| `scripts/` | Geração do executável |
| `docs/` | Especificação do projeto e imagens |

A regra principal: o `motor` não conhece a `interface` nem a `saida`. Dá para trocar a tela sem mexer nas contas, e cada parte é testada sozinha.

Feito com Python, [PySide6](https://doc.qt.io/qtforpython-6/) (interface), [openpyxl](https://openpyxl.readthedocs.io/) (Excel) e [RapidFuzz](https://rapidfuzz.github.io/RapidFuzz/) (comparação de textos).

## Próximos passos

- [ ] Confirmar na própria tela os itens marcados com `?` (é o mesmo produto?)
- [ ] Enviar o resultado por e-mail, abrindo o Outlook com o arquivo anexado
- [ ] Guardar as confirmações para o programa acertar mais a cada uso
- [ ] Pesos da nota ajustáveis pela pessoa
- [ ] Leitura de cotações em PDF
- [ ] Instalador e assinatura digital

A especificação completa está em [docs/especificacao.md](docs/especificacao.md).

## Dúvidas, erros e ideias

Abra uma [issue](https://github.com/omatheusguilherme/comparador-cotacoes/issues/new/choose). Para mexer no código, veja o [guia de contribuição](CONTRIBUTING.md). O histórico de versões está no [CHANGELOG](CHANGELOG.md).

> Todos os dados em `dados_exemplo/` são fictícios. **Nunca envie cotações reais** de empresas para este repositório.

## Licença

[MIT](LICENSE).
