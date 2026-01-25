"""
Tests unitaires pour le module d'export eBay
"""
import pytest
import tempfile
import os
from pathlib import Path

from src.core.ebay_exporter import (
    FilenameParser, EbayListingManager, EbayCSVExporter
)
from src.models.ebay_listing import (
    EbayListing, EbayExportBatch, ListingCondition, ListingFormat
)


class TestFilenameParser:
    """Tests pour le parser de noms de fichiers"""

    def test_parser_initialization(self):
        """Test d'initialisation du parser"""
        parser = FilenameParser()
        assert parser is not None
        assert parser.errors == []

    def test_parse_simple_filename(self):
        """Test de parsing d'un nom de fichier simple"""
        parser = FilenameParser()
        result = parser.parse_filename("GUAD_71aB_150_38_1.png")

        assert result is not None
        assert result['category'] == 'GUAD'
        assert result['catalog_number'] == '71aB'
        assert result['catalog_price'] == 150.0
        assert result['sale_price'] == 38.0
        assert result['quantity'] == 1
        assert result['country'] == 'Guadeloupe'

    def test_parse_filename_with_hyphen_category(self):
        """Test avec catégorie contenant un tiret"""
        parser = FilenameParser()
        result = parser.parse_filename("COL-GEN_17-1_200_50_2.jpg")

        assert result is not None
        assert result['category'] == 'COL-GEN'
        assert result['catalog_number'] == '17-1'
        assert result['catalog_price'] == 200.0
        assert result['sale_price'] == 50.0
        assert result['quantity'] == 2
        assert result['country'] == 'Colonies Générales'

    def test_parse_filename_without_quantity(self):
        """Test sans quantité (défaut = 1)"""
        parser = FilenameParser()
        result = parser.parse_filename("FRANCE_1234_25_10.png")

        assert result is not None
        assert result['category'] == 'FRANCE'
        assert result['catalog_number'] == '1234'
        assert result['catalog_price'] == 25.0
        assert result['sale_price'] == 10.0
        assert result['quantity'] == 1

    def test_parse_filename_with_decimal_comma(self):
        """Test avec virgule comme séparateur décimal"""
        parser = FilenameParser()
        result = parser.parse_filename("MONACO_45_12,50_5,00_1.png")

        assert result is not None
        assert result['catalog_price'] == 12.5
        assert result['sale_price'] == 5.0

    def test_parse_invalid_extension(self):
        """Test avec extension non supportée"""
        parser = FilenameParser()
        result = parser.parse_filename("GUAD_71aB_150_38_1.pdf")

        assert result is None
        assert len(parser.errors) > 0
        assert "Extension non supportée" in parser.errors[0]

    def test_parse_invalid_format(self):
        """Test avec format invalide (pas assez de parties)"""
        parser = FilenameParser()
        result = parser.parse_filename("GUAD_71aB.png")

        assert result is None
        assert len(parser.errors) > 0
        assert "Format invalide" in parser.errors[0]

    def test_known_categories(self):
        """Test des catégories connues"""
        parser = FilenameParser()

        test_cases = [
            ("FRANCE_1_10_5_1.png", "France"),
            ("GUAD_1_10_5_1.png", "Guadeloupe"),
            ("MART_1_10_5_1.png", "Martinique"),
            ("REUN_1_10_5_1.png", "Réunion"),
            ("SPM_1_10_5_1.png", "Saint-Pierre-et-Miquelon"),
            ("NCE_1_10_5_1.png", "Nouvelle-Calédonie"),
            ("POLY_1_10_5_1.png", "Polynésie Française"),
            ("TAAF_1_10_5_1.png", "Terres Australes"),
            ("MONACO_1_10_5_1.png", "Monaco"),
            ("ANDORRE_1_10_5_1.png", "Andorre"),
        ]

        for filename, expected_country in test_cases:
            result = parser.parse_filename(filename)
            assert result is not None, f"Failed for {filename}"
            assert result['country'] == expected_country, f"Expected {expected_country} for {filename}"

    def test_unknown_category_uses_code(self):
        """Test qu'une catégorie inconnue utilise le code comme pays"""
        parser = FilenameParser()
        result = parser.parse_filename("UNKNOWN_123_10_5_1.png")

        assert result is not None
        assert result['category'] == 'UNKNOWN'
        assert result['country'] == 'UNKNOWN'


