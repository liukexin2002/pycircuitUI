"""
日志配置 — 统一应用内日志输出格式和级别。

基于 Python logging 模块，提供控制台和文件双通道输出。
"""

import logging
import sys
from typing import Optional


def setup_logger(
    name: str = "CircuitUI",
    level: int = logging.DEBUG,
    log_file: Optional[str] = None,
) -> logging.Logger:
    """配置并返回应用日志记录器。

    Args:
        name: 日志记录器名称
        level: 日志级别（logging.DEBUG / INFO 等）
        log_file: 可选的日志文件路径，为 None 则仅输出到控制台

    Returns:
        配置好的 Logger 实例
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)

    # 避免重复添加 handler
    if logger.handlers:
        return logger

    # 控制台输出
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    fmt = logging.Formatter(
        "[%(asctime)s] %(levelname)-8s %(name)s — %(message)s",
        datefmt="%H:%M:%S",
    )
    console_handler.setFormatter(fmt)
    logger.addHandler(console_handler)

    # 文件输出（可选）
    if log_file:
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(level)
        file_handler.setFormatter(fmt)
        logger.addHandler(file_handler)

    return logger


# 模块级默认日志实例
log = setup_logger()
