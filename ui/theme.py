"""Native HUD palette, typography and accessible interaction states."""
BG = "#030913"
BG2 = "#071522"
PANEL = "#0c192400"       # Panel paints the translucent surface.
PANEL_SOLID = "#0c1924"
EDGE = "#1d4054"
EDGE_HI = "#3d91a8"
CYAN = "#62efff"
TEAL = "#39cbb6"
AMBER = "#efbd73"
BLUE = "#7caff0"
TEXT = "#e7fbff"
MUTED = "#91b5c4"
WARN = AMBER
ERR = "#ff7b89"
OK = TEAL

FONT_UI = "'Segoe UI', 'DejaVu Sans', sans-serif"
FONT_MONO = "'Cascadia Mono', 'Consolas', 'DejaVu Sans Mono', monospace"
FONT_DISPLAY = "'Bahnschrift', 'Segoe UI Semibold', 'DejaVu Sans', sans-serif"

QSS = f"""
* {{ font-family: {FONT_UI}; color: {TEXT}; font-size: 13px; }}
QMainWindow, QDialog {{ background: {BG}; }}
QWidget#transparent, QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollArea {{ border: none; }}
QLabel {{ background: transparent; }}
QLabel#title {{ font-family: {FONT_DISPLAY}; font-size: 10px; letter-spacing: 2px; color: {MUTED}; }}
QLabel#brand {{ font-family: {FONT_DISPLAY}; font-size: 24px; letter-spacing: 5px; color: {CYAN}; font-weight: 600; }}
QLabel#hudtime {{ font-family: {FONT_MONO}; font-size: 38px; letter-spacing: 3px; color: {CYAN}; font-weight: 500; }}
QLabel#huddate {{ font-family: {FONT_MONO}; font-size: 24px; letter-spacing: 2px; color: {BLUE}; }}
QLabel#diagnostic {{ font-family: {FONT_MONO}; font-size: 10px; letter-spacing: 0.5px; color: {CYAN}; padding: 2px 0; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#mono {{ font-family: {FONT_MONO}; color: {MUTED}; font-size: 11px; }}
QLabel#value {{ font-family: {FONT_MONO}; font-size: 12px; color: {TEXT}; }}
QLabel#key {{ color: {MUTED}; font-size: 12px; }}
QLabel#big {{ font-family: {FONT_DISPLAY}; font-size: 19px; letter-spacing: 3px; font-weight: 600; color: {CYAN}; }}
QLabel#chip {{ font-family: {FONT_DISPLAY}; font-size: 10px; letter-spacing: 1px; padding: 5px 10px;
  border: 1px solid {EDGE}; border-radius: 5px; background: rgba(8,24,38,235); }}
QLabel#statuschip {{ font-family: {FONT_MONO}; font-size: 9px; letter-spacing: 0.6px; padding: 5px 7px;
  border: 1px solid {EDGE}; border-radius: 10px; background: rgba(6,20,33,225); min-height: 14px; }}
QLabel#error {{ color: {ERR}; padding: 5px 0; }}
QLabel#okmsg {{ color: {OK}; }}
QTextBrowser, QPlainTextEdit, QLineEdit, QComboBox {{
  background: rgba(4,15,27,242); border: 1px solid {EDGE}; border-radius: 7px; padding: 9px;
  selection-background-color: #28576b; }}
QTextBrowser {{ font-size: 13px; }}
QLineEdit {{ font-size: 14px; padding: 11px; }}
QPushButton {{ background: rgba(10,29,45,238); border: 1px solid {EDGE}; border-radius: 6px; padding: 8px 12px;
  font-family: {FONT_DISPLAY}; font-size: 11px; letter-spacing: 1px; }}
QPushButton:hover {{ border-color: {CYAN}; background: rgba(17,61,79,235); }}
QPushButton:pressed {{ background: #204956; }}
QPushButton:checked {{ background: rgba(22,65,70,235); border: 1px solid {TEAL}; color: #ffffff; }}
QPushButton:disabled {{ color: #718791; border-color: #243540; background: rgba(12,23,32,180); }}
QPushButton#danger {{ border-color: #87434f; }}
QPushButton#danger:hover {{ border-color: {ERR}; background: rgba(78,29,39,230); }}
QPushButton#primary {{ border-color: {CYAN}; background: #143b46; color: {TEXT}; }}
QPushButton#linkstatus {{ color: {MUTED}; border: 1px solid {EDGE}; background: rgba(8,22,31,190);
  font-size: 10px; padding: 5px 12px; border-radius: 10px; }}
QPushButton#linkstatus:hover {{ color: {CYAN}; border-color: {CYAN}; }}
QPushButton:focus, QLineEdit:focus, QComboBox:focus, QTextBrowser:focus, QPlainTextEdit:focus, QCheckBox:focus
  {{ border: 1px solid {CYAN}; outline: 1px solid rgba(98,239,255,80); }}
QCheckBox {{ spacing: 8px; padding: 3px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {EDGE_HI}; border-radius: 3px; background: #09151e; }}
QCheckBox::indicator:checked {{ background: {TEAL}; }}
QComboBox QAbstractItemView {{ background: {PANEL_SOLID}; selection-background-color: #28576b; border: 1px solid {EDGE}; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {EDGE}; border-radius: 4px; min-height: 24px; }}
QScrollBar::handle:vertical:hover {{ background: {EDGE_HI}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QProgressBar {{ background: #07131c; border: 1px solid {EDGE}; border-radius: 3px; }}
QProgressBar::chunk {{ background: {TEAL}; border-radius: 2px; }}
QToolTip {{ background: {PANEL_SOLID}; color: {TEXT}; border: 1px solid {CYAN}; padding: 7px; }}
QMessageBox {{ background: {BG2}; }}
QTabWidget, QStackedWidget {{ background: transparent; }}
QTabWidget::pane {{ background: rgba(8,22,32,225); border: 1px solid {EDGE}; border-radius: 8px; top: 0; }}
QRadioButton {{ spacing: 10px; padding: 4px; }}
QRadioButton::indicator {{ width: 16px; height: 16px; border: 2px solid {EDGE_HI}; border-radius: 9px; background: #09151e; }}
QRadioButton::indicator:checked {{ background: {CYAN}; border-color: {CYAN}; }}
QRadioButton#choice {{ font-size: 15px; font-weight: 600; padding: 14px 16px; border: 2px solid {EDGE};
  border-radius: 9px; background: rgba(8,24,38,235); }}
QRadioButton#choice:hover {{ border-color: {EDGE_HI}; background: rgba(14,46,62,235); }}
QRadioButton#choice:checked {{ border-color: {CYAN}; background: rgba(20,78,101,235); color: #ffffff; }}
QPushButton#primary:hover {{ background: #1d5664; }}
QPushButton:default {{ border-color: {CYAN}; background: #143b46; }}
"""


def apply(app) -> None:
    """Dark palette + Fusion style, so Windows light mode never paints white behind the HUD styles."""
    from PySide6.QtGui import QColor, QPalette
    app.setStyle("Fusion")
    R = QPalette.ColorRole
    pal = QPalette()
    roles = {
        R.Window: BG, R.WindowText: TEXT, R.Base: "#04101b",
        R.AlternateBase: BG2, R.Button: "#0a1d2d", R.ButtonText: TEXT,
        R.Text: TEXT, R.ToolTipBase: PANEL_SOLID, R.ToolTipText: TEXT,
        R.PlaceholderText: MUTED, R.Highlight: "#28576b", R.HighlightedText: "#ffffff",
        R.Link: CYAN, R.BrightText: CYAN,
    }
    for role, color in roles.items():
        pal.setColor(role, QColor(color))
    for role in (R.WindowText, R.Text, R.ButtonText):
        pal.setColor(QPalette.ColorGroup.Disabled, role, QColor("#718791"))
    app.setPalette(pal)
    app.setStyleSheet(QSS)
