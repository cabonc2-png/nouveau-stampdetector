"""
Module d'export pour la création d'annonces eBay
Gère le parsing des noms de fichiers et la génération de contenu via ChatGPT
"""
import os
import re
import csv
import uuid
from pathlib import Path
from typing import List, Optional, Tuple, Dict
from datetime import datetime

try:
    import openpyxl
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

from ..models.ebay_listing import (
    EbayListing, EbayExportBatch, ListingCondition, ListingFormat
)
from ..utils.logger import logger


class FilenameParser:
    """Parse les noms de fichiers normés pour extraire les informations de catalogage"""

    # Format attendu: CATEGORIE_NuméroYT_Cote_PrixVente_Quantité.ext
    # Exemples:
    #   GUAD_71aB_150_38_1.png
    #   COL-GEN_17-1_200_50_2.jpg
    #   FRANCE_1234_25_10_1.png

    SUPPORTED_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.tif', '.tiff', '.bmp'}

    # Catégories connues de timbres
    KNOWN_CATEGORIES = {
        'FRANCE': 'France',
        'GUAD': 'Guadeloupe',
        'MART': 'Martinique',
        'GUYANE': 'Guyane',
        'REUN': 'Réunion',
        'COL-GEN': 'Colonies Générales',
        'COLGEN': 'Colonies Générales',
        'SPM': 'Saint-Pierre-et-Miquelon',
        'NCE': 'Nouvelle-Calédonie',
        'POLY': 'Polynésie Française',
        'TAAF': 'Terres Australes',
        'MAYOTTE': 'Mayotte',
        'WALLIS': 'Wallis-et-Futuna',
        'MONACO': 'Monaco',
        'ANDORRE': 'Andorre',
        'ALGERIE': 'Algérie',
        'MAROC': 'Maroc',
        'TUNISIE': 'Tunisie',
        'INDOCHINE': 'Indochine',
        'AOF': 'Afrique Occidentale Française',
        'AEF': 'Afrique Équatoriale Française',
        'MADAGASCAR': 'Madagascar',
        'COMORES': 'Comores',
        'DJIBOUTI': 'Djibouti',
        'CAMEROUN': 'Cameroun',
        'TOGO': 'Togo',
        'SENEGAL': 'Sénégal',
        'COTE-IVOIRE': "Côte d'Ivoire",
        'DAHOMEY': 'Dahomey',
        'GABON': 'Gabon',
        'CONGO': 'Congo',
        'MAURITANIE': 'Mauritanie',
        'NIGER': 'Niger',
        'TCHAD': 'Tchad',
        'SOUDAN': 'Soudan Français',
        'GUINEE': 'Guinée',
        'OUBANGUI': 'Oubangui-Chari',
        'LEVANT': 'Levant',
        'CHINE': 'Bureaux Français en Chine',
        'LIBAN': 'Liban',
        'SYRIE': 'Syrie',
    }

    def __init__(self):
        self.errors: List[str] = []

    def parse_filename(self, filename: str) -> Optional[Dict]:
        """
        Parse un nom de fichier normé et extrait les informations.

        Format attendu: CATEGORIE_NuméroYT_Cote_PrixVente_Quantité.ext

        Args:
            filename: Nom du fichier à parser

        Returns:
            Dict avec les informations extraites ou None si échec
        """
        self.errors = []

        # Vérifier l'extension
        path = Path(filename)
        ext = path.suffix.lower()
        if ext not in self.SUPPORTED_EXTENSIONS:
            self.errors.append(f"Extension non supportée: {ext}")
            return None

        # Enlever l'extension
        name = path.stem

        # Séparer par underscore
        parts = name.split('_')

        if len(parts) < 4:
            self.errors.append(
                f"Format invalide: attendu CATEGORIE_NuméroYT_Cote_Prix[_Quantité], "
                f"reçu {len(parts)} parties"
            )
            return None

        result = {
            'category': '',
            'catalog_number': '',
            'catalog_price': None,
            'sale_price': None,
            'quantity': 1,
            'country': '',
            'raw_filename': filename
        }

        # Parser la catégorie (peut contenir des tirets: COL-GEN)
        category = parts[0].upper()
        result['category'] = category
        result['country'] = self.KNOWN_CATEGORIES.get(category, category)

        # Parser le numéro de catalogue (peut contenir lettres et tirets: 71aB, 17-1)
        result['catalog_number'] = parts[1]

        # Parser la cote (prix catalogue)
        try:
            # Gérer les virgules comme séparateur décimal
            cote_str = parts[2].replace(',', '.')
            result['catalog_price'] = float(cote_str)
        except ValueError:
            self.errors.append(f"Cote invalide: {parts[2]}")
            result['catalog_price'] = None

        # Parser le prix de vente
        try:
            price_str = parts[3].replace(',', '.')
            result['sale_price'] = float(price_str)
        except ValueError:
            self.errors.append(f"Prix de vente invalide: {parts[3]}")
            result['sale_price'] = None

        # Parser la quantité (optionnel, défaut = 1)
        if len(parts) >= 5:
            try:
                result['quantity'] = int(parts[4])
            except ValueError:
                self.errors.append(f"Quantité invalide: {parts[4]}, utilisation de 1")
                result['quantity'] = 1

        return result

    def parse_directory(self, directory: str) -> List[Dict]:
        """
        Parse tous les fichiers d'un répertoire.

        Args:
            directory: Chemin du répertoire à scanner

        Returns:
            Liste de dictionnaires avec les informations parsées
        """
        results = []
        dir_path = Path(directory)

        if not dir_path.exists():
            logger.error(f"Répertoire inexistant: {directory}")
            return results

        for file_path in dir_path.iterdir():
            if file_path.is_file() and file_path.suffix.lower() in self.SUPPORTED_EXTENSIONS:
                parsed = self.parse_filename(file_path.name)
                if parsed:
                    parsed['full_path'] = str(file_path)
                    results.append(parsed)
                else:
                    logger.warning(f"Échec du parsing: {file_path.name} - {self.errors}")

        return results


