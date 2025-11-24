"""
Point d'entrée principal de StampDetector NG
"""
import sys
from pathlib import Path

# Ajouter le répertoire parent au path pour les imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

from src.ui.main_window import MainWindow
from src.ui.styles import StyleManager
from src.utils.config import config
from src.utils.logger import logger


def main():
    """Fonction principale"""
    try:
        logger.info("=" * 60)
        logger.info(f"Démarrage de {config.app_name} v{config.version}")
        logger.info("=" * 60)

        # Créer l'application Qt
        app = QApplication(sys.argv)

        # Configurer l'application
        app.setApplicationName(config.app_name)
        app.setApplicationVersion(config.version)
        app.setOrganizationName("StampDetector")

        # Activer le support High-DPI
        QApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )

        # Appliquer le thème
        StyleManager.apply_theme(app)

        # Créer et afficher la fenêtre principale
        window = MainWindow()
        window.show()

        logger.info("Fenêtre principale affichée")

        # Lancer la boucle d'événements
        exit_code = app.exec()

        logger.info(f"Application terminée avec le code : {exit_code}")
        return exit_code

    except Exception as e:
        logger.critical(f"Erreur fatale lors du démarrage : {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
