"""
Modèle de données pour une annonce eBay de timbre
"""
from dataclasses import dataclass, field
from typing import Optional, List
from datetime import datetime
from enum import Enum


class ListingCondition(Enum):
    """Condition du timbre selon les standards eBay"""
    NEUF_SANS_CHARNIERE = "1000"  # Mint Never Hinged (MNH)
    NEUF_AVEC_CHARNIERE = "1500"  # Mint Hinged (MH)
    OBLITERE = "3000"  # Used
    SUR_LETTRE = "4000"  # On Cover
    NON_SPECIFIE = "1750"  # Seller refurbished / Unspecified


class ListingFormat(Enum):
    """Format de vente eBay"""
    PRIX_FIXE = "FixedPrice"
    ENCHERES = "Auction"


class ShippingOption(Enum):
    """Options d'expédition"""
    LETTRE_VERTE = "FR_LetterTracked"
    LETTRE_SUIVIE = "FR_TrackedLetter"
    COLISSIMO = "FR_Colissimo"
    MONDIAL_RELAY = "FR_MondialRelay"


@dataclass
class EbayListing:
    """Représente une annonce eBay pour un timbre"""

    # Identifiant interne
    id: str = ""

    # Informations du fichier source
    source_filename: str = ""
    source_image_path: str = ""

    # Informations de catalogage (extraites du nom de fichier)
    category: str = ""  # Ex: "GUAD", "FRANCE", "COL GEN"
    catalog_number: str = ""  # Numéro Yvert et Tellier
    catalog_price: Optional[float] = None  # Cote en euros
    sale_price: Optional[float] = None  # Prix de vente en euros
    quantity: int = 1  # Nombre d'exemplaires
    year: Optional[int] = None  # Année d'émission

    # Contenu généré par ChatGPT
    title: str = ""  # Titre eBay (max 80 caractères)
    description: str = ""  # Description HTML de l'annonce

    # Informations supplémentaires pour la description
    country: str = ""  # Pays d'origine du timbre
    theme: str = ""  # Thème du timbre (personnage, paysage, etc.)
    color: str = ""  # Couleur(s) du timbre
    perforation: str = ""  # Type de dentelure
    printing_type: str = ""  # Type d'impression

    # Paramètres eBay
    condition: ListingCondition = ListingCondition.OBLITERE
    listing_format: ListingFormat = ListingFormat.PRIX_FIXE
    duration: int = 30  # Durée en jours (GTC = Good Till Cancelled)

    # Catégorie eBay
    ebay_category_id: str = "260"  # 260 = Timbres France
    ebay_store_category: str = ""  # Catégorie boutique vendeur

    # Expédition
    shipping_service: ShippingOption = ShippingOption.LETTRE_SUIVIE
    shipping_cost: float = 1.50  # Frais de port en euros
    handling_time: int = 3  # Délai d'expédition en jours

    # Politique vendeur
    returns_accepted: bool = True
    return_period: int = 14  # Jours pour retour
    payment_policy_id: str = ""  # ID politique de paiement eBay
    shipping_policy_id: str = ""  # ID politique d'expédition eBay
    return_policy_id: str = ""  # ID politique de retour eBay

    # Métadonnées
    created_at: datetime = field(default_factory=datetime.now)
    is_generated: bool = False  # True si titre/description générés par IA
    generation_model: str = ""  # Modèle utilisé (gpt-4, gpt-3.5-turbo, etc.)

    # Statut
    is_validated: bool = False
    is_exported: bool = False
    ebay_item_id: str = ""  # ID de l'annonce après publication

    def get_ebay_title(self) -> str:
        """Retourne le titre formaté pour eBay (max 80 caractères)"""
        if self.title:
            return self.title[:80]
        # Fallback: titre basique
        basic_title = f"Timbre {self.category} YT {self.catalog_number}"
        if self.year:
            basic_title += f" {self.year}"
        return basic_title[:80]

    def get_condition_name(self) -> str:
        """Retourne le nom lisible de la condition"""
        names = {
            ListingCondition.NEUF_SANS_CHARNIERE: "Neuf sans charnière (MNH)",
            ListingCondition.NEUF_AVEC_CHARNIERE: "Neuf avec charnière (MH)",
            ListingCondition.OBLITERE: "Oblitéré",
            ListingCondition.SUR_LETTRE: "Sur lettre/document",
            ListingCondition.NON_SPECIFIE: "Non spécifié"
        }
        return names.get(self.condition, "Non spécifié")

    def validate(self) -> List[str]:
        """Valide les champs obligatoires et retourne les erreurs"""
        errors = []

        if not self.source_image_path:
            errors.append("Chemin de l'image source manquant")
        if not self.title or len(self.title) < 10:
            errors.append("Titre trop court (minimum 10 caractères)")
        if len(self.title) > 80:
            errors.append("Titre trop long (maximum 80 caractères)")
        if not self.description:
            errors.append("Description manquante")
        if not self.sale_price or self.sale_price <= 0:
            errors.append("Prix de vente invalide")
        if self.quantity < 1:
            errors.append("Quantité invalide")
        if not self.catalog_number:
            errors.append("Numéro de catalogue manquant")

        return errors

    def __str__(self) -> str:
        return f"EbayListing({self.category} YT{self.catalog_number} - {self.sale_price}€)"


@dataclass
class EbayExportBatch:
    """Représente un lot d'annonces à exporter vers eBay"""

    id: str = ""
    name: str = ""
    listings: List[EbayListing] = field(default_factory=list)

    # Paramètres d'export
    output_format: str = "csv"  # csv ou xlsx
    output_path: str = ""

    # Statistiques
    total_listings: int = 0
    successful_generations: int = 0
    failed_generations: int = 0

    # Métadonnées
    created_at: datetime = field(default_factory=datetime.now)
    exported_at: Optional[datetime] = None

    def add_listing(self, listing: EbayListing):
        """Ajoute une annonce au lot"""
        self.listings.append(listing)
        self.total_listings = len(self.listings)

    def get_total_value(self) -> float:
        """Retourne la valeur totale du lot"""
        return sum(
            (l.sale_price or 0) * l.quantity
            for l in self.listings
        )

    def get_validation_summary(self) -> dict:
        """Retourne un résumé de validation du lot"""
        valid = 0
        invalid = 0
        errors = []

        for listing in self.listings:
            listing_errors = listing.validate()
            if listing_errors:
                invalid += 1
                errors.append({
                    "listing": str(listing),
                    "errors": listing_errors
                })
            else:
                valid += 1

        return {
            "total": len(self.listings),
            "valid": valid,
            "invalid": invalid,
            "errors": errors
        }
