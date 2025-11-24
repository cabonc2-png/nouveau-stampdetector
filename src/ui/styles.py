"""
Gestionnaire de styles et thèmes pour l'interface
"""
from pathlib import Path
from typing import Optional
from PySide6.QtWidgets import QApplication
from ..utils.config import config
from ..utils.logger import logger


class StyleManager:
    """Gestionnaire de thèmes visuels"""

    # Chemins vers les fichiers de styles
    STYLES_DIR = Path(__file__).parent.parent.parent / "resources" / "styles"
    LIGHT_THEME_PATH = STYLES_DIR / "light_theme.qss"
    DARK_THEME_PATH = STYLES_DIR / "dark_theme.qss"

    @staticmethod
    def load_stylesheet(theme: str = "light") -> str:
        """
        Charge une feuille de style

        Args:
            theme: "light" ou "dark"

        Returns:
            Contenu du fichier QSS
        """
        try:
            if theme == "dark":
                stylesheet_path = StyleManager.DARK_THEME_PATH
            else:
                stylesheet_path = StyleManager.LIGHT_THEME_PATH

            if not stylesheet_path.exists():
                logger.warning(f"Fichier de style introuvable : {stylesheet_path}")
                return ""

            with open(stylesheet_path, 'r', encoding='utf-8') as f:
                stylesheet = f.read()

            logger.debug(f"Thème '{theme}' chargé")
            return stylesheet

        except Exception as e:
            logger.error(f"Erreur lors du chargement du thème : {e}")
            return ""

    @staticmethod
    def apply_theme(app: QApplication, theme: Optional[str] = None):
        """
        Applique un thème à l'application

        Args:
            app: Instance de QApplication
            theme: "light", "dark", ou None pour utiliser le thème configuré
        """
        if theme is None:
            theme = config.get("theme", "light")

        stylesheet = StyleManager.load_stylesheet(theme)

        if stylesheet:
            app.setStyleSheet(stylesheet)
            logger.info(f"Thème '{theme}' appliqué")

            # Sauvegarder la préférence
            if config.get("theme") != theme:
                config.set("theme", theme)
        else:
            logger.warning("Impossible d'appliquer le thème")

    @staticmethod
    def toggle_theme(app: QApplication):
        """
        Bascule entre thème clair et sombre

        Args:
            app: Instance de QApplication
        """
        current_theme = config.get("theme", "light")
        new_theme = "dark" if current_theme == "light" else "light"

        StyleManager.apply_theme(app, new_theme)
        logger.info(f"Thème basculé : {current_theme} -> {new_theme}")


# Couleurs et constantes de style
class Colors:
    """Constantes de couleurs pour l'interface"""

    # Thème clair
    LIGHT_PRIMARY = "#0078D4"
    LIGHT_BACKGROUND = "#F3F3F3"
    LIGHT_SURFACE = "#FFFFFF"
    LIGHT_TEXT = "#202020"
    LIGHT_TEXT_SECONDARY = "#404040"
    LIGHT_BORDER = "#D0D0D0"
    LIGHT_SUCCESS = "#107C10"
    LIGHT_WARNING = "#F7630C"
    LIGHT_ERROR = "#D13438"

    # Thème sombre
    DARK_PRIMARY = "#0078D4"
    DARK_BACKGROUND = "#202020"
    DARK_SURFACE = "#2A2A2A"
    DARK_TEXT = "#F0F0F0"
    DARK_TEXT_SECONDARY = "#D0D0D0"
    DARK_BORDER = "#404040"
    DARK_SUCCESS = "#6CCB5F"
    DARK_WARNING = "#FCE100"
    DARK_ERROR = "#FF6B6B"

    @staticmethod
    def get_color(name: str, theme: str = "light") -> str:
        """
        Récupère une couleur selon le thème

        Args:
            name: "primary", "background", "success", etc.
            theme: "light" ou "dark"

        Returns:
            Code couleur hexadécimal
        """
        prefix = "DARK_" if theme == "dark" else "LIGHT_"
        attr_name = f"{prefix}{name.upper()}"

        return getattr(Colors, attr_name, "#000000")


# Icônes et ressources
class Icons:
    """Gestionnaire d'icônes (placeholder pour icônes futures)"""

    # Chemins relatifs aux icônes
    ICONS_DIR = Path(__file__).parent.parent.parent / "resources" / "icons"

    @staticmethod
    def get_icon_path(name: str) -> Path:
        """Retourne le chemin vers une icône"""
        return Icons.ICONS_DIR / f"{name}.png"
