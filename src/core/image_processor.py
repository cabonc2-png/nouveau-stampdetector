"""
Processeur d'images pour StampDetector NG
Gère la rotation, découpe, compression des timbres
"""
import cv2
import numpy as np
from PIL import Image
from typing import Optional, Tuple
from pathlib import Path
import io

from ..models.stamp import Stamp
from ..utils.logger import logger


class ImageProcessor:
    """Processeur d'images pour les timbres"""

    @staticmethod
    def rotate_image(image: np.ndarray, angle: float) -> np.ndarray:
        """
        Rotate une image d'un angle donné (en degrés)
        Conserve toute l'image après rotation (pas de crop)
        """
        if abs(angle) < 0.1:
            return image

        height, width = image.shape[:2]
        center = (width // 2, height // 2)

        # Matrice de rotation
        rotation_matrix = cv2.getRotationMatrix2D(center, angle, 1.0)

        # Calculer les nouvelles dimensions pour contenir toute l'image
        cos = np.abs(rotation_matrix[0, 0])
        sin = np.abs(rotation_matrix[0, 1])

        new_width = int((height * sin) + (width * cos))
        new_height = int((height * cos) + (width * sin))

        # Ajuster la matrice de translation
        rotation_matrix[0, 2] += (new_width / 2) - center[0]
        rotation_matrix[1, 2] += (new_height / 2) - center[1]

        # Appliquer la rotation
        rotated = cv2.warpAffine(
            image,
            rotation_matrix,
            (new_width, new_height),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(255, 255, 255)  # Fond blanc
        )

        logger.debug(f"Image rotée de {angle:.2f}°")
        return rotated

    @staticmethod
    def crop_stamp(
        image: np.ndarray,
        bbox: Tuple[int, int, int, int]
    ) -> Optional[np.ndarray]:
        """
        Découpe un timbre de l'image source

        Args:
            image: Image source
            bbox: (x, y, width, height)

        Returns:
            Image du timbre découpé ou None si erreur
        """
        try:
            x, y, w, h = bbox

            # Vérifier les limites
            if x < 0 or y < 0 or x + w > image.shape[1] or y + h > image.shape[0]:
                logger.warning(f"Bbox hors limites : {bbox}")
                # Ajuster les limites
                x = max(0, x)
                y = max(0, y)
                w = min(w, image.shape[1] - x)
                h = min(h, image.shape[0] - y)

            # Découper
            cropped = image[y:y+h, x:x+w].copy()

            return cropped

        except Exception as e:
            logger.error(f"Erreur lors de la découpe : {e}")
            return None

    @staticmethod
    def resize_if_needed(
        image: np.ndarray,
        max_dimension: int = 4000
    ) -> np.ndarray:
        """
        Redimensionne l'image si elle est trop grande
        Conserve le ratio aspect
        """
        height, width = image.shape[:2]
        max_current = max(height, width)

        if max_current <= max_dimension:
            return image

        # Calculer le ratio de redimensionnement
        ratio = max_dimension / max_current
        new_width = int(width * ratio)
        new_height = int(height * ratio)

        resized = cv2.resize(
            image,
            (new_width, new_height),
            interpolation=cv2.INTER_AREA  # Meilleur pour downscaling
        )

        logger.debug(f"Image redimensionnée de {width}x{height} à {new_width}x{new_height}")
        return resized

    @staticmethod
    def enhance_stamp(image: np.ndarray) -> np.ndarray:
        """
        Améliore la qualité visuelle d'un timbre
        - Amélioration du contraste
        - Réduction du bruit
        - Netteté
        """
        try:
            # Conversion en LAB pour travailler sur la luminance
            lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
            l, a, b = cv2.split(lab)

            # CLAHE (Contrast Limited Adaptive Histogram Equalization)
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            l = clahe.apply(l)

            # Fusionner les canaux
            enhanced = cv2.merge([l, a, b])
            enhanced = cv2.cvtColor(enhanced, cv2.COLOR_LAB2BGR)

            # Réduction légère du bruit
            enhanced = cv2.fastNlMeansDenoisingColored(enhanced, None, 3, 3, 7, 21)

            # Netteté (unsharp mask)
            gaussian = cv2.GaussianBlur(enhanced, (0, 0), 2.0)
            enhanced = cv2.addWeighted(enhanced, 1.5, gaussian, -0.5, 0)

            return enhanced

        except Exception as e:
            logger.error(f"Erreur lors de l'amélioration : {e}")
            return image

    @staticmethod
    def compress_image(
        image: np.ndarray,
        output_path: Path,
        max_size_mb: float = 10.0,
        initial_quality: int = 95
    ) -> bool:
        """
        Compresse et sauvegarde une image PNG en respectant une taille maximale

        Args:
            image: Image à sauvegarder (BGR numpy array)
            output_path: Chemin de sortie
            max_size_mb: Taille maximale en Mo
            initial_quality: Qualité initiale (1-100)

        Returns:
            True si succès
        """
        try:
            # Convertir BGR (OpenCV) vers RGB (PIL)
            if len(image.shape) == 3 and image.shape[2] == 3:
                image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            else:
                image_rgb = image

            pil_image = Image.fromarray(image_rgb)

            # Essayer avec compression PNG standard (lossless)
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # Sauvegarder avec compression PNG optimale
            pil_image.save(
                output_path,
                'PNG',
                optimize=True,
                compress_level=9  # Maximum compression
            )

            # Vérifier la taille
            file_size_mb = output_path.stat().st_size / (1024 * 1024)

            if file_size_mb <= max_size_mb:
                logger.info(f"Image sauvegardée : {output_path} ({file_size_mb:.2f} MB)")
                return True

            # Si trop grand, convertir en JPEG avec qualité progressive
            logger.warning(f"Image trop grande ({file_size_mb:.2f} MB), compression JPEG...")

            quality = initial_quality
            while quality > 50 and file_size_mb > max_size_mb:
                # Sauvegarder en JPEG temporairement
                temp_path = output_path.with_suffix('.jpg')
                pil_image.save(
                    temp_path,
                    'JPEG',
                    quality=quality,
                    optimize=True,
                    progressive=True
                )

                file_size_mb = temp_path.stat().st_size / (1024 * 1024)
                quality -= 5

                # Si on atteint la taille cible, reconvertir en PNG
                if file_size_mb <= max_size_mb:
                    # Recharger et sauver en PNG
                    jpeg_image = Image.open(temp_path)
                    jpeg_image.save(output_path, 'PNG', optimize=True)
                    temp_path.unlink()  # Supprimer le JPEG temporaire
                    break

            final_size_mb = output_path.stat().st_size / (1024 * 1024)
            logger.info(f"Image compressée sauvegardée : {output_path} ({final_size_mb:.2f} MB)")
            return True

        except Exception as e:
            logger.error(f"Erreur lors de la compression/sauvegarde : {e}", exc_info=True)
            return False

    @staticmethod
    def auto_crop_white_borders(image: np.ndarray, threshold: int = 250) -> np.ndarray:
        """
        Supprime automatiquement les bords blancs autour d'un timbre
        Utile pour nettoyer les marges après rotation
        """
        try:
            # Convertir en niveaux de gris
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = image.copy()

            # Binariser (tout ce qui est presque blanc -> blanc)
            _, binary = cv2.threshold(gray, threshold, 255, cv2.THRESH_BINARY_INV)

            # Trouver les contours du contenu
            contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            if not contours:
                return image

            # Rectangle englobant de tout le contenu
            x, y, w, h = cv2.boundingRect(np.vstack(contours))

            # Ajouter une petite marge (2%)
            margin = int(min(w, h) * 0.02)
            x = max(0, x - margin)
            y = max(0, y - margin)
            w = min(image.shape[1] - x, w + 2 * margin)
            h = min(image.shape[0] - y, h + 2 * margin)

            # Découper
            cropped = image[y:y+h, x:x+w].copy()

            return cropped

        except Exception as e:
            logger.error(f"Erreur lors de l'auto-crop : {e}")
            return image

    @staticmethod
    def detect_and_fix_orientation(image: np.ndarray) -> Tuple[np.ndarray, float]:
        """
        Détecte si un timbre est à l'envers et le corrige
        Retourne l'image corrigée et l'angle appliqué
        """
        # Pour l'instant, on se base uniquement sur la détection de lignes
        # Une amélioration future pourrait utiliser l'OCR ou la détection de texte
        # pour déterminer l'orientation correcte

        # Placeholder : retourner l'image telle quelle
        return image, 0.0

    @staticmethod
    def create_thumbnail(image: np.ndarray, max_size: int = 200) -> np.ndarray:
        """Crée une miniature de l'image pour l'aperçu"""
        height, width = image.shape[:2]

        # Calculer le ratio
        if height > width:
            new_height = max_size
            new_width = int(width * (max_size / height))
        else:
            new_width = max_size
            new_height = int(height * (max_size / width))

        thumbnail = cv2.resize(
            image,
            (new_width, new_height),
            interpolation=cv2.INTER_AREA
        )

        return thumbnail
