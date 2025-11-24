"""
Tests unitaires pour le parser d'étiquettes
"""
import pytest
from src.core.parser import LabelParser
from src.models.stamp import StampLabel


class TestLabelParser:
    """Tests pour LabelParser"""

    @pytest.fixture
    def parser(self):
        """Fixture: instance du parser"""
        return LabelParser()

    def test_parser_initialization(self, parser):
        """Test l'initialisation du parser"""
        assert parser is not None

    def test_parse_simple_label(self, parser):
        """Test le parsing d'une étiquette simple"""
        text = """
        GUAD
        1881
        71aB
        150€
        38€
        """

        label = parser.parse_label_text(text, ocr_confidence=0.9)

        assert label is not None
        assert "GUAD" in label.category
        assert label.year == 1881
        assert label.catalog_number == "71aB"
        assert label.catalog_price == 150.0
        assert label.sale_price == 38.0

    def test_parse_label_without_year(self, parser):
        """Test le parsing d'une étiquette sans année"""
        text = """
        COL GEN
        17-1
        160€
        36€
        """

        label = parser.parse_label_text(text, ocr_confidence=0.8)

        assert label is not None
        assert "COL" in label.category
        assert label.year is None
        assert label.catalog_number == "17-1"
        assert label.catalog_price == 160.0
        assert label.sale_price == 36.0

    def test_extract_year(self, parser):
        """Test l'extraction d'année"""
        assert parser._extract_year("1881") == 1881
        assert parser._extract_year("2020") == 2020
        assert parser._extract_year("no year here") is None
        assert parser._extract_year("1700") is None  # Trop ancien
        assert parser._extract_year("2200") is None  # Trop récent

    def test_extract_prices(self, parser):
        """Test l'extraction de prix"""
        prices = parser._extract_prices("150€ et 38€")
        assert len(prices) == 2
        assert prices[0] == 150.0
        assert prices[1] == 38.0

        prices = parser._extract_prices("45,50€")
        assert len(prices) == 1
        assert prices[0] == 45.5

        prices = parser._extract_prices("100E")  # 'E' au lieu de '€'
        assert len(prices) == 1
        assert prices[0] == 100.0

    def test_extract_catalog_number(self, parser):
        """Test l'extraction de numéro de catalogue"""
        lines = ["GUAD", "71aB", "150€"]
        catalog = parser._extract_catalog_number(lines, "GUAD")

        assert catalog == "71aB"

        lines = ["FRANCE", "17-1", "200€"]
        catalog = parser._extract_catalog_number(lines, "FRANCE")

        assert catalog == "17-1"

    def test_validate_label(self, parser):
        """Test la validation d'étiquettes"""
        # Étiquette valide
        label = StampLabel(
            category="GUAD",
            catalog_number="71aB",
            ocr_confidence=0.9
        )
        is_valid, error = parser.validate_label(label, min_confidence=0.5)
        assert is_valid is True
        assert error == ""

        # Confiance trop faible
        label.ocr_confidence = 0.3
        is_valid, error = parser.validate_label(label, min_confidence=0.5)
        assert is_valid is False
        assert "confiance" in error.lower()

        # Catégorie manquante
        label = StampLabel(
            category="",
            catalog_number="71aB",
            ocr_confidence=0.9
        )
        is_valid, error = parser.validate_label(label)
        assert is_valid is False
        assert "catégorie" in error.lower()

    def test_suggest_corrections(self, parser):
        """Test les suggestions de corrections"""
        # Catégorie avec faute de frappe
        label = StampLabel(
            category="GUADELOUPE",  # Pourrait être "GUAD"
            catalog_number="O1",  # O au lieu de 0
            ocr_confidence=0.8
        )

        suggestions = parser.suggest_corrections(label)
        assert len(suggestions) > 0

    def test_fuzzy_match(self, parser):
        """Test le matching approximatif"""
        assert parser._fuzzy_match("GUAD", "GUAD", threshold=0.7) is True
        assert parser._fuzzy_match("GUADELOUPE", "GUAD", threshold=0.5) is False
        assert parser._fuzzy_match("COL GEN", "COLGEN", threshold=0.7) is True
