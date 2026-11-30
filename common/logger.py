# -*- coding: utf-8 -*-
"""日志：控制台 + 文件双输出，失败时能往回查"""
import logging
import os
from logging.handlers import RotatingFileHandler

LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
os.makedirs(LOG_DIR, exist_ok=True)


def get_logger(name: str = "api") -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:                      # 避免重复添加 handler
        return logger

    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s - %(message)s")

    console = logging.StreamHandler()
    console.setFormatter(fmt)
    logger.addHandler(console)

    # 按 5MB 滚动，保留 3 份，日志不会无限涨
    file_handler = RotatingFileHandler(
        os.path.join(LOG_DIR, "api_test.log"),
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(fmt)
    logger.addHandler(file_handler)
    return logger
