"""
Logger pour StampDetector NG
Gère les logs de l'application avec rotation et niveaux
"""
import logging
import sys
from pathlib import Path
from logging.handlers import RotatingFileHandler
from .config import config


class Logger:
    """Gestionnaire de logs centralisé"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self._initialized = True
        self.logger = logging.getLogger("StampDetector")
        self.logger.setLevel(logging.DEBUG)

        # Format des logs
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )

        # Handler pour fichier (avec rotation)
        try:
            file_handler = RotatingFileHandler(
                config.log_file,
                maxBytes=5 * 1024 * 1024,  # 5 MB
                backupCount=3,
                encoding='utf-8'
            )
            file_handler.setLevel(logging.DEBUG)
            file_handler.setFormatter(formatter)
            self.logger.addHandler(file_handler)
        except Exception as e:
            print(f"Impossible de créer le fichier de log : {e}")

        # Handler pour console (seulement WARNING et plus)
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.WARNING)
        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)

    def get_logger(self) -> logging.Logger:
        """Retourne l'instance du logger"""
        return self.logger

    def debug(self, message: str):
        """Log de niveau DEBUG"""
        self.logger.debug(message)

    def info(self, message: str):
        """Log de niveau INFO"""
        self.logger.info(message)

    def warning(self, message: str):
        """Log de niveau WARNING"""
        self.logger.warning(message)

    def error(self, message: str, exc_info=False):
        """Log de niveau ERROR"""
        self.logger.error(message, exc_info=exc_info)

    def critical(self, message: str, exc_info=False):
        """Log de niveau CRITICAL"""
        self.logger.critical(message, exc_info=exc_info)


# Instance globale
logger = Logger()
