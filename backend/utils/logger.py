import os
import logging
import sys
from logging.handlers import RotatingFileHandler

# Define log level
LOG_LEVEL = logging.INFO

# Ensure directory for logs exists
os.makedirs("logs", exist_ok=True)

# Define formatter
FORMATTER = logging.Formatter(
    "[%(asctime)s] %(levelname)s [%(name)s:%(lineno)s] - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

def get_logger(module_name: str) -> logging.Logger:
    """
    Creates and returns a configured logger for the specified module.
    """
    logger = logging.getLogger(module_name)
    logger.setLevel(LOG_LEVEL)
    
    # Avoid duplicate handlers if the logger has already been initialized
    if logger.hasHandlers():
        return logger
        
    # Console Handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(FORMATTER)
    logger.addHandler(console_handler)
    
    # Rotating File Handler
    file_handler = RotatingFileHandler(
        os.path.join("logs", "app.log"),
        maxBytes=5 * 1024 * 1024,  # 5 MB
        backupCount=3,
        encoding="utf-8"
    )
    file_handler.setFormatter(FORMATTER)
    logger.addHandler(file_handler)
    
    # Do not propagate to root logger to avoid duplicate prints
    logger.propagate = False
    
    return logger
