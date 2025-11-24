"""
Modèle pour les sessions de scan
"""
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional
from datetime import datetime
from .stamp import Stamp
from .profile import ScanProfile


@dataclass
class ScanSession:
    """Représente une session de scan complète"""
    # Identifiant unique
    id: str = ""

    # Informations de base
    name: str = ""
    source_image_path: str = ""
    output_directory: str = ""

    # Profil utilisé
    profile: Optional[ScanProfile] = None

    # Timbres détectés
    stamps: List[Stamp] = field(default_factory=list)

    # Métadonnées de session
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    duration_seconds: float = 0.0

    # Statistiques
    total_stamps_detected: int = 0
    total_stamps_saved: int = 0
    ocr_success_count: int = 0
    ocr_failure_count: int = 0

    # Statut
    status: str = "pending"  # pending, processing, completed, failed

    # Notes utilisateur
    notes: str = ""

    def __post_init__(self):
        if not self.name:
            self.name = f"Session {self.created_at.strftime('%Y-%m-%d %H:%M')}"

    def add_stamp(self, stamp: Stamp):
        """Ajoute un timbre à la session"""
        self.stamps.append(stamp)
        self.total_stamps_detected = len(self.stamps)

        # Mettre à jour les stats OCR
        if stamp.label and stamp.label.is_valid():
            self.ocr_success_count += 1
        else:
            self.ocr_failure_count += 1

    def mark_completed(self):
        """Marque la session comme complétée"""
        self.status = "completed"
        self.completed_at = datetime.now()
        if self.created_at:
            delta = self.completed_at - self.created_at
            self.duration_seconds = delta.total_seconds()

    def mark_failed(self):
        """Marque la session comme échouée"""
        self.status = "failed"
        self.completed_at = datetime.now()

    def get_success_rate(self) -> float:
        """Retourne le taux de succès OCR (0.0 à 1.0)"""
        total = self.ocr_success_count + self.ocr_failure_count
        if total == 0:
            return 0.0
        return self.ocr_success_count / total

    def to_dict(self) -> Dict[str, Any]:
        """Convertit la session en dictionnaire (pour DB)"""
        data = {
            'id': self.id,
            'name': self.name,
            'source_image_path': self.source_image_path,
            'output_directory': self.output_directory,
            'profile_id': self.profile.id if self.profile else None,
            'created_at': self.created_at.isoformat(),
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'duration_seconds': self.duration_seconds,
            'total_stamps_detected': self.total_stamps_detected,
            'total_stamps_saved': self.total_stamps_saved,
            'ocr_success_count': self.ocr_success_count,
            'ocr_failure_count': self.ocr_failure_count,
            'status': self.status,
            'notes': self.notes
        }
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any], profile: Optional[ScanProfile] = None) -> 'ScanSession':
        """Crée une session depuis un dictionnaire"""
        # Convertir les ISO strings en datetime
        if 'created_at' in data and isinstance(data['created_at'], str):
            data['created_at'] = datetime.fromisoformat(data['created_at'])
        if 'completed_at' in data and data['completed_at']:
            if isinstance(data['completed_at'], str):
                data['completed_at'] = datetime.fromisoformat(data['completed_at'])

        # Retirer les champs non présents dans le constructeur
        data.pop('profile_id', None)

        session = cls(**data)
        session.profile = profile
        return session

    def __str__(self) -> str:
        return f"{self.name} - {self.total_stamps_detected} timbres - {self.status}"