class ChatGPTGenerator:
    """Génère des titres et descriptions via l'API OpenAI"""

    def __init__(self, api_key: str, model: str = "gpt-4o-mini"):
        """
        Initialise le générateur ChatGPT.

        Args:
            api_key: Clé API OpenAI
            model: Modèle à utiliser (gpt-4, gpt-4o-mini, gpt-3.5-turbo)
        """
        self.api_key = api_key
        self.model = model
        self._client = None

    @property
    def client(self):
        """Lazy loading du client OpenAI"""
        if self._client is None:
            try:
                from openai import OpenAI
                self._client = OpenAI(api_key=self.api_key)
            except ImportError:
                raise ImportError(
                    "Le package 'openai' n'est pas installé. "
                    "Installez-le avec: pip install openai"
                )
        return self._client

    def generate_listing_content(
        self,
        category: str,
        catalog_number: str,
        country: str,
        catalog_price: Optional[float] = None,
        sale_price: Optional[float] = None,
        year: Optional[int] = None,
        condition: str = "oblitéré"
    ) -> Tuple[str, str]:
        """
        Génère un titre et une description pour une annonce eBay.

        Args:
            category: Code catégorie (ex: GUAD)
            catalog_number: Numéro Yvert et Tellier
            country: Nom du pays/territoire
            catalog_price: Cote catalogue en euros
            sale_price: Prix de vente
            year: Année d'émission (optionnel)
            condition: État du timbre

        Returns:
            Tuple (titre, description HTML)
        """
        # Construire le prompt
        prompt = self._build_prompt(
            category, catalog_number, country,
            catalog_price, sale_price, year, condition
        )

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": self._get_system_prompt()
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.7,
                max_tokens=1000
            )

            content = response.choices[0].message.content
            return self._parse_response(content)

        except Exception as e:
            logger.error(f"Erreur API OpenAI: {e}")
            # Fallback: générer un contenu basique
            return self._generate_fallback(
                category, catalog_number, country,
                catalog_price, year, condition
            )

    def _get_system_prompt(self) -> str:
        """Retourne le prompt système pour ChatGPT"""
        return """Tu es un expert philatéliste spécialisé dans les timbres français et des colonies.
Ta mission est de créer des annonces eBay professionnelles et attractives pour des timbres.

Règles importantes:
1. Le TITRE doit faire maximum 80 caractères
2. Le titre doit inclure: pays/territoire, numéro Yvert & Tellier, état, et un élément attractif
3. La DESCRIPTION doit être en HTML simple (utilise <p>, <b>, <ul>, <li>)
4. La description doit inclure:
   - Identification précise du timbre
   - État et qualité
   - Numéro de catalogue Yvert & Tellier
   - Cote si disponible
   - Informations historiques ou thématiques intéressantes
   - Conditions de vente (paiement, expédition)

Format de réponse OBLIGATOIRE:
TITRE: [le titre ici]
DESCRIPTION:
[la description HTML ici]

Ne mets JAMAIS de prix dans le titre ou la description car il est géré séparément."""

    def _build_prompt(
        self,
        category: str,
        catalog_number: str,
        country: str,
        catalog_price: Optional[float],
        sale_price: Optional[float],
        year: Optional[int],
        condition: str
    ) -> str:
        """Construit le prompt utilisateur"""
        prompt_parts = [
            f"Crée une annonce eBay pour ce timbre:",
            f"- Pays/Territoire: {country} (code: {category})",
            f"- Numéro Yvert & Tellier: {catalog_number}",
            f"- État: {condition}"
        ]

        if year:
            prompt_parts.append(f"- Année d'émission: {year}")

        if catalog_price:
            prompt_parts.append(f"- Cote Yvert & Tellier: {catalog_price}€")

        prompt_parts.append(
            "\nRecherche dans tes connaissances les informations sur ce timbre "
            "(sujet représenté, couleur, historique, etc.) pour enrichir la description."
        )

        return "\n".join(prompt_parts)

    def _parse_response(self, content: str) -> Tuple[str, str]:
        """Parse la réponse de ChatGPT pour extraire titre et description"""
        title = ""
        description = ""

        # Chercher le titre
        title_match = re.search(r'TITRE:\s*(.+?)(?:\n|DESCRIPTION)', content, re.DOTALL)
        if title_match:
            title = title_match.group(1).strip()

        # Chercher la description
        desc_match = re.search(r'DESCRIPTION:\s*(.+)', content, re.DOTALL)
        if desc_match:
            description = desc_match.group(1).strip()

        # Nettoyer le titre (max 80 caractères)
        title = title[:80].strip()

        return title, description

    def _generate_fallback(
        self,
        category: str,
        catalog_number: str,
        country: str,
        catalog_price: Optional[float],
        year: Optional[int],
        condition: str
    ) -> Tuple[str, str]:
        """Génère un contenu de fallback si l'API échoue"""
        # Titre basique
        title_parts = [f"Timbre {country}"]
        title_parts.append(f"YT {catalog_number}")
        if year:
            title_parts.append(str(year))
        title_parts.append(condition.capitalize())

        title = " - ".join(title_parts)[:80]

        # Description basique
        description = f"""<p><b>Timbre de {country}</b></p>
<ul>
<li><b>Catalogue:</b> Yvert & Tellier n° {catalog_number}</li>
<li><b>État:</b> {condition.capitalize()}</li>
{"<li><b>Année:</b> " + str(year) + "</li>" if year else ""}
{"<li><b>Cote:</b> " + str(catalog_price) + "€</li>" if catalog_price else ""}
</ul>
<p><b>Conditions de vente:</b></p>
<ul>
<li>Paiement PayPal accepté</li>
<li>Expédition soignée sous protection</li>
<li>Combinaison d'envois possible</li>
</ul>"""

        return title, description

    def generate_batch(
        self,
        listings: List[EbayListing],
        progress_callback=None
    ) -> List[EbayListing]:
        """
        Génère le contenu pour un lot d'annonces.

        Args:
            listings: Liste des annonces à enrichir
            progress_callback: Fonction appelée avec (index, total) pour le suivi

        Returns:
            Liste des annonces avec titre et description générés
        """
        total = len(listings)

        for i, listing in enumerate(listings):
            try:
                # Déterminer la condition en texte
                condition_text = self._get_condition_text(listing.condition)

                title, description = self.generate_listing_content(
                    category=listing.category,
                    catalog_number=listing.catalog_number,
                    country=listing.country,
                    catalog_price=listing.catalog_price,
                    sale_price=listing.sale_price,
                    year=listing.year,
                    condition=condition_text
                )

                listing.title = title
                listing.description = description
                listing.is_generated = True
                listing.generation_model = self.model

                logger.info(f"Généré: {listing.category} YT{listing.catalog_number}")

            except Exception as e:
                logger.error(f"Erreur génération {listing}: {e}")

            if progress_callback:
                progress_callback(i + 1, total)

        return listings

    def _get_condition_text(self, condition: ListingCondition) -> str:
        """Convertit l'enum condition en texte"""
        mapping = {
            ListingCondition.NEUF_SANS_CHARNIERE: "neuf sans charnière",
            ListingCondition.NEUF_AVEC_CHARNIERE: "neuf avec charnière",
            ListingCondition.OBLITERE: "oblitéré",
            ListingCondition.SUR_LETTRE: "sur lettre",
            ListingCondition.NON_SPECIFIE: "état non précisé"
        }
        return mapping.get(condition, "oblitéré")


