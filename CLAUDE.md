# Comparador Inteligente de Cotações

Programa desktop em Python que compara até 5 cotações de fornecedores, lado a lado. A especificação completa está em `especificacao-comparador.md`: leia antes de mudar o escopo.

## Sobre o usuário
- Estudante de Engenharia Civil com experiência em orçamentos e cotações. Está começando em programação.
- Fala português (pt-BR). Explique cada passo em linguagem simples: ele vai precisar explicar o código em entrevistas.
- Prefere passo a passo fácil. Quando der, faça você mesmo e depois avise o que foi feito.
- Quer gastar poucos tokens. Avise quando valer a pena trocar de modelo:
  - Opus para arquitetura, para casar itens equivalentes e para bugs que o Sonnet não resolveu em 2 tentativas.
  - Sonnet para o resto (código do dia a dia, testes, interface, ajustes).
- Avise também quando uma etapa terminar e for melhor abrir uma sessão nova.

## Decisões tomadas
- Python 3.14 (não 3.15). Interface desktop em PySide6. Vai virar .exe com PyInstaller e ser distribuído pelo GitHub Releases.
- O motor de análise fica separado da interface (pasta `comparador/`), com testes em Pytest (pasta `tests/`).
- Funciona offline. A internet é opcional, só para uma fase futura.
- Nada de SAP neste projeto.
- Demonstrações e testes usam somente cotações fictícias; dados reais de empresas nunca vão para o repositório.

## Ambiente
- Windows 11, PowerShell 5.1, 16 GB de RAM.
- Git configurado com o e-mail noreply do GitHub; branch padrão `main`.
