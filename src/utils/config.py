"""
Configuration Manager for StampDetector NG
Gère la configuration globale de l'application
"""
import json
import os
from pathlib import Path
from typing import Any, Dict


class Config:
    """Gestionnaire de configuration singleton"""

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
        self.app_name = "StampDetector NG"
        self.version = "1.0.0"

        # Chemins de base
        self.app_dir = Path.home() / ".stampdetector"
        self.config_file = self.app_dir / "config.json"
        self.log_file = self.app_dir / "stampdetector.log"
        self.db_file = self.app_dir / "stampdetector.db"

        # Créer le dossier de l'application s'il n'existe pas
        self.app_dir.mkdir(parents=True, exist_ok=True)

        # Configuration par défaut
        self.defaults = {
            "theme": "light",  # light ou dark
            "language": "fr",
            "default_output_dir": str(Path.home() / "Documents" / "StampDetector_Output"),
            "default_dpi": 600,
            "auto_rotation": True,
            "margin_mm": 1,
            "max_file_size_mb": 10,
            "compression_quality": 95,
            "enable_ocr": True,
            "ocr_confidence_threshold": 0.7,
            "ocr_engine": "easyocr",  # easyocr, tesseract, google, azure
            "recent_files": [],
            "window_geometry": None,
            "shortcuts": {
                "scan": "Ctrl+S",
                "open": "Ctrl+O",
                "detect": "Space",
                "validate": "Return",
                "undo": "Ctrl+Z",
                "profiles": "Ctrl+P"
            }
        }

        # Charger ou créer la configuration
        self.settings = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        """Charge la configuration depuis le fichier JSON"""
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    loaded = json.load(f)
                    # Fusionner avec les defaults pour les nouvelles clés
                    return {**self.defaults, **loaded}
            except Exception as e:
                print(f"Erreur lors du chargement de la config : {e}")
                return self.defaults.copy()
        else:
            # Créer le fichier de config avec les valeurs par défaut
            self.save_config(self.defaults)
            return self.defaults.copy()

    def save_config(self, settings: Dict[str, Any] = None):
        """Sauvegarde la configuration dans le fichier JSON"""
        if settings is not None:
            self.settings = settings

        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.settings, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Erreur lors de la sauvegarde de la config : {e}")

    def get(self, key: str, default=None) -> Any:
        """Récupère une valeur de configuration"""
        return self.settings.get(key, default)

    def set(self, key: str, value: Any):
        """Définit une valeur de configuration et sauvegarde"""
        self.settings[key] = value
        self.save_config()

    def reset_to_defaults(self):
        """Réinitialise la configuration aux valeurs par défaut"""
        self.settings = self.defaults.copy()
        self.save_config()


# Instance globale
config = Config()
