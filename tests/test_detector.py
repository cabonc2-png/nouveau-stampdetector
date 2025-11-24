"""
Tests unitaires pour le détecteur de timbres
"""
import pytest
import numpy as np
import cv2
from src.core.detector import StampDetector
from src.models.stamp import Stamp


class TestStampDetector:
    """Tests pour StampDetector"""

    @pytest.fixture
    def detector(self):
        """Fixture: instance du détecteur"""
        return StampDetector(min_area=1000, max_area=100000)

    @pytest.fixture
    def sample_image(self):
        """Fixture: image de test simple avec rectangles"""
        # Créer une image blanche 800x600
        image = np.ones((600, 800, 3), dtype=np.uint8) * 255

        # Dessiner quelques rectangles noirs (simuler des timbres)
        cv2.rectangle(image, (50, 50), (150, 150), (0, 0, 0), -1)
        cv2.rectangle(image, (200, 50), (300, 150), (0, 0, 0), -1)
        cv2.rectangle(image, (350, 50), (450, 150), (0, 0, 0), -1)

        cv2.rectangle(image, (50, 200), (150, 300), (0, 0, 0), -1)
        cv2.rectangle(image, (200, 200), (300, 300), (0, 0, 0), -1)

        return image

    def test_detector_initialization(self, detector):
        """Test l'initialisation du détecteur"""
        assert detector is not None
        assert detector.min_area == 1000
        assert detector.max_area == 100000

    def test_preprocess_image(self, detector, sample_image):
        """Test le prétraitement d'image"""
        preprocessed = detector._preprocess_image(sample_image)

        assert preprocessed is not None
        assert len(preprocessed.shape) == 2  # Image en niveaux de gris
        assert preprocessed.dtype == np.uint8

    def test_detect_stamps_basic(self, detector, sample_image):
        """Test la détection basique de timbres"""
        stamps = detector.detect_stamps(sample_image, dpi=600, margin_mm=1.0)

        assert stamps is not None
        assert len(stamps) > 0
        assert all(isinstance(stamp, Stamp) for stamp in stamps)

    def test_calculate_rotation_angle(self, detector):
        """Test le calcul d'angle de rotation"""
        # Image simple avec une ligne horizontale
        image = np.ones((200, 200), dtype=np.uint8) * 255
        cv2.line(image, (10, 100), (190, 100), (0, 0, 0), 2)

        angle = detector.calculate_rotation_angle(image)

        # L'angle devrait être proche de 0 pour une ligne horizontale
        assert abs(angle) < 5.0

    def test_merge_overlapping_stamps(self, detector):
        """Test la fusion de timbres qui se chevauchent"""
        # Créer deux timbres qui se chevauchent
        stamp1 = Stamp(id="1", bbox=(100, 100, 100, 100))
        stamp2 = Stamp(id="2", bbox=(150, 100, 100, 100))  # Chevauchement de 50px

        stamps = [stamp1, stamp2]
        merged = detector.merge_overlapping_stamps(stamps)

        # Les timbres devraient être fusionnés
        assert len(merged) == 1

    def test_merge_non_overlapping_stamps(self, detector):
        """Test que les timbres non-chevauchants ne sont pas fusionnés"""
        stamp1 = Stamp(id="1", bbox=(100, 100, 100, 100))
        stamp2 = Stamp(id="2", bbox=(300, 100, 100, 100))  # Pas de chevauchement

        stamps = [stamp1, stamp2]
        merged = detector.merge_overlapping_stamps(stamps)

        # Les timbres ne devraient pas être fusionnés
        assert len(merged) == 2
