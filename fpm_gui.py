#!/usr/bin/env python3
"""Minimal FPM frontend. SPDX-License-Identifier: MIT"""
import codecs
import os
import re
import shlex
import sys
from PySide6 import QtCore, QtGui, QtWidgets as W


def parse_help(text):
    """Keep the exact option spelling/arity printed by this installed FPM."""
    options = []
    for line in text.splitlines():
        match = re.match(r'^\s+((?:-\S).*?)\s{2,}(\S.*)$', line)
        if match:
            signature, description = match.groups()
            if '--' in signature:
                options.append((signature.strip(), description.strip()))
    types = re.search(r'Loaded package types:\s*\n((?:\s+- [\w-]+\s*\n)+)', text)
    return options, re.findall(r'- ([\w-]+)', types.group(1)) if types else []


def build_argv(executable, source, target, fields, dependencies, rows, extra, inputs):
    args = [executable, '-s', source, '-t', target]
    for flag, value in fields:
        if value:
            args += [flag, value]
    for value in dependencies.splitlines():
        if value.strip():
            args += ['--depends', value.strip()]
    for flag, value, takes_value in rows:
        if not re.fullmatch(r'--?[A-Za-z0-9][A-Za-z0-9_-]*', flag):
            raise ValueError('Each option must be one flag, for example --rpm-compression.')
        args.append(flag)
        if takes_value:
            args.append(value)
    args += shlex.split(extra)
    if inputs:
        args += ['--'] + inputs
    return args


