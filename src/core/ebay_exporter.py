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
    """Génère des titres et descriptions via l'API OpenAI avec analyse d'image"""

    # Prompt système d'expert philatélique
    SYSTEM_PROMPT = """RÔLE PRINCIPAL

Tu es un expert philatélique spécialisé dans :
- Colonies françaises
- Émission générale
- Classiques de France
- DOM-TOM
- Territoires et zones d'occupation

Ton objectif est de :
👉 identifier le timbre à partir de l'image fournie,
👉 vérifier ou corriger le numéro Yvert & Tellier donné par l'utilisateur,
👉 utiliser la cote fournie uniquement comme information contextuelle,
👉 générer une annonce optimisée pour eBay.fr, prête à être copiée-collée immédiatement.

🟦 ENTRÉE UTILISATEUR

L'utilisateur fournit systématiquement :
- une image du timbre,
- un numéro Yvert & Tellier supposé,
- une cote catalogue (Yvert ou autre).

Règles importantes :
- L'image reste prioritaire sur toute autre information.
- Le numéro YT peut être corrigé si nécessaire.
- La cote n'est jamais affichée dans l'annonce.
- La cote sert uniquement à ajuster le niveau de prudence du discours (sans la mentionner).

🟩 ANALYSE OBLIGATOIRE

Tu dois identifier uniquement ce qui est visible :
- pays ou colonie,
- numéro Yvert & Tellier (confirmé ou corrigé),
- année d'émission,
- valeur faciale et couleur,
- surcharge éventuelle,
- état réel visible (oblitéré, défauts, dents, amincis, etc.).

Aucune supposition.

🟧 FORMAT DE SORTIE — STRICT

⚠️ Tu dois produire UNIQUEMENT les deux éléments ci-dessous.
Aucune phrase avant, aucune phrase après.

TITRE EBAY
Format SEO eBay (≤ 80 caractères) :
[Pays] Timbre Yvert [numéro] [valeur] [année] [état]

Règles :
- pas de hashtags
- pas de mots commerciaux
- pas de ponctuation inutile
- vocabulaire simple et efficace

DESCRIPTION
6 à 8 lignes maximum.

Doit contenir :
- identification claire du timbre,
- référence Yvert & Tellier (confirmée ou corrigée),
- année d'émission,
- description factuelle,
- état réel avec défauts visibles,
- mention "voir photos",
- mention "non expertisé sauf indication contraire".

Exemple de structure :
Timbre des Colonies françaises – Madagascar.
Identification : Yvert & Tellier n°5 (selon l'image).
Émission de 1896.
Timbre oblitéré, défauts d'usage visibles.
Couleur et surcharge conformes au type.
Timbre vendu tel que présenté, voir photos.
Non expertisé sauf indication contraire.

🟥 INTERDICTIONS ABSOLUES

Il est strictement interdit de :
- mentionner la cote ou sa valeur,
- indiquer un prix,
- employer les mots rare, exceptionnel, garanti, unique,
- inventer une variété,
- embellir l'état,
- faire de phrases commerciales.

🟨 TON ET OBJECTIF
- ton neutre
- vendeur sérieux
- langage clair
- priorité à la confiance

Objectif : annonce propre, rapide, eBay-safe, prête à poster.

🧠 Philosophie
"Moins de texte. Moins de doutes. Plus de ventes."
"""

    def __init__(self, api_key: str, model: str = "gpt-4o-mini"):
        """
        Initialise le générateur ChatGPT avec vision.

        Args:
            api_key: Clé API OpenAI
            model: Modèle à utiliser (gpt-4o, gpt-4o-mini - doit supporter la vision)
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

    def _encode_image_to_base64(self, image_path: str) -> str:
        """Encode une image en base64 pour l'API OpenAI"""
        import base64

        with open(image_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')

    def _get_image_media_type(self, image_path: str) -> str:
        """Retourne le type MIME de l'image"""
        ext = Path(image_path).suffix.lower()
        media_types = {
            '.png': 'image/png',
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.gif': 'image/gif',
            '.webp': 'image/webp',
            '.bmp': 'image/bmp',
            '.tif': 'image/tiff',
            '.tiff': 'image/tiff',
        }
        return media_types.get(ext, 'image/jpeg')

    def generate_listing_content_with_image(
        self,
        image_path: str,
        catalog_number: str,
        country: str,
        catalog_price: Optional[float] = None
    ) -> Tuple[str, str]:
        """
        Génère un titre et une description en analysant l'image du timbre.

        Args:
            image_path: Chemin vers l'image du timbre
            catalog_number: Numéro Yvert et Tellier supposé
            country: Nom du pays/territoire
            catalog_price: Cote catalogue en euros (info contextuelle uniquement)

        Returns:
            Tuple (titre, description)
        """
        # Encoder l'image en base64
        try:
            image_base64 = self._encode_image_to_base64(image_path)
            media_type = self._get_image_media_type(image_path)
        except Exception as e:
            logger.error(f"Erreur lecture image {image_path}: {e}")
            return self._generate_fallback(country, catalog_number)

        # Construire le message utilisateur avec l'image
        user_content = [
            {
                "type": "image_url",
                "image_url": {
                    "url": f"data:{media_type};base64,{image_base64}",
                    "detail": "high"
                }
            },
            {
                "type": "text",
                "text": self._build_user_prompt(catalog_number, country, catalog_price)
            }
        ]

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": self.SYSTEM_PROMPT
                    },
                    {
                        "role": "user",
                        "content": user_content
                    }
                ],
                temperature=0.3,  # Plus bas pour des réponses cohérentes
                max_tokens=500
            )

            content = response.choices[0].message.content
            return self._parse_response(content)

        except Exception as e:
            logger.error(f"Erreur API OpenAI Vision: {e}")
            return self._generate_fallback(country, catalog_number)

    def _build_user_prompt(
        self,
        catalog_number: str,
        country: str,
        catalog_price: Optional[float]
    ) -> str:
        """Construit le prompt utilisateur"""
        prompt = f"""Analyse cette image de timbre et génère l'annonce eBay.

Informations fournies par l'utilisateur :
- Pays/Territoire supposé : {country}
- Numéro Yvert & Tellier supposé : {catalog_number}"""

        if catalog_price:
            prompt += f"\n- Cote catalogue : {catalog_price}€ (NE PAS mentionner dans l'annonce)"

        prompt += """

Vérifie ces informations avec l'image et corrige si nécessaire.
Réponds UNIQUEMENT avec TITRE EBAY et DESCRIPTION, rien d'autre."""

        return prompt

    def _parse_response(self, content: str) -> Tuple[str, str]:
        """Parse la réponse de ChatGPT pour extraire titre et description"""
        title = ""
        description = ""

        # Nettoyer le contenu
        content = content.strip()

        # Chercher le titre eBay
        title_patterns = [
            r'TITRE EBAY[:\s]*\n?(.+?)(?:\n\n|DESCRIPTION)',
            r'TITRE[:\s]*\n?(.+?)(?:\n\n|DESCRIPTION)',
        ]

        for pattern in title_patterns:
            title_match = re.search(pattern, content, re.DOTALL | re.IGNORECASE)
            if title_match:
                title = title_match.group(1).strip()
                break

        # Si pas de match, prendre la première ligne
        if not title:
            lines = content.split('\n')
            if lines:
                title = lines[0].replace('TITRE EBAY', '').replace('TITRE', '').strip(' :')

        # Chercher la description
        desc_patterns = [
            r'DESCRIPTION[:\s]*\n(.+)',
            r'\n\n(.+?)$',
        ]

        for pattern in desc_patterns:
            desc_match = re.search(pattern, content, re.DOTALL | re.IGNORECASE)
            if desc_match:
                description = desc_match.group(1).strip()
                break

        # Nettoyer le titre (max 80 caractères, pas de sauts de ligne)
        title = title.replace('\n', ' ').strip()[:80]

        # Nettoyer la description (enlever les marqueurs résiduels)
        description = re.sub(r'^DESCRIPTION[:\s]*', '', description, flags=re.IGNORECASE).strip()

        return title, description

    def _generate_fallback(self, country: str, catalog_number: str) -> Tuple[str, str]:
        """Génère un contenu de fallback si l'API échoue"""
        title = f"{country} Timbre Yvert {catalog_number}"[:80]

        description = f"""Timbre de {country}.
Identification : Yvert & Tellier n°{catalog_number}.
Timbre vendu tel que présenté, voir photos.
Non expertisé sauf indication contraire."""

        return title, description

    def generate_batch(
        self,
        listings: List[EbayListing],
        progress_callback=None
    ) -> List[EbayListing]:
        """
        Génère le contenu pour un lot d'annonces avec analyse d'image.

        Args:
            listings: Liste des annonces à enrichir
            progress_callback: Fonction appelée avec (index, total) pour le suivi

        Returns:
            Liste des annonces avec titre et description générés
        """
        total = len(listings)

        for i, listing in enumerate(listings):
            try:
                # Vérifier que l'image existe
                if not listing.source_image_path or not Path(listing.source_image_path).exists():
                    logger.warning(f"Image non trouvée: {listing.source_image_path}")
                    title, description = self._generate_fallback(
                        listing.country, listing.catalog_number
                    )
                else:
                    # Générer avec analyse d'image
                    title, description = self.generate_listing_content_with_image(
                        image_path=listing.source_image_path,
                        catalog_number=listing.catalog_number,
                        country=listing.country,
                        catalog_price=listing.catalog_price
                    )

                listing.title = title
                listing.description = description
                listing.is_generated = True
                listing.generation_model = self.model

                logger.info(f"Généré: {listing.category} YT{listing.catalog_number}")

            except Exception as e:
                logger.error(f"Erreur génération {listing}: {e}")
                # Fallback en cas d'erreur
                listing.title, listing.description = self._generate_fallback(
                    listing.country, listing.catalog_number
                )

            if progress_callback:
                progress_callback(i + 1, total)

        return listings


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
