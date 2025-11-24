"""
Détecteur de timbres utilisant OpenCV
Détecte automatiquement les timbres sur une planche scannée
"""
import cv2
import numpy as np
from typing import List, Tuple, Optional
import uuid

from ..models.stamp import Stamp
from ..utils.logger import logger


class StampDetector:
    """Détecteur de timbres par analyse de contours et morphologie"""

    def __init__(self, min_area: int = 5000, max_area: int = 500000):
        """
        Args:
            min_area: Aire minimale d'un timbre en pixels (défaut ~15mm x 15mm à 600 DPI)
            max_area: Aire maximale d'un timbre en pixels
        """
        self.min_area = min_area
        self.max_area = max_area

    def detect_stamps(
        self,
        image: np.ndarray,
        dpi: int = 600,
        margin_mm: float = 1.0
    ) -> List[Stamp]:
        """
        Détecte les timbres sur une image

        Args:
            image: Image source (BGR numpy array)
            dpi: Résolution de l'image
            margin_mm: Marge à ajouter autour de chaque timbre en mm

        Returns:
            Liste d'objets Stamp détectés
        """
        logger.info(f"Début de la détection de timbres (DPI={dpi}, margin={margin_mm}mm)")

        try:
            # Prétraitement de l'image
            preprocessed = self._preprocess_image(image)

            # Détection des contours
            contours = self._find_contours(preprocessed)

            # Filtrage et validation des contours
            valid_contours = self._filter_contours(contours, image.shape)

            # Conversion en objets Stamp
            stamps = []
            for contour in valid_contours:
                stamp = self._contour_to_stamp(contour, image, dpi, margin_mm)
                if stamp:
                    stamps.append(stamp)

            logger.info(f"Détection terminée : {len(stamps)} timbres trouvés")
            return stamps

        except Exception as e:
            logger.error(f"Erreur lors de la détection : {e}", exc_info=True)
            return []

    def _preprocess_image(self, image: np.ndarray) -> np.ndarray:
        """
        Prétraite l'image pour améliorer la détection
        - Conversion en niveaux de gris
        - Réduction du bruit
        - Binarisation adaptative
        - Opérations morphologiques
        """
        # Conversion en niveaux de gris
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()

        # Réduction du bruit avec un filtre médian
        denoised = cv2.medianBlur(gray, 5)

        # Binarisation adaptative (meilleure que seuil global)
        binary = cv2.adaptiveThreshold(
            denoised,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY_INV,
            blockSize=11,
            C=2
        )

        # Opérations morphologiques pour fermer les petits trous
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        morph = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel, iterations=2)

        return morph

    def _find_contours(self, binary_image: np.ndarray) -> List[np.ndarray]:
        """Trouve tous les contours dans l'image binaire"""
        contours, _ = cv2.findContours(
            binary_image,
            cv2.RETR_EXTERNAL,  # Seulement les contours externes
            cv2.CHAIN_APPROX_SIMPLE
        )
        return contours

    def _filter_contours(
        self,
        contours: List[np.ndarray],
        image_shape: Tuple[int, int, int]
    ) -> List[np.ndarray]:
        """
        Filtre les contours pour ne garder que ceux qui ressemblent à des timbres
        Critères:
        - Aire dans la plage attendue
        - Forme rectangulaire approximative
        - Pas sur le bord de l'image
        """
        valid_contours = []
        height, width = image_shape[:2]

        # Marge pour éviter les bords (5% de chaque côté)
        margin_x = int(width * 0.05)
        margin_y = int(height * 0.05)

        for contour in contours:
            # Calculer l'aire
            area = cv2.contourArea(contour)

            # Filtrer par aire
            if area < self.min_area or area > self.max_area:
                continue

            # Obtenir le rectangle englobant
            x, y, w, h = cv2.boundingRect(contour)

            # Vérifier qu'on n'est pas sur le bord
            if x < margin_x or y < margin_y:
                continue
            if x + w > width - margin_x or y + h > height - margin_y:
                continue

            # Vérifier le ratio aspect (les timbres sont souvent ~1:1 à 2:1)
            aspect_ratio = max(w, h) / min(w, h)
            if aspect_ratio > 3.0:  # Trop allongé, probablement pas un timbre
                continue

            # Vérifier la "rectangularité" (aire du contour vs aire du rectangle englobant)
            rect_area = w * h
            extent = area / rect_area
            if extent < 0.5:  # Trop irrégulier
                continue

            valid_contours.append(contour)

        # Trier par position (de haut en bas, puis gauche à droite)
        valid_contours = sorted(
            valid_contours,
            key=lambda c: (cv2.boundingRect(c)[1], cv2.boundingRect(c)[0])
        )

        return valid_contours

    def _contour_to_stamp(
        self,
        contour: np.ndarray,
        image: np.ndarray,
        dpi: int,
        margin_mm: float
    ) -> Optional[Stamp]:
        """Convertit un contour en objet Stamp"""
        try:
            # Rectangle englobant
            x, y, w, h = cv2.boundingRect(contour)

            # Calculer la marge en pixels
            margin_px = int((margin_mm / 25.4) * dpi)

            # Ajouter la marge (en restant dans l'image)
            x_margin = max(0, x - margin_px)
            y_margin = max(0, y - margin_px)
            w_margin = min(image.shape[1] - x_margin, w + 2 * margin_px)
            h_margin = min(image.shape[0] - y_margin, h + 2 * margin_px)

            # Créer l'objet Stamp
            stamp = Stamp(
                id=str(uuid.uuid4()),
                bbox=(x_margin, y_margin, w_margin, h_margin),
                scan_dpi=dpi
            )

            return stamp

        except Exception as e:
            logger.error(f"Erreur lors de la conversion contour -> stamp : {e}")
            return None

    def calculate_rotation_angle(self, image: np.ndarray) -> float:
        """
        Calcule l'angle de rotation nécessaire pour redresser un timbre
        Utilise la transformée de Hough pour détecter les lignes principales
        """
        try:
            # Conversion en niveaux de gris
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = image.copy()

            # Détection de bords avec Canny
            edges = cv2.Canny(gray, 50, 150, apertureSize=3)

            # Détection de lignes avec transformée de Hough
            lines = cv2.HoughLines(edges, 1, np.pi / 180, threshold=100)

            if lines is None or len(lines) == 0:
                return 0.0

            # Calculer les angles de toutes les lignes
            angles = []
            for line in lines:
                rho, theta = line[0]
                angle = np.degrees(theta) - 90
                # Normaliser entre -45 et 45 degrés
                if angle < -45:
                    angle += 90
                elif angle > 45:
                    angle -= 90
                angles.append(angle)

            # Angle médian (plus robuste que la moyenne)
            median_angle = np.median(angles)

            # Seuil de tolérance : si < 2 degrés, on ne corrige pas
            if abs(median_angle) < 2.0:
                return 0.0

            logger.debug(f"Angle de rotation calculé : {median_angle:.2f}°")
            return median_angle

        except Exception as e:
            logger.error(f"Erreur lors du calcul de l'angle : {e}")
            return 0.0

    def merge_overlapping_stamps(self, stamps: List[Stamp]) -> List[Stamp]:
        """
        Fusionne les timbres qui se chevauchent (détections multiples du même timbre)
        """
        if len(stamps) <= 1:
            return stamps

        merged = []
        used = set()

        for i, stamp1 in enumerate(stamps):
            if i in used:
                continue

            x1, y1, w1, h1 = stamp1.bbox
            overlapping = [stamp1]

            for j, stamp2 in enumerate(stamps[i + 1:], start=i + 1):
                if j in used:
                    continue

                x2, y2, w2, h2 = stamp2.bbox

                # Calculer l'intersection
                x_overlap = max(0, min(x1 + w1, x2 + w2) - max(x1, x2))
                y_overlap = max(0, min(y1 + h1, y2 + h2) - max(y1, y2))
                overlap_area = x_overlap * y_overlap

                # Calculer le pourcentage de chevauchement
                area1 = w1 * h1
                area2 = w2 * h2
                overlap_ratio = overlap_area / min(area1, area2)

                # Si chevauchement > 50%, fusionner
                if overlap_ratio > 0.5:
                    overlapping.append(stamp2)
                    used.add(j)

            # Fusionner tous les stamps qui se chevauchent
            if len(overlapping) == 1:
                merged.append(stamp1)
            else:
                # Calculer le rectangle englobant de tous les stamps
                xs = [s.bbox[0] for s in overlapping]
                ys = [s.bbox[1] for s in overlapping]
                x_ends = [s.bbox[0] + s.bbox[2] for s in overlapping]
                y_ends = [s.bbox[1] + s.bbox[3] for s in overlapping]

                x_min = min(xs)
                y_min = min(ys)
                x_max = max(x_ends)
                y_max = max(y_ends)

                merged_stamp = Stamp(
                    id=stamp1.id,
                    bbox=(x_min, y_min, x_max - x_min, y_max - y_min),
                    scan_dpi=stamp1.scan_dpi
                )
                merged.append(merged_stamp)

            used.add(i)

        logger.info(f"Fusion de {len(stamps)} détections en {len(merged)} timbres uniques")
        return merged
