"""Folha de estilo neutra do tema "Capa viva" (aplicada UMA vez, na abertura).

Tudo que depende da cor da capa (destaque) fica em theme.accent_qss e é aplicado por widget.
O degradê de fundo é pintado pelo widget raiz (main_window.RootBackground).
"""
TEXT = "#F6EFE3"
MUTED = "#C8BFB0"
ACCENT = "#F0CF9C"          # destaque padrão (sem música); o tema troca em tempo de execução
RAISED = "rgba(255,255,255,0.08)"
HOVER = "rgba(255,255,255,0.10)"
PANEL = "rgba(0,0,0,0.22)"
FONT = "Manrope"

QSS = f"""
* {{ color: {TEXT}; }}  /* (a fonte padrão vem de QApplication.setFont: no QSS `*` custava segundos na abertura) */
QMainWindow {{ background: #1A150E; }}
QWidget#root, QWidget#center, QStackedWidget {{ background: transparent; }}
QWidget#sidebar {{ background: transparent; }}
QFrame#librow {{ background: transparent; border-radius: 10px; }}
QPushButton#topicon {{ background: transparent; border: none; border-radius: 18px; min-width: 36px; max-width: 36px; min-height: 36px; max-height: 36px; padding: 0; }}
QPushButton#topicon:hover {{ background: {HOVER}; }}
QPushButton#topicon:checked {{ background: {RAISED}; }}
QPushButton#avatarbtn {{ background: #F0CF9C; color: #2C2315; border: none; border-radius: 17px; min-width: 34px; max-width: 34px; min-height: 34px; max-height: 34px; padding: 0; font-weight: 800; font-size: 11pt; }}
QPushButton#avatarbtn:hover {{ background: #F6DDB4; }}
QToolButton#cardplay {{ background: rgba(14,11,8,0.82); border: none; border-radius: 20px; }}
QToolButton#cardplay:hover {{ background: rgba(14,11,8,0.95); }}
QToolButton#cardmore {{ background: rgba(14,11,8,0.55); border: none; border-radius: 15px; }}
QToolButton#cardmore:hover {{ background: rgba(14,11,8,0.85); }}
QToolButton#cararrow {{ background: rgba(20,16,12,0.82); border: none; border-radius: 19px; }}
QToolButton#cararrow:hover {{ background: rgba(60,52,44,0.95); }}
QPushButton#hdalt {{ background: rgba(255,255,255,0.12); border: none; border-radius: 30px; min-width: 60px; max-width: 60px; min-height: 60px; max-height: 60px; padding: 0; }}
QPushButton#hdalt:hover {{ background: rgba(255,255,255,0.2); }}
QPushButton#hdmini {{ background: rgba(255,255,255,0.07); border: none; border-radius: 20px; min-width: 40px; max-width: 40px; min-height: 40px; max-height: 40px; padding: 0; }}
QPushButton#hdmini:hover {{ background: rgba(255,255,255,0.15); }}
QPushButton#hdmini:checked {{ background: rgba(255,255,255,0.07); }}
QToolButton#rowplay {{ background: rgba(255,255,255,0.14); border: none; border-radius: 15px; }}
QToolButton#rowplay:hover {{ background: rgba(255,255,255,0.26); }}
QFrame#librow:hover {{ background: {HOVER}; }}
QLabel#librowtitle {{ font-weight: 700; }}
QLabel#librowtitle[now="true"] {{ color: #F0CF9C; }}
QLabel#libmoreplus {{ font-weight: 800; }}
QFrame#libmore {{ background: rgba(255,255,255,0.05); border-radius: 10px; margin: 2px 4px 0 4px; }}
QFrame#libmore:hover {{ background: {HOVER}; }}
QPushButton#libhead {{ background: transparent; text-align: left; padding: 4px 8px; font-size: 9.5pt; font-weight: 700; color: {MUTED}; }}
QPushButton#libhead:hover {{ color: {TEXT}; }}
QPushButton#libadd {{ background: transparent; border-radius: 12px; padding: 0 8px; font-size: 13pt; color: {MUTED}; }}
QPushButton#libadd:hover {{ background: {HOVER}; color: {TEXT}; }}
QWidget#libinner {{ background: transparent; }}
QWidget#npstage {{ background: transparent; }}
QLabel#nptitle {{ font-size: 22pt; font-weight: 800; }}
QPushButton#npact {{ background: {RAISED}; border-radius: 17px; padding: 7px 14px; font-weight: 600; }}
QPushButton#npact:hover {{ background: {HOVER}; }}
QWidget#playerbar {{ background: rgba(0,0,0,0.35); }}
QWidget#sidepanel {{ background: {PANEL}; border-top-left-radius: 18px; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QLabel#h1 {{ font-size: 24pt; font-weight: 800; }}
QLabel#hero {{ font-size: 40pt; font-weight: 800; }}
QLabel#h2 {{ font-size: 14pt; font-weight: 700; }}
QLabel#muted, QLabel#cardsub {{ color: {MUTED}; }}
QLabel#cardtitle {{ font-weight: 700; }}
QLabel#error {{ color: #ff9a8a; }}
QLineEdit {{ background: {RAISED}; border: 1px solid transparent; border-radius: 18px; padding: 7px 16px; }}
QLineEdit:focus {{ border: 1px solid rgba(240,207,156,0.35); }}
QPushButton {{ background: rgba(240,207,156,0.12); border: none; border-radius: 16px; padding: 7px 15px; font-weight: 600; }}
QPushButton:hover {{ background: rgba(240,207,156,0.20); }}
QPushButton#primary {{ font-weight: 800; padding: 9px 20px; border-radius: 19px; }}
QPushButton#ghost {{ background: transparent; border-radius: 19px; padding: 8px 16px; }}
QPushButton#ghost:hover {{ background: {HOVER}; }}
QPushButton#nav {{ background: transparent; text-align: left; padding: 9px 14px; border-radius: 12px; font-size: 11pt; font-weight: 500; }}
QPushButton#nav:hover {{ background: {HOVER}; }}
QPushButton#nav:checked {{ font-weight: 700; }}
QPushButton#link {{ background: transparent; padding: 2px 4px; font-size: 9pt; font-weight: 700; }}
QPushButton#link:hover {{ text-decoration: underline; background: transparent; }}
QWidget#minitools {{ background: rgba(26,21,14,0.55); border-radius: 8px; }}
QWidget#segmented {{ background: rgba(0,0,0,0.25); border-radius: 12px; }}
QPushButton#seg {{ background: transparent; border-radius: 9px; padding: 6px 13px; color: {MUTED}; }}
QToolButton {{ background: transparent; border: none; border-radius: 17px; padding: 5px; }}
QToolButton:hover {{ background: {HOVER}; }}
QToolButton:disabled {{ color: #6b6155; }}
QToolButton#playbtn {{ background: transparent; border: none; padding: 0; }}
QListView, QListWidget, QTextBrowser {{ background: transparent; border: none; outline: none; }}
QListView::item:selected, QListWidget::item:selected {{ background: {HOVER}; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: transparent; padding: 9px 14px; color: {MUTED}; border-bottom: 2px solid transparent; font-weight: 600; }}
QSlider::groove:horizontal {{ height: 4px; background: rgba(255,255,255,0.18); border-radius: 2px; }}
QSlider::sub-page:horizontal {{ border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {TEXT}; width: 12px; height: 12px; margin: -4px 0; border-radius: 6px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: rgba(255,255,255,0.18); border-radius: 5px; min-height: 30px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; }}
QScrollBar::handle:horizontal {{ background: rgba(255,255,255,0.18); border-radius: 5px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QMenu {{ background: #2C2315; border: 1px solid rgba(240,207,156,0.2); padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: rgba(240,207,156,0.16); }}
QToolTip {{ background: #2C2315; color: {TEXT}; border: 1px solid rgba(240,207,156,0.25); }}
QFrame#box {{ background: rgba(0,0,0,0.20); border-radius: 14px; }}
QFrame#topcard {{ background: rgba(255,255,255,0.06); border-radius: 16px; }}
QLabel#toast {{ background: #3a2f22; border-radius: 8px; padding: 9px 16px; }}
QDialog {{ background: #2C2315; }}
QComboBox {{ background: {RAISED}; border: 1px solid transparent; border-radius: 16px; padding: 6px 14px; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: #2C2315; border: 1px solid rgba(240,207,156,0.2); selection-background-color: rgba(240,207,156,0.2); }}
"""
