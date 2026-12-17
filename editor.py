import os
import struct
import sys
import tempfile
import zlib
from collections import Counter
from datetime import datetime
from pathlib import Path
from zipfile import BadZipFile

from PySide6.QtCore import QLocale, QSettings, QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

import catalog
import inventory
import savefile as sf
from panels import Collection, History

FILE_ERRORS = (
    OSError,
    struct.error,
    zlib.error,
    IndexError,
    ValueError,
    KeyError,
    TypeError,
    BadZipFile,
    RuntimeError,
    OverflowError,
)
ICON = str(Path(__file__).with_name("lua.svg"))
CSS = """
QWidget {background:#15171d; color:#f4eee4; font:14px 'Noto Sans';}
QFrame#panel {background:#20232c;border:1px solid #343844;border-radius:14px;}
QLabel {background:transparent;}
QLabel#title {font: bold 27px 'Noto Serif';}
QLabel#hero {font:bold 25px 'Noto Serif';}
QLabel#level {font:bold 32px 'Noto Serif';color:#f5cd91;}
QLabel#muted {font-size:13px;color:#b8beca;}
QLabel#over {font:bold 11px 'Noto Sans';letter-spacing:2px;color:#dfbc87;}
QLabel#number {color:#e7bd86;font-size:14px;}
QComboBox,QPushButton,QSpinBox {border:1px solid #454959;border-radius:7px;background:#292d38;padding:7px 12px;}
QPushButton:hover,QComboBox:hover {background:#393e4d;border-color:#b99a72;}
QPushButton:pressed {background:#181a21;}
QPushButton:disabled {color:#828695;background:#242630;border-color:#323641;}
QPushButton#primary {font-weight:bold;padding:10px 21px;}
QPushButton#primary:enabled {background:#ecc48a;color:#201b19;border-color:#ecc48a;}
QPushButton#primary:enabled:hover {background:#ffda9f;}
QPushButton#step {font:bold 18px 'Noto Sans';padding:2px;}
QSpinBox {background:#171920;font-size:16px;font-weight:bold;padding:5px 7px;}
QSpinBox:focus,QPushButton:focus,QComboBox:focus {border-color:#ebc48a;}
QComboBox QAbstractItemView {background:#272b35;selection-background-color:#654040;padding:6px;}
QToolTip {background:#30323a;color:white;}
QScrollArea {border:0;}
QTabWidget::pane {border:0;}
QTabBar::tab {padding:10px 24px; border-bottom:2px solid #3b3f49;color:#aeb6c8;font-weight:600;}
QTabBar::tab:selected {color:#f3cc95; border-bottom:2px solid #efc58a; background:#24252b;}
QTabBar::tab:hover {background:#2a2e38;}
QLineEdit {background:#1b1e26; border:1px solid #414754; border-radius:7px; padding:8px 11px;}
QLineEdit:focus {border-color:#ecc48a;}
QSpinBox QLineEdit {padding:0;border:none;background:transparent;}
QTableWidget,QPlainTextEdit {background:#1d2028; alternate-background-color:#222630;border:1px solid #353b47;border-radius:8px;}
QTableWidget::item {padding:0 9px;}
QHeaderView::section {background:#303440;color:#e1c196;border:none;padding:10px 3px;font-size:12px;font-weight:700;}
QFrame#controls {background:transparent;}
QPushButton#mini {padding:6px 11px;font-size:13px;}
QScrollBar:vertical {background:#1d2028;width:11px;margin:0;}
QScrollBar::handle:vertical {background:#505766;min-height:25px;border-radius:5px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:#1d2028;}
QLabel#pending {color:#ebc48a;font-size:13px;}
"""


def label(s, style=""):
    w = QLabel(s)
    w.setTextFormat(Qt.PlainText)
    w.setObjectName(style)
    return w


def button(s, fn, style=""):
    w = QPushButton(s)
    w.setObjectName(style)
    w.clicked.connect(lambda checked=False: fn())
    w.setCursor(Qt.PointingHandCursor)
    return w


def row(*items):
    h = QHBoxLayout()
    h.setSpacing(9)
    for x in items:
        if x is None:
            h.addStretch()
        elif isinstance(x, QWidget):
            h.addWidget(x)
        else:
            h.addLayout(x)
    return h


