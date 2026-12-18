"""Visual do app (tema escuro). Mude as cores aqui para mudar o app inteiro."""

DESTAQUE = "#4f8cff"
FUNDO = "#16181d"
PAINEL = "#1f232b"
BORDA = "#2c313c"
TEXTO = "#e6e9ef"
TEXTO_SUAVE = "#9aa3b2"
OK = "#3ecf8e"
ERRO = "#ff6b6b"

QSS = f"""
* {{ font-family: "Segoe UI", "Inter", sans-serif; font-size: 10pt; color: {TEXTO}; }}
QMainWindow, QWidget#raiz, QDialog {{ background: {FUNDO}; }}

QListWidget#menu {{
    background: {PAINEL}; border: none; border-right: 1px solid {BORDA};
    padding: 10px 6px; outline: 0;
}}
QListWidget#menu::item {{ padding: 10px 12px; border-radius: 8px; margin: 2px 0; color: {TEXTO_SUAVE}; }}
QListWidget#menu::item:hover {{ background: {BORDA}; color: {TEXTO}; }}
QListWidget#menu::item:selected {{ background: {DESTAQUE}; color: white; }}

QLabel#titulo {{ font-size: 17pt; font-weight: 600; }}
QLabel#subtitulo {{ color: {TEXTO_SUAVE}; }}
QLabel#rotulo {{ color: {TEXTO_SUAVE}; font-size: 9pt; }}
QLabel#marca {{ font-size: 14pt; font-weight: 700; }}
QLabel#assinatura {{ color: {TEXTO_SUAVE}; font-size: 8pt; padding: 12px 12px 0 12px; border-top: 1px solid {BORDA}; }}
QLabel#versao {{ color: {TEXTO_SUAVE}; font-size: 8pt; padding: 8px 12px; }}

QPushButton#apoie {{
    background: transparent; color: #f2c46d; text-align: left; padding: 8px 12px 0 12px; font-size: 9pt;
}}
QPushButton#apoie:hover {{ color: #ffd88f; text-decoration: underline; }}
QPushButton#novaversao {{
    background: #1f3b2c; color: {OK}; border: 1px solid #2f6b4c; text-align: left; margin: 8px 10px 0 10px;
    padding: 7px 10px; font-size: 9pt; font-weight: 600;
}}
QPushButton#novaversao:hover {{ background: #24503a; }}
QTextBrowser {{ background: {FUNDO}; border: 1px solid {BORDA}; border-radius: 8px; padding: 8px; }}
QComboBox#idioma {{ background: transparent; border: none; color: {TEXTO_SUAVE}; font-size: 8pt; padding: 2px 4px; }}
QComboBox#idioma:hover {{ color: {TEXTO}; }}
QComboBox#idioma::drop-down {{ border: none; width: 0px; }}
QPlainTextEdit {{
    background: {FUNDO}; border: 1px solid {BORDA}; border-radius: 8px; padding: 6px 8px;
    selection-background-color: {DESTAQUE};
}}
QPlainTextEdit:focus {{ border-color: {DESTAQUE}; }}

QFrame#cartao {{ background: {PAINEL}; border: 1px solid {BORDA}; border-radius: 12px; }}
QLabel#zona {{
    border: 2px dashed {BORDA}; border-radius: 10px; color: {TEXTO_SUAVE}; padding: 12px;
}}
QLabel#zona[ativa="true"] {{ border-color: {DESTAQUE}; color: {TEXTO}; background: #1d2840; }}
QFrame#aviso {{ background: #3a2f12; border: 1px solid #6b5520; border-radius: 10px; }}

QLineEdit, QComboBox {{
    background: {FUNDO}; border: 1px solid {BORDA}; border-radius: 8px; padding: 7px 10px;
    selection-background-color: {DESTAQUE};
}}
QLineEdit:focus, QComboBox:focus {{ border-color: {DESTAQUE}; }}
QLineEdit:disabled {{ color: #5c6370; }}
QComboBox QAbstractItemView {{ background: {PAINEL}; border: 1px solid {BORDA}; selection-background-color: {DESTAQUE}; }}

QPushButton {{
    background: {BORDA}; border: none; border-radius: 8px; padding: 8px 14px;
}}
QPushButton:hover {{ background: #3a404d; }}
QPushButton:disabled {{ color: #5c6370; background: #22262e; }}
QPushButton#primario {{ background: {DESTAQUE}; color: white; font-weight: 600; }}
QPushButton#primario:hover {{ background: #6a9dff; }}
QPushButton#primario:disabled {{ background: #2a3a5c; color: #7d8aa5; }}

QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid {BORDA}; background: {FUNDO}; }}
QCheckBox::indicator:checked {{ background: {DESTAQUE}; border-color: {DESTAQUE}; }}

QTableWidget {{
    background: {PAINEL}; border: 1px solid {BORDA}; border-radius: 12px; gridline-color: transparent;
    alternate-background-color: #232833;
}}
QTableWidget::item {{ padding: 6px; border: none; }}
QTableWidget::item:selected {{ background: #2a3550; }}
QHeaderView::section {{
    background: {PAINEL}; color: {TEXTO_SUAVE}; border: none; border-bottom: 1px solid {BORDA};
    border-right: 1px solid {BORDA}; padding: 8px 6px; font-size: 9pt;
}}
QHeaderView::section:last {{ border-right: none; }}

QProgressBar {{
    background: {FUNDO}; border: none; border-radius: 6px; text-align: center; height: 14px; font-size: 8pt;
}}
QProgressBar::chunk {{ background: {DESTAQUE}; border-radius: 6px; }}

QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {BORDA}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QToolTip {{ background: {PAINEL}; border: 1px solid {BORDA}; padding: 6px; }}
"""