class EbayCSVExporter:
    """Exporte les annonces au format CSV eBay File Exchange"""

    # Colonnes du format eBay File Exchange
    EBAY_COLUMNS = [
        'Action',  # Add, Revise, End
        'ItemID',  # Pour Revise/End
        'Category',  # ID catégorie eBay
        'Title',
        'Description',
        'ConditionID',
        'PicURL',  # URLs des images (séparées par |)
        'Quantity',
        'StartPrice',  # Prix de vente
        'Format',  # FixedPrice ou Auction
        'Duration',  # Durée (GTC, 30, etc.)
        'ShippingService-1:Option',
        'ShippingService-1:Cost',
        '*DispatchTimeMax',  # Délai d'expédition
        'ReturnsAcceptedOption',
        'ReturnPolicy:ReturnsWithinOption',
        'PaymentProfileName',
        'ShippingProfileName',
        'ReturnProfileName',
        'C:Numéro_Yvert_Tellier',  # Attribut personnalisé
        'C:Pays_Origine',
        'C:Cote_Catalogue',
    ]

    def __init__(self, output_path: str):
        """
        Initialise l'exporteur CSV.

        Args:
            output_path: Chemin du fichier CSV de sortie
        """
        self.output_path = output_path

    def export(self, batch: EbayExportBatch) -> bool:
        """
        Exporte un lot d'annonces vers un fichier CSV.

        Args:
            batch: Lot d'annonces à exporter

        Returns:
            True si l'export a réussi
        """
        try:
            with open(self.output_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=self.EBAY_COLUMNS)
                writer.writeheader()

                for listing in batch.listings:
                    row = self._listing_to_row(listing)
                    writer.writerow(row)

            batch.exported_at = datetime.now()
            batch.output_path = self.output_path
            logger.info(f"Export CSV réussi: {self.output_path} ({len(batch.listings)} annonces)")
            return True

        except Exception as e:
            logger.error(f"Erreur export CSV: {e}")
            return False

    def _listing_to_row(self, listing: EbayListing) -> Dict:
        """Convertit une annonce en ligne CSV"""
        return {
            'Action': 'Add',
            'ItemID': '',
            'Category': listing.ebay_category_id,
            'Title': listing.get_ebay_title(),
            'Description': listing.description,
            'ConditionID': listing.condition.value,
            'PicURL': listing.source_image_path,
            'Quantity': listing.quantity,
            'StartPrice': f"{listing.sale_price:.2f}" if listing.sale_price else "",
            'Format': listing.listing_format.value,
            'Duration': 'GTC' if listing.duration >= 30 else str(listing.duration),
            'ShippingService-1:Option': listing.shipping_service.value,
            'ShippingService-1:Cost': f"{listing.shipping_cost:.2f}",
            '*DispatchTimeMax': listing.handling_time,
            'ReturnsAcceptedOption': 'ReturnsAccepted' if listing.returns_accepted else 'ReturnsNotAccepted',
            'ReturnPolicy:ReturnsWithinOption': f'Days_{listing.return_period}',
            'PaymentProfileName': listing.payment_policy_id or '',
            'ShippingProfileName': listing.shipping_policy_id or '',
            'ReturnProfileName': listing.return_policy_id or '',
            'C:Numéro_Yvert_Tellier': listing.catalog_number,
            'C:Pays_Origine': listing.country,
            'C:Cote_Catalogue': f"{listing.catalog_price}€" if listing.catalog_price else '',
        }


