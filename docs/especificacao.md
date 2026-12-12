# Comparador Inteligente de Cotações — Especificação

## Objetivo
Programa que roda no computador, com ou sem internet. Recebe até 5 cotações de fornecedores, coloca todas lado a lado e mostra:
- a cotação mais cara e a mais barata;
- o melhor custo-benefício;
- quem cotou todos os itens, ou quase todos;
- quem deixou itens de fora, e quais;
- quem entrega mais rápido;
- os itens equivalentes com nomes diferentes (ex.: "PARAF SEXT M8X30 ZB" = "Parafuso sextavado 8x30mm zincado").

## Arquitetura
O motor de análise fica separado da interface:

```
comparador/
  app.py              # abre o programa
  motor/              # leitura, normalizacao, equivalencia, analise, indicadores
  saida/              # tabelas, relatorio, painel (Excel), exportar, modelo, temas
  interface/          # telas em PySide6, estilo e dados do usuário
tests/                # Pytest
dados_exemplo/        # cotações fictícias para demonstração
```

Com essa separação dá para trocar a interface sem reescrever a lógica, e cada parte pode ser testada sozinha.

## Como casar nomes diferentes (em camadas, funciona sem internet)
1. **Normalização:** caixa alta, sem acentos, pontuação padronizada.
2. **Dicionário de abreviações:** PARAF → PARAFUSO, SEXT → SEXTAVADO, ZB → ZINCADO BRANCO, GALV → GALVANIZADO, SOLD → SOLDÁVEL etc.
3. **Extração de atributos técnicos:** tipo, bitola/diâmetro (M8, 1/4", 25mm, DN50), comprimento, material e acabamento. Dois itens só são equivalentes se os atributos principais baterem. Assim, "M8x30" nunca casa com "M8x40".
4. **Similaridade de texto (RapidFuzz):** pontua o que sobra.
5. **Confirmação do usuário:** casamentos incertos aparecem como "pendente" para a pessoa aceitar ou recusar.
6. **Dicionário aprendido (SQLite):** casamentos confirmados ficam salvos, e o programa acerta mais a cada uso, mesmo offline.
7. **Opcional, depois:** IA local (Ollama) sugere equivalências. A internet entra só como consulta opcional, sempre com confirmação.

## Regras de análise
- **Comparação justa de preço:** o total também é calculado só sobre os itens que todos cotaram. Quem não cota um item parece mais barato sem ser.
- **Cobertura:** % de itens cotados e a lista dos itens faltantes por fornecedor.
- **Unidades:** converter para a mesma base (caixa com 100 → unidade; barra de 6 m → metro). Se a quantidade cotada for diferente da pedida, gera alerta.
- **Custo-benefício:** nota ponderada com preço, cobertura, prazo de entrega, frete e condição de pagamento. Os pesos são ajustáveis pelo usuário, e o programa mostra como a nota foi calculada.
- **Compra mista:** quanto custaria comprar cada item do fornecedor mais barato, comparado com a melhor compra num fornecedor só.

## Segurança e confiabilidade
- Nunca altera os arquivos originais, só lê.
- Valida as entradas: preço vazio, texto no lugar de número, valor negativo, linhas duplicadas.
- Alerta de preço fora do padrão (ex.: 10x acima da média, provável erro de unidade).
- Nenhum dado sai do computador sem permissão; a busca online é opcional e desligada por padrão.
- Histórico das decisões (o que foi casado e por quem), para auditoria.
- Testes automatizados nas regras principais.

## Saídas
- Tela com a matriz itens × fornecedores: menor preço em verde, item faltando em vermelho, equivalência pendente em amarelo.
- Resumo: mais cara, mais barata, melhor custo-benefício, mais completa, entrega mais rápida.
- Exportação do "mapa de cotação" em Excel.

## Plataforma (10/12/2026)
- **Python puro, sem relação com SAP.**
- **Interface:** desktop com PySide6 (Qt) desde o início, no lugar de Streamlit. Gera um .exe bem melhor com PyInstaller, tem tabela com células coloridas, janela para escolher arquivos e funciona 100% offline.

## Distribuição (executável)
- PyInstaller no modo pasta (`--onedir`), compactado em .zip. Depois, um instalador com Inno Setup.
- Publicar pelo GitHub Releases, com número de versão (v0.1, v0.2…) e notas do que mudou.
- O Windows SmartScreen e alguns antivírus podem alertar sobre o .exe porque ele não é assinado (um certificado de assinatura é pago). Explicar isso no README e no post, com o código aberto no GitHub como prova de transparência.
- Público: o pai do Matheus, colegas e amigos. Instalação direta, sem passar por TI.
- Escolher uma licença (ex.: MIT) antes de divulgar.

## Divulgação (LinkedIn)
- Usar **somente cotações fictícias** nas demonstrações. Preços e fornecedores reais da empresa são confidenciais.
- Post com um vídeo curto ou GIF mostrando: carregar 3–5 cotações → matriz lado a lado → resumo → exportar Excel.
- Link para o GitHub (código + download do .exe).
- Contar a história: o problema real de orçamento → a solução → o que aprendi.

## Fases
- **MVP (fim de semana):** motor (leitura Excel/CSV, normalização + abreviações + fuzzy, matriz, resumo, ranking simples, exportação para Excel), testes e README. Interface PySide6 básica.
- **Fase 2:** confirmação de equivalências na tela, extração de atributos mais completa, dicionário aprendido em SQLite, conversão de unidades, pesos ajustáveis.
- **Fase 3:** .exe + GitHub Releases + post no LinkedIn.
- **Fase 4:** leitura de PDF, IA local, busca online opcional, instalador.

## Ambiente (10/12/2026)
- Python e Git ainda não estão instalados.

## Visual da tela: claro corporativo (11/12/2026)

**Ideia:** a resposta primeiro, os detalhes depois. Qualquer pessoa precisa entender sem treinamento.
- Substitui o visual escuro com verde neon, que ficou forte demais. A planilha Excel ainda usa o visual antigo.
- Fundo `#F3F5F7`, blocos brancos, destaque verde escuro `#1B6B50`, cuidados em amarelo escuro `#8A5A00`.
- Cabeçalhos de tabela `#14543F`.
- Frases simples e símbolos (✔ ! ?) junto das cores, para quem não distingue bem as cores.
- Muita informação, organizada em partes: sugestão, destaques, ranking, pontos fortes e cuidados, compra dividida, o que conferir e como a nota é calculada.

**Nota de custo-benefício:** preço com frete 55, itens cotados 20, prazo de entrega 15, prazo de pagamento 10.

**Telas do programa**
1. **Boas-vindas** (só na primeira vez): nome, e-mail, botão "Começar" e o aviso "Seus dados ficam só neste computador".
2. **Principal:** barra do topo com "Olá, <nome>"; botões "Adicionar cotações" e "Exportar"; o mesmo conteúdo do painel da planilha.
3. **Exportar:** formato Excel, PDF ou CSV; botões "Baixar" e "Enviar para <e-mail>".

**Envio por e-mail:** o programa abre um e-mail pronto no Outlook do computador, com o arquivo anexado, e a pessoa clica em enviar. O programa nunca pede senha. Sem Outlook, a pessoa baixa o arquivo e anexa.

**Pedidos acrescentados na etapa 7 (11/12/2026)**
- Aba "Fornecedor x fornecedor": escolher dois e ver quem sai mais em conta, produto por produto.
- Exportar escolhe o conteúdo (completo, item por item ou fornecedor x fornecedor) e o formato.
- Nome e e-mail são pedidos uma vez só; o botão "Meus dados" permite mudar.
- Botão "Ajuda": passo a passo e "Fale comigo" com o e-mail de contato do autor.

**Campos opcionais (11/12/2026):** validade da proposta, tipo de frete (CIF/FOB), impostos por fora (%), desconto (%), pedido mínimo, garantia e marca.
- Desconto e impostos entram no preço usado nas comparações.
- Proposta vencida, frete FOB sem valor e pedido mínimo não alcançado geram aviso.
- A divisão da compra respeita o pedido mínimo.
- Garantia e marca são informativas: não mudam a nota.
