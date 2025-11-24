"""
Dialogue de gestion des profils de scan
"""
from typing import Optional
import uuid

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QListWidget, QGroupBox, QFormLayout,
    QLineEdit, QSpinBox, QDoubleSpinBox, QCheckBox,
    QComboBox, QMessageBox, QListWidgetItem
)
from PySide6.QtCore import Qt

from ..models.profile import ScanProfile
from ..database.db_manager import DatabaseManager
from ..utils.logger import logger


class ProfileDialog(QDialog):
    """Dialogue de gestion des profils de scan"""

    def __init__(self, db_manager: DatabaseManager, parent=None):
        super().__init__(parent)

        self.db_manager = db_manager
        self.selected_profile: Optional[ScanProfile] = None
        self.current_edit_profile: Optional[ScanProfile] = None

        self.init_ui()
        self.load_profiles()

    def init_ui(self):
        """Initialise l'interface"""
        self.setWindowTitle("Profils de scan")
        self.setMinimumSize(700, 500)

        layout = QHBoxLayout(self)

        # Liste des profils à gauche
        left_layout = QVBoxLayout()

        title = QLabel("Profils disponibles")
        title.setProperty("subheading", True)
        left_layout.addWidget(title)

        self.list_profiles = QListWidget()
        self.list_profiles.currentItemChanged.connect(self.on_profile_selected)
        left_layout.addWidget(self.list_profiles)

        # Boutons de gestion
        btn_layout = QHBoxLayout()

        btn_new = QPushButton("➕ Nouveau")
        btn_new.clicked.connect(self.create_new_profile)
        btn_layout.addWidget(btn_new)

        self.btn_delete = QPushButton("🗑️ Supprimer")
        self.btn_delete.clicked.connect(self.delete_profile)
        self.btn_delete.setEnabled(False)
        btn_layout.addWidget(btn_delete)

        left_layout.addLayout(btn_layout)

        layout.addLayout(left_layout, stretch=1)

        # Détails du profil à droite
        right_layout = QVBoxLayout()

        details_title = QLabel("Détails du profil")
        details_title.setProperty("subheading", True)
        right_layout.addWidget(details_title)

        self.details_group = QGroupBox("Configuration")
        details_form = QFormLayout(self.details_group)

        # Nom
        self.edit_name = QLineEdit()
        details_form.addRow("Nom:", self.edit_name)

        # DPI
        self.spin_dpi = QComboBox()
        self.spin_dpi.addItems(["150", "300", "600", "1200"])
        self.spin_dpi.setCurrentText("600")
        details_form.addRow("Résolution (DPI):", self.spin_dpi)

        # Mode couleur
        self.combo_color_mode = QComboBox()
        self.combo_color_mode.addItems(["color", "grayscale", "bw"])
        details_form.addRow("Mode couleur:", self.combo_color_mode)

        # Rotation automatique
        self.check_auto_rotation = QCheckBox("Activer")
        self.check_auto_rotation.setChecked(True)
        details_form.addRow("Rotation auto:", self.check_auto_rotation)

        # Marge
        self.spin_margin = QDoubleSpinBox()
        self.spin_margin.setRange(0.0, 10.0)
        self.spin_margin.setValue(1.0)
        self.spin_margin.setSuffix(" mm")
        details_form.addRow("Marge:", self.spin_margin)

        # Qualité de compression
        self.spin_quality = QSpinBox()
        self.spin_quality.setRange(50, 100)
        self.spin_quality.setValue(95)
        self.spin_quality.setSuffix(" %")
        details_form.addRow("Qualité compression:", self.spin_quality)

        # Taille max fichier
        self.spin_max_size = QSpinBox()
        self.spin_max_size.setRange(1, 50)
        self.spin_max_size.setValue(10)
        self.spin_max_size.setSuffix(" MB")
        details_form.addRow("Taille max:", self.spin_max_size)

        # OCR
        ocr_layout = QHBoxLayout()
        self.check_enable_ocr = QCheckBox("Activer")
        self.check_enable_ocr.setChecked(True)
        ocr_layout.addWidget(self.check_enable_ocr)

        self.combo_ocr_engine = QComboBox()
        self.combo_ocr_engine.addItems(["easyocr", "tesseract", "google", "azure"])
        ocr_layout.addWidget(self.combo_ocr_engine)

        details_form.addRow("OCR:", ocr_layout)

        # Seuil de confiance OCR
        self.spin_ocr_threshold = QDoubleSpinBox()
        self.spin_ocr_threshold.setRange(0.0, 1.0)
        self.spin_ocr_threshold.setSingleStep(0.05)
        self.spin_ocr_threshold.setValue(0.7)
        details_form.addRow("Seuil confiance:", self.spin_ocr_threshold)

        right_layout.addWidget(self.details_group)

        # Bouton de sauvegarde
        self.btn_save = QPushButton("💾 Sauvegarder")
        self.btn_save.setProperty("primary", True)
        self.btn_save.clicked.connect(self.save_current_profile)
        self.btn_save.setEnabled(False)
        right_layout.addWidget(self.btn_save)

        right_layout.addStretch()

        layout.addLayout(right_layout, stretch=1)

        # Boutons de dialogue
        dialog_btn_layout = QHBoxLayout()
        dialog_btn_layout.addStretch()

        btn_cancel = QPushButton("Annuler")
        btn_cancel.clicked.connect(self.reject)
        dialog_btn_layout.addWidget(btn_cancel)

        btn_select = QPushButton("Sélectionner ce profil")
        btn_select.setProperty("primary", True)
        btn_select.clicked.connect(self.select_and_close)
        dialog_btn_layout.addWidget(btn_select)

        main_layout = QVBoxLayout()
        main_layout.addLayout(layout)
        main_layout.addLayout(dialog_btn_layout)

        self.setLayout(main_layout)

    def load_profiles(self):
        """Charge tous les profils depuis la base de données"""
        self.list_profiles.clear()

        try:
            profiles = self.db_manager.get_all_profiles(include_defaults=True)

            for profile in profiles:
                item = QListWidgetItem(profile.name)
                item.setData(Qt.UserRole, profile)
                self.list_profiles.addItem(item)

        except Exception as e:
            logger.error(f"Erreur lors du chargement des profils : {e}")
            QMessageBox.critical(self, "Erreur", f"Impossible de charger les profils :\n{e}")

    def on_profile_selected(self, current, previous):
        """Appelé quand un profil est sélectionné"""
        if current is None:
            self.current_edit_profile = None
            self.btn_delete.setEnabled(False)
            self.btn_save.setEnabled(False)
            return

        profile = current.data(Qt.UserRole)
        if profile:
            self.current_edit_profile = profile
            self.populate_form(profile)
            self.btn_delete.setEnabled(True)
            self.btn_save.setEnabled(True)

    def populate_form(self, profile: ScanProfile):
        """Remplit le formulaire avec les données du profil"""
        self.edit_name.setText(profile.name)
        self.spin_dpi.setCurrentText(str(profile.dpi))
        self.combo_color_mode.setCurrentText(profile.color_mode)
        self.check_auto_rotation.setChecked(profile.auto_rotation)
        self.spin_margin.setValue(profile.margin_mm)
        self.spin_quality.setValue(profile.compression_quality)
        self.spin_max_size.setValue(profile.max_file_size_mb)
        self.check_enable_ocr.setChecked(profile.enable_ocr)
        self.combo_ocr_engine.setCurrentText(profile.ocr_engine)
        self.spin_ocr_threshold.setValue(profile.ocr_confidence_threshold)

    def create_new_profile(self):
        """Crée un nouveau profil"""
        profile = ScanProfile(
            id=str(uuid.uuid4()),
            name="Nouveau profil"
        )

        self.current_edit_profile = profile
        self.populate_form(profile)
        self.btn_save.setEnabled(True)
        self.edit_name.setFocus()
        self.edit_name.selectAll()

    def save_current_profile(self):
        """Sauvegarde le profil en cours d'édition"""
        if self.current_edit_profile is None:
            return

        # Récupérer les valeurs du formulaire
        self.current_edit_profile.name = self.edit_name.text()
        self.current_edit_profile.dpi = int(self.spin_dpi.currentText())
        self.current_edit_profile.color_mode = self.combo_color_mode.currentText()
        self.current_edit_profile.auto_rotation = self.check_auto_rotation.isChecked()
        self.current_edit_profile.margin_mm = self.spin_margin.value()
        self.current_edit_profile.compression_quality = self.spin_quality.value()
        self.current_edit_profile.max_file_size_mb = self.spin_max_size.value()
        self.current_edit_profile.enable_ocr = self.check_enable_ocr.isChecked()
        self.current_edit_profile.ocr_engine = self.combo_ocr_engine.currentText()
        self.current_edit_profile.ocr_confidence_threshold = self.spin_ocr_threshold.value()

        # Sauvegarder dans la base de données
        try:
            success = self.db_manager.save_profile(self.current_edit_profile)

            if success:
                QMessageBox.information(self, "Succès", "Profil sauvegardé avec succès")
                self.load_profiles()
            else:
                QMessageBox.warning(self, "Erreur", "Impossible de sauvegarder le profil")

        except Exception as e:
            logger.error(f"Erreur lors de la sauvegarde du profil : {e}")
            QMessageBox.critical(self, "Erreur", f"Erreur lors de la sauvegarde :\n{e}")

    def delete_profile(self):
        """Supprime le profil sélectionné"""
        if self.current_edit_profile is None:
            return

        # Confirmation
        reply = QMessageBox.question(
            self,
            "Confirmation",
            f"Êtes-vous sûr de vouloir supprimer le profil '{self.current_edit_profile.name}' ?",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            try:
                success = self.db_manager.delete_profile(self.current_edit_profile.id)

                if success:
                    QMessageBox.information(self, "Succès", "Profil supprimé")
                    self.load_profiles()
                else:
                    QMessageBox.warning(
                        self,
                        "Impossible",
                        "Impossible de supprimer ce profil (probablement un profil par défaut)"
                    )

            except Exception as e:
                logger.error(f"Erreur lors de la suppression du profil : {e}")
                QMessageBox.critical(self, "Erreur", f"Erreur lors de la suppression :\n{e}")

    def select_and_close(self):
        """Sélectionne le profil en cours et ferme le dialogue"""
        if self.current_edit_profile:
            self.selected_profile = self.current_edit_profile
            self.accept()
        else:
            QMessageBox.warning(self, "Attention", "Veuillez sélectionner un profil")

    def get_selected_profile(self) -> Optional[ScanProfile]:
        """Retourne le profil sélectionné"""
        return self.selected_profile
