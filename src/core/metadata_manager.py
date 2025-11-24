"""
Gestionnaire de métadonnées EXIF pour les images de timbres
Injecte les informations de catalogage dans les PNG
"""
import piexif
from PIL import Image
from datetime import datetime
from typing import Optional, Dict, Any
from pathlib import Path

from ..models.stamp import Stamp, StampLabel
from ..utils.logger import logger


class MetadataManager:
    """Gestionnaire de métadonnées EXIF"""

    @staticmethod
    def inject_metadata(
        image_path: Path,
        stamp: Stamp
    ) -> bool:
        """
        Injecte les métadonnées EXIF dans une image PNG

        Args:
            image_path: Chemin vers l'image
            stamp: Objet Stamp contenant les métadonnées

        Returns:
            True si succès
        """
        try:
            # Charger l'image
            img = Image.open(image_path)

            # Créer les données EXIF
            exif_dict = MetadataManager._create_exif_dict(stamp)

            # Convertir en bytes
            exif_bytes = piexif.dump(exif_dict)

            # Sauvegarder avec les métadonnées
            img.save(image_path, "PNG", exif=exif_bytes)

            logger.debug(f"Métadonnées EXIF injectées dans {image_path}")
            return True

        except Exception as e:
            logger.error(f"Erreur lors de l'injection des métadonnées : {e}", exc_info=True)
            return False

    @staticmethod
    def _create_exif_dict(stamp: Stamp) -> Dict[str, Any]:
        """
        Crée un dictionnaire EXIF à partir des données du timbre

        EXIF Tags utilisés:
        - ImageDescription: Description générale
        - DateTime: Date du scan
        - XResolution/YResolution: DPI
        - UserComment: Notes utilisateur
        - Copyright: Informations de catalogage
        """
        exif_dict = {
            "0th": {},
            "Exif": {},
            "GPS": {},
            "1st": {},
            "thumbnail": None
        }

        # === Section 0th (IFD principale) ===

        # Description de l'image
        description_parts = []
        if stamp.label and stamp.label.is_valid():
            description_parts.append(f"Timbre {stamp.label.category}")
            if stamp.label.year:
                description_parts.append(f"({stamp.label.year})")
            description_parts.append(f"YT {stamp.label.catalog_number}")

        description = " ".join(description_parts) if description_parts else "Timbre postal"
        exif_dict["0th"][piexif.ImageIFD.ImageDescription] = description.encode('utf-8')

        # Date et heure du scan
        datetime_str = stamp.scan_date.strftime("%Y:%m:%d %H:%M:%S")
        exif_dict["0th"][piexif.ImageIFD.DateTime] = datetime_str.encode('utf-8')

        # Résolution (DPI)
        exif_dict["0th"][piexif.ImageIFD.XResolution] = (stamp.scan_dpi, 1)
        exif_dict["0th"][piexif.ImageIFD.YResolution] = (stamp.scan_dpi, 1)
        exif_dict["0th"][piexif.ImageIFD.ResolutionUnit] = 2  # pouces

        # Logiciel utilisé
        exif_dict["0th"][piexif.ImageIFD.Software] = b"StampDetector NG v1.0"

        # Copyright / Informations de catalogage
        if stamp.label and stamp.label.is_valid():
            copyright_info = f"Catalogue Yvert & Tellier - {stamp.label.category} {stamp.label.catalog_number}"
            if stamp.label.catalog_price:
                copyright_info += f" - Cote: {stamp.label.catalog_price}€"
            exif_dict["0th"][piexif.ImageIFD.Copyright] = copyright_info.encode('utf-8')

        # === Section Exif (sous-IFD) ===

        # Date de création originale
        exif_dict["Exif"][piexif.ExifIFD.DateTimeOriginal] = datetime_str.encode('utf-8')

        # Notes utilisateur (format JSON pour structurer les données)
        user_comment = MetadataManager._create_user_comment(stamp)
        exif_dict["Exif"][piexif.ExifIFD.UserComment] = user_comment.encode('utf-8')

        return exif_dict

    @staticmethod
    def _create_user_comment(stamp: Stamp) -> str:
        """
        Crée un commentaire utilisateur structuré au format JSON

        Contient toutes les métadonnées détaillées :
        - Catégorie, année, numéro YT
        - Cote et prix de vente
        - Confiance OCR
        - Notes personnalisées
        """
        import json

        data = {
            "source": "StampDetector NG",
            "scan_dpi": stamp.scan_dpi,
            "scan_date": stamp.scan_date.isoformat(),
        }

        if stamp.label:
            data["catalog"] = {
                "category": stamp.label.category,
                "year": stamp.label.year,
                "yvert_tellier_number": stamp.label.catalog_number,
                "catalog_price_eur": stamp.label.catalog_price,
                "sale_price_eur": stamp.label.sale_price,
                "ocr_confidence": round(stamp.label.ocr_confidence, 3)
            }

        if stamp.user_notes:
            data["notes"] = stamp.user_notes

        if stamp.rotation_angle != 0:
            data["rotation_applied"] = round(stamp.rotation_angle, 2)

        return json.dumps(data, ensure_ascii=False)

    @staticmethod
    def read_metadata(image_path: Path) -> Optional[Dict[str, Any]]:
        """
        Lit les métadonnées EXIF d'une image

        Returns:
            Dictionnaire avec les métadonnées ou None
        """
        try:
            img = Image.open(image_path)

            if "exif" not in img.info:
                logger.debug(f"Aucune métadonnée EXIF dans {image_path}")
                return None

            exif_dict = piexif.load(img.info["exif"])

            # Extraire les informations importantes
            metadata = {}

            # Description
            if piexif.ImageIFD.ImageDescription in exif_dict["0th"]:
                metadata["description"] = exif_dict["0th"][piexif.ImageIFD.ImageDescription].decode('utf-8')

            # Date
            if piexif.ImageIFD.DateTime in exif_dict["0th"]:
                metadata["datetime"] = exif_dict["0th"][piexif.ImageIFD.DateTime].decode('utf-8')

            # DPI
            if piexif.ImageIFD.XResolution in exif_dict["0th"]:
                dpi_tuple = exif_dict["0th"][piexif.ImageIFD.XResolution]
                metadata["dpi"] = dpi_tuple[0] // dpi_tuple[1] if dpi_tuple[1] != 0 else dpi_tuple[0]

            # Commentaire utilisateur (JSON)
            if piexif.ExifIFD.UserComment in exif_dict["Exif"]:
                import json
                comment_str = exif_dict["Exif"][piexif.ExifIFD.UserComment].decode('utf-8')
                try:
                    metadata["user_data"] = json.loads(comment_str)
                except:
                    metadata["user_data"] = comment_str

            return metadata

        except Exception as e:
            logger.error(f"Erreur lors de la lecture des métadonnées : {e}")
            return None

    @staticmethod
    def update_user_notes(image_path: Path, notes: str) -> bool:
        """
        Met à jour uniquement les notes utilisateur dans une image existante

        Args:
            image_path: Chemin vers l'image
            notes: Nouvelles notes

        Returns:
            True si succès
        """
        try:
            img = Image.open(image_path)

            # Charger les EXIF existantes
            if "exif" in img.info:
                exif_dict = piexif.load(img.info["exif"])
            else:
                # Créer un dictionnaire EXIF minimal
                exif_dict = {
                    "0th": {},
                    "Exif": {},
                    "GPS": {},
                    "1st": {},
                    "thumbnail": None
                }

            # Récupérer le commentaire existant et le mettre à jour
            if piexif.ExifIFD.UserComment in exif_dict["Exif"]:
                import json
                comment_str = exif_dict["Exif"][piexif.ExifIFD.UserComment].decode('utf-8')
                try:
                    user_data = json.loads(comment_str)
                    user_data["notes"] = notes
                    new_comment = json.dumps(user_data, ensure_ascii=False)
                except:
                    # Si le format n'est pas JSON, créer un nouveau
                    user_data = {"notes": notes}
                    new_comment = json.dumps(user_data, ensure_ascii=False)
            else:
                user_data = {"notes": notes}
                new_comment = json.dumps(user_data, ensure_ascii=False)

            exif_dict["Exif"][piexif.ExifIFD.UserComment] = new_comment.encode('utf-8')

            # Sauvegarder
            exif_bytes = piexif.dump(exif_dict)
            img.save(image_path, "PNG", exif=exif_bytes)

            logger.debug(f"Notes utilisateur mises à jour dans {image_path}")
            return True

        except Exception as e:
            logger.error(f"Erreur lors de la mise à jour des notes : {e}")
            return False
