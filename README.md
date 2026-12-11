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

Cria o arquivo `mapa_de_cotacao.xlsx` a partir das cotações de exemplo, com três abas:

- **Mapa:** os fornecedores lado a lado. Verde é o menor preço, vermelho é item não cotado e amarelo é equivalência a confirmar.
- **Resumo:** mais barata, mais cara, mais completa e entrega mais rápida.
- **Alertas:** preço fora do padrão, unidade ou quantidade diferente e problemas nos arquivos.
