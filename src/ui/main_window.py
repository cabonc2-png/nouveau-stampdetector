"""
Fenêtre principale de StampDetector NG
"""
import cv2
import numpy as np
from pathlib import Path
from typing import List, Optional
from datetime import datetime
import uuid

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QFileDialog, QMessageBox,
    QProgressDialog, QStatusBar, QMenuBar, QMenu,
    QToolBar, QSplitter
)
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QAction, QKeySequence

from .preview_widget import PreviewWidget
from .scan_dialog import ScanDialog
from .profile_dialog import ProfileDialog
from .history_dialog import HistoryDialog
from .styles import StyleManager

from ..core.detector import StampDetector
from ..core.image_processor import ImageProcessor
from ..core.ocr_engine import OCREngine
from ..core.metadata_manager import MetadataManager
from ..models.stamp import Stamp
from ..models.session import ScanSession
from ..models.profile import ScanProfile, DEFAULT_PROFILES
from ..database.db_manager import DatabaseManager
from ..utils.config import config
from ..utils.logger import logger
from ..utils.validators import validate_output_dir


class ProcessingThread(QThread):
    """Thread pour le traitement en arrière-plan"""

    progress = Signal(int, str)  # (pourcentage, message)
    finished = Signal(bool, str)  # (succès, message)

    def __init__(self, task, *args, **kwargs):
        super().__init__()
        self.task = task
        self.args = args
        self.kwargs = kwargs

    def run(self):
        try:
            self.task(*self.args, **self.kwargs)
            self.finished.emit(True, "Traitement terminé avec succès")
        except Exception as e:
            logger.error(f"Erreur dans le thread de traitement : {e}", exc_info=True)
            self.finished.emit(False, str(e))


