"""
Dialogue d'affichage de l'historique des sessions
"""
from typing import Optional

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QGroupBox
)
from PySide6.QtCore import Qt

from ..database.db_manager import DatabaseManager
from ..models.session import ScanSession
from ..utils.logger import logger


class HistoryDialog(QDialog):
    """Dialogue d'affichage de l'historique des sessions"""

    def __init__(self, db_manager: DatabaseManager, parent=None):
        super().__init__(parent)

        self.db_manager = db_manager

        self.init_ui()
        self.load_history()

    def init_ui(self):
        """Initialise l'interface"""
        self.setWindowTitle("Historique des sessions")
        self.setMinimumSize(900, 600)

        layout = QVBoxLayout(self)

        # Titre
        title = QLabel("Historique des scans et traitements")
        title.setProperty("heading", True)
        layout.addWidget(title)

        # Statistiques globales
        stats_group = QGroupBox("Statistiques globales")
        stats_layout = QHBoxLayout(stats_group)

        self.lbl_total_sessions = QLabel("Sessions : 0")
        stats_layout.addWidget(self.lbl_total_sessions)

        self.lbl_total_stamps = QLabel("Timbres extraits : 0")
        stats_layout.addWidget(self.lbl_total_stamps)

        self.lbl_avg_ocr = QLabel("Taux OCR moyen : 0%")
        stats_layout.addWidget(self.lbl_avg_ocr)

        stats_layout.addStretch()

        layout.addWidget(stats_group)

        # Table d'historique
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "Date",
            "Nom",
            "Image source",
            "Profil",
            "Timbres détectés",
            "Timbres sauvegardés",
            "Statut"
        ])

        # Configuration de la table
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)

        # Redimensionnement automatique des colonnes
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Stretch)

        layout.addWidget(self.table, stretch=1)

        # Boutons d'action
        btn_layout = QHBoxLayout()

        self.btn_details = QPushButton("📋 Détails")
        self.btn_details.clicked.connect(self.show_details)
        self.btn_details.setEnabled(False)
        btn_layout.addWidget(self.btn_details)

        self.btn_reopen = QPushButton("🔄 Rouvrir")
        self.btn_reopen.clicked.connect(self.reopen_session)
        self.btn_reopen.setEnabled(False)
        btn_layout.addWidget(self.btn_reopen)

        self.btn_delete = QPushButton("🗑️ Supprimer")
        self.btn_delete.clicked.connect(self.delete_session)
        self.btn_delete.setEnabled(False)
        btn_layout.addWidget(self.btn_delete)

        btn_layout.addStretch()

        btn_refresh = QPushButton("🔄 Actualiser")
        btn_refresh.clicked.connect(self.load_history)
        btn_layout.addWidget(btn_refresh)

        btn_close = QPushButton("Fermer")
        btn_close.clicked.connect(self.accept)
        btn_layout.addWidget(btn_close)

        layout.addLayout(btn_layout)

        # Connexions
        self.table.selectionModel().selectionChanged.connect(self.on_selection_changed)

    def load_history(self):
        """Charge l'historique depuis la base de données"""
        try:
            # Charger les statistiques
            stats = self.db_manager.get_statistics()
            self.lbl_total_sessions.setText(f"Sessions : {stats['total_sessions']}")
            self.lbl_total_stamps.setText(f"Timbres extraits : {stats['total_stamps']}")
            ocr_percent = stats['avg_ocr_success_rate'] * 100
            self.lbl_avg_ocr.setText(f"Taux OCR moyen : {ocr_percent:.1f}%")

            # Charger les sessions
            sessions = self.db_manager.get_recent_sessions(limit=100)

            self.table.setRowCount(len(sessions))

            for row, session in enumerate(sessions):
                # Date
                date_str = session.created_at.strftime("%Y-%m-%d %H:%M")
                self.table.setItem(row, 0, QTableWidgetItem(date_str))

                # Nom
                self.table.setItem(row, 1, QTableWidgetItem(session.name))

                # Image source
                from pathlib import Path
                source_name = Path(session.source_image_path).name
                self.table.setItem(row, 2, QTableWidgetItem(source_name))

                # Profil
                profile_name = session.profile.name if session.profile else "N/A"
                self.table.setItem(row, 3, QTableWidgetItem(profile_name))

                # Timbres détectés
                self.table.setItem(row, 4, QTableWidgetItem(str(session.total_stamps_detected)))

                # Timbres sauvegardés
                self.table.setItem(row, 5, QTableWidgetItem(str(session.total_stamps_saved)))

                # Statut
                status_emoji = {
                    "pending": "⏳",
                    "processing": "⚙️",
                    "completed": "✅",
                    "failed": "❌"
                }.get(session.status, "❓")
                self.table.setItem(row, 6, QTableWidgetItem(f"{status_emoji} {session.status}"))

                # Stocker l'objet session dans la ligne
                self.table.item(row, 0).setData(Qt.UserRole, session)

            logger.info(f"{len(sessions)} sessions chargées")

        except Exception as e:
            logger.error(f"Erreur lors du chargement de l'historique : {e}")
            QMessageBox.critical(self, "Erreur", f"Impossible de charger l'historique :\n{e}")

    def on_selection_changed(self):
        """Appelé quand la sélection change"""
        has_selection = len(self.table.selectedItems()) > 0
        self.btn_details.setEnabled(has_selection)
        self.btn_reopen.setEnabled(has_selection)
        self.btn_delete.setEnabled(has_selection)

    def get_selected_session(self) -> Optional[ScanSession]:
        """Retourne la session sélectionnée"""
        selected_rows = self.table.selectionModel().selectedRows()

        if not selected_rows:
            return None

        row = selected_rows[0].row()
        item = self.table.item(row, 0)

        if item:
            return item.data(Qt.UserRole)

        return None

    def show_details(self):
        """Affiche les détails de la session sélectionnée"""
        session = self.get_selected_session()

        if not session:
            return

        # Formater les détails
        details = f"""
<h3>{session.name}</h3>

<p><b>Date :</b> {session.created_at.strftime("%Y-%m-%d %H:%M:%S")}</p>
<p><b>Image source :</b> {session.source_image_path}</p>
<p><b>Dossier de sortie :</b> {session.output_directory}</p>
<p><b>Profil utilisé :</b> {session.profile.name if session.profile else 'N/A'}</p>

<h4>Statistiques</h4>
<ul>
<li>Timbres détectés : {session.total_stamps_detected}</li>
<li>Timbres sauvegardés : {session.total_stamps_saved}</li>
<li>OCR réussi : {session.ocr_success_count}</li>
<li>OCR échoué : {session.ocr_failure_count}</li>
<li>Taux de succès OCR : {session.get_success_rate() * 100:.1f}%</li>
</ul>

<p><b>Durée :</b> {session.duration_seconds:.1f} secondes</p>
<p><b>Statut :</b> {session.status}</p>
"""

        if session.notes:
            details += f"<p><b>Notes :</b> {session.notes}</p>"

        msg = QMessageBox(self)
        msg.setWindowTitle("Détails de la session")
        msg.setTextFormat(Qt.RichText)
        msg.setText(details)
        msg.exec()

    def reopen_session(self):
        """Rouvre une session pour la retraiter"""
        session = self.get_selected_session()

        if not session:
            return

        # TODO: Implémenter la réouverture de session
        QMessageBox.information(
            self,
            "Réouverture",
            f"Fonctionnalité de réouverture à implémenter.\n\n"
            f"Session : {session.name}\n"
            f"Source : {session.source_image_path}"
        )

    def delete_session(self):
        """Supprime la session sélectionnée"""
        session = self.get_selected_session()

        if not session:
            return

        # Confirmation
        reply = QMessageBox.question(
            self,
            "Confirmation",
            f"Êtes-vous sûr de vouloir supprimer la session '{session.name}' ?\n\n"
            f"Attention : les fichiers de timbres ne seront pas supprimés.",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            try:
                success = self.db_manager.delete_session(session.id)

                if success:
                    QMessageBox.information(self, "Succès", "Session supprimée de l'historique")
                    self.load_history()
                else:
                    QMessageBox.warning(self, "Erreur", "Impossible de supprimer la session")

            except Exception as e:
                logger.error(f"Erreur lors de la suppression de la session : {e}")
                QMessageBox.critical(self, "Erreur", f"Erreur lors de la suppression :\n{e}")