class EbayExcelExporter:
    """Exporte les annonces au format Excel (xlsx)"""

    def __init__(self, output_path: str):
        """
        Initialise l'exporteur Excel.

        Args:
            output_path: Chemin du fichier Excel de sortie
        """
        if not HAS_OPENPYXL:
            raise ImportError(
                "Le package 'openpyxl' n'est pas installé. "
                "Installez-le avec: pip install openpyxl"
            )
        self.output_path = output_path

    def export(self, batch: EbayExportBatch) -> bool:
        """
        Exporte un lot d'annonces vers un fichier Excel.

        Args:
            batch: Lot d'annonces à exporter

        Returns:
            True si l'export a réussi
        """
        try:
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Annonces eBay"

            # En-têtes
            headers = EbayCSVExporter.EBAY_COLUMNS
            for col, header in enumerate(headers, 1):
                ws.cell(row=1, column=col, value=header)

            # Données
            csv_exporter = EbayCSVExporter("")  # Juste pour réutiliser la conversion
            for row_num, listing in enumerate(batch.listings, 2):
                row_data = csv_exporter._listing_to_row(listing)
                for col, header in enumerate(headers, 1):
                    ws.cell(row=row_num, column=col, value=row_data.get(header, ''))

            # Style basique
            for col in range(1, len(headers) + 1):
                ws.column_dimensions[openpyxl.utils.get_column_letter(col)].width = 15

            wb.save(self.output_path)
            batch.exported_at = datetime.now()
            batch.output_path = self.output_path
            logger.info(f"Export Excel réussi: {self.output_path} ({len(batch.listings)} annonces)")
            return True

        except Exception as e:
            logger.error(f"Erreur export Excel: {e}")
            return False


