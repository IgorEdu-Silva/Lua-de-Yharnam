"""Abas de equipamentos, consumíveis e recuperação."""

import unicodedata

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


def fold(text):
    return "".join(
        c
        for c in unicodedata.normalize("NFD", text.casefold())
        if not unicodedata.combining(c)
    )


def action(text, callback, small=False):
    btn = QPushButton(text)
    btn.setCursor(Qt.PointingHandCursor)
    btn.clicked.connect(lambda: callback())
    if small:
        btn.setObjectName("mini")
    return btn


def textcell(grid, row, col, text, muted=False):
    cell = QTableWidgetItem(text)
    if col > 0:
        cell.setTextAlignment(Qt.AlignCenter)
    if muted:
        cell.setForeground(QColor("#afb9c8"))
    cell.setToolTip(text)
    grid.setItem(row, col, cell)
    return cell


def grid_for(labels, widths):
    grid = QTableWidget(0, len(labels))
    grid.setHorizontalHeaderLabels(labels)
    grid.setEditTriggers(QAbstractItemView.NoEditTriggers)
    grid.setSelectionMode(QAbstractItemView.NoSelection)
    grid.setShowGrid(False)
    grid.setAlternatingRowColors(True)
    grid.setFocusPolicy(Qt.NoFocus)
    grid.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
    grid.verticalHeader().hide()
    grid.verticalHeader().setDefaultSectionSize(49)
    head = grid.horizontalHeader()
    head.setHighlightSections(False)
    head.setSectionResizeMode(0, QHeaderView.Stretch)
    for j, width in enumerate(widths, 1):
        head.setSectionResizeMode(j, QHeaderView.Fixed)
        grid.setColumnWidth(j, width)
    return grid


class Value(QSpinBox):
    def wheelEvent(self, event):
        event.ignore()


class Collection(QWidget):
    def __init__(self, weapons, sync, pick):
        super().__init__()
        self.weapons = weapons
        self.fields = {}
        self.entries = []
        self.sync = sync
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 12, 0, 0)
        box.setSpacing(9)
        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText("Buscar arma…" if weapons else "Buscar item…")
        self.search.textChanged.connect(self.filter)
        self.count = QLabel()
        self.count.setObjectName("muted")
        self.fill = action("Maximizar visíveis", self.maximize)
        self.fill.setToolTip(
            "Ajustar apenas as linhas editáveis que a busca mostra. Revise antes de salvar."
        )
        bar.addWidget(self.search, 1)
        bar.addSpacing(8)
        bar.addWidget(self.count)
        bar.addSpacing(8)
        bar.addWidget(self.fill)
        box.addLayout(bar)
        self.grid = grid_for(
            [
                "Arma" if weapons else "Item",
                "Situação",
                "Atual",
                "Reforço" if weapons else "Quantidade",
                "Máximo",
            ],
            [157, 76, 157, 88],
        )
        box.addWidget(self.grid, 1)
        self.hint = QLabel()
        self.hint.setObjectName("muted")
        self.hint.setWordWrap(True)
        self.hint.setTextFormat(Qt.PlainText)
        bottom = QHBoxLayout()
        bottom.addWidget(self.hint, 1)
        bottom.addWidget(action("Pasta do jogo…", pick, True))
        box.addLayout(bottom)

    def set_rows(self, entries, error=""):
        self.grid.setRowCount(0)
        self.fields.clear()
        self.entries = sorted(
            [e for e in entries.values() if e.weapon == self.weapons],
            key=lambda e: (not e.editable, not e.equipped, fold(e.name), e.slot),
        )
        self.search.clear()
        self.grid.setRowCount(len(self.entries))
        self.hint.setText(
            error
            or (
                (
                    "Os encaixes seguem o reforço. Gemas equipadas ficam protegidas."
                    if self.weapons
                    else "Somente itens carregados. O baú e os itens-chave ficam de fora."
                )
                if self.entries
                else "Nenhum registro compatível neste inventário."
            )
        )
        names = [e.name for e in self.entries]
        for i, e in enumerate(self.entries):
            title = (
                e.name if names.count(e.name) == 1 else f"{e.name}  ·  #{e.slot + 1}"
            )
            textcell(self.grid, i, 0, title)
            status = e.reason or (
                "Equipada"
                if e.equipped
                else "Na mochila"
                if self.weapons
                else "Empilhável"
            )
            if self.weapons and e.minimum and not e.reason:
                status = f"Gema • mín. +{e.minimum}"
            textcell(self.grid, i, 1, status, True)
            prefix = "+" if self.weapons else ""
            textcell(self.grid, i, 2, prefix + str(e.value), True)
            textcell(self.grid, i, 4, prefix + str(e.maximum), True)
            if not e.editable:
                textcell(self.grid, i, 3, "Bloqueado", True)
                continue
            holder = QFrame()
            holder.setObjectName("controls")
            h = QHBoxLayout(holder)
            h.setContentsMargins(3, 4, 3, 4)
            h.setSpacing(5)
            field = Value()
            field.setFixedSize(59, 34)
            field.setAlignment(Qt.AlignCenter)
            field.setButtonSymbols(QAbstractSpinBox.NoButtons)
            field.setPrefix(prefix)
            field.setRange(e.minimum, e.maximum)
            field.setValue(e.value)
            field.setAccessibleName(title)
            self.fields[e.slot] = field
            field.valueChanged.connect(
                lambda value, r=i, entry=e: self.changed(r, entry, value)
            )
            h.addStretch()
            for sym, cb, desc in [
                ("−", field.stepDown, "Diminuir"),
                ("+", field.stepUp, "Aumentar"),
            ]:
                btn = action(sym, cb)
                btn.setObjectName("step")
                btn.setFixedSize(31, 33)
                btn.setAutoRepeat(True)
                btn.setAccessibleName(desc + " " + title)
                h.addWidget(btn)
                if sym == "−":
                    h.addWidget(field)
            h.addStretch()
            self.grid.setCellWidget(i, 3, holder)
        self.filter()

    def changed(self, row, entry, value):
        cell = self.grid.item(row, 0)
        if cell:
            cell.setForeground(QColor("#f7ca87" if value != entry.value else "#f4eee4"))
        self.sync()

    def filter(self):
        needle = fold(self.search.text().strip())
        visible = editable = 0
        for i, e in enumerate(self.entries):
            show = needle in fold(e.name)
            self.grid.setRowHidden(i, not show)
            if show:
                visible += 1
                editable += e.editable
        self.count.setText(
            f"{visible} de {len(self.entries)}  •  {editable} editáveis"
            if editable != 1
            else f"{visible} de {len(self.entries)}  •  1 editável"
        )
        self.fill.setEnabled(editable > 0)

    def maximize(self):
        for i, e in enumerate(self.entries):
            if e.editable and not self.grid.isRowHidden(i):
                self.fields[e.slot].setValue(e.maximum)

    def reset(self):
        for e in self.entries:
            if e.editable:
                self.fields[e.slot].setValue(e.value)

    def changes(self):
        return {
            e.slot: self.fields[e.slot].value()
            for e in self.entries
            if e.editable and self.fields[e.slot].value() != e.value
        }


