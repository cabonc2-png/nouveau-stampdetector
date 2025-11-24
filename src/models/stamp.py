"""
Modèle de données pour un timbre détecté
"""
from dataclasses import dataclass, field
from typing import Optional, Tuple
from datetime import datetime


@dataclass
class StampLabel:
    """Étiquette de catalogage détectée par OCR"""
    category: str = ""  # Ex: "GUAD", "COL GEN"
    year: Optional[int] = None  # Ex: 1881
    catalog_number: str = ""  # Ex: "71aB", "17-1"
    catalog_price: Optional[float] = None  # Cote en euros
    sale_price: Optional[float] = None  # Prix de vente en euros
    ocr_confidence: float = 0.0  # Confiance OCR (0.0 à 1.0)
    raw_text: str = ""  # Texte brut détecté par l'OCR

    def is_valid(self) -> bool:
        """Vérifie si l'étiquette contient les informations minimales"""
        return bool(self.category and self.catalog_number)

    def __str__(self) -> str:
        parts = [self.category]
        if self.year:
            parts.append(str(self.year))
        parts.append(f"YT{self.catalog_number}")
        if self.catalog_price:
            parts.append(f"{self.catalog_price}€")
        return " - ".join(parts)


@dataclass
class Stamp:
    """Représente un timbre détecté sur une planche"""
    # Identifiant unique
    id: str = ""

    # Position sur l'image source (x, y, width, height)
    bbox: Tuple[int, int, int, int] = (0, 0, 0, 0)

    # Image du timbre découpé (array numpy ou None)
    image: Optional[any] = None  # np.ndarray

    # Angle de rotation détecté (en degrés)
    rotation_angle: float = 0.0

    # Étiquette de catalogage
    label: Optional[StampLabel] = None

    # Métadonnées
    scan_date: datetime = field(default_factory=datetime.now)
    scan_dpi: int = 600
    user_notes: str = ""

    # Chemin du fichier de sortie (après sauvegarde)
    output_path: Optional[str] = None

    # Statut de validation manuelle
    is_validated: bool = False
    is_manually_added: bool = False  # Ajouté manuellement par l'utilisateur

    def get_filename(self) -> str:
        """Génère un nom de fichier basé sur l'étiquette ou un fallback"""
        if self.label and self.label.is_valid():
            from ..utils.validators import format_filename_from_metadata
            return format_filename_from_metadata(
                self.label.category,
                self.label.catalog_number,
                self.label.year,
                self.label.catalog_price
            )
        else:
            # Fallback: utiliser l'ID ou timestamp
            timestamp = self.scan_date.strftime("%Y%m%d_%H%M%S")
            return f"stamp_{self.id}_{timestamp}.png"

    def get_center(self) -> Tuple[int, int]:
        """Retourne le centre du timbre"""
        x, y, w, h = self.bbox
        return (x + w // 2, y + h // 2)

    def get_area(self) -> int:
        """Retourne l'aire du timbre en pixels"""
        _, _, w, h = self.bbox
        return w * h

    def __str__(self) -> str:
        x, y, w, h = self.bbox
        label_str = str(self.label) if self.label else "Pas d'étiquette"
        return f"Stamp(bbox=({x},{y},{w},{h}), label={label_str})"