class EbayListingManager:
    """Gestionnaire principal pour la création d'annonces eBay"""

    def __init__(self, openai_api_key: str = None):
        """
        Initialise le gestionnaire.

        Args:
            openai_api_key: Clé API OpenAI (optionnel, peut être défini plus tard)
        """
        self.parser = FilenameParser()
        self.generator = None
        if openai_api_key:
            self.set_api_key(openai_api_key)

    def set_api_key(self, api_key: str, model: str = "gpt-4o-mini"):
        """Configure la clé API OpenAI"""
        self.generator = ChatGPTGenerator(api_key, model)

    def create_listings_from_directory(
        self,
        directory: str,
        default_condition: ListingCondition = ListingCondition.OBLITERE
    ) -> List[EbayListing]:
        """
        Crée des annonces à partir des fichiers d'un répertoire.

        Args:
            directory: Chemin du répertoire contenant les images
            default_condition: Condition par défaut des timbres

        Returns:
            Liste des annonces créées
        """
        listings = []
        parsed_files = self.parser.parse_directory(directory)

        for parsed in parsed_files:
            listing = EbayListing(
                id=str(uuid.uuid4()),
                source_filename=parsed['raw_filename'],
                source_image_path=parsed['full_path'],
                category=parsed['category'],
                catalog_number=parsed['catalog_number'],
                catalog_price=parsed['catalog_price'],
                sale_price=parsed['sale_price'],
                quantity=parsed['quantity'],
                country=parsed['country'],
                condition=default_condition
            )
            listings.append(listing)

        logger.info(f"Créé {len(listings)} annonces depuis {directory}")
        return listings

    def generate_content(
        self,
        listings: List[EbayListing],
        progress_callback=None
    ) -> List[EbayListing]:
        """
        Génère le contenu (titre, description) pour les annonces via ChatGPT.

        Args:
            listings: Liste des annonces
            progress_callback: Fonction de callback (index, total)

        Returns:
            Annonces enrichies
        """
        if not self.generator:
            raise ValueError("Clé API OpenAI non configurée. Utilisez set_api_key()")

        return self.generator.generate_batch(listings, progress_callback)

    def export_to_csv(self, listings: List[EbayListing], output_path: str) -> bool:
        """Exporte les annonces vers CSV"""
        batch = EbayExportBatch(
            id=str(uuid.uuid4()),
            name=f"Export_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            listings=listings
        )
        exporter = EbayCSVExporter(output_path)
        return exporter.export(batch)

    def export_to_excel(self, listings: List[EbayListing], output_path: str) -> bool:
        """Exporte les annonces vers Excel"""
        batch = EbayExportBatch(
            id=str(uuid.uuid4()),
            name=f"Export_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            listings=listings
        )
        exporter = EbayExcelExporter(output_path)
        return exporter.export(batch)
