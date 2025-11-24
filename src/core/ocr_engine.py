"""
Moteur OCR pour la reconnaissance des étiquettes de catalogage
Support : EasyOCR, Tesseract, Google Vision API, Azure Computer Vision
"""
import cv2
import numpy as np
from typing import Optional, Tuple, List, Dict, Any
from pathlib import Path
import re

from ..models.stamp import StampLabel
from ..utils.logger import logger


class OCREngine:
    """Moteur OCR multi-backend"""

    def __init__(self, engine: str = "easyocr", language: str = "fr"):
        """
        Args:
            engine: "easyocr", "tesseract", "google", "azure"
            language: Code langue (fr, en, etc.)
        """
        self.engine = engine.lower()
        self.language = language
        self._reader = None
        self._initialize_engine()

    def _initialize_engine(self):
        """Initialise le moteur OCR sélectionné"""
        try:
            if self.engine == "easyocr":
                self._init_easyocr()
            elif self.engine == "tesseract":
                self._init_tesseract()
            elif self.engine == "google":
                self._init_google_vision()
            elif self.engine == "azure":
                self._init_azure()
            else:
                logger.warning(f"Moteur OCR inconnu : {self.engine}, fallback sur EasyOCR")
                self.engine = "easyocr"
                self._init_easyocr()

        except Exception as e:
            logger.error(f"Erreur lors de l'initialisation de l'OCR : {e}", exc_info=True)
            # Fallback sur EasyOCR
            if self.engine != "easyocr":
                logger.warning("Fallback sur EasyOCR")
                self.engine = "easyocr"
                self._init_easyocr()

    def _init_easyocr(self):
        """Initialise EasyOCR (local, sans API)"""
        try:
            import easyocr
            self._reader = easyocr.Reader([self.language, 'en'], gpu=False)
            logger.info("EasyOCR initialisé avec succès")
        except ImportError:
            logger.error("EasyOCR n'est pas installé. Installez-le avec : pip install easyocr")
            raise
        except Exception as e:
            logger.error(f"Erreur lors de l'initialisation d'EasyOCR : {e}")
            raise

    def _init_tesseract(self):
        """Initialise Tesseract OCR"""
        try:
            import pytesseract
            # Vérifier que Tesseract est installé
            pytesseract.get_tesseract_version()
            logger.info("Tesseract initialisé avec succès")
        except ImportError:
            logger.error("pytesseract n'est pas installé. Installez-le avec : pip install pytesseract")
            raise
        except Exception as e:
            logger.error(f"Tesseract n'est pas installé ou non trouvé : {e}")
            raise

    def _init_google_vision(self):
        """Initialise Google Cloud Vision API"""
        try:
            from google.cloud import vision
            self._reader = vision.ImageAnnotatorClient()
            logger.info("Google Cloud Vision initialisé")
        except ImportError:
            logger.error("google-cloud-vision n'est pas installé")
            raise
        except Exception as e:
            logger.error(f"Erreur Google Vision (vérifiez vos credentials) : {e}")
            raise

    def _init_azure(self):
        """Initialise Azure Computer Vision"""
        try:
            from azure.cognitiveservices.vision.computervision import ComputerVisionClient
            from msrest.authentication import CognitiveServicesCredentials
            # Les credentials doivent être configurés par l'utilisateur
            logger.info("Azure Computer Vision initialisé")
        except ImportError:
            logger.error("azure-cognitiveservices-vision-computervision n'est pas installé")
            raise

    def find_label_region(
        self,
        full_image: np.ndarray,
        stamp_bbox: Tuple[int, int, int, int],
        search_width_ratio: float = 1.5
    ) -> Optional[np.ndarray]:
        """
        Cherche la zone d'étiquette à droite du timbre

        Args:
            full_image: Image complète de la planche
            stamp_bbox: (x, y, w, h) du timbre
            search_width_ratio: Largeur de la zone de recherche (en ratio de la largeur du timbre)

        Returns:
            Image de la zone d'étiquette ou None
        """
        try:
            x, y, w, h = stamp_bbox

            # Définir la zone de recherche à droite du timbre
            search_x = x + w + 5  # 5 pixels de marge
            search_y = y
            search_w = int(w * search_width_ratio)
            search_h = h

            # Vérifier les limites
            if search_x + search_w > full_image.shape[1]:
                search_w = full_image.shape[1] - search_x

            if search_x < 0 or search_x >= full_image.shape[1]:
                return None

            # Extraire la zone
            label_region = full_image[search_y:search_y+search_h, search_x:search_x+search_w].copy()

            return label_region

        except Exception as e:
            logger.error(f"Erreur lors de la recherche de la zone d'étiquette : {e}")
            return None

    def preprocess_for_ocr(self, image: np.ndarray) -> np.ndarray:
        """
        Prétraite l'image pour améliorer la reconnaissance OCR
        Important pour le texte manuscrit
        """
        try:
            # Conversion en niveaux de gris
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = image.copy()

            # Augmenter le contraste
            clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
            enhanced = clahe.apply(gray)

            # Réduction du bruit
            denoised = cv2.fastNlMeansDenoising(enhanced, None, 10, 7, 21)

            # Binarisation adaptative (meilleure pour le manuscrit)
            binary = cv2.adaptiveThreshold(
                denoised,
                255,
                cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                cv2.THRESH_BINARY,
                blockSize=15,
                C=5
            )

            # Inverser si nécessaire (texte noir sur fond blanc)
            # Compter les pixels noirs et blancs
            black_pixels = np.sum(binary == 0)
            white_pixels = np.sum(binary == 255)

            if black_pixels > white_pixels:
                binary = cv2.bitwise_not(binary)

            return binary

        except Exception as e:
            logger.error(f"Erreur lors du prétraitement OCR : {e}")
            return image

    def read_text(self, image: np.ndarray) -> Tuple[str, float]:
        """
        Lit le texte d'une image

        Returns:
            (texte détecté, score de confiance)
        """
        if image is None or image.size == 0:
            return "", 0.0

        try:
            # Prétraiter l'image
            preprocessed = self.preprocess_for_ocr(image)

            # Appeler le moteur approprié
            if self.engine == "easyocr":
                return self._read_easyocr(preprocessed)
            elif self.engine == "tesseract":
                return self._read_tesseract(preprocessed)
            elif self.engine == "google":
                return self._read_google(preprocessed)
            elif self.engine == "azure":
                return self._read_azure(preprocessed)
            else:
                return "", 0.0

        except Exception as e:
            logger.error(f"Erreur lors de la lecture OCR : {e}", exc_info=True)
            return "", 0.0

    def _read_easyocr(self, image: np.ndarray) -> Tuple[str, float]:
        """Lit le texte avec EasyOCR"""
        try:
            results = self._reader.readtext(image, detail=1)

            if not results:
                return "", 0.0

            # Combiner tous les textes et calculer la confiance moyenne
            texts = []
            confidences = []

            for (bbox, text, conf) in results:
                texts.append(text)
                confidences.append(conf)

            combined_text = "\n".join(texts)
            avg_confidence = np.mean(confidences) if confidences else 0.0

            logger.debug(f"EasyOCR: '{combined_text}' (confiance: {avg_confidence:.2f})")
            return combined_text, avg_confidence

        except Exception as e:
            logger.error(f"Erreur EasyOCR : {e}")
            return "", 0.0

    def _read_tesseract(self, image: np.ndarray) -> Tuple[str, float]:
        """Lit le texte avec Tesseract"""
        try:
            import pytesseract

            # Configuration pour manuscrit
            custom_config = r'--oem 3 --psm 6'

            # Lecture
            data = pytesseract.image_to_data(image, lang=self.language, config=custom_config, output_type=pytesseract.Output.DICT)

            # Extraire le texte et les confidences
            texts = []
            confidences = []

            for i, conf in enumerate(data['conf']):
                if conf > 0:  # Ignorer les détections de faible confiance
                    text = data['text'][i].strip()
                    if text:
                        texts.append(text)
                        confidences.append(conf / 100.0)  # Normaliser 0-1

            combined_text = " ".join(texts)
            avg_confidence = np.mean(confidences) if confidences else 0.0

            logger.debug(f"Tesseract: '{combined_text}' (confiance: {avg_confidence:.2f})")
            return combined_text, avg_confidence

        except Exception as e:
            logger.error(f"Erreur Tesseract : {e}")
            return "", 0.0

    def _read_google(self, image: np.ndarray) -> Tuple[str, float]:
        """Lit le texte avec Google Cloud Vision"""
        # Placeholder - nécessite configuration API
        logger.warning("Google Vision API nécessite une configuration (clé API)")
        return "", 0.0

    def _read_azure(self, image: np.ndarray) -> Tuple[str, float]:
        """Lit le texte avec Azure Computer Vision"""
        # Placeholder - nécessite configuration API
        logger.warning("Azure Computer Vision nécessite une configuration (clé API)")
        return "", 0.0

    def extract_label_from_stamp(
        self,
        full_image: np.ndarray,
        stamp_bbox: Tuple[int, int, int, int]
    ) -> Optional[StampLabel]:
        """
        Extrait et parse l'étiquette d'un timbre

        Returns:
            StampLabel ou None si échec
        """
        # Trouver la zone d'étiquette
        label_region = self.find_label_region(full_image, stamp_bbox)

        if label_region is None:
            logger.debug("Aucune zone d'étiquette trouvée")
            return None

        # Lire le texte
        raw_text, confidence = self.read_text(label_region)

        if not raw_text or confidence < 0.3:
            logger.debug(f"OCR échoué ou confiance trop faible : {confidence:.2f}")
            return None

        # Parser le texte pour extraire les informations structurées
        from .parser import LabelParser
        parser = LabelParser()
        label = parser.parse_label_text(raw_text, confidence)

        return label
