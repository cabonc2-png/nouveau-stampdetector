"""
Interface utilisateur pour l'outil de publication eBay
"""
from pathlib import Path
from typing import List, Optional

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QComboBox, QSpinBox, QDoubleSpinBox, QProgressBar,
    QFileDialog, QMessageBox, QGroupBox, QTextEdit,
    QHeaderView, QAbstractItemView, QCheckBox, QTabWidget, QWidget
)
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont

from ..core.ebay_exporter import (
    EbayListingManager, FilenameParser
)
from ..models.ebay_listing import (
    EbayListing, ListingCondition, ListingFormat, ShippingOption
)
from ..utils.logger import logger


class GenerationWorker(QThread):
    """Thread pour la génération de contenu via ChatGPT"""
    progress = Signal(int, int)  # (current, total)
    finished = Signal(list)  # Liste des annonces générées
    error = Signal(str)

    def __init__(self, manager: EbayListingManager, listings: List[EbayListing]):
        super().__init__()
        self.manager = manager
        self.listings = listings

    def run(self):
        try:
            def progress_callback(current, total):
                self.progress.emit(current, total)

            result = self.manager.generate_content(
                self.listings,
                progress_callback=progress_callback
            )
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class EbayListingDialog(QDialog):
    """Dialogue principal pour la création d'annonces eBay"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Outil de Publication eBay")
        self.setMinimumSize(1000, 700)

        self.manager = EbayListingManager()
        self.listings: List[EbayListing] = []
        self.worker: Optional[GenerationWorker] = None

        self._setup_ui()
        self._connect_signals()

    def _setup_ui(self):
        """Configure l'interface utilisateur"""
        layout = QVBoxLayout(self)

        # Onglets
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        # Onglet 1: Configuration
        config_tab = QWidget()
        self.tabs.addTab(config_tab, "Configuration")
        self._setup_config_tab(config_tab)

        # Onglet 2: Annonces
        listings_tab = QWidget()
        self.tabs.addTab(listings_tab, "Annonces")
        self._setup_listings_tab(listings_tab)

        # Onglet 3: Aperçu
        preview_tab = QWidget()
        self.tabs.addTab(preview_tab, "Aperçu")
        self._setup_preview_tab(preview_tab)

        # Barre de progression
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        # Boutons d'action
        buttons_layout = QHBoxLayout()

        self.btn_export_csv = QPushButton("Exporter CSV")
        self.btn_export_csv.setEnabled(False)
        buttons_layout.addWidget(self.btn_export_csv)

        self.btn_export_excel = QPushButton("Exporter Excel")
        self.btn_export_excel.setEnabled(False)
        buttons_layout.addWidget(self.btn_export_excel)

        buttons_layout.addStretch()

        self.btn_close = QPushButton("Fermer")
        buttons_layout.addWidget(self.btn_close)

        layout.addLayout(buttons_layout)

    def _setup_config_tab(self, tab: QWidget):
        """Configure l'onglet de configuration"""
        layout = QVBoxLayout(tab)

        # Groupe API OpenAI
        api_group = QGroupBox("Configuration API OpenAI")
        api_layout = QGridLayout(api_group)

        api_layout.addWidget(QLabel("Clé API:"), 0, 0)
        self.input_api_key = QLineEdit()
        self.input_api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.input_api_key.setPlaceholderText("sk-...")
        api_layout.addWidget(self.input_api_key, 0, 1)

        api_layout.addWidget(QLabel("Modèle (vision):"), 1, 0)
        self.combo_model = QComboBox()
        self.combo_model.addItem("gpt-4o-mini (rapide, économique)", "gpt-4o-mini")
        self.combo_model.addItem("gpt-4o (plus précis)", "gpt-4o")
        api_layout.addWidget(self.combo_model, 1, 1)

        layout.addWidget(api_group)

        # Groupe Répertoire source
        source_group = QGroupBox("Source des images")
        source_layout = QHBoxLayout(source_group)

        self.input_source_dir = QLineEdit()
        self.input_source_dir.setPlaceholderText("Sélectionnez le répertoire contenant les images...")
        source_layout.addWidget(self.input_source_dir)

        self.btn_browse = QPushButton("Parcourir...")
        source_layout.addWidget(self.btn_browse)

        layout.addWidget(source_group)

        # Groupe Paramètres par défaut
        defaults_group = QGroupBox("Paramètres par défaut")
        defaults_layout = QGridLayout(defaults_group)

        defaults_layout.addWidget(QLabel("Condition:"), 0, 0)
        self.combo_condition = QComboBox()
        self.combo_condition.addItem("Oblitéré", ListingCondition.OBLITERE)
        self.combo_condition.addItem("Neuf sans charnière (MNH)", ListingCondition.NEUF_SANS_CHARNIERE)
        self.combo_condition.addItem("Neuf avec charnière (MH)", ListingCondition.NEUF_AVEC_CHARNIERE)
        self.combo_condition.addItem("Sur lettre", ListingCondition.SUR_LETTRE)
        defaults_layout.addWidget(self.combo_condition, 0, 1)

        defaults_layout.addWidget(QLabel("Frais de port (€):"), 1, 0)
        self.spin_shipping = QDoubleSpinBox()
        self.spin_shipping.setRange(0, 50)
        self.spin_shipping.setValue(1.50)
        self.spin_shipping.setDecimals(2)
        defaults_layout.addWidget(self.spin_shipping, 1, 1)

        defaults_layout.addWidget(QLabel("Délai expédition (jours):"), 2, 0)
        self.spin_handling = QSpinBox()
        self.spin_handling.setRange(1, 30)
        self.spin_handling.setValue(3)
        defaults_layout.addWidget(self.spin_handling, 2, 1)

        defaults_layout.addWidget(QLabel("Catégorie eBay:"), 3, 0)
        self.combo_ebay_category = QComboBox()
        self.combo_ebay_category.addItem("260 - Timbres France", "260")
        self.combo_ebay_category.addItem("4742 - Timbres Europe", "4742")
        self.combo_ebay_category.addItem("4271 - Timbres Colonies", "4271")
        defaults_layout.addWidget(self.combo_ebay_category, 3, 1)

        layout.addWidget(defaults_group)

        # Bouton charger
        load_layout = QHBoxLayout()
        load_layout.addStretch()

        self.btn_load = QPushButton("Charger les images")
        self.btn_load.setMinimumWidth(150)
        load_layout.addWidget(self.btn_load)

        layout.addLayout(load_layout)
        layout.addStretch()

        # Info format
        info_label = QLabel(
            "<b>Format des noms de fichiers attendu:</b><br>"
            "<code>CATEGORIE_NuméroYT_Cote_PrixVente_Quantité.png</code><br><br>"
            "<b>Exemples:</b><br>"
            "<code>GUAD_71aB_150_38_1.png</code> (Guadeloupe, YT 71aB, cote 150€, vente 38€, 1 ex.)<br>"
            "<code>FRANCE_1234_25_10_2.jpg</code> (France, YT 1234, cote 25€, vente 10€, 2 ex.)"
        )
        info_label.setWordWrap(True)
        info_label.setStyleSheet("color: #666; padding: 10px;")
        layout.addWidget(info_label)

    def _setup_listings_tab(self, tab: QWidget):
        """Configure l'onglet des annonces"""
        layout = QVBoxLayout(tab)

        # Tableau des annonces
        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "Fichier", "Catégorie", "N° YT", "Cote (€)",
            "Prix (€)", "Qté", "Titre", "Statut"
        ])

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)

        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)

        layout.addWidget(self.table)

        # Boutons d'action
        actions_layout = QHBoxLayout()

        self.btn_generate = QPushButton("Générer titres et descriptions (ChatGPT)")
        self.btn_generate.setEnabled(False)
        actions_layout.addWidget(self.btn_generate)

        actions_layout.addStretch()

        self.btn_edit = QPushButton("Modifier sélection")
        self.btn_edit.setEnabled(False)
        actions_layout.addWidget(self.btn_edit)

        self.btn_delete = QPushButton("Supprimer sélection")
        self.btn_delete.setEnabled(False)
        actions_layout.addWidget(self.btn_delete)

        layout.addLayout(actions_layout)

        # Statistiques
        self.label_stats = QLabel("Aucune annonce chargée")
        layout.addWidget(self.label_stats)

    def _setup_preview_tab(self, tab: QWidget):
        """Configure l'onglet d'aperçu"""
        layout = QVBoxLayout(tab)

        # Sélection de l'annonce
        select_layout = QHBoxLayout()
        select_layout.addWidget(QLabel("Annonce:"))

        self.combo_preview = QComboBox()
        self.combo_preview.setMinimumWidth(300)
        select_layout.addWidget(self.combo_preview)

        select_layout.addStretch()
        layout.addLayout(select_layout)

        # Aperçu du titre
        layout.addWidget(QLabel("<b>Titre:</b>"))
        self.preview_title = QLineEdit()
        self.preview_title.setReadOnly(True)
        self.preview_title.setStyleSheet("font-size: 14px; padding: 5px;")
        layout.addWidget(self.preview_title)

        # Compteur de caractères
        self.label_title_count = QLabel("0/80 caractères")
        layout.addWidget(self.label_title_count)

        # Aperçu de la description
        layout.addWidget(QLabel("<b>Description:</b>"))
        self.preview_description = QTextEdit()
        self.preview_description.setReadOnly(True)
        layout.addWidget(self.preview_description)

        # Informations complémentaires
        info_group = QGroupBox("Informations de l'annonce")
        info_layout = QGridLayout(info_group)

        self.info_labels = {}
        info_fields = [
            ("category", "Catégorie:"),
            ("catalog_number", "N° Yvert & Tellier:"),
            ("catalog_price", "Cote:"),
            ("sale_price", "Prix de vente:"),
            ("quantity", "Quantité:"),
            ("condition", "Condition:"),
        ]

        for i, (key, label) in enumerate(info_fields):
            info_layout.addWidget(QLabel(label), i, 0)
            self.info_labels[key] = QLabel("-")
            info_layout.addWidget(self.info_labels[key], i, 1)

        layout.addWidget(info_group)

    def _connect_signals(self):
        """Connecte les signaux aux slots"""
        self.btn_browse.clicked.connect(self._browse_directory)
        self.btn_load.clicked.connect(self._load_images)
        self.btn_generate.clicked.connect(self._generate_content)
        self.btn_export_csv.clicked.connect(self._export_csv)
        self.btn_export_excel.clicked.connect(self._export_excel)
        self.btn_close.clicked.connect(self.close)
        self.btn_delete.clicked.connect(self._delete_selected)

        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        self.combo_preview.currentIndexChanged.connect(self._update_preview)

    def _browse_directory(self):
        """Ouvre le dialogue de sélection de répertoire"""
        directory = QFileDialog.getExistingDirectory(
            self,
            "Sélectionner le répertoire des images",
            str(Path.home())
        )
        if directory:
            self.input_source_dir.setText(directory)

    def _load_images(self):
        """Charge les images depuis le répertoire"""
        source_dir = self.input_source_dir.text()
        if not source_dir:
            QMessageBox.warning(self, "Erreur", "Veuillez sélectionner un répertoire source.")
            return

        if not Path(source_dir).exists():
            QMessageBox.warning(self, "Erreur", "Le répertoire sélectionné n'existe pas.")
            return

        # Obtenir la condition par défaut
        condition = self.combo_condition.currentData()

        # Charger les annonces
        self.listings = self.manager.create_listings_from_directory(source_dir, condition)

        # Appliquer les paramètres par défaut
        ebay_category = self.combo_ebay_category.currentData()
        shipping_cost = self.spin_shipping.value()
        handling_time = self.spin_handling.value()

        for listing in self.listings:
            listing.ebay_category_id = ebay_category
            listing.shipping_cost = shipping_cost
            listing.handling_time = handling_time

        # Mettre à jour l'interface
        self._update_table()
        self._update_preview_combo()
        self._update_stats()

        self.btn_generate.setEnabled(len(self.listings) > 0)

        if len(self.listings) == 0:
            QMessageBox.information(
                self, "Information",
                "Aucune image avec un nom de fichier valide n'a été trouvée.\n\n"
                "Format attendu: CATEGORIE_NuméroYT_Cote_PrixVente_Quantité.ext"
            )
        else:
            self.tabs.setCurrentIndex(1)  # Aller à l'onglet Annonces

    def _update_table(self):
        """Met à jour le tableau des annonces"""
        self.table.setRowCount(len(self.listings))

        for row, listing in enumerate(self.listings):
            self.table.setItem(row, 0, QTableWidgetItem(listing.source_filename))
            self.table.setItem(row, 1, QTableWidgetItem(listing.category))
            self.table.setItem(row, 2, QTableWidgetItem(listing.catalog_number))
            self.table.setItem(row, 3, QTableWidgetItem(
                f"{listing.catalog_price:.2f}" if listing.catalog_price else "-"
            ))
            self.table.setItem(row, 4, QTableWidgetItem(
                f"{listing.sale_price:.2f}" if listing.sale_price else "-"
            ))
            self.table.setItem(row, 5, QTableWidgetItem(str(listing.quantity)))
            self.table.setItem(row, 6, QTableWidgetItem(
                listing.title if listing.title else "(Non généré)"
            ))

            status = "Prêt" if listing.is_generated else "En attente"
            status_item = QTableWidgetItem(status)
            if listing.is_generated:
                status_item.setForeground(Qt.GlobalColor.darkGreen)
            self.table.setItem(row, 7, status_item)

    def _update_preview_combo(self):
        """Met à jour le combo de sélection d'aperçu"""
        self.combo_preview.clear()
        for listing in self.listings:
            label = f"{listing.category} YT{listing.catalog_number}"
            self.combo_preview.addItem(label)

    def _update_stats(self):
        """Met à jour les statistiques"""
        total = len(self.listings)
        generated = sum(1 for l in self.listings if l.is_generated)
        total_value = sum((l.sale_price or 0) * l.quantity for l in self.listings)

        self.label_stats.setText(
            f"Total: {total} annonces | "
            f"Générées: {generated}/{total} | "
            f"Valeur totale: {total_value:.2f}€"
        )

    def _on_selection_changed(self):
        """Gère le changement de sélection dans le tableau"""
        has_selection = len(self.table.selectedItems()) > 0
        self.btn_edit.setEnabled(has_selection)
        self.btn_delete.setEnabled(has_selection)

    def _update_preview(self, index: int):
        """Met à jour l'aperçu de l'annonce sélectionnée"""
        if index < 0 or index >= len(self.listings):
            return

        listing = self.listings[index]

        # Titre
        self.preview_title.setText(listing.title or "(Non généré)")
        self.label_title_count.setText(f"{len(listing.title)}/80 caractères")

        # Description
        self.preview_description.setHtml(listing.description or "<i>Non générée</i>")

        # Informations
        self.info_labels["category"].setText(f"{listing.category} ({listing.country})")
        self.info_labels["catalog_number"].setText(listing.catalog_number)
        self.info_labels["catalog_price"].setText(
            f"{listing.catalog_price:.2f}€" if listing.catalog_price else "-"
        )
        self.info_labels["sale_price"].setText(
            f"{listing.sale_price:.2f}€" if listing.sale_price else "-"
        )
        self.info_labels["quantity"].setText(str(listing.quantity))
        self.info_labels["condition"].setText(listing.get_condition_name())

    def _generate_content(self):
        """Lance la génération de contenu via ChatGPT"""
        api_key = self.input_api_key.text().strip()
        if not api_key:
            QMessageBox.warning(
                self, "Erreur",
                "Veuillez entrer votre clé API OpenAI dans l'onglet Configuration."
            )
            self.tabs.setCurrentIndex(0)
            return

        model = self.combo_model.currentData()
        self.manager.set_api_key(api_key, model)

        # Désactiver les boutons pendant la génération
        self.btn_generate.setEnabled(False)
        self.btn_load.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)

        # Lancer le worker
        self.worker = GenerationWorker(self.manager, self.listings)
        self.worker.progress.connect(self._on_generation_progress)
        self.worker.finished.connect(self._on_generation_finished)
        self.worker.error.connect(self._on_generation_error)
        self.worker.start()

    def _on_generation_progress(self, current: int, total: int):
        """Met à jour la progression"""
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(current)

    def _on_generation_finished(self, listings: List[EbayListing]):
        """Gère la fin de la génération"""
        self.listings = listings
        self._update_table()
        self._update_preview_combo()
        self._update_stats()

        self.progress_bar.setVisible(False)
        self.btn_generate.setEnabled(True)
        self.btn_load.setEnabled(True)
        self.btn_export_csv.setEnabled(True)
        self.btn_export_excel.setEnabled(True)

        # Aller à l'onglet Aperçu
        self.tabs.setCurrentIndex(2)

        QMessageBox.information(
            self, "Génération terminée",
            f"Titres et descriptions générés pour {len(listings)} annonces."
        )

    def _on_generation_error(self, error: str):
        """Gère les erreurs de génération"""
        self.progress_bar.setVisible(False)
        self.btn_generate.setEnabled(True)
        self.btn_load.setEnabled(True)

        QMessageBox.critical(
            self, "Erreur",
            f"Erreur lors de la génération:\n\n{error}"
        )

    def _delete_selected(self):
        """Supprime les annonces sélectionnées"""
        selected_rows = set(item.row() for item in self.table.selectedItems())
        if not selected_rows:
            return

        reply = QMessageBox.question(
            self, "Confirmation",
            f"Supprimer {len(selected_rows)} annonce(s) ?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            # Supprimer en ordre inverse pour ne pas décaler les indices
            for row in sorted(selected_rows, reverse=True):
                if row < len(self.listings):
                    del self.listings[row]

            self._update_table()
            self._update_preview_combo()
            self._update_stats()

    def _export_csv(self):
        """Exporte les annonces en CSV"""
        if not self.listings:
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Enregistrer le fichier CSV",
            str(Path.home() / "ebay_listings.csv"),
            "Fichiers CSV (*.csv)"
        )

        if file_path:
            if self.manager.export_to_csv(self.listings, file_path):
                QMessageBox.information(
                    self, "Export réussi",
                    f"Fichier CSV exporté:\n{file_path}"
                )
            else:
                QMessageBox.critical(
                    self, "Erreur",
                    "Erreur lors de l'export CSV."
                )

    def _export_excel(self):
        """Exporte les annonces en Excel"""
        if not self.listings:
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Enregistrer le fichier Excel",
            str(Path.home() / "ebay_listings.xlsx"),
            "Fichiers Excel (*.xlsx)"
        )

        if file_path:
            try:
                if self.manager.export_to_excel(self.listings, file_path):
                    QMessageBox.information(
                        self, "Export réussi",
                        f"Fichier Excel exporté:\n{file_path}"
                    )
                else:
                    QMessageBox.critical(
                        self, "Erreur",
                        "Erreur lors de l'export Excel."
                    )
            except ImportError as e:
                QMessageBox.warning(
                    self, "Module manquant",
                    "Le module 'openpyxl' n'est pas installé.\n\n"
                    "Installez-le avec: pip install openpyxl\n\n"
                    "Utilisez l'export CSV en attendant."
                )
