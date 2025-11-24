"""
Dialogue pour scanner une planche de timbres
"""
import numpy as np
from typing import Optional, List

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QComboBox, QGroupBox, QFormLayout,
    QRadioButton, QButtonGroup, QMessageBox, QProgressDialog
)
from PySide6.QtCore import Qt

from ..core.scanner import Scanner, DummyScanner
from ..utils.logger import logger
import platform


class ScanDialog(QDialog):
    """Dialogue de configuration et lancement d'un scan"""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.scanned_image: Optional[np.ndarray] = None

        # Initialiser le scanner
        try:
            if platform.system() == "Windows":
                self.scanner = Scanner()
            else:
                logger.warning("Système non-Windows : utilisation du scanner factice")
                self.scanner = DummyScanner()
        except Exception as e:
            logger.error(f"Impossible d'initialiser le scanner : {e}")
            self.scanner = DummyScanner()

        self.init_ui()
        self.load_scanners()

    def init_ui(self):
        """Initialise l'interface"""
        self.setWindowTitle("Scanner une planche")
        self.setMinimumWidth(500)

        layout = QVBoxLayout(self)

        # Titre
        title = QLabel("Configuration du scan")
        title.setProperty("subheading", True)
        layout.addWidget(title)

        # Sélection du scanner
        scanner_group = QGroupBox("Scanner")
        scanner_layout = QFormLayout(scanner_group)

        self.combo_scanner = QComboBox()
        self.combo_scanner.currentIndexChanged.connect(self.on_scanner_selected)
        scanner_layout.addRow("Périphérique:", self.combo_scanner)

        self.btn_refresh = QPushButton("🔄 Actualiser")
        self.btn_refresh.clicked.connect(self.load_scanners)
        scanner_layout.addRow("", self.btn_refresh)

        layout.addWidget(scanner_group)

        # Paramètres de scan
        params_group = QGroupBox("Paramètres")
        params_layout = QFormLayout(params_group)

        # Résolution
        self.combo_dpi = QComboBox()
        self.combo_dpi.addItems(["150 DPI", "300 DPI", "600 DPI", "1200 DPI"])
        self.combo_dpi.setCurrentText("600 DPI")
        params_layout.addRow("Résolution:", self.combo_dpi)

        # Mode couleur
        color_layout = QHBoxLayout()
        self.btn_group_color = QButtonGroup()

        self.radio_color = QRadioButton("Couleur")
        self.radio_color.setChecked(True)
        self.btn_group_color.addButton(self.radio_color)
        color_layout.addWidget(self.radio_color)

        self.radio_gray = QRadioButton("Niveaux de gris")
        self.btn_group_color.addButton(self.radio_gray)
        color_layout.addWidget(self.radio_gray)

        self.radio_bw = QRadioButton("Noir et blanc")
        self.btn_group_color.addButton(self.radio_bw)
        color_layout.addWidget(self.radio_bw)

        params_layout.addRow("Mode:", color_layout)

        layout.addWidget(params_group)

        # Info
        info_label = QLabel(
            "💡 Conseil : Utilisez 600 DPI en couleur pour un bon équilibre "
            "entre qualité et taille de fichier."
        )
        info_label.setWordWrap(True)
        layout.addWidget(info_label)

        layout.addStretch()

        # Boutons
        btn_layout = QHBoxLayout()

        btn_native_dialog = QPushButton("Scanner (dialogue Windows)")
        btn_native_dialog.clicked.connect(self.scan_with_native_dialog)
        btn_layout.addWidget(btn_native_dialog)

        btn_layout.addStretch()

        btn_cancel = QPushButton("Annuler")
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(btn_cancel)

        self.btn_scan = QPushButton("Scanner")
        self.btn_scan.setProperty("primary", True)
        self.btn_scan.clicked.connect(self.start_scan)
        self.btn_scan.setEnabled(False)
        btn_layout.addWidget(self.btn_scan)

        layout.addLayout(btn_layout)

    def load_scanners(self):
        """Charge la liste des scanners disponibles"""
        self.combo_scanner.clear()

        try:
            scanners = self.scanner.get_available_scanners()

            if not scanners:
                self.combo_scanner.addItem("Aucun scanner trouvé")
                self.btn_scan.setEnabled(False)
                return

            for scanner_info in scanners:
                name = scanner_info.get('name', 'Scanner inconnu')
                scanner_id = scanner_info.get('id', '')
                self.combo_scanner.addItem(name, scanner_id)

            self.btn_scan.setEnabled(True)

        except Exception as e:
            logger.error(f"Erreur lors du chargement des scanners : {e}")
            self.combo_scanner.addItem("Erreur de détection")
            self.btn_scan.setEnabled(False)

    def on_scanner_selected(self, index: int):
        """Appelé quand un scanner est sélectionné"""
        if index >= 0:
            scanner_id = self.combo_scanner.itemData(index)
            if scanner_id:
                try:
                    self.scanner.select_scanner(scanner_id)
                    logger.info(f"Scanner sélectionné : {scanner_id}")
                except Exception as e:
                    logger.error(f"Impossible de sélectionner le scanner : {e}")

    def get_scan_parameters(self) -> dict:
        """Retourne les paramètres de scan configurés"""
        # Extraire le DPI
        dpi_text = self.combo_scanner.currentText()
        dpi = int(dpi_text.split()[0])

        # Mode couleur
        if self.radio_color.isChecked():
            color_mode = "color"
        elif self.radio_gray.isChecked():
            color_mode = "grayscale"
        else:
            color_mode = "bw"

        return {
            "dpi": dpi,
            "color_mode": color_mode
        }

    def start_scan(self):
        """Lance le scan avec les paramètres configurés"""
        params = self.get_scan_parameters()

        progress = QProgressDialog("Scan en cours...", None, 0, 0, self)
        progress.setWindowModality(Qt.WindowModal)
        progress.show()

        try:
            logger.info(f"Démarrage du scan avec paramètres : {params}")

            image = self.scanner.scan_image(
                dpi=params["dpi"],
                color_mode=params["color_mode"],
                format="PNG"
            )

            progress.close()

            if image is not None:
                self.scanned_image = image
                logger.info("Scan terminé avec succès")
                self.accept()
            else:
                raise Exception("Le scan a retourné une image vide")

        except Exception as e:
            progress.close()
            logger.error(f"Erreur lors du scan : {e}", exc_info=True)
            QMessageBox.critical(
                self,
                "Erreur de scan",
                f"Impossible de scanner l'image :\n{e}"
            )

    def scan_with_native_dialog(self):
        """Utilise le dialogue natif Windows pour scanner"""
        progress = QProgressDialog("Scan en cours...", None, 0, 0, self)
        progress.setWindowModality(Qt.WindowModal)
        progress.show()

        try:
            logger.info("Scan via dialogue natif Windows")

            image = self.scanner.show_scanner_dialog()

            progress.close()

            if image is not None:
                self.scanned_image = image
                logger.info("Scan terminé avec succès")
                self.accept()
            else:
                raise Exception("Le scan a été annulé ou a échoué")

        except Exception as e:
            progress.close()
            logger.error(f"Erreur lors du scan natif : {e}")
            QMessageBox.critical(
                self,
                "Erreur de scan",
                f"Impossible de scanner l'image :\n{e}"
            )

    def get_scanned_image(self) -> Optional[np.ndarray]:
        """Retourne l'image scannée"""
        return self.scanned_image
