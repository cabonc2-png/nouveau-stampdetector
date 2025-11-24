"""
Validateurs pour StampDetector NG
Fonctions de validation pour les entrées utilisateur et les données
"""
import re
from pathlib import Path
from typing import Optional, Tuple


def validate_dpi(dpi: int) -> bool:
    """Valide une valeur DPI"""
    return dpi in [150, 300, 600, 1200]


def validate_file_path(file_path: str) -> bool:
    """Valide qu'un chemin de fichier existe et est une image"""
    try:
        path = Path(file_path)
        if not path.exists() or not path.is_file():
            return False

        # Vérifier l'extension
        valid_extensions = {'.jpg', '.jpeg', '.png', '.tiff', '.tif', '.bmp'}
        return path.suffix.lower() in valid_extensions
    except Exception:
        return False


def validate_output_dir(dir_path: str) -> Tuple[bool, Optional[str]]:
    """
    Valide un dossier de sortie
    Returns: (is_valid, error_message)
    """
    try:
        path = Path(dir_path)

        # Si le dossier n'existe pas, essayer de le créer
        if not path.exists():
            try:
                path.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                return False, f"Impossible de créer le dossier : {e}"

        # Vérifier qu'on peut écrire dedans
        if not path.is_dir():
            return False, "Le chemin n'est pas un dossier"

        # Tester les permissions d'écriture
        test_file = path / ".write_test"
        try:
            test_file.touch()
            test_file.unlink()
        except Exception:
            return False, "Pas de permission d'écriture dans ce dossier"

        return True, None
    except Exception as e:
        return False, str(e)


def sanitize_filename(filename: str) -> str:
    """
    Nettoie un nom de fichier pour être compatible Windows
    Remplace les caractères invalides par des underscores
    """
    # Caractères interdits sous Windows
    invalid_chars = r'[<>:"/\\|?*]'
    # Remplacer par underscore
    sanitized = re.sub(invalid_chars, '_', filename)

    # Remplacer les espaces par underscores aussi
    sanitized = sanitized.replace(' ', '_')

    # Limiter la longueur (Windows max = 255)
    if len(sanitized) > 200:  # Garder de la marge pour l'extension
        sanitized = sanitized[:200]

    return sanitized


def parse_price(price_str: str) -> Optional[float]:
    """
    Parse un prix depuis une chaîne (ex: "150€", "38 €", "150")
    Returns: montant en float ou None si invalide
    """
    try:
        # Retirer le symbole € et les espaces
        clean = price_str.replace('€', '').replace('E', '').strip()

        # Remplacer la virgule par un point
        clean = clean.replace(',', '.')

        return float(clean)
    except Exception:
        return None


def parse_year(year_str: str) -> Optional[int]:
    """
    Parse une année depuis une chaîne
    Returns: année en int ou None si invalide
    """
    try:
        year = int(year_str.strip())
        # Valider que c'est une année raisonnable pour des timbres
        if 1800 <= year <= 2100:
            return year
        return None
    except Exception:
        return None


def validate_catalog_number(catalog_num: str) -> bool:
    """
    Valide un numéro de catalogue Yvert & Tellier
    Peut contenir des chiffres, lettres, tirets (ex: 71aB, 17-1)
    """
    if not catalog_num:
        return False

    # Pattern: au moins un chiffre, peut contenir lettres, tirets
    pattern = r'^[0-9]+[a-zA-Z0-9\-]*$'
    return bool(re.match(pattern, catalog_num))


def validate_category(category: str) -> bool:
    """
    Valide une catégorie de timbre
    Peut contenir lettres, chiffres, espaces, tirets
    """
    if not category or len(category) > 50:
        return False

    # Pattern: lettres, chiffres, espaces, tirets
    pattern = r'^[a-zA-Z0-9\s\-]+$'
    return bool(re.match(pattern, category))


def format_filename_from_metadata(
    category: str,
    catalog_num: str,
    year: Optional[int] = None,
    price: Optional[float] = None
) -> str:
    """
    Génère un nom de fichier formaté depuis les métadonnées
    Format: {CATEGORIE}_YT{NUMERO}_{ANNEE}_{PRIX}.png
    Exemple: GUAD_YT71aB_1881_150E.png
    """
    parts = []

    # Catégorie (nettoyée)
    clean_category = sanitize_filename(category.upper())
    parts.append(clean_category)

    # Numéro YT
    clean_catalog = sanitize_filename(catalog_num)
    parts.append(f"YT{clean_catalog}")

    # Année (optionnelle)
    if year:
        parts.append(str(year))

    # Prix (optionnel)
    if price:
        # Convertir en entier si c'est un nombre rond
        if price == int(price):
            price_str = f"{int(price)}E"
        else:
            price_str = f"{price:.2f}E".replace('.', '_')
        parts.append(price_str)

    filename = "_".join(parts) + ".png"
    return filename
