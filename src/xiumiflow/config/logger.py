# -*- coding: utf-8 -*-
"""
XiumiFlow AI - 统一日志模块 (Unified Logger)
=============================================

为整个项目提供统一的日志接口，替代散落各处的 print() 调用。

用法：
    from xiumiflow.config.logger import get_logger
    log = get_logger("generator")
    log.info("蓝图生成完成")
    log.warning("JSON 解析失败，尝试修复")
    log.error("所有模型均失败")
"""

import logging
import os
import sys
from datetime import datetime

from xiumiflow.config.config import LOGS_DIR


# ============================================================
# 日志格式
# ============================================================

# 控制台格式：简洁，带颜色标记
CONSOLE_FORMAT = "[%(name)s] %(message)s"

# 文件格式：详细，带时间戳
FILE_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"

# 日志文件路径
LOG_FILE = os.path.join(LOGS_DIR, f"xiumi_{datetime.now():%Y%m%d}.log")


# ============================================================
# 全局配置（只执行一次）
# ============================================================

_configured = False


def _configure_root_logger():
    """配置根日志器（仅首次调用时执行）"""
    global _configured
    if _configured:
        return
    _configured = True

    root = logging.getLogger("xiumi")
    root.setLevel(logging.DEBUG)

    # 控制台 Handler（INFO 及以上）
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(logging.Formatter(CONSOLE_FORMAT))
    root.addHandler(console_handler)

    # 文件 Handler（DEBUG 及以上）
    try:
        file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(logging.Formatter(FILE_FORMAT))
        root.addHandler(file_handler)
    except (IOError, OSError):
        # 文件写入失败不影响程序运行
        pass


def get_logger(name: str) -> logging.Logger:
    """
    获取指定模块的日志器。

    Args:
        name: 模块名称（如 "generator", "cleanser", "crawler"）

    Returns:
        配置好的 Logger 实例
    """
    _configure_root_logger()
    return logging.getLogger(f"xiumi.{name}")
