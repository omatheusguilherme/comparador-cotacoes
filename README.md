# Comparador Inteligente de Cotações

Compara até 5 cotações de fornecedores lado a lado: mais cara, mais barata, melhor custo-benefício, itens faltando e itens equivalentes com nomes diferentes. Funciona offline.

> Em desenvolvimento. Todos os dados em `dados_exemplo/` são fictícios.

## Como rodar (Windows, PowerShell)

```powershell
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python dados_exemplo/gerar_exemplos.py
pytest
```

## Gerar o mapa de cotação em Excel

```powershell
python -m comparador.relatorio
```

Cria o arquivo `mapa_de_cotacao.xlsx` a partir das cotações de exemplo, com quatro abas:

- **Painel:** onde vale mais a pena comprar, ranking com nota de 0 a 100, pontos fortes e cuidados de cada fornecedor, se compensa dividir a compra e o que conferir antes de fechar.
- **Item a item:** quem vende cada produto mais barato e quanto dinheiro está em jogo.
- **Mapa:** os fornecedores lado a lado. Verde é o menor preço, vermelho é item não cotado e amarelo é equivalência a confirmar.
- **Alertas:** preço fora do padrão, unidade ou quantidade diferente e problemas nos arquivos.
