"""
utils/logger.py
────────────────
Configures a consistent logger for the entire project.

Import and call setup_logging() once at startup (in main.py).
Every other module then uses:
    import logging
    logger = logging.getLogger(__name__)
"""
import logging
import sys
from pathlib import Path
from datetime import datetime


def setup_logging(log_dir: str = "logs", level: int = logging.INFO) -> None:
    """
    Set up root logger to write to both the console and a daily log file.

    Args:
        log_dir: Directory where .log files are stored.
        level:   Logging level (default INFO).
    """
    Path(log_dir).mkdir(exist_ok=True)

    log_file = Path(log_dir) / f"news_agent_{datetime.now().strftime('%Y%m%d')}.log"

    fmt = logging.Formatter(
        fmt="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
        datefmt="%H:%M:%S",
    )

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(fmt)

    # File handler
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(fmt)

    # Root logger
    root = logging.getLogger()
    root.setLevel(level)
    root.addHandler(console_handler)
    root.addHandler(file_handler)

    logging.info("Logging initialised → %s", log_file)