class TestEbayListing:
    """Tests pour le modèle EbayListing"""

    def test_listing_creation(self):
        """Test de création d'une annonce"""
        listing = EbayListing(
            id="test-123",
            category="GUAD",
            catalog_number="71aB",
            catalog_price=150.0,
            sale_price=38.0,
            quantity=1,
            country="Guadeloupe"
        )

        assert listing.id == "test-123"
        assert listing.category == "GUAD"
        assert listing.catalog_number == "71aB"
        assert listing.condition == ListingCondition.OBLITERE  # Défaut

    def test_get_ebay_title_with_title(self):
        """Test du titre eBay avec titre défini"""
        listing = EbayListing(
            title="Timbre Guadeloupe YT 71aB 1881 - Oblitéré - Type Alphée Dubois"
        )
        assert len(listing.get_ebay_title()) <= 80

    def test_get_ebay_title_fallback(self):
        """Test du titre eBay de fallback"""
        listing = EbayListing(
            category="GUAD",
            catalog_number="71aB",
            year=1881
        )
        title = listing.get_ebay_title()

        assert "GUAD" in title
        assert "71aB" in title
        assert "1881" in title
        assert len(title) <= 80

    def test_validate_valid_listing(self):
        """Test de validation d'une annonce valide"""
        listing = EbayListing(
            source_image_path="/path/to/image.png",
            title="Timbre test - minimum 10 caractères",
            description="<p>Description test</p>",
            sale_price=10.0,
            quantity=1,
            catalog_number="123"
        )
        errors = listing.validate()
        assert len(errors) == 0

    def test_validate_invalid_listing(self):
        """Test de validation d'une annonce invalide"""
        listing = EbayListing()  # Tous les champs vides
        errors = listing.validate()

        assert len(errors) > 0
        assert any("image source" in e.lower() for e in errors)
        assert any("titre" in e.lower() for e in errors)


class TestEbayExportBatch:
    """Tests pour les lots d'export"""

    def test_batch_creation(self):
        """Test de création d'un lot"""
        batch = EbayExportBatch(
            id="batch-123",
            name="Test batch"
        )
        assert batch.total_listings == 0
        assert len(batch.listings) == 0

    def test_add_listing(self):
        """Test d'ajout d'annonces au lot"""
        batch = EbayExportBatch()
        listing1 = EbayListing(sale_price=10.0, quantity=2)
        listing2 = EbayListing(sale_price=20.0, quantity=1)

        batch.add_listing(listing1)
        batch.add_listing(listing2)

        assert batch.total_listings == 2
        assert len(batch.listings) == 2

    def test_get_total_value(self):
        """Test du calcul de la valeur totale"""
        batch = EbayExportBatch()
        batch.add_listing(EbayListing(sale_price=10.0, quantity=2))
        batch.add_listing(EbayListing(sale_price=20.0, quantity=1))
        batch.add_listing(EbayListing(sale_price=5.0, quantity=3))

        # 10*2 + 20*1 + 5*3 = 20 + 20 + 15 = 55
        assert batch.get_total_value() == 55.0


