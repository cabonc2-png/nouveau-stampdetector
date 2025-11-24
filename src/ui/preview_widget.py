"""
Widget d'aperçu interactif pour visualiser et éditer les détections de timbres
"""
import cv2
import numpy as np
from typing import List, Optional, Tuple
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QMessageBox, QLineEdit, QFormLayout
)
from PySide6.QtCore import Qt, QRect, QPoint, Signal
from PySide6.QtGui import QImage, QPixmap, QPainter, QPen, QColor, QFont

from ..models.stamp import Stamp
from ..utils.logger import logger


class InteractiveImageLabel(QLabel):
    """Label d'image avec interaction souris pour éditer les rectangles"""

    stamp_selected = Signal(int)  # Émet l'index du timbre sélectionné
    stamps_modified = Signal()  # Émet quand les stamps sont modifiés

    def __init__(self, parent=None):
        super().__init__(parent)
        self.image = None
        self.stamps: List[Stamp] = []
        self.scale_factor = 1.0

        # État de l'édition
        self.selected_stamp_idx: Optional[int] = None
        self.is_dragging = False
        self.is_resizing = False
        self.drag_start_pos: Optional[QPoint] = None
        self.resize_corner: Optional[str] = None  # "tl", "tr", "bl", "br"

        # État de création de nouveau timbre
        self.is_creating = False
        self.creation_start: Optional[QPoint] = None

        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(400, 400)
        self.setMouseTracking(True)

    def set_image_and_stamps(self, image: np.ndarray, stamps: List[Stamp]):
        """Définit l'image et les timbres à afficher"""
        self.image = image
        self.stamps = stamps
        self.selected_stamp_idx = None
        self.update_display()

    def update_display(self):
        """Met à jour l'affichage avec les rectangles des timbres"""
        if self.image is None:
            return

        # Convertir l'image OpenCV en QImage
        display_image = self.image.copy()
        height, width = display_image.shape[:2]

        # Dessiner les rectangles des timbres
        for idx, stamp in enumerate(self.stamps):
            x, y, w, h = stamp.bbox

            # Couleur selon l'état
            if idx == self.selected_stamp_idx:
                color = (0, 120, 212)  # Bleu (sélectionné)
                thickness = 3
            else:
                # Couleur selon la confiance OCR
                if stamp.label and stamp.label.ocr_confidence > 0.7:
                    color = (16, 124, 16)  # Vert (confiance élevée)
                elif stamp.label and stamp.label.ocr_confidence > 0.4:
                    color = (247, 99, 12)  # Orange (confiance moyenne)
                else:
                    color = (209, 52, 56)  # Rouge (confiance faible ou pas de label)
                thickness = 2

            # Dessiner le rectangle
            cv2.rectangle(display_image, (x, y), (x + w, y + h), color, thickness)

            # Afficher l'index
            cv2.putText(
                display_image,
                f"#{idx + 1}",
                (x, y - 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                color,
                2
            )

            # Afficher les infos OCR si disponibles
            if stamp.label and stamp.label.is_valid():
                label_text = f"{stamp.label.category} YT{stamp.label.catalog_number}"
                cv2.putText(
                    display_image,
                    label_text,
                    (x, y + h + 20),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    color,
                    1
                )

        # Convertir BGR -> RGB
        display_image = cv2.cvtColor(display_image, cv2.COLOR_BGR2RGB)

        # Convertir en QImage
        q_image = QImage(
            display_image.data,
            width,
            height,
            3 * width,
            QImage.Format_RGB888
        )

        # Redimensionner si nécessaire pour tenir dans le widget
        pixmap = QPixmap.fromImage(q_image)

        # Calculer le facteur d'échelle
        widget_width = self.width()
        widget_height = self.height()

        if widget_width > 0 and widget_height > 0:
            self.scale_factor = min(
                widget_width / width,
                widget_height / height,
                1.0  # Ne pas agrandir au-delà de la taille originale
            )

            if self.scale_factor < 1.0:
                pixmap = pixmap.scaled(
                    int(width * self.scale_factor),
                    int(height * self.scale_factor),
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation
                )

        self.setPixmap(pixmap)

    def mousePressEvent(self, event):
        """Gère le clic souris"""
        if event.button() == Qt.LeftButton:
            # Convertir la position en coordonnées image
            img_pos = self._widget_to_image_coords(event.pos())

            if img_pos is None:
                return

            # Vérifier si on clique sur un coin de redimensionnement
            corner, idx = self._get_resize_corner(img_pos)
            if corner and idx is not None:
                self.is_resizing = True
                self.resize_corner = corner
                self.selected_stamp_idx = idx
                self.drag_start_pos = img_pos
                self.update_display()
                return

            # Vérifier si on clique sur un timbre existant
            clicked_idx = self._get_stamp_at_pos(img_pos)

            if clicked_idx is not None:
                self.selected_stamp_idx = clicked_idx
                self.is_dragging = True
                self.drag_start_pos = img_pos
                self.stamp_selected.emit(clicked_idx)
                self.update_display()
            else:
                # Démarrer la création d'un nouveau timbre
                self.is_creating = True
                self.creation_start = img_pos
                self.selected_stamp_idx = None
                self.update_display()

        elif event.button() == Qt.RightButton:
            # Clic droit : supprimer le timbre
            img_pos = self._widget_to_image_coords(event.pos())
            if img_pos:
                clicked_idx = self._get_stamp_at_pos(img_pos)
                if clicked_idx is not None:
                    self._remove_stamp(clicked_idx)

    def mouseMoveEvent(self, event):
        """Gère le déplacement de la souris"""
        img_pos = self._widget_to_image_coords(event.pos())

        if img_pos is None:
            return

        # Mode déplacement
        if self.is_dragging and self.drag_start_pos and self.selected_stamp_idx is not None:
            dx = img_pos.x() - self.drag_start_pos.x()
            dy = img_pos.y() - self.drag_start_pos.y()

            stamp = self.stamps[self.selected_stamp_idx]
            x, y, w, h = stamp.bbox

            # Déplacer le rectangle
            new_x = max(0, min(x + dx, self.image.shape[1] - w))
            new_y = max(0, min(y + dy, self.image.shape[0] - h))

            stamp.bbox = (new_x, new_y, w, h)
            self.drag_start_pos = img_pos
            self.update_display()

        # Mode redimensionnement
        elif self.is_resizing and self.drag_start_pos and self.selected_stamp_idx is not None:
            self._resize_stamp(img_pos)

        # Mode création
        elif self.is_creating and self.creation_start:
            # Afficher le rectangle en cours de création
            self.update_display()

            # Dessiner le rectangle temporaire
            if self.pixmap():
                pixmap = self.pixmap().copy()
                painter = QPainter(pixmap)
                pen = QPen(QColor(0, 120, 212), 2, Qt.DashLine)
                painter.setPen(pen)

                # Coordonnées dans le widget
                start = self._image_to_widget_coords(self.creation_start)
                current = event.pos()

                rect = QRect(start, current).normalized()
                painter.drawRect(rect)
                painter.end()

                self.setPixmap(pixmap)

        # Changer le curseur si on survole un coin
        else:
            corner, idx = self._get_resize_corner(img_pos)
            if corner:
                if corner in ["tl", "br"]:
                    self.setCursor(Qt.SizeFDiagCursor)
                else:
                    self.setCursor(Qt.SizeBDiagCursor)
            else:
                self.setCursor(Qt.ArrowCursor)

    def mouseReleaseEvent(self, event):
        """Gère le relâchement de la souris"""
        if event.button() == Qt.LeftButton:
            if self.is_creating and self.creation_start:
                # Finaliser la création du nouveau timbre
                img_pos = self._widget_to_image_coords(event.pos())
                if img_pos:
                    self._create_new_stamp(self.creation_start, img_pos)
                self.is_creating = False
                self.creation_start = None

            self.is_dragging = False
            self.is_resizing = False
            self.resize_corner = None

            if self.is_dragging or self.is_resizing:
                self.stamps_modified.emit()

    def _widget_to_image_coords(self, pos: QPoint) -> Optional[QPoint]:
        """Convertit les coordonnées du widget en coordonnées image"""
        if not self.pixmap() or self.image is None:
            return None

        # Obtenir la position du pixmap dans le widget
        pixmap_rect = self.pixmap().rect()
        widget_rect = self.rect()

        # Centrer le pixmap
        x_offset = (widget_rect.width() - pixmap_rect.width()) // 2
        y_offset = (widget_rect.height() - pixmap_rect.height()) // 2

        # Position relative au pixmap
        rel_x = pos.x() - x_offset
        rel_y = pos.y() - y_offset

        # Vérifier qu'on est dans le pixmap
        if rel_x < 0 or rel_y < 0 or rel_x >= pixmap_rect.width() or rel_y >= pixmap_rect.height():
            return None

        # Convertir en coordonnées image
        img_x = int(rel_x / self.scale_factor)
        img_y = int(rel_y / self.scale_factor)

        return QPoint(img_x, img_y)

    def _image_to_widget_coords(self, pos: QPoint) -> QPoint:
        """Convertit les coordonnées image en coordonnées widget"""
        if not self.pixmap():
            return pos

        pixmap_rect = self.pixmap().rect()
        widget_rect = self.rect()

        x_offset = (widget_rect.width() - pixmap_rect.width()) // 2
        y_offset = (widget_rect.height() - pixmap_rect.height()) // 2

        widget_x = int(pos.x() * self.scale_factor) + x_offset
        widget_y = int(pos.y() * self.scale_factor) + y_offset

        return QPoint(widget_x, widget_y)

    def _get_stamp_at_pos(self, pos: QPoint) -> Optional[int]:
        """Retourne l'index du timbre à la position donnée"""
        for idx, stamp in enumerate(self.stamps):
            x, y, w, h = stamp.bbox
            if x <= pos.x() <= x + w and y <= pos.y() <= y + h:
                return idx
        return None

    def _get_resize_corner(self, pos: QPoint) -> Tuple[Optional[str], Optional[int]]:
        """Retourne le coin de redimensionnement et l'index du timbre"""
        corner_size = 10  # Taille de la zone de détection du coin

        for idx, stamp in enumerate(self.stamps):
            x, y, w, h = stamp.bbox

            corners = {
                "tl": (x, y),
                "tr": (x + w, y),
                "bl": (x, y + h),
                "br": (x + w, y + h)
            }

            for corner_name, (cx, cy) in corners.items():
                if abs(pos.x() - cx) <= corner_size and abs(pos.y() - cy) <= corner_size:
                    return corner_name, idx

        return None, None

    def _resize_stamp(self, current_pos: QPoint):
        """Redimensionne le timbre sélectionné"""
        if self.selected_stamp_idx is None or not self.resize_corner:
            return

        stamp = self.stamps[self.selected_stamp_idx]
        x, y, w, h = stamp.bbox

        if self.resize_corner == "br":  # Bas-droite
            new_w = max(50, current_pos.x() - x)
            new_h = max(50, current_pos.y() - y)
            stamp.bbox = (x, y, new_w, new_h)
        elif self.resize_corner == "tl":  # Haut-gauche
            new_x = min(current_pos.x(), x + w - 50)
            new_y = min(current_pos.y(), y + h - 50)
            new_w = (x + w) - new_x
            new_h = (y + h) - new_y
            stamp.bbox = (new_x, new_y, new_w, new_h)
        elif self.resize_corner == "tr":  # Haut-droite
            new_y = min(current_pos.y(), y + h - 50)
            new_w = max(50, current_pos.x() - x)
            new_h = (y + h) - new_y
            stamp.bbox = (x, new_y, new_w, new_h)
        elif self.resize_corner == "bl":  # Bas-gauche
            new_x = min(current_pos.x(), x + w - 50)
            new_w = (x + w) - new_x
            new_h = max(50, current_pos.y() - y)
            stamp.bbox = (new_x, y, new_w, new_h)

        self.update_display()

    def _create_new_stamp(self, start: QPoint, end: QPoint):
        """Crée un nouveau timbre"""
        import uuid
        from ..models.stamp import Stamp

        x = min(start.x(), end.x())
        y = min(start.y(), end.y())
        w = abs(end.x() - start.x())
        h = abs(end.y() - start.y())

        # Vérifier la taille minimale
        if w < 30 or h < 30:
            return

        new_stamp = Stamp(
            id=str(uuid.uuid4()),
            bbox=(x, y, w, h),
            is_manually_added=True
        )

        self.stamps.append(new_stamp)
        self.selected_stamp_idx = len(self.stamps) - 1
        self.stamps_modified.emit()
        self.update_display()
        logger.info(f"Nouveau timbre ajouté manuellement : {new_stamp.bbox}")

    def _remove_stamp(self, idx: int):
        """Supprime un timbre"""
        if 0 <= idx < len(self.stamps):
            removed = self.stamps.pop(idx)
            self.selected_stamp_idx = None
            self.stamps_modified.emit()
            self.update_display()
            logger.info(f"Timbre supprimé : {removed.bbox}")


class PreviewWidget(QWidget):
    """Widget complet d'aperçu avec contrôles"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        """Initialise l'interface"""
        layout = QVBoxLayout(self)

        # Zone d'image interactive dans un scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)

        self.image_label = InteractiveImageLabel()
        scroll.setWidget(self.image_label)

        layout.addWidget(scroll, stretch=1)

        # Panneau d'informations en bas
        info_layout = QHBoxLayout()

        self.info_label = QLabel("Aucune image chargée")
        self.info_label.setProperty("subheading", True)
        info_layout.addWidget(self.info_label)

        info_layout.addStretch()

        # Boutons d'action
        self.btn_validate = QPushButton("Valider et découper")
        self.btn_validate.setProperty("primary", True)
        self.btn_validate.clicked.connect(self.validate_and_cut)

        info_layout.addWidget(self.btn_validate)

        layout.addLayout(info_layout)

    def set_image_and_stamps(self, image: np.ndarray, stamps: List[Stamp]):
        """Définit l'image et les timbres"""
        self.image_label.set_image_and_stamps(image, stamps)
        self._update_info()

    def _update_info(self):
        """Met à jour les informations affichées"""
        count = len(self.image_label.stamps)
        self.info_label.setText(f"{count} timbre(s) détecté(s) - Clic gauche: déplacer | Clic droit: supprimer | Glisser: créer")

    def validate_and_cut(self):
        """Signal pour valider et lancer la découpe"""
        # Cette méthode sera connectée dans la fenêtre principale
        pass

    def get_stamps(self) -> List[Stamp]:
        """Retourne la liste des timbres (après édition)"""
        return self.image_label.stamps
