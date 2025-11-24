"""
Modèle pour les profils de scan
"""
from dataclasses import dataclass, asdict
from typing import Dict, Any
from datetime import datetime


@dataclass
class ScanProfile:
    """Profil de configuration pour un scan"""
    # Identifiant et nom
    id: str = ""
    name: str = "Nouveau profil"

    # Paramètres de scan
    dpi: int = 600
    color_mode: str = "color"  # color, grayscale, bw

    # Paramètres de détection
    auto_rotation: bool = True
    margin_mm: float = 1.0
    min_stamp_size_mm: float = 15.0  # Taille minimale d'un timbre
    max_stamp_size_mm: float = 60.0  # Taille maximale

    # Paramètres de compression
    compression_quality: int = 95
    max_file_size_mb: int = 10

    # Paramètres OCR
    enable_ocr: bool = True
    ocr_engine: str = "easyocr"  # easyocr, tesseract, google, azure
    ocr_confidence_threshold: float = 0.7

    # Métadonnées
    created_at: datetime = None
    last_used: datetime = None
    use_count: int = 0

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.last_used is None:
            self.last_used = datetime.now()

    def to_dict(self) -> Dict[str, Any]:
        """Convertit le profil en dictionnaire (pour JSON/DB)"""
        data = asdict(self)
        # Convertir les datetime en ISO string
        data['created_at'] = self.created_at.isoformat()
        data['last_used'] = self.last_used.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ScanProfile':
        """Crée un profil depuis un dictionnaire"""
        # Convertir les ISO strings en datetime
        if 'created_at' in data and isinstance(data['created_at'], str):
            data['created_at'] = datetime.fromisoformat(data['created_at'])
        if 'last_used' in data and isinstance(data['last_used'], str):
            data['last_used'] = datetime.fromisoformat(data['last_used'])
        return cls(**data)

    def increment_use(self):
        """Incrémente le compteur d'utilisation"""
        self.use_count += 1
        self.last_used = datetime.now()

    def __str__(self) -> str:
        return f"{self.name} ({self.dpi} DPI)"


# Profils prédéfinis
DEFAULT_PROFILES = {
    "high_quality": ScanProfile(
        id="high_quality",
        name="Haute qualité",
        dpi=1200,
        compression_quality=98,
        max_file_size_mb=15
    ),
    "standard": ScanProfile(
        id="standard",
        name="Standard",
        dpi=600,
        compression_quality=95,
        max_file_size_mb=10
    ),
    "fast": ScanProfile(
        id="fast",
        name="Rapide",
        dpi=300,
        compression_quality=90,
        max_file_size_mb=5,
        enable_ocr=True
    )
}