class TestEbayCSVExporter:
    """Tests pour l'export CSV"""

    def test_export_csv(self):
        """Test d'export CSV basique"""
        # Créer un lot test
        batch = EbayExportBatch(id="test", name="Test")
        batch.add_listing(EbayListing(
            source_image_path="/test/image.png",
            category="GUAD",
            catalog_number="71aB",
            catalog_price=150.0,
            sale_price=38.0,
            quantity=1,
            country="Guadeloupe",
            title="Test Timbre Guadeloupe YT 71aB",
            description="<p>Description test</p>",
            ebay_category_id="260"
        ))

        # Exporter vers un fichier temporaire
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            output_path = f.name

        try:
            exporter = EbayCSVExporter(output_path)
            result = exporter.export(batch)

            assert result is True
            assert os.path.exists(output_path)

            # Vérifier le contenu
            with open(output_path, 'r', encoding='utf-8') as f:
                content = f.read()
                assert 'Action' in content  # En-tête
                assert 'Add' in content  # Action
                assert 'GUAD' in content  # Catégorie
                assert '71aB' in content  # Numéro
                assert '38.00' in content  # Prix

        finally:
            os.unlink(output_path)


class TestEbayListingManager:
    """Tests pour le gestionnaire d'annonces"""

    def test_manager_initialization(self):
        """Test d'initialisation du manager"""
        manager = EbayListingManager()
        assert manager.parser is not None
        assert manager.generator is None  # Pas de clé API

    def test_manager_with_api_key(self):
        """Test d'initialisation avec clé API"""
        manager = EbayListingManager(openai_api_key="test-key")
        assert manager.generator is not None
        assert manager.generator.api_key == "test-key"

    def test_create_listings_from_directory(self):
        """Test de création d'annonces depuis un répertoire"""
        # Créer un répertoire temporaire avec des fichiers test
        with tempfile.TemporaryDirectory() as tmpdir:
            # Créer des fichiers test
            test_files = [
                "GUAD_71aB_150_38_1.png",
                "FRANCE_1234_25_10_2.jpg",
                "invalid.png",  # Ne devrait pas être parsé
            ]

            for filename in test_files:
                Path(tmpdir, filename).touch()

            # Créer les annonces
            manager = EbayListingManager()
            listings = manager.create_listings_from_directory(tmpdir)

            # Vérifier les résultats
            assert len(listings) == 2  # Seulement les 2 fichiers valides

            # Vérifier le premier
            guad_listing = next((l for l in listings if l.category == "GUAD"), None)
            assert guad_listing is not None
            assert guad_listing.catalog_number == "71aB"
            assert guad_listing.catalog_price == 150.0
            assert guad_listing.sale_price == 38.0

            # Vérifier le second
            france_listing = next((l for l in listings if l.category == "FRANCE"), None)
            assert france_listing is not None
            assert france_listing.catalog_number == "1234"
            assert france_listing.quantity == 2


class TestChatGPTGenerator:
    """Tests pour le générateur ChatGPT (sans appel API réel)"""

    def test_fallback_generation(self):
        """Test de la génération de fallback"""
        from src.core.ebay_exporter import ChatGPTGenerator

        generator = ChatGPTGenerator(api_key="fake-key")

        title, description = generator._generate_fallback(
            category="GUAD",
            catalog_number="71aB",
            country="Guadeloupe",
            catalog_price=150.0,
            year=1881,
            condition="oblitéré"
        )

        assert len(title) <= 80
        assert "Guadeloupe" in title
        assert "71aB" in title

        assert "<p>" in description
        assert "Guadeloupe" in description
        assert "71aB" in description

    def test_parse_response(self):
        """Test du parsing de réponse ChatGPT"""
        from src.core.ebay_exporter import ChatGPTGenerator

        generator = ChatGPTGenerator(api_key="fake-key")

        response = """TITRE: Timbre Guadeloupe YT 71aB 1881 - Oblitéré - Alphée Dubois
DESCRIPTION:
<p><b>Magnifique timbre de Guadeloupe</b></p>
<ul>
<li>Numéro Yvert & Tellier: 71aB</li>
<li>Année: 1881</li>
</ul>"""

        title, description = generator._parse_response(response)

        assert "Guadeloupe" in title
        assert "71aB" in title
        assert len(title) <= 80

        assert "<p>" in description
        assert "71aB" in description