class MainWindow(QMainWindow):
    """Fenêtre principale de l'application"""

    def __init__(self):
        super().__init__()

        # Données
        self.current_image: Optional[np.ndarray] = None
        self.current_stamps: List[Stamp] = []
        self.current_session: Optional[ScanSession] = None
        self.current_profile: ScanProfile = DEFAULT_PROFILES["standard"]

        # Modules
        self.detector = StampDetector()
        self.image_processor = ImageProcessor()
        self.ocr_engine: Optional[OCREngine] = None
        self.metadata_manager = MetadataManager()
        self.db_manager = DatabaseManager()

        # Threads
        self.processing_thread: Optional[QThread] = None

        self.init_ui()
        self.setup_connections()
        self.apply_theme()

        logger.info("Fenêtre principale initialisée")

    def init_ui(self):
        """Initialise l'interface utilisateur"""
        self.setWindowTitle(f"{config.app_name} v{config.version}")
        self.setMinimumSize(1200, 800)

        # Restaurer la géométrie de fenêtre
        geometry = config.get("window_geometry")
        if geometry:
            self.restoreGeometry(geometry)

        # Menu bar
        self.create_menu_bar()

        # Toolbar
        self.create_toolbar()

        # Widget central
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # Titre et description
        title = QLabel("StampDetector NG")
        title.setProperty("heading", True)
        layout.addWidget(title)

        description = QLabel(
            "Scanner et extraire automatiquement vos timbres avec reconnaissance des étiquettes de catalogage"
        )
        layout.addWidget(description)

        # Zone d'importation ou aperçu
        self.main_stack = QSplitter(Qt.Vertical)

        # Widget de démarrage (dropzone)
        self.start_widget = self.create_start_widget()
        self.main_stack.addWidget(self.start_widget)

        # Widget d'aperçu (masqué au départ)
        self.preview_widget = PreviewWidget()
        self.preview_widget.setVisible(False)
        self.main_stack.addWidget(self.preview_widget)

        layout.addWidget(self.main_stack, stretch=1)

        # Barre de statut
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Prêt")

    def create_start_widget(self) -> QWidget:
        """Crée le widget de démarrage (avant chargement d'image)"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setAlignment(Qt.AlignCenter)

        # Zone de glisser-déposer
        dropzone = QLabel(
            "📁 Glissez-déposez une image ici\n\n"
            "ou utilisez les boutons ci-dessous"
        )
        dropzone.setProperty("dropzone", True)
        dropzone.setAlignment(Qt.AlignCenter)
        dropzone.setAcceptDrops(True)
        dropzone.setMinimumHeight(300)

        # Connecter les events de drag&drop
        dropzone.dragEnterEvent = self.drag_enter_event
        dropzone.dropEvent = self.drop_event

        layout.addWidget(dropzone)

        # Boutons d'action
        btn_layout = QHBoxLayout()

        btn_scan = QPushButton("📷 Scanner une planche")
        btn_scan.clicked.connect(self.show_scan_dialog)
        btn_layout.addWidget(btn_scan)

        btn_open = QPushButton("📂 Ouvrir une image")
        btn_open.clicked.connect(self.open_image)
        btn_layout.addWidget(btn_open)

        btn_history = QPushButton("📜 Historique")
        btn_history.clicked.connect(self.show_history)
        btn_layout.addWidget(btn_history)

        layout.addLayout(btn_layout)

        return widget

    def create_menu_bar(self):
        """Crée la barre de menu"""
        menubar = self.menuBar()

        # Menu Fichier
        file_menu = menubar.addMenu("&Fichier")

        action_scan = QAction("Scanner...", self)
        action_scan.setShortcut(QKeySequence("Ctrl+S"))
        action_scan.triggered.connect(self.show_scan_dialog)
        file_menu.addAction(action_scan)

        action_open = QAction("Ouvrir une image...", self)
        action_open.setShortcut(QKeySequence("Ctrl+O"))
        action_open.triggered.connect(self.open_image)
        file_menu.addAction(action_open)

        file_menu.addSeparator()

        action_quit = QAction("Quitter", self)
        action_quit.setShortcut(QKeySequence("Ctrl+Q"))
        action_quit.triggered.connect(self.close)
        file_menu.addAction(action_quit)

        # Menu Édition
        edit_menu = menubar.addMenu("&Édition")

        action_detect = QAction("Détecter les timbres", self)
        action_detect.setShortcut(QKeySequence("Space"))
        action_detect.triggered.connect(self.detect_stamps)
        edit_menu.addAction(action_detect)

        action_validate = QAction("Valider et découper", self)
        action_validate.setShortcut(QKeySequence("Return"))
        action_validate.triggered.connect(self.validate_and_cut)
        edit_menu.addAction(action_validate)

        # Menu Outils
        tools_menu = menubar.addMenu("&Outils")

        action_profiles = QAction("Profils de scan...", self)
        action_profiles.setShortcut(QKeySequence("Ctrl+P"))
        action_profiles.triggered.connect(self.show_profile_dialog)
        tools_menu.addAction(action_profiles)

        action_history = QAction("Historique...", self)
        action_history.setShortcut(QKeySequence("Ctrl+H"))
        action_history.triggered.connect(self.show_history)
        tools_menu.addAction(action_history)

        tools_menu.addSeparator()

        action_settings = QAction("Paramètres...", self)
        action_settings.triggered.connect(self.show_settings)
        tools_menu.addAction(action_settings)

        tools_menu.addSeparator()

        action_ebay = QAction("Publication eBay...", self)
        action_ebay.setShortcut(QKeySequence("Ctrl+E"))
        action_ebay.triggered.connect(self.show_ebay_dialog)
        tools_menu.addAction(action_ebay)

        # Menu Affichage
        view_menu = menubar.addMenu("&Affichage")

        action_toggle_theme = QAction("Basculer thème clair/sombre", self)
        action_toggle_theme.setShortcut(QKeySequence("Ctrl+T"))
        action_toggle_theme.triggered.connect(self.toggle_theme)
        view_menu.addAction(action_toggle_theme)

        # Menu Aide
        help_menu = menubar.addMenu("&Aide")

        action_about = QAction("À propos", self)
        action_about.triggered.connect(self.show_about)
        help_menu.addAction(action_about)

    def create_toolbar(self):
        """Crée la barre d'outils"""
        toolbar = QToolBar()
        self.addToolBar(toolbar)

        # Boutons principaux
        toolbar.addAction("📷 Scanner", self.show_scan_dialog)
        toolbar.addAction("📂 Ouvrir", self.open_image)
        toolbar.addSeparator()
        toolbar.addAction("🔍 Détecter", self.detect_stamps)
        toolbar.addAction("✂️ Découper", self.validate_and_cut)
        toolbar.addSeparator()
        toolbar.addAction("⚙️ Profils", self.show_profile_dialog)
        toolbar.addAction("🛒 eBay", self.show_ebay_dialog)

    def setup_connections(self):
        """Configure les connexions de signaux"""
        self.preview_widget.btn_validate.clicked.connect(self.validate_and_cut)

    def drag_enter_event(self, event):
        """Gère l'entrée d'un drag"""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def drop_event(self, event):
        """Gère le drop d'un fichier"""
        urls = event.mimeData().urls()
        if urls:
            file_path = urls[0].toLocalFile()
            self.load_image(file_path)

    def open_image(self):
        """Ouvre un dialogue pour sélectionner une image"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Ouvrir une image",
            str(Path.home()),
            "Images (*.png *.jpg *.jpeg *.tif *.tiff *.bmp)"
        )

        if file_path:
            self.load_image(file_path)

    def load_image(self, file_path: str):
        """Charge une image et initialise une session"""
        try:
            logger.info(f"Chargement de l'image : {file_path}")

            # Charger avec OpenCV
            image = cv2.imread(file_path)

            if image is None:
                raise ValueError("Impossible de charger l'image")

            self.current_image = image

            # Créer une nouvelle session
            self.current_session = ScanSession(
                id=str(uuid.uuid4()),
                source_image_path=file_path,
                profile=self.current_profile,
                output_directory=config.get("default_output_dir")
            )

            # Basculer vers l'aperçu
            self.start_widget.setVisible(False)
            self.preview_widget.setVisible(True)

            # Détecter automatiquement
            self.detect_stamps()

            self.status_bar.showMessage(f"Image chargée : {Path(file_path).name}")

        except Exception as e:
            logger.error(f"Erreur lors du chargement de l'image : {e}", exc_info=True)
            QMessageBox.critical(
                self,
                "Erreur",
                f"Impossible de charger l'image :\n{e}"
            )

    def detect_stamps(self):
        """Lance la détection des timbres"""
        if self.current_image is None:
            QMessageBox.warning(self, "Attention", "Aucune image chargée")
            return

        # Dialogue de progression
        progress = QProgressDialog("Détection des timbres en cours...", None, 0, 0, self)
        progress.setWindowModality(Qt.WindowModal)
        progress.show()

        try:
            # Détection
            stamps = self.detector.detect_stamps(
                self.current_image,
                dpi=self.current_profile.dpi,
                margin_mm=self.current_profile.margin_mm
            )

            # Fusion des détections qui se chevauchent
            stamps = self.detector.merge_overlapping_stamps(stamps)

            # OCR des étiquettes si activé
            if self.current_profile.enable_ocr:
                progress.setLabelText("Reconnaissance OCR des étiquettes...")
                self._perform_ocr(stamps)

            self.current_stamps = stamps

            # Afficher dans l'aperçu
            self.preview_widget.set_image_and_stamps(self.current_image, stamps)

            progress.close()

            logger.info(f"{len(stamps)} timbres détectés")
            self.status_bar.showMessage(f"{len(stamps)} timbres détectés")

        except Exception as e:
            progress.close()
            logger.error(f"Erreur lors de la détection : {e}", exc_info=True)
            QMessageBox.critical(
                self,
                "Erreur",
                f"Erreur lors de la détection :\n{e}"
            )

    def _perform_ocr(self, stamps: List[Stamp]):
        """Effectue l'OCR sur tous les timbres"""
        if self.ocr_engine is None:
            self.ocr_engine = OCREngine(
                engine=self.current_profile.ocr_engine,
                language="fr"
            )

        for stamp in stamps:
            try:
                label = self.ocr_engine.extract_label_from_stamp(
                    self.current_image,
                    stamp.bbox
                )
                stamp.label = label
            except Exception as e:
                logger.warning(f"OCR échoué pour timbre {stamp.id} : {e}")

    def validate_and_cut(self):
        """Valide les détections et lance la découpe"""
        if not self.current_stamps:
            QMessageBox.warning(self, "Attention", "Aucun timbre détecté")
            return

        # Récupérer les timbres édités
        self.current_stamps = self.preview_widget.get_stamps()

        # Demander le dossier de sortie
        output_dir = QFileDialog.getExistingDirectory(
            self,
            "Choisir le dossier de sortie",
            config.get("default_output_dir")
        )

        if not output_dir:
            return

        # Valider le dossier
        is_valid, error = validate_output_dir(output_dir)
        if not is_valid:
            QMessageBox.critical(self, "Erreur", f"Dossier invalide :\n{error}")
            return

        # Lancer le traitement
        self._process_and_save_stamps(output_dir)

    def _process_and_save_stamps(self, output_dir: str):
        """Traite et sauvegarde tous les timbres"""
        progress = QProgressDialog("Découpe et sauvegarde en cours...", "Annuler", 0, len(self.current_stamps), self)
        progress.setWindowModality(Qt.WindowModal)

        output_path = Path(output_dir)
        saved_count = 0

        for idx, stamp in enumerate(self.current_stamps):
            if progress.wasCanceled():
                break

            progress.setValue(idx)
            progress.setLabelText(f"Traitement du timbre {idx + 1}/{len(self.current_stamps)}...")

            try:
                # Découper le timbre
                cropped = self.image_processor.crop_stamp(self.current_image, stamp.bbox)

                if cropped is None:
                    continue

                # Rotation si nécessaire
                if self.current_profile.auto_rotation:
                    angle = self.detector.calculate_rotation_angle(cropped)
                    if abs(angle) > 0.5:
                        cropped = self.image_processor.rotate_image(cropped, angle)
                        stamp.rotation_angle = angle

                # Auto-crop des bords blancs
                cropped = self.image_processor.auto_crop_white_borders(cropped)

                # Générer le nom de fichier
                filename = stamp.get_filename()
                file_path = output_path / filename

                # Sauvegarder avec compression
                success = self.image_processor.compress_image(
                    cropped,
                    file_path,
                    max_size_mb=self.current_profile.max_file_size_mb,
                    initial_quality=self.current_profile.compression_quality
                )

                if success:
                    # Injecter les métadonnées EXIF
                    stamp.scan_date = datetime.now()
                    stamp.scan_dpi = self.current_profile.dpi
                    stamp.output_path = str(file_path)

                    self.metadata_manager.inject_metadata(file_path, stamp)
                    saved_count += 1

            except Exception as e:
                logger.error(f"Erreur lors du traitement du timbre {stamp.id} : {e}")

        progress.setValue(len(self.current_stamps))

        # Sauvegarder la session
        if self.current_session:
            self.current_session.stamps = self.current_stamps
            self.current_session.total_stamps_saved = saved_count
            self.current_session.output_directory = output_dir
            self.current_session.mark_completed()
            self.db_manager.save_session(self.current_session)

        # Message de fin
        QMessageBox.information(
            self,
            "Terminé",
            f"{saved_count} timbre(s) sauvegardé(s) dans :\n{output_dir}"
        )

        logger.info(f"Traitement terminé : {saved_count} timbres sauvegardés")
        self.status_bar.showMessage(f"{saved_count} timbres sauvegardés")

    def show_scan_dialog(self):
        """Affiche le dialogue de scan"""
        dialog = ScanDialog(self)
        if dialog.exec():
            scanned_image = dialog.get_scanned_image()
            if scanned_image is not None:
                self.current_image = scanned_image
                self.detect_stamps()

    def show_profile_dialog(self):
        """Affiche le dialogue de gestion des profils"""
        dialog = ProfileDialog(self.db_manager, self)
        if dialog.exec():
            selected_profile = dialog.get_selected_profile()
            if selected_profile:
                self.current_profile = selected_profile

    def show_history(self):
        """Affiche l'historique des sessions"""
        dialog = HistoryDialog(self.db_manager, self)
        dialog.exec()

    def show_settings(self):
        """Affiche les paramètres"""
        # TODO: Implémenter un dialogue de paramètres
        QMessageBox.information(self, "Paramètres", "Dialogue de paramètres à implémenter")

    def show_ebay_dialog(self):
        """Affiche l'outil de publication eBay"""
        from .ebay_dialog import EbayListingDialog
        dialog = EbayListingDialog(self)
        dialog.exec()

    def toggle_theme(self):
        """Bascule entre thème clair et sombre"""
        from PySide6.QtWidgets import QApplication
        StyleManager.toggle_theme(QApplication.instance())

    def apply_theme(self):
        """Applique le thème configuré"""
        from PySide6.QtWidgets import QApplication
        StyleManager.apply_theme(QApplication.instance())

    def show_about(self):
        """Affiche la boîte À propos"""
        QMessageBox.about(
            self,
            "À propos",
            f"<h2>{config.app_name}</h2>"
            f"<p>Version {config.version}</p>"
            f"<p>Application professionnelle pour scanner et extraire "
            f"automatiquement les timbres avec reconnaissance OCR "
            f"des étiquettes de catalogage.</p>"
            f"<p><b>Fonctionnalités :</b></p>"
            f"<ul>"
            f"<li>Détection automatique avec OpenCV</li>"
            f"<li>OCR manuscrit avec EasyOCR</li>"
            f"<li>Rotation automatique</li>"
            f"<li>Métadonnées EXIF complètes</li>"
            f"</ul>"
        )

    def closeEvent(self, event):
        """Gère la fermeture de la fenêtre"""
        # Sauvegarder la géométrie
        config.set("window_geometry", self.saveGeometry())

        event.accept()