class History(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 12, 0, 0)
        box.setSpacing(10)
        bar = QHBoxLayout()
        self.count = QLabel()
        self.count.setObjectName("muted")
        self.manual = action("Criar backup agora", editor.make_backup)
        bar.addWidget(self.count)
        bar.addStretch()
        bar.addWidget(action("Abrir pasta", editor.open_folder))
        bar.addWidget(self.manual)
        box.addLayout(bar)
        self.grid = grid_for(
            ["Data e hora", "Nível", "Tamanho", "Recuperação"], [104, 140, 162]
        )
        box.addWidget(self.grid, 1)
        self.help = QLabel("A restauração também cria um backup do estado atual.")
        self.help.setObjectName("muted")
        box.addWidget(self.help)

    def refresh(self, paths, enabled):
        from datetime import datetime

        self.manual.setEnabled(enabled)
        self.grid.setRowCount(0)
        self.grid.setRowCount(len(paths))
        self.count.setText(
            ("1 backup" if len(paths) == 1 else f"{len(paths)} backups")
            if paths
            else "Nenhum backup para esta pasta."
        )
        for i, path in enumerate(paths):
            try:
                info = path.stat()
            except OSError:
                continue
            cell = textcell(
                self.grid,
                i,
                0,
                datetime.fromtimestamp(info.st_mtime).strftime(
                    "%d/%m/%Y   •   %H:%M:%S"
                ),
            )
            cell.setToolTip(path.name)
            lv = path.stem.rpartition("_Nv")[2]
            textcell(self.grid, i, 1, lv if lv.isdigit() else "—")
            textcell(self.grid, i, 2, f"{info.st_size / 1024:.0f} KB", True)
            holder = QFrame()
            holder.setObjectName("controls")
            h = QHBoxLayout(holder)
            h.setContentsMargins(15, 6, 15, 6)
            btn = action("Restaurar…", lambda p=path: self.editor.restore(p), True)
            btn.setEnabled(enabled)
            h.addWidget(btn)
            self.grid.setCellWidget(i, 3, holder)
