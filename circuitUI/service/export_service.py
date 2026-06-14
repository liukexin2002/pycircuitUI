"""
导出服务 — 将电路图导出为图片或矢量格式。

支持 PNG、PDF、SVG 等格式的导出。
"""

from __future__ import annotations
from pathlib import Path
from typing import Optional
from PySide6.QtWidgets import QGraphicsScene
from PySide6.QtCore import QRectF
from PySide6.QtGui import QPainter, QImage
from utils.logger import log


class ExportService:
    """导出服务。

    将电路画布内容导出为各种图像/矢量格式文件。

    Attributes:
        scene: 要导出的图形场景引用
    """

    def __init__(self, scene: QGraphicsScene) -> None:
        """初始化导出服务。

        Args:
            scene: 电路图形场景（CircuitScene）
        """
        self.scene = scene

    def export_png(self, path: str, scale: float = 2.0) -> bool:
        """导出为 PNG 图片。

        Args:
            path: 输出文件路径
            scale: 导出分辨率缩放因子（2.0 表示两倍分辨率）

        Returns:
            导出成功返回 True
        """
        try:
            rect = self.scene.sceneRect()
            width = int(rect.width() * scale)
            height = int(rect.height() * scale)

            image = QImage(width, height, QImage.Format_ARGB32_Premultiplied)
            image.fill(0)  # 透明背景

            painter = QPainter(image)
            painter.scale(scale, scale)
            self.scene.render(painter, rect, rect)
            painter.end()

            image.save(path)
            log.info(f"已导出 PNG: {path} ({width}x{height})")
            return True

        except Exception as e:
            log.error(f"导出 PNG 失败: {e}")
            return False

    def export_svg(self, path: str) -> bool:
        """导出为 SVG 矢量格式。

        Args:
            path: 输出文件路径

        Returns:
            导出成功返回 True
        """
        try:
            from PySide6.QtSvg import QSvgGenerator

            generator = QSvgGenerator()
            generator.setFileName(path)
            size = self.scene.sceneRect().size().toSize()
            if size.width() < 1 or size.height() < 1:
                size = size.expandedTo(800, 600)
            generator.setSize(size)
            generator.setViewBox(self.scene.sceneRect())

            painter = QPainter(generator)
            self.scene.render(painter)
            painter.end()

            log.info(f"已导出 SVG: {path}")
            return True

        except Exception as e:
            log.error(f"导出 SVG 失败: {e}")
            return False

    def export_pdf(self, path: str) -> bool:
        """导出为 PDF 文档。

        Args:
            path: 输出文件路径

        Returns:
            导出成功返回 True
        """
        try:
            from PySide6.QtPdf import QPdfWriter
            from PySide6.QtGui import QPagedPaintDevice

            writer = QPdfWriter(path)
            writer.setPageSize(QPagedPaintDevice.A4)

            painter = QPainter(writer)
            rect = self.scene.sceneRect()
            self.scene.render(painter, rect, rect)
            painter.end()

            log.info(f"已导出 PDF: {path}")
            return True

        except ImportError:
            # fallback: 尝试通过打印机方式导出
            log.warning("QPdfWriter 不可用，尝试备用 PDF 导出方案")
            return False
        except Exception as e:
            log.error(f"导出 PDF 失败: {e}")
            return False
