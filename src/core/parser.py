"""
Parser pour analyser les étiquettes de catalogage
Extrait les informations structurées du texte OCR
"""
import re
from typing import Optional, List, Tuple
from ..models.stamp import StampLabel
from ..utils.logger import logger
from ..utils.validators import parse_price, parse_year, validate_catalog_number


class LabelParser:
    """Parser intelligent pour les étiquettes de catalogage"""

    # Patterns regex pour l'extraction
    YEAR_PATTERN = r'\b(18\d{2}|19\d{2}|20\d{2})\b'
    PRICE_PATTERN = r'(\d+(?:[.,]\d+)?)\s*[€E]'
    CATALOG_PATTERN = r'\b(\d+[a-zA-Z]*(?:-\d+)?)\b'

    # Catégories connues (à étendre selon les besoins)
    KNOWN_CATEGORIES = [
        'GUAD', 'GUADELOUPE',
        'COL GEN', 'COL-GEN', 'COLGEN', 'COLONIES GENERALES',
        'MART', 'MARTINIQUE',
        'REUN', 'REUNION',
        'GUYANE',
        'NC', 'NOUVELLE-CALEDONIE',
        'PF', 'POLYNESIE',
        'SPM', 'ST-PIERRE',
        'WALLIS',
        'COTE D\'IVOIRE',
        'SENEGAL',
        'MADAGASCAR',
        'INDOCHINE',
        'AEF', 'AOF',
        'FRANCE'
    ]

    def __init__(self):
        pass

    def parse_label_text(self, text: str, ocr_confidence: float) -> StampLabel:
        """
        Parse le texte OCR pour extraire les informations structurées

        Format attendu (ligne par ligne):
        1. Catégorie (ex: "GUAD", "COL GEN")
        2. Année optionnelle (ex: "1871", "1881")
        3. Numéro YT (ex: "71aB", "17-1")
        4. Cote (ex: "150€", "160€")
        5. Prix de vente (ex: "38€", "36€")

        Args:
            text: Texte brut de l'OCR
            ocr_confidence: Score de confiance de l'OCR

        Returns:
            StampLabel avec les informations extraites
        """
        label = StampLabel(
            raw_text=text,
            ocr_confidence=ocr_confidence
        )

        # Nettoyer le texte
        text = text.strip()
        lines = [line.strip() for line in text.split('\n') if line.strip()]

        if not lines:
            return label

        logger.debug(f"Parsing de {len(lines)} lignes : {lines}")

        # Extraire les informations ligne par ligne
        label.category = self._extract_category(lines)
        label.year = self._extract_year(text)
        label.catalog_number = self._extract_catalog_number(lines, label.category)

        # Extraire les prix (deux occurrences attendues : cote et prix de vente)
        prices = self._extract_prices(text)
        if len(prices) >= 1:
            label.catalog_price = prices[0]
        if len(prices) >= 2:
            label.sale_price = prices[1]

        logger.debug(f"Résultat du parsing : {label}")
        return label

    def _extract_category(self, lines: List[str]) -> str:
        """
        Extrait la catégorie (généralement sur la première ligne)
        """
        if not lines:
            return ""

        # Essayer la première ligne
        first_line = lines[0].upper()

        # Chercher dans les catégories connues
        for known_cat in self.KNOWN_CATEGORIES:
            # Recherche flexible (permet quelques variations)
            if known_cat in first_line or self._fuzzy_match(first_line, known_cat):
                # Nettoyer pour le nom de fichier
                clean_cat = known_cat.replace(' ', '-').replace("'", '')
                return clean_cat

        # Si pas de match, prendre la première ligne nettoyée
        # (retirer les chiffres qui pourraient être une année)
        clean = re.sub(r'\b\d{4}\b', '', first_line).strip()
        clean = re.sub(r'[^\w\s-]', '', clean)  # Garder lettres, chiffres, espaces, tirets

        return clean[:30]  # Limiter la longueur

    def _fuzzy_match(self, text: str, pattern: str, threshold: float = 0.7) -> bool:
        """
        Matching approximatif pour gérer les erreurs OCR
        Utilise la distance de Levenshtein simplifiée
        """
        # Pour simplifier, on vérifie si au moins 70% des caractères correspondent
        text = text.replace(' ', '').replace('-', '')
        pattern = pattern.replace(' ', '').replace('-', '')

        if len(pattern) == 0:
            return False

        # Compter les caractères communs
        matches = sum(1 for a, b in zip(text, pattern) if a == b)
        ratio = matches / len(pattern)

        return ratio >= threshold

    def _extract_year(self, text: str) -> Optional[int]:
        """Extrait l'année (format 18XX, 19XX, 20XX)"""
        matches = re.findall(self.YEAR_PATTERN, text)

        if matches:
            year = parse_year(matches[0])
            return year

        return None

    def _extract_catalog_number(self, lines: List[str], category: str) -> str:
        """
        Extrait le numéro de catalogue Yvert & Tellier
        Généralement après la catégorie et l'année éventuelle
        """
        # Chercher dans toutes les lignes
        for line in lines:
            # Ignorer la ligne de catégorie
            if category and category.replace('-', ' ') in line.upper():
                continue

            # Chercher un pattern de numéro de catalogue
            # Ex: 71aB, 17-1, 123, 45A
            matches = re.findall(self.CATALOG_PATTERN, line)

            for match in matches:
                # Vérifier que c'est bien un numéro de catalogue (pas un prix, pas une année)
                if len(match) <= 10 and validate_catalog_number(match):
                    # Exclure les années
                    if len(match) == 4 and match.isdigit():
                        year_val = int(match)
                        if 1800 <= year_val <= 2100:
                            continue

                    return match

        return ""

    def _extract_prices(self, text: str) -> List[float]:
        """
        Extrait tous les prix du texte
        Retourne une liste (normalement 2 : cote et prix de vente)
        """
        matches = re.findall(self.PRICE_PATTERN, text)

        prices = []
        for match in matches:
            price = parse_price(match)
            if price is not None:
                prices.append(price)

        return prices

    def validate_label(self, label: StampLabel, min_confidence: float = 0.5) -> Tuple[bool, str]:
        """
        Valide une étiquette parsée

        Returns:
            (is_valid, error_message)
        """
        if label.ocr_confidence < min_confidence:
            return False, f"Confiance OCR trop faible : {label.ocr_confidence:.2f}"

        if not label.category:
            return False, "Catégorie manquante"

        if not label.catalog_number:
            return False, "Numéro de catalogue manquant"

        return True, ""

    def suggest_corrections(self, label: StampLabel) -> List[str]:
        """
        Suggère des corrections possibles pour une étiquette
        Utile pour l'interface utilisateur
        """
        suggestions = []

        # Vérifier la catégorie
        if label.category:
            # Chercher des catégories similaires
            for known_cat in self.KNOWN_CATEGORIES:
                if self._fuzzy_match(label.category.upper(), known_cat, threshold=0.6):
                    if known_cat.replace(' ', '-') != label.category:
                        suggestions.append(f"Catégorie : {known_cat} au lieu de {label.category} ?")

        # Vérifier le numéro de catalogue
        if label.catalog_number:
            # Vérifier les confusions courantes OCR
            # O/0, I/1, S/5, etc.
            corrected = label.catalog_number
            corrected = corrected.replace('O', '0').replace('o', '0')
            corrected = corrected.replace('I', '1').replace('l', '1')

            if corrected != label.catalog_number:
                suggestions.append(f"Numéro YT : {corrected} au lieu de {label.catalog_number} ?")

        # Vérifier la cohérence des prix
        if label.catalog_price and label.sale_price:
            if label.sale_price > label.catalog_price:
                suggestions.append("Attention : prix de vente > cote (inversés ?)")

        return suggestions