def panel():
    f = QFrame()
    f.setObjectName("panel")
    v = QVBoxLayout(f)
    v.setContentsMargins(20, 15, 20, 16)
    v.setSpacing(10)
    return f, v


def fmt(n):
    return f"{n:,}".replace(",", ".")


class Field(QSpinBox):
    def wheelEvent(self, event):
        event.ignore()

    def __init__(self, wide=False):
        super().__init__()
        self.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.setAlignment(Qt.AlignCenter)
        self.setFixedWidth(158 if wide else 58)
        self.setRange(0, 999999999 if wide else 99)
        self.setGroupSeparatorShown(wide)
        self.setMinimumHeight(36)
        self.setLocale(QLocale("pt_BR"))


class Editor(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Lua de Yharnam • Editor de Bloodborne")
        self.setWindowIcon(QIcon(ICON))
        self.setMinimumSize(810, 530)
        self.entries = {}
        self.catalog = None
        self.loaded = None
        self.busy = True
        self.prev = -1
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)
        body = QWidget()
        scroll.setWidget(body)
        box = QVBoxLayout(body)
        box.setContentsMargins(25, 20, 25, 20)
        box.setSpacing(11)
        logo = label("")
        logo.setPixmap(QIcon(ICON).pixmap(QSize(58, 58)))
        t = QVBoxLayout()
        t.setSpacing(0)
        t.addWidget(label("BLOODBORNE    /    EDITOR DE SAVES", "over"))
        t.addWidget(label("Lua de Yharnam", "title"))
        box.addLayout(
            row(
                logo,
                t,
                None,
                button("Recarregar", self.reload),
            )
        )
        self.combo = QComboBox()
        self.combo.setMinimumHeight(38)
        self.settings = (
            QSettings(str(sf.BACKUPS.parent / "test.ini"), QSettings.IniFormat)
            if "--self-test" in sys.argv
            else QSettings("LuaDeYharnam", "Editor")
        )
        for k in sf.DIRS:
            saved = self.settings.value("pastas/" + k, "")
            if saved and Path(saved).is_absolute():
                sf.DIRS[k] = Path(saved)
        picker = button("Escolher pasta…", self.pick_folder)
        picker.setToolTip("Selecionar a pasta SPRJ0005 do perfil atual")
        selection = row(self.combo, picker)
        selection.setStretch(0, 1)
        box.addLayout(selection)
        banner, b = panel()
        self.name = label("", "hero")
        self.info = label("", "muted")
        identity = QVBoxLayout()
        identity.setSpacing(3)
        identity.addWidget(self.name)
        identity.addWidget(self.info)
        self.lv = label("", "level")
        self.delta = label("", "muted")
        b.addLayout(row(identity, None, self.delta, label("NÍVEL", "over"), self.lv))
        box.addWidget(banner)
        self.tabs = QTabWidget()
        self.tabs.setMinimumHeight(356)
        self.tabs.tabBar().setDrawBase(False)
        self.tabs.setElideMode(Qt.ElideNone)
        box.addWidget(self.tabs, 1)
        character = QWidget()
        stats_page = QVBoxLayout(character)
        stats_page.setContentsMargins(0, 12, 0, 0)
        stats_page.setSpacing(12)
        self.tabs.addTab(character, "Personagem")
        self.weapons = Collection(True, self.sync, self.pick_game)
        self.items = Collection(False, self.sync, self.pick_game)
        self.history = History(self)
        self.tabs.addTab(self.weapons, "Armas")
        self.tabs.addTab(self.items, "Inventário")
        self.tabs.addTab(self.history, "Backups")
        self.stats, s = panel()
        self.summary = label("", "muted")
        s.addLayout(row(label("ATRIBUTOS", "over"), None, self.summary))
        g = QGridLayout()
        g.setHorizontalSpacing(38)
        g.setVerticalSpacing(12)
        self.fields = []
        for i, text in enumerate(sf.LABELS):
            f = Field(i == 6)
            self.fields.append(f)
            f.setAccessibleName(text)
            f.valueChanged.connect(self.sync)
            if i == 6:
                break
            minus = button("−", f.stepDown, "step")
            plus = button("+", f.stepUp, "step")
            for w, action in [(minus, "Diminuir"), (plus, "Aumentar")]:
                w.setFixedSize(34, 36)
                w.setAutoRepeat(True)
                w.setAccessibleName(action + " " + text)
            g.addLayout(row(label(text), None, minus, f, plus), i % 3, i // 3)
        s.addLayout(g)
        s.addSpacing(3)
        s.addLayout(
            row(
                label("Definir todos", "muted"),
                button("25", lambda: self.preset(25)),
                button("50", lambda: self.preset(50)),
                button("99", lambda: self.preset(99)),
                None,
                label("O nível acompanha os atributos.", "muted"),
            )
        )
        stats_page.addWidget(self.stats)
        self.ecos, c = panel()
        c.addLayout(
            row(
                label("ECOS DE SANGUE", "over"),
                self.fields[6],
                None,
                button("+ 100 mil", lambda: self.add(100000)),
                button("+ 1 milhão", lambda: self.add(1000000)),
                button("+ 10 milhões", lambda: self.add(10000000)),
            )
        )
        stats_page.addWidget(self.ecos)
        stats_page.addStretch()
        self.note = label("", "muted")
        self.note.setWordWrap(True)
        self.pending = label("", "pending")
        box.addWidget(self.note)
        self.reset = button("Desfazer edições", self.reset_values)
        self.save = button("Salvar alterações", self.apply, "primary")
        box.addLayout(
            row(
                self.pending,
                None,
                self.reset,
                self.save,
            )
        )
        self.tabs.currentChanged.connect(self.refresh_history)
        self.combo.currentIndexChanged.connect(self.load)
        self.reload()
        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(min(966, screen.width() - 30), min(832, screen.height() - 55))

    def pick_folder(self):
        if not self.discard():
            return
        folder = QFileDialog.getExistingDirectory(
            self, "Selecione SPRJ0005 para " + self.k, str(Path.home())
        )
        if not folder:
            return
        old = sf.DIRS[self.k]
        try:
            path = Path(folder).resolve()
            sf.DIRS[self.k] = path
            h = sf.parse(sf.read(self.k))
            if not self.confirm(
                "Usar esta pasta para " + self.k + "?",
                f"{h.name} • Nível {sf.level(h.values)}\n{path}",
            ):
                sf.DIRS[self.k] = old
                return
            self.settings.setValue("pastas/" + self.k, str(path))
            self.reload(True)
        except FILE_ERRORS as exc:
            sf.DIRS[self.k] = old
            self.error(exc)

    def confirm(self, title, msg):
        m = QMessageBox(self)
        m.setWindowTitle("Lua de Yharnam")
        m.setTextFormat(Qt.PlainText)
        m.setText(title)
        m.setInformativeText(msg)
        ok = m.addButton("Confirmar", QMessageBox.AcceptRole)
        cancel = m.addButton("Cancelar", QMessageBox.RejectRole)
        m.setDefaultButton(cancel)
        m.exec()
        return m.clickedButton() == ok

    def pending_inventory(self):
        return self.weapons.changes() | self.items.changes()

    def dirty(self):
        return self.loaded is not None and (
            self.values() != self.hero.values or bool(self.pending_inventory())
        )

    def discard(self):
        return not self.dirty() or self.confirm(
            "Descartar edições pendentes?",
            "As alterações ainda não gravadas serão perdidas.",
        )

    def closeEvent(self, e):
        if not self.discard():
            e.ignore()

    def values(self):
        return tuple(f.value() for f in self.fields)

    def reload(self, force=False):
        if not force and not self.discard():
            return
        last = self.combo.currentData()
        self.combo.blockSignals(True)
        self.combo.clear()
        for k, p in sf.DIRS.items():
            try:
                h = sf.parse(sf.read(k))
                date = datetime.fromtimestamp((p / sf.A).stat().st_mtime).strftime(
                    "%d/%m/%Y  %H:%M"
                )
                title = f"{k}     •     {h.name}     •     Nível {sf.level(h.values)}     •     {date}"
            except FILE_ERRORS:
                title = k + "     •     Indisponível"
            self.combo.addItem(title, k)
            self.combo.setItemData(self.combo.count() - 1, str(p), Qt.ToolTipRole)
        self.combo.setCurrentIndex(max(0, self.combo.findData(last)) if last else 0)
        self.combo.blockSignals(False)
        self.loaded = None
        self.load(self.combo.currentIndex())

    def load(self, i):
        if not self.discard():
            self.combo.blockSignals(True)
            self.combo.setCurrentIndex(self.prev)
            self.combo.blockSignals(False)
            return
        self.prev = i
        self.k = self.combo.currentData()
        self.busy = True
        self.loaded = None
        try:
            d = sf.read(self.k)
            self.hero = sf.parse(d)
            self.loaded = d
            self.name.setText(self.hero.name)
            self.info.setToolTip(str(sf.DIRS[self.k]))
            self.info.setText(f"{self.k}   /   Personagem 1   /   userdata0000")
            self.read_inventory()
            self.reset_values()
        except FILE_ERRORS as exc:
            self.loaded = None
            self.entries = {}
            self.pending.clear()
            for page in (self.weapons, self.items):
                page.set_rows({}, "Selecione uma pasta de save válida.")
            self.name.setText("Save indisponível")
            self.info.setText("Use Escolher pasta… e selecione SPRJ0005.")
            self.info.setToolTip(str(exc))
            self.lv.setText("—")
            self.delta.clear()
            self.summary.clear()
            self.note.setText("Confira a pasta do perfil e clique em Recarregar.")
            self.busy = True
            for f in self.fields:
                f.clear()
                self.save.setEnabled(False)
                self.reset.setEnabled(False)
        self.stats.setEnabled(self.loaded is not None)
        self.ecos.setEnabled(self.loaded is not None)
        self.refresh_history()

    def read_inventory(self):
        self.entries = {}
        self.catalog = None
        error = ""
        try:
            directory = catalog.find_root(self.settings.value("jogo/" + self.k, ""))
            if not directory:
                raise ValueError("Selecione dvdroot_ps4 para ler as tabelas do jogo.")
            self.catalog = catalog.load(directory)
            self.entries = inventory.scan(self.loaded, self.catalog)
        except FILE_ERRORS as exc:
            error = "Não foi possível ler o inventário. Escolha a pasta dvdroot_ps4 do jogo."
            if isinstance(exc, ValueError) and str(exc).startswith("Inventário"):
                error = str(exc)
        for page in (self.weapons, self.items):
            page.set_rows(self.entries, error)

    def pick_game(self):
        selected = QFileDialog.getExistingDirectory(
            self,
            "Selecione dvdroot_ps4 ou a pasta que contém esse diretório",
            str(Path.home()),
        )
        if not selected:
            return
        try:
            path = Path(selected).resolve()
            catalog.load(path)
            if not self.discard():
                return
            self.settings.setValue("jogo/" + self.k, str(path))
            self.reload(True)
        except FILE_ERRORS as exc:
            self.error(exc)

    def reset_values(self):
        self.busy = True
        for f, n, minimum in zip(self.fields, self.hero.values, self.hero.minimum):
            f.setMinimum(minimum)
            f.setValue(n)
        self.weapons.reset()
        self.items.reset()
        self.busy = False
        self.sync()

    def sync(self):
        if self.busy or not self.loaded:
            return
        v = self.values()
        lv = sf.level(v)
        diff = lv - sf.level(self.hero.values)
        self.lv.setText(str(lv))
        self.delta.setText(f"{diff:+} níveis   " if diff else "")
        self.summary.setText(
            f"Vida base   {sf.HP[v[0]]}      •      Vigor base   {sf.ST[v[1]]}"
        )
        self.note.setText(
            "Feche o jogo antes de salvar. Um backup verificado será criado a cada gravação."
        )
        count = sum(a != b for a, b in zip(v, self.hero.values)) + len(
            self.pending_inventory()
        )
        self.pending.setText(
            "Sem alterações pendentes"
            if not count
            else (
                "1 alteração pendente"
                if count == 1
                else f"{count} alterações pendentes"
            )
        )
        self.save.setEnabled(self.dirty())
        self.reset.setEnabled(self.dirty())

    def preset(self, n):
        for f in self.fields[:6]:
            f.setValue(n)

    def add(self, n):
        f = self.fields[6]
        f.setValue(min(f.maximum(), f.value() + n))

    def error(self, e):
        QMessageBox.warning(self, "Não foi possível concluir", str(e))

    def apply(self):
        v = self.values()
        old = self.hero.values
        changes = [
            f"{s}     {fmt(a)} → {fmt(b)}"
            for s, a, b in zip(sf.LABELS, old, v)
            if a != b
        ]
        inv = self.pending_inventory()
        names = Counter(e.name for e in self.entries.values())
        sockets = 0
        for key, val in inv.items():
            e = self.entries[key]
            desc = e.name if names[e.name] == 1 else f"{e.name}  ·  #{key + 1}"
            sign = "+" if e.weapon else ""
            changes.append(f"{desc}     {sign}{e.value} → {sign}{val}")
            if (
                e.weapon
                and self.catalog.sockets[e.base + 100 * val]
                != self.catalog.sockets[e.base + 100 * e.value]
            ):
                sockets += 1
        if not changes:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Revisar alterações")
        dlg.resize(560, 390)
        body = QVBoxLayout(dlg)
        body.setContentsMargins(20, 18, 20, 18)
        body.addWidget(label(f"{self.hero.name}   •   {self.k}", "hero"))
        body.addWidget(
            label(f"Nível {sf.level(old)} → {sf.level(v)}   •   Todas as abas", "muted")
        )
        view = QPlainTextEdit()
        view.setReadOnly(True)
        view.setPlainText("\n".join(changes))
        body.addWidget(view, 1)
        if sockets:
            msg = label(
                "Os encaixes vazios vão acompanhar o reforço. As gemas equipadas serão preservadas.",
                "muted",
            )
            msg.setWordWrap(True)
            body.addWidget(msg)
        body.addWidget(
            label("Feche o jogo. O editor fará um backup antes de gravar.", "muted")
        )
        back = button("Voltar", dlg.reject)
        back.setDefault(True)
        ok = button("Confirmar e salvar", dlg.accept, "primary")
        ok.setAutoDefault(False)
        body.addLayout(row(None, back, ok))
        if dlg.exec() == QDialog.Accepted:
            self.write(values=v, changes=inv, catalog=self.catalog)

    def write(self, **kw):
        try:
            path = sf.commit(self.k, self.loaded, **kw)
            self.reload(True)
            self.note.setText("Gravação conferida. Backup anterior em " + path.name)
        except FILE_ERRORS as exc:
            self.error(exc)

    def open_folder(self):
        try:
            p = sf.backup_folder(self.k)
            p.mkdir(parents=True, exist_ok=True)
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(p))):
                self.error(p)
        except FILE_ERRORS as exc:
            self.error(exc)

    def refresh_history(self, *_):
        if not hasattr(self, "k"):
            return
        paths = sorted(sf.backup_folder(self.k).glob("*.zip"), reverse=True)
        self.history.refresh(paths, self.loaded is not None)

    def make_backup(self):
        if not self.loaded:
            return
        try:
            with sf.lock():
                sf.guard()
                sf.check(
                    sf.read(self.k) == self.loaded,
                    "O save mudou. Recarregue antes de criar o backup.",
                )
                sf.backup(self.k, self.loaded)
            self.refresh_history()
            self.note.setText(
                "Backup verificado do save em disco. Edições pendentes não foram incluídas."
            )
        except FILE_ERRORS as exc:
            self.error(exc)

    def restore(self, path):
        try:
            if not self.loaded or not self.discard():
                return
            item = path.stem
            h = sf.parse(sf.unpack(self.k, path))
            if self.confirm(
                f"Restaurar {h.name} no nível {sf.level(h.values)}?",
                f"{self.k} • {item}\nO progresso do primeiro personagem e o índice de personagens voltarão a essa data. O estado atual será salvo em outro backup.",
            ):
                self.write(restore=path)
        except FILE_ERRORS as exc:
            self.error(exc)


def app():
    a = QApplication(sys.argv)
    a.setStyle("Fusion")
    a.setStyleSheet(CSS)
    a.setDesktopFileName("lua-de-yharnam")
    a.setWindowIcon(QIcon(ICON))
    return a


def smoke_test():
    """Confere a janela e os recursos empacotados sem acessar um save pessoal."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    with tempfile.TemporaryDirectory() as folder:
        sf.DIRS = {"Teste": Path(folder) / "vazio"}
        sf.BACKUPS = Path(folder) / "backups"
        a = app()
        w = Editor()
        w.show()
        a.processEvents()
        ok = (
            w.tabs.count() == 4
            and not w.windowIcon().pixmap(32, 32).isNull()
            and not w.save.isEnabled()
        )
        w.close()
        return 0 if ok else 1


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        sys.exit(smoke_test())
    a = app()
    w = Editor()
    w.show()
    sys.exit(a.exec())
