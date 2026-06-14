"""
关于对话框 — 显示应用版本、许可证和作者信息。
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont


class AboutDialog(QDialog):
    """关于对话框。

    展示 CircuitUI 电路编辑器的版本信息、功能简介和许可证声明。

    Attributes:
        _app_name: 应用名称
        _version: 应用版本号
    """

    APP_NAME = "CircuitUI"
    VERSION = "1.0.0"
    DESCRIPTION = (
        "A production-grade circuit schematic editor built with PySide6/Qt6.\n\n"
        "Key Features:\n"
        "  • Layered architecture with clear separation of concerns\n"
        "  • Undo/Redo command pattern support\n"
        "  • Event-driven decoupling for easy extensibility\n"
        "  • Export to PNG / SVG / PDF formats\n"
        "  • DRC design rule checking\n"
        "  • JSON-based project file storage"
    )
    COPYRIGHT = "© 2024-2025 CircuitUI Team"
    LICENSE = "LGPL v3.0"

    def __init__(self, parent=None) -> None:
        """初始化关于对话框。

        Args:
            parent: 父窗口
        """
        super().__init__(parent)
        self.setWindowTitle("About CircuitUI")
        self.setFixedSize(420, 380)
        self.setWindowFlags(
            self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint
        )

        self._setup_ui()

    def _setup_ui(self) -> None:
        """构建对话框界面。"""
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(24, 20, 24, 16)

        # 应用名称（大标题）
        title_label = QLabel(self.APP_NAME)
        title_font = QFont("Segoe UI", 22, QFont.Weight.Bold)
        title_label.setFont(title_font)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("color: #89b4fa;")
        layout.addWidget(title_label)

        # 版本号
        version_label = QLabel(f"版本 {self.VERSION}")
        version_font = QFont("Consolas", 10)
        version_label.setFont(version_font)
        version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        version_label.setStyleSheet("color: #6c7086;")
        layout.addWidget(version_label)

        # 分隔线
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: #313244;")
        layout.addWidget(line)

        # 功能描述
        desc_label = QLabel(self.DESCRIPTION)
        desc_font = QFont("Microsoft YaHei UI", 9)
        desc_label.setFont(desc_font)
        desc_label.setStyleSheet("color: #cdd6f4; background: transparent;")
        desc_label.setWordWrap(True)
        desc_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(desc_label)

        layout.addStretch()

        # 版权与许可证
        copyright_label = QLabel(self.COPYRIGHT)
        copyright_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        copyright_label.setStyleSheet("color: #6c7086; font-size: 11px;")

        license_label = QLabel(f"License: {self.LICENSE}")
        license_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        license_label.setStyleSheet("color: #a6e3a1; font-size: 11px;")

        layout.addWidget(copyright_label)
        layout.addWidget(license_label)

        # 关闭按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        close_btn = QPushButton("OK")
        close_btn.setFixedWidth(100)
        close_btn.clicked.connect(self.accept)
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #89b4fa;
                color: #1e1e2e;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: bold;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #b4d0fb;
            }
            QPushButton:pressed {
                background-color: #74a8ed;
            }
        """)
        btn_layout.addWidget(close_btn)
        btn_layout.addStretch()

        layout.addLayout(btn_layout)
