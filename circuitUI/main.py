"""
CircuitUI 电路编辑器 — 程序入口。

启动流程：QApplication -> Application(单例) -> MainWindow -> exec()
"""

import sys
import os

# 确保项目根目录在 Python 搜索路径中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from app.application import Application
from ui.main_window import MainWindow


def main() -> None:
    """应用程序入口函数。

    创建 Qt 应用实例、全局 Application 单例、主窗口，
    并进入事件循环。
    """
    # 启用高 DPI 支持（Windows）
    if hasattr(Qt, 'HighDpiScaleFactorRoundingPolicy'):
        QApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )

    # 创建 Qt 应用
    app = QApplication(sys.argv)
    app.setApplicationName("CircuitUI")
    app.setApplicationDisplayName("CircuitUI 电路编辑器")
    app.setApplicationVersion("1.0.0")

    # 设置全局默认字体
    font = QFont("Microsoft YaHei UI", 9)
    app.setFont(font)

    # 初始化全局应用单例
    application = Application.instance()

    # 创建并显示主窗口
    window = MainWindow(app=application)
    window.show()

    # 输出启动信息
    from utils.logger import log
    log.info("CircuitUI 启动完成")

    # 进入事件循环
    exit_code = app.exec()
    log.info(f"CircuitUI 正常退出 (code={exit_code})")
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