class Window(W.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('FPM GUI')
        self.resize(920, 820)
        self.proc = None
        self.help_proc = None
        self.decoder = codecs.getincrementaldecoder('utf-8')(errors='replace')
        root = W.QWidget(); self.setCentralWidget(root)
        layout = W.QVBoxLayout(root)
        top = W.QHBoxLayout(); layout.addLayout(top)
        top.addWidget(W.QLabel('FPM executable'))
        self.exe = W.QLineEdit('fpm'); top.addWidget(self.exe)
        reload = W.QPushButton('Load CLI help'); reload.clicked.connect(self.load_help); top.addWidget(reload)
        self.status = W.QLabel('Load help to discover the installed FPM options and formats.')
        self.status.setWordWrap(True); layout.addWidget(self.status)
        self.tabs = W.QTabWidget(); layout.addWidget(self.tabs, 3)
        basic = W.QWidget(); form = W.QFormLayout(basic)
        form.setRowWrapPolicy(W.QFormLayout.WrapLongRows)
        form.setFieldGrowthPolicy(W.QFormLayout.AllNonFixedFieldsGrow)
        package_scroll = W.QScrollArea(); package_scroll.setWidgetResizable(True); package_scroll.setWidget(basic)
        self.tabs.addTab(package_scroll, 'Package')
        self.source = W.QComboBox(); self.target = W.QComboBox()
        for combo, default in [(self.source, 'dir'), (self.target, 'pacman')]:
            combo.setEditable(True); combo.addItems(['dir', 'pacman', 'deb', 'rpm', 'tar', 'gem', 'python', 'npm']); combo.setCurrentText(default)
        form.addRow('Source format', self.source); form.addRow('Target format', self.target)
        self.fields = {}
        for flag, title in [('--name','Name'),('--version','Version'),('--iteration','Release / iteration'),('--architecture','Architecture'),('--maintainer','Maintainer'),('--description','Description'),('--license','License'),('--url','URL'),('--chdir','Input base directory'),('--package','Output file / directory')]:
            edit = W.QLineEdit(); self.fields[flag] = edit
            if flag in ('--chdir','--package'):
                row = W.QWidget(); box = W.QHBoxLayout(row); box.setContentsMargins(0,0,0,0); box.addWidget(edit)
                button = W.QPushButton('Browse…'); button.clicked.connect(lambda checked=False, f=flag: self.browse_field(f)); box.addWidget(button); form.addRow(title,row)
            else: form.addRow(title,edit)
        self.deps = W.QPlainTextEdit(); self.deps.setMinimumHeight(self.fontMetrics().lineSpacing() * 3 + 16); self.deps.setMaximumHeight(self.fontMetrics().lineSpacing() * 5 + 16); form.addRow('Dependencies (one per line)',self.deps)
        self.inputs = W.QListWidget(); self.inputs.setMinimumHeight(self.fontMetrics().lineSpacing() * 5 + 16); self.inputs.setSelectionMode(W.QAbstractItemView.ExtendedSelection); form.addRow('Inputs (paths, names or mappings)',self.inputs)
        buttons = W.QWidget(); box = W.QHBoxLayout(buttons)
        for title, callback in [('Add files',self.add_files),('Add directory',self.add_dir),('Add text',self.add_text),('Remove',self.remove_inputs)]:
            b=W.QPushButton(title); b.clicked.connect(callback); box.addWidget(b)
        form.addRow(buttons)
        advanced=W.QWidget(); av=W.QVBoxLayout(advanced)
        options_scroll = W.QScrollArea(); options_scroll.setWidgetResizable(True); options_scroll.setWidget(advanced)
        self.tabs.addTab(options_scroll,'All options')
        av.addWidget(W.QLabel('Select any discovered option, or type a flag. Add a row for each repetition.'))
        self.options=W.QComboBox(); self.options.setEditable(True); self.options.setMinimumContentsLength(28); self.options.setSizeAdjustPolicy(W.QComboBox.AdjustToMinimumContentsLengthWithIcon); av.addWidget(self.options)
        self.option_desc=W.QLabel(); self.option_desc.setWordWrap(True); av.addWidget(self.option_desc)
        self.options.currentIndexChanged.connect(lambda: self.option_desc.setText(self.options.currentData() or ''))
        b=W.QPushButton('Add option'); b.clicked.connect(self.add_option); av.addWidget(b)
        self.table=W.QTableWidget(0,3); self.table.setHorizontalHeaderLabels(['Flag','Value (literal, no quoting)','Takes value']); self.table.horizontalHeader().setSectionResizeMode(0,W.QHeaderView.ResizeToContents); self.table.horizontalHeader().setSectionResizeMode(1,W.QHeaderView.Stretch); self.table.horizontalHeader().setSectionResizeMode(2,W.QHeaderView.ResizeToContents); self.table.verticalHeader().setSectionResizeMode(W.QHeaderView.ResizeToContents); self.table.setMinimumHeight(self.fontMetrics().lineSpacing() * 7 + 24); av.addWidget(self.table)
        b=W.QPushButton('Remove selected option rows'); b.clicked.connect(self.remove_rows); av.addWidget(b)
        av.addWidget(W.QLabel('Extra arguments (POSIX quoting; parsed to argv, never run in a shell)'))
        self.extra=W.QPlainTextEdit(); self.extra.setMinimumHeight(self.fontMetrics().lineSpacing() * 3 + 16); self.extra.setMaximumHeight(self.fontMetrics().lineSpacing() * 5 + 16); av.addWidget(self.extra)
        self.help=W.QPlainTextEdit(); self.help.setReadOnly(True); self.tabs.addTab(self.help,'CLI help')
        layout.addWidget(W.QLabel('Command preview'))
        self.preview=W.QPlainTextEdit(); self.preview.setReadOnly(True); self.preview.setMinimumHeight(self.fontMetrics().lineSpacing() * 3 + 16); self.preview.setMaximumHeight(self.fontMetrics().lineSpacing() * 4 + 16); layout.addWidget(self.preview)
        bar=W.QHBoxLayout(); layout.addLayout(bar)
        self.run=W.QPushButton('Run'); self.cancel=W.QPushButton('Cancel'); self.cancel.setEnabled(False)
        self.run.clicked.connect(self.start); self.cancel.clicked.connect(self.stop); bar.addWidget(self.run); bar.addWidget(self.cancel)
        self.output=W.QPlainTextEdit(); self.output.setReadOnly(True); self.output.document().setMaximumBlockCount(10000); self.output.setMinimumHeight(self.fontMetrics().lineSpacing() * 4 + 16); layout.addWidget(self.output, 1)
        # Let the scroll areas absorb height pressure instead of crushing controls.
        for label in root.findChildren(W.QLabel):
            label.setWordWrap(True)
            label.setSizePolicy(W.QSizePolicy.Preferred, W.QSizePolicy.Minimum)
        for control in root.findChildren(W.QLineEdit) + root.findChildren(W.QComboBox) + root.findChildren(W.QPushButton):
            control.setMinimumHeight(control.sizeHint().height())
        self.timer=QtCore.QTimer(self); self.timer.timeout.connect(self.update_preview); self.timer.start(250)
        QtCore.QTimer.singleShot(0,self.load_help)

    def browse_field(self,flag):
        value = W.QFileDialog.getExistingDirectory(self,'Input base directory') if flag=='--chdir' else W.QFileDialog.getSaveFileName(self,'Output package')[0]
        if value: self.fields[flag].setText(value)
    def add_files(self): self.inputs.addItems(W.QFileDialog.getOpenFileNames(self,'Input files')[0])
    def add_dir(self):
        value=W.QFileDialog.getExistingDirectory(self,'Input directory')
        if value: self.inputs.addItem(value)
    def add_text(self):
        value,ok=W.QInputDialog.getText(self,'Input','Package name, path, or source=destination:')
        if ok and value: self.inputs.addItem(value)
    def remove_inputs(self):
        for item in self.inputs.selectedItems(): self.inputs.takeItem(self.inputs.row(item))
    def add_option(self):
        signature=self.options.currentText(); flags=re.findall(r'--(?:\[no-\])?[\w-]+|-\w',signature)
        flag=flags[-1] if flags else signature
        flag=flag.replace('[no-]','')
        row=self.table.rowCount(); self.table.insertRow(row)
        self.table.setItem(row,0,W.QTableWidgetItem(flag)); self.table.setItem(row,1,W.QTableWidgetItem(''))
        check=W.QTableWidgetItem(); check.setFlags(QtCore.Qt.ItemIsEnabled|QtCore.Qt.ItemIsUserCheckable)
        check.setCheckState(QtCore.Qt.Checked if re.search(r'\s+[A-Z][A-Z_]*',signature) else QtCore.Qt.Unchecked); self.table.setItem(row,2,check)
    def remove_rows(self):
        for row in sorted({i.row() for i in self.table.selectedIndexes()},reverse=True): self.table.removeRow(row)
    def argv(self):
        rows=[(self.table.item(r,0).text(),self.table.item(r,1).text(),self.table.item(r,2).checkState()==QtCore.Qt.Checked) for r in range(self.table.rowCount())]
        return build_argv(self.exe.text(),self.source.currentText(),self.target.currentText(),[(k,v.text()) for k,v in self.fields.items()],self.deps.toPlainText(),rows,self.extra.toPlainText(),[self.inputs.item(i).text() for i in range(self.inputs.count())])
    def update_preview(self):
        try: self.preview.setPlainText(shlex.join(self.argv()))
        except ValueError as e: self.preview.setPlainText(str(e))
    def load_help(self):
        if self.help_proc is not None: return
        self.help_proc=QtCore.QProcess(self); p=self.help_proc; p.setProcessChannelMode(QtCore.QProcess.MergedChannels)
        p.finished.connect(self.help_done); p.errorOccurred.connect(lambda _: self.status.setText('Cannot load FPM: '+p.errorString()))
        p.errorOccurred.connect(lambda _: self.help_failed(p))
        p.start(self.exe.text(),['--help']); QtCore.QTimer.singleShot(15000,lambda: p.kill() if self.help_proc is p and p.state()!=QtCore.QProcess.NotRunning else None)
    def help_failed(self,p):
        if p.error()==QtCore.QProcess.FailedToStart: self.help_proc=None; p.deleteLater()
    def help_done(self,code,status):
        p=self.help_proc
        if p is None: return
        text=bytes(p.readAllStandardOutput()).decode('utf-8','replace'); self.help.setPlainText(text)
        options,types=parse_help(text); self.options.clear()
        for signature,description in options:
            self.options.addItem(signature.replace('[no-]', ''),description)
            if '[no-]' in signature:
                self.options.addItem(signature.replace('[no-]', 'no-'),description)
        for combo in (self.source,self.target):
            old=combo.currentText()
            if types: combo.clear(); combo.addItems(types); combo.setCurrentText(old)
        self.status.setText(f'Help exit {code}: {len(options)} option signatures discovered. All flags also work through editable rows / extra arguments.')
        self.help_proc=None; p.deleteLater()
    def start(self):
        try: args=self.argv()
        except ValueError as e: W.QMessageBox.warning(self,'Invalid arguments',str(e)); return
        if not all(args[:1]+[self.source.currentText(),self.target.currentText()]): return
        self.output.clear(); self.decoder.reset(); self.proc=QtCore.QProcess(self); p=self.proc
        p.setProcessChannelMode(QtCore.QProcess.MergedChannels)
        p.readyReadStandardOutput.connect(self.read_output); p.finished.connect(self.finished)
        p.errorOccurred.connect(self.process_error)
        self.run.setEnabled(False); self.cancel.setEnabled(True); self.tabs.setEnabled(False); self.exe.setEnabled(False)
        self.output.insertPlainText('$ '+shlex.join(args)+'\n'); p.start(args[0],args[1:])
    def read_output(self):
        if self.proc:
            self.output.moveCursor(__import__('PySide6.QtGui',fromlist=['QTextCursor']).QTextCursor.End)
            self.output.insertPlainText(self.decoder.decode(bytes(self.proc.readAllStandardOutput())))
    def process_error(self,error):
        self.output.insertPlainText('\nProcess error: '+self.proc.errorString()+'\n')
        if error==QtCore.QProcess.FailedToStart: self.finished(-1,QtCore.QProcess.CrashExit)
    def finished(self,code,status):
        self.read_output(); self.output.insertPlainText(self.decoder.decode(b'',final=True)+f'\nFinished: exit {code}, {status.name}\n')
        self.run.setEnabled(True); self.cancel.setEnabled(False); self.tabs.setEnabled(True); self.exe.setEnabled(True)
        p=self.proc; self.proc=None
        if p: p.deleteLater()
    def stop(self):
        if self.proc:
            p=self.proc; p.terminate(); QtCore.QTimer.singleShot(3000,lambda: p.kill() if self.proc is p and p.state()!=QtCore.QProcess.NotRunning else None)
    def closeEvent(self,event):
        if self.proc:
            self.stop(); event.ignore(); self.status.setText('Cancelling process; close again after it exits.'); return
        if self.help_proc: self.help_proc.kill(); self.help_proc.waitForFinished(1000)
        event.accept()


def main():
    app=W.QApplication(sys.argv); app.setApplicationName('FPM GUI'); app.setDesktopFileName('fpm-gui'); app.setWindowIcon(QtGui.QIcon.fromTheme('fpm-gui', QtGui.QIcon(os.path.join(os.path.dirname(os.path.realpath(__file__)), 'fpm-gui.svg')))); window=Window(); window.show(); sys.exit(app.exec())

if __name__=='__main__': main()
