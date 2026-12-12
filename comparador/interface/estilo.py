"""O visual da tela: claro, sóbrio e fácil de ler ("claro corporativo").

O Qt usa uma "folha de estilo" parecida com o CSS dos sites. Cada regra diz
como um tipo de peça se parece.

Para uma peça específica, damos um nome a ela no código
(peca.setObjectName("titulo")) e usamos #titulo aqui.
"""

FUNDO = "#F3F5F7"
BRANCO = "#FFFFFF"
BORDA = "#D5DBE1"
TEXTO = "#1F2933"
SUAVE = "#5F6B76"  # texto secundário
VERDE = "#1B6B50"  # botões e destaques
VERDE_ESCURO = "#14543F"  # títulos
VERDE_CLARO = "#E3F2EA"  # fundo do que é bom
AMARELO = "#8A5A00"  # texto dos cuidados (escuro, para ler bem no claro)
AMARELO_CLARO = "#FFF3D1"
VERMELHO = "#9B1C1C"
VERMELHO_CLARO = "#FBE4E4"


def folha_de_estilo() -> str:
    return f"""
    QWidget {{
        color: {TEXTO};
        font-family: "Segoe UI";
        font-size: 11pt;
    }}
    QMainWindow, #fundo {{ background: {FUNDO}; }}
    QScrollArea {{ background: {FUNDO}; border: none; }}

    #cartao {{
        background: {BRANCO};
        border: 1px solid {BORDA};
        border-radius: 10px;
    }}
    #sugestao {{
        background: {VERDE_CLARO};
        border: 1px solid {VERDE};
        border-radius: 10px;
    }}
    /* Faixa verde do alto */
    #topo {{ background: {VERDE_ESCURO}; }}
    #nome_do_programa {{ color: {BRANCO}; font-size: 15pt; font-weight: bold; }}
    #lema {{ color: #B7D5CA; font-size: 9pt; }}
    #topo #saudacao {{ color: {BRANCO}; }}

    /* Faixa branca com as cotações */
    #ferramentas {{ background: {BRANCO}; border-bottom: 1px solid {BORDA}; }}

    #titulo {{ color: {VERDE_ESCURO}; font-size: 18pt; font-weight: bold; }}
    #saudacao {{ font-size: 12pt; font-weight: bold; }}
    #secao {{ color: {VERDE_ESCURO}; font-size: 12pt; font-weight: bold; }}
    #suave {{ color: {SUAVE}; font-size: 10pt; }}
    #destaque {{ color: {VERDE}; font-weight: bold; }}
    #grande {{ font-size: 20pt; font-weight: bold; }}
    #medio {{ font-size: 14pt; font-weight: bold; }}
    #nota {{ color: {VERDE_ESCURO}; font-size: 34pt; font-weight: bold; }}
    #bom {{ color: {VERDE}; }}
    #aviso {{ color: {AMARELO}; }}
    #caixa_aviso {{
        background: {AMARELO_CLARO};
        color: {AMARELO};
        border-radius: 6px;
        padding: 8px 12px;
    }}

    QLineEdit {{
        background: {BRANCO};
        border: 1px solid {BORDA};
        border-radius: 6px;
        padding: 10px;
        font-size: 12pt;
        selection-background-color: {VERDE};
    }}
    QLineEdit:focus {{ border: 2px solid {VERDE}; }}

    QPushButton {{
        background: {VERDE};
        color: {BRANCO};
        border: 2px solid {VERDE};
        border-radius: 6px;
        padding: 9px 20px;
        font-weight: bold;
    }}
    QPushButton:hover {{ background: {VERDE_ESCURO}; border-color: {VERDE_ESCURO}; }}
    QPushButton:focus {{ border-color: {TEXTO}; }}
    QPushButton:disabled {{ background: {FUNDO}; color: {SUAVE}; border-color: {BORDA}; }}

    /* O botão de cada cotação adicionada */
    #ficha {{
        background: {BRANCO};
        color: {TEXTO};
        border: 1px solid {BORDA};
        border-radius: 15px;
        padding: 5px 14px;
        font-weight: normal;
    }}
    #ficha:hover {{ background: {VERMELHO_CLARO}; border-color: {VERMELHO}; }}

    QProgressBar {{ background: {BORDA}; border: none; border-radius: 4px; }}
    QProgressBar::chunk {{ background: {VERDE}; border-radius: 4px; }}

    QTabWidget::pane {{ border: none; }}
    QTabBar::tab {{
        background: transparent;
        color: {SUAVE};
        padding: 8px 18px;
        border-bottom: 3px solid transparent;
        font-weight: bold;
    }}
    QTabBar::tab:selected {{ color: {VERDE_ESCURO}; border-bottom-color: {VERDE}; }}

    QTableWidget {{
        background: {BRANCO};
        border: 1px solid {BORDA};
        gridline-color: {BORDA};
    }}
    QHeaderView::section {{
        background: {VERDE_ESCURO};
        color: {BRANCO};
        border: none;
        padding: 8px;
        font-weight: bold;
    }}
    QDialog {{ background: {FUNDO}; }}

    /* Botões menos importantes: brancos */
    #secundario {{ background: {BRANCO}; color: {VERDE_ESCURO}; border: 2px solid {BORDA}; }}
    #secundario:hover {{ background: {VERDE_CLARO}; border-color: {VERDE}; }}
    #secundario:disabled {{ background: {FUNDO}; color: {SUAVE}; border-color: {BORDA}; }}

    /* Botões sobre a faixa verde: só o contorno */
    #no_topo {{
        background: transparent;
        color: {BRANCO};
        border: 1px solid #5E8F7F;
        padding: 7px 16px;
        font-size: 10pt;
    }}
    #no_topo:hover {{ background: {VERDE}; border-color: {BRANCO}; }}
    #no_topo:focus {{ border-color: {BRANCO}; }}

    #ajuda {{
        background: {BRANCO};
        color: {VERDE_ESCURO};
        border: 2px solid {BRANCO};
        border-radius: 17px;
        padding: 0;
        font-size: 13pt;
    }}
    #ajuda:hover {{ background: {VERDE_CLARO}; border-color: {VERDE_CLARO}; }}

    QComboBox {{
        background: {BRANCO};
        border: 1px solid {BORDA};
        border-radius: 6px;
        padding: 7px 10px;
    }}
    QComboBox QAbstractItemView {{ background: {BRANCO}; selection-background-color: {VERDE}; }}

    QRadioButton {{ spacing: 8px; padding: 3px 0; }}

    QListWidget {{ background: {BRANCO}; border: 1px solid {BORDA}; border-radius: 8px; }}
    QListWidget::item {{ padding: 10px; }}
    QListWidget::item:selected {{ background: {VERDE_CLARO}; color: {VERDE_ESCURO}; }}

    #onde_apertar {{
        background: {VERDE};
        color: {BRANCO};
        border-radius: 6px;
        padding: 10px 18px;
        font-weight: bold;
    }}

    QToolTip {{ background: {BRANCO}; color: {TEXTO}; border: 1px solid {BORDA}; }}
    """
