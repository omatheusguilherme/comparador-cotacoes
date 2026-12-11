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
