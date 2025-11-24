"""
Interface avec les scanners Windows via WIA (Windows Image Acquisition)
"""
from typing import List, Optional, Tuple
import numpy as np
from pathlib import Path
import tempfile

from ..utils.logger import logger


class Scanner:
    """Interface pour les scanners Windows"""

    def __init__(self):
        self._wia = None
        self._available_scanners = []
        self._current_scanner = None
        self._initialize_wia()

    def _initialize_wia(self):
        """Initialise l'interface WIA"""
        try:
            # WIA n'est disponible que sur Windows
            import win32com.client
            self._wia = win32com.client.Dispatch("WIA.DeviceManager")
            logger.info("Interface WIA initialisée")
            self._refresh_scanner_list()
        except ImportError:
            logger.warning("pywin32 n'est pas installé - fonctionnalités scanner désactivées")
        except Exception as e:
            logger.error(f"Impossible d'initialiser WIA : {e}")

    def _refresh_scanner_list(self):
        """Rafraîchit la liste des scanners disponibles"""
        if not self._wia:
            return

        try:
            self._available_scanners = []

            # Énumérer tous les périphériques WIA
            for i in range(1, self._wia.DeviceInfos.Count + 1):
                device_info = self._wia.DeviceInfos.Item(i)

                # Filtrer seulement les scanners (Type = 1)
                if device_info.Type == 1:  # Scanner
                    scanner_info = {
                        'id': device_info.DeviceID,
                        'name': device_info.Properties("Name").Value,
                        'manufacturer': device_info.Properties("Manufacturer").Value,
                        'description': device_info.Properties("Description").Value
                    }
                    self._available_scanners.append(scanner_info)

            logger.info(f"{len(self._available_scanners)} scanner(s) trouvé(s)")

        except Exception as e:
            logger.error(f"Erreur lors de l'énumération des scanners : {e}")

    def get_available_scanners(self) -> List[dict]:
        """
        Retourne la liste des scanners disponibles

        Returns:
            Liste de dictionnaires avec les infos des scanners
        """
        self._refresh_scanner_list()
        return self._available_scanners

    def select_scanner(self, scanner_id: str) -> bool:
        """
        Sélectionne un scanner par son ID

        Args:
            scanner_id: ID du scanner à sélectionner

        Returns:
            True si succès
        """
        if not self._wia:
            logger.error("WIA non initialisé")
            return False

        try:
            # Connecter au périphérique
            import win32com.client
            device = self._wia.DeviceInfos.Item(scanner_id).Connect()
            self._current_scanner = device
            logger.info(f"Scanner sélectionné : {scanner_id}")
            return True

        except Exception as e:
            logger.error(f"Erreur lors de la sélection du scanner : {e}")
            return False

    def scan_image(
        self,
        dpi: int = 600,
        color_mode: str = "color",
        format: str = "PNG"
    ) -> Optional[np.ndarray]:
        """
        Lance un scan et retourne l'image

        Args:
            dpi: Résolution en DPI (150, 300, 600, 1200)
            color_mode: "color", "grayscale", ou "bw"
            format: Format de sortie ("PNG", "JPEG")

        Returns:
            Image scannée (numpy array BGR) ou None si erreur
        """
        if not self._current_scanner:
            logger.error("Aucun scanner sélectionné")
            return None

        try:
            # Obtenir l'item à scanner (généralement le premier)
            item = self._current_scanner.Items(1)

            # Configurer les propriétés du scan
            self._configure_scan_properties(item, dpi, color_mode)

            # Lancer le scan
            logger.info(f"Démarrage du scan ({dpi} DPI, {color_mode})...")
            image_data = item.Transfer(f"{{{format}}}")

            # Sauvegarder temporairement
            temp_file = Path(tempfile.gettempdir()) / f"scan_temp.{format.lower()}"
            image_data.SaveFile(str(temp_file))

            # Charger avec OpenCV
            import cv2
            image = cv2.imread(str(temp_file))

            # Nettoyer
            temp_file.unlink()

            logger.info(f"Scan terminé : {image.shape[1]}x{image.shape[0]} pixels")
            return image

        except Exception as e:
            logger.error(f"Erreur lors du scan : {e}", exc_info=True)
            return None

    def _configure_scan_properties(self, item, dpi: int, color_mode: str):
        """
        Configure les propriétés du scan

        WIA Property IDs:
        - 6146 (0x1802): Horizontal Resolution
        - 6147 (0x1803): Vertical Resolution
        - 6148 (0x1804): Color Mode (1=BW, 2=Grayscale, 4=Color)
        """
        try:
            # Résolution horizontale
            if 6146 in [p.PropertyID for p in item.Properties]:
                item.Properties(6146).Value = dpi

            # Résolution verticale
            if 6147 in [p.PropertyID for p in item.Properties]:
                item.Properties(6147).Value = dpi

            # Mode couleur
            if 6148 in [p.PropertyID for p in item.Properties]:
                color_map = {
                    "bw": 1,
                    "grayscale": 2,
                    "color": 4
                }
                item.Properties(6148).Value = color_map.get(color_mode, 4)

            logger.debug(f"Propriétés de scan configurées : {dpi} DPI, {color_mode}")

        except Exception as e:
            logger.warning(f"Impossible de configurer certaines propriétés : {e}")

    def show_scanner_dialog(self) -> Optional[np.ndarray]:
        """
        Affiche le dialogue natif Windows pour scanner
        Alternative plus simple que la configuration manuelle

        Returns:
            Image scannée ou None
        """
        if not self._wia:
            logger.error("WIA non disponible")
            return None

        try:
            import win32com.client

            # Créer un dialogue de sélection
            common_dialog = win32com.client.Dispatch("WIA.CommonDialog")

            # Afficher le dialogue et scanner
            image_data = common_dialog.ShowAcquireImage()

            # Sauvegarder temporairement
            temp_file = Path(tempfile.gettempdir()) / "scan_dialog_temp.png"
            image_data.SaveFile(str(temp_file))

            # Charger avec OpenCV
            import cv2
            image = cv2.imread(str(temp_file))

            # Nettoyer
            temp_file.unlink()

            logger.info("Scan via dialogue Windows terminé")
            return image

        except Exception as e:
            logger.error(f"Erreur lors du scan via dialogue : {e}")
            return None

    def get_scanner_capabilities(self) -> dict:
        """
        Retourne les capacités du scanner sélectionné
        (résolutions supportées, modes couleur, etc.)
        """
        if not self._current_scanner:
            return {}

        try:
            item = self._current_scanner.Items(1)
            capabilities = {
                "resolutions": [],
                "color_modes": [],
                "max_scan_size": (0, 0)
            }

            # Parcourir les propriétés
            for prop in item.Properties:
                prop_id = prop.PropertyID

                # Résolution horizontale (6146)
                if prop_id == 6146 and hasattr(prop, 'SubTypeValues'):
                    capabilities["resolutions"] = list(prop.SubTypeValues)

                # Mode couleur (6148)
                if prop_id == 6148 and hasattr(prop, 'SubTypeValues'):
                    color_map = {1: "bw", 2: "grayscale", 4: "color"}
                    capabilities["color_modes"] = [
                        color_map.get(val, "unknown") for val in prop.SubTypeValues
                    ]

            return capabilities

        except Exception as e:
            logger.error(f"Erreur lors de la récupération des capacités : {e}")
            return {}


# Classe de fallback pour les systèmes non-Windows
class DummyScanner:
    """Scanner factice pour les systèmes non-Windows (tests, etc.)"""

    def get_available_scanners(self) -> List[dict]:
        logger.warning("Scanners WIA non disponibles sur ce système")
        return []

    def select_scanner(self, scanner_id: str) -> bool:
        return False

    def scan_image(self, dpi: int = 600, color_mode: str = "color", format: str = "PNG") -> Optional[np.ndarray]:
        logger.warning("Fonction de scan non disponible")
        return None

    def show_scanner_dialog(self) -> Optional[np.ndarray]:
        logger.warning("Dialogue scanner non disponible")
        return None

    def get_scanner_capabilities(self) -> dict:
        return {}
