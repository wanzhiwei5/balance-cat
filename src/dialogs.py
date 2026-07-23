"""弹窗工具 — 带主题适配的 QMessageBox."""

from __future__ import annotations

from PySide6.QtWidgets import QMessageBox, QWidget


def msg_warning(parent: QWidget | None, title: str, text: str):
    """带样式的警告弹窗."""
    mb = QMessageBox(parent)
    mb.setWindowTitle(title)
    mb.setText(text)
    mb.setIcon(QMessageBox.Warning)
    mb.setStyleSheet("""
        QMessageBox {
            background-color: #1E1E1E;
            color: #E0E0E0;
        }
        QMessageBox QLabel {
            color: #E0E0E0;
            font-size: 12px;
        }
        QMessageBox QPushButton {
            background-color: #3B82F6;
            color: white;
            border: none;
            border-radius: 4px;
            padding: 6px 16px;
            min-width: 60px;
            font-size: 12px;
        }
        QMessageBox QPushButton:hover {
            background-color: #2563EB;
        }
    """)
    mb.exec()


def msg_info(parent: QWidget | None, title: str, text: str):
    """带样式的信息弹窗."""
    mb = QMessageBox(parent)
    mb.setWindowTitle(title)
    mb.setText(text)
    mb.setIcon(QMessageBox.Information)
    mb.setStyleSheet("""
        QMessageBox {
            background-color: #1E1E1E;
            color: #E0E0E0;
        }
        QMessageBox QLabel {
            color: #E0E0E0;
            font-size: 12px;
        }
        QMessageBox QPushButton {
            background-color: #3B82F6;
            color: white;
            border: none;
            border-radius: 4px;
            padding: 6px 16px;
            min-width: 60px;
            font-size: 12px;
        }
        QMessageBox QPushButton:hover {
            background-color: #2563EB;
        }
    """)
    mb.exec()


def msg_critical(parent: QWidget | None, title: str, text: str):
    """带样式的错误弹窗."""
    mb = QMessageBox(parent)
    mb.setWindowTitle(title)
    mb.setText(text)
    mb.setIcon(QMessageBox.Critical)
    mb.setStyleSheet("""
        QMessageBox {
            background-color: #1E1E1E;
            color: #E0E0E0;
        }
        QMessageBox QLabel {
            color: #E0E0E0;
            font-size: 12px;
        }
        QMessageBox QPushButton {
            background-color: #DC2626;
            color: white;
            border: none;
            border-radius: 4px;
            padding: 6px 16px;
            min-width: 60px;
            font-size: 12px;
        }
        QMessageBox QPushButton:hover {
            background-color: #B91C1C;
        }
    """)
    mb.exec()


def msg_ask(parent, title, text):
    """带样式的确认弹窗. 返回 True=是, False=否."""
    from PySide6.QtWidgets import QMessageBox
    mb = QMessageBox(parent)
    mb.setWindowTitle(title)
    mb.setText(text)
    mb.setIcon(QMessageBox.Question)
    mb.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
    mb.setDefaultButton(QMessageBox.No)
    mb.setStyleSheet('''
        QMessageBox {
            background-color: #1E1E1E;
            color: #E0E0E0;
        }
        QMessageBox QLabel {
            color: #E0E0E0;
            font-size: 12px;
        }
        QMessageBox QPushButton {
            background-color: #3B82F6;
            color: white;
            border: none;
            border-radius: 4px;
            padding: 6px 16px;
            min-width: 60px;
            font-size: 12px;
        }
        QMessageBox QPushButton:hover {
            background-color: #2563EB;
        }
    ''')
    return mb.exec() == QMessageBox.Yes
