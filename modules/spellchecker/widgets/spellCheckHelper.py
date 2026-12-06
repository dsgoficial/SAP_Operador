import logging

from qgis.PyQt import QtCore, QtGui, QtWidgets

from SAP_Operador.modules.spellchecker.factories.spellCheckerSingleton import SpellCheckerSingleton

logger = logging.getLogger('SAP_Operador.spellchecker')

PROPERTY_NAME = 'sapSpellCheckHelper'
DEBOUNCE_MS = 400
ERROR_COLOR = '#d9534f'


class SpellCheckHelper(QtCore.QObject):
    """Marca palavras fora do dicionário num widget de texto e oferece sugestões
    no menu de contexto (botão direito sobre a palavra).

    QTextEdit/QPlainTextEdit recebem sublinhado ondulado; QLineEdit, que não
    permite formatar trechos, recebe borda vermelha e dica com as palavras.
    """

    SUPPORTED = (QtWidgets.QLineEdit, QtWidgets.QTextEdit, QtWidgets.QPlainTextEdit)

    # Referência forte aos helpers. Sem ela o Python coleta o objeto (o Qt só guarda o
    # lado C++) e o filtro de eventos e os slots deixam de funcionar: o campo continua
    # pintado, mas o botão direito volta ao menu padrão.
    _instances = set()

    @staticmethod
    def attach(widget):
        """Anexa o corretor ao widget (uma única vez). Retorna o helper ou None."""
        if not isinstance(widget, SpellCheckHelper.SUPPORTED):
            return None
        if widget.property(PROPERTY_NAME):
            return None
        helper = SpellCheckHelper(widget)
        widget.setProperty(PROPERTY_NAME, True)
        SpellCheckHelper._instances.add(helper)
        widget.destroyed.connect(lambda *_: SpellCheckHelper._instances.discard(helper))
        return helper

    def __init__(self, widget):
        super(SpellCheckHelper, self).__init__(widget)
        self.widget = widget
        self.misspellings = []
        self.baseStyleSheet = widget.styleSheet()
        self.baseToolTip = widget.toolTip()
        self.timer = QtCore.QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(DEBOUNCE_MS)
        self.timer.timeout.connect(self.recheck)
        widget.textChanged.connect(self.timer.start)
        widget.installEventFilter(self)
        self.swallowRelease = False
        self.recheck()

    def isLineEdit(self):
        return isinstance(self.widget, QtWidgets.QLineEdit)

    def getText(self):
        if self.isLineEdit():
            return self.widget.text()
        return self.widget.toPlainText()

    def recheck(self):
        checker = SpellCheckerSingleton.getInstance()
        if checker is None:
            return
        try:
            self.misspellings = checker.findMisspellings(self.getText())
            self.paint()
        except RuntimeError:
            # widget já destruído junto com o formulário
            return
        except Exception:
            logger.exception('Falha ao verificar a ortografia do campo')

    def paint(self):
        words = [word for _, _, word in self.misspellings]
        if self.isLineEdit():
            self.paintLineEdit(words)
        else:
            self.paintTextEdit()
            self.widget.setToolTip(self.getToolTip(words))

    def getToolTip(self, words):
        if not words:
            return self.baseToolTip
        tip = 'Palavras fora do dicionário: {}. Botão direito sobre a palavra para ver sugestões.'.format(
            ', '.join(words)
        )
        return '{}\n{}'.format(self.baseToolTip, tip) if self.baseToolTip else tip

    def paintLineEdit(self, words):
        if words:
            self.widget.setStyleSheet(
                '{}\nQLineEdit {{ border: 1px solid {}; }}'.format(self.baseStyleSheet, ERROR_COLOR)
            )
        else:
            self.widget.setStyleSheet(self.baseStyleSheet)
        self.widget.setToolTip(self.getToolTip(words))

    def paintTextEdit(self):
        selections = []
        for start, end, _ in self.misspellings:
            cursor = QtGui.QTextCursor(self.widget.document())
            cursor.setPosition(start)
            cursor.setPosition(end, QtGui.QTextCursor.MoveMode.KeepAnchor)
            selection = QtWidgets.QTextEdit.ExtraSelection()
            selection.cursor = cursor
            textFormat = QtGui.QTextCharFormat()
            textFormat.setUnderlineStyle(QtGui.QTextCharFormat.UnderlineStyle.SpellCheckUnderline)
            textFormat.setUnderlineColor(QtGui.QColor(ERROR_COLOR))
            selection.format = textFormat
            selections.append(selection)
        self.widget.setExtraSelections(selections)

    def eventFilter(self, obj, event):
        """Abre o menu com sugestões no botão direito.

        No formulário de atributos do QGIS o campo não recebe o evento de menu de
        contexto antes de abrir o menu padrão (só o clique do mouse), então o botão
        direito é tratado direto no clique; o evento de menu de contexto, usado pela
        tecla de menu, também é tratado.
        """
        eventType = event.type()
        try:
            if eventType == QtCore.QEvent.Type.ContextMenu:
                self.showContextMenu(event.pos(), event.globalPos())
                return True
            if self.isRightButton(event):
                if eventType == QtCore.QEvent.Type.MouseButtonPress:
                    self.swallowRelease = True
                    self.showContextMenu(event.position().toPoint(), event.globalPosition().toPoint())
                    return True
                if eventType == QtCore.QEvent.Type.MouseButtonRelease and self.swallowRelease:
                    self.swallowRelease = False
                    return True
        except Exception:
            logger.exception('Falha ao montar o menu de sugestões')
        return False

    def isRightButton(self, event):
        return (
            event.type() in (QtCore.QEvent.Type.MouseButtonPress, QtCore.QEvent.Type.MouseButtonRelease)
            and event.button() == QtCore.Qt.MouseButton.RightButton
        )

    def getPositionAt(self, point):
        if self.isLineEdit():
            return self.widget.cursorPositionAt(point)
        return self.widget.cursorForPosition(point).position()

    def findMisspellingAt(self, position):
        for start, end, word in self.misspellings:
            if start <= position <= end:
                return start, end, word
        return None

    def showContextMenu(self, position, globalPosition):
        menu = self.widget.createStandardContextMenu()
        checker = SpellCheckerSingleton.getInstance()
        if self.misspellings and checker is not None:
            first = menu.actions()[0] if menu.actions() else None
            found = self.findMisspellingAt(self.getPositionAt(position))
            if found is not None:
                self.addSuggestions(menu, first, checker, found)
            else:
                # clique fora de uma palavra incorreta: oferece todas, em submenus
                for item in self.misspellings:
                    self.addSuggestionsSubmenu(menu, first, checker, item)
            menu.insertSeparator(first)
        menu.exec(globalPosition)
        menu.deleteLater()

    def addSuggestions(self, menu, before, checker, item):
        """Insere, no topo do menu, as sugestões da palavra clicada."""
        start, end, word = item
        header = QtGui.QAction('"{}" fora do dicionário'.format(word), menu)
        header.setEnabled(False)
        menu.insertAction(before, header)
        suggestions = checker.suggest(word)
        if not suggestions:
            empty = QtGui.QAction('(sem sugestões)', menu)
            empty.setEnabled(False)
            menu.insertAction(before, empty)
        for suggestion in suggestions:
            action = QtGui.QAction(suggestion, menu)
            action.triggered.connect(
                lambda checked=False, s=start, e=end, t=suggestion: self.replace(s, e, t)
            )
            menu.insertAction(before, action)

    def addSuggestionsSubmenu(self, menu, before, checker, item):
        start, end, word = item
        submenu = QtWidgets.QMenu('Sugestões para "{}"'.format(word), menu)
        suggestions = checker.suggest(word)
        if not suggestions:
            submenu.addAction('(sem sugestões)').setEnabled(False)
        for suggestion in suggestions:
            action = submenu.addAction(suggestion)
            action.triggered.connect(
                lambda checked=False, s=start, e=end, t=suggestion: self.replace(s, e, t)
            )
        menu.insertMenu(before, submenu)

    def replace(self, start, end, text):
        if self.isLineEdit():
            self.widget.setSelection(start, end - start)
            self.widget.insert(text)
        else:
            cursor = self.widget.textCursor()
            cursor.setPosition(start)
            cursor.setPosition(end, QtGui.QTextCursor.MoveMode.KeepAnchor)
            cursor.insertText(text)
            self.widget.setTextCursor(cursor)
        self.recheck()
