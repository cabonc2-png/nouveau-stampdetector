# StampDetector NG

**Application professionnelle Windows pour scanner et extraire automatiquement les timbres avec reconnaissance OCR des étiquettes de catalogage.**

![Version](https://img.shields.io/badge/version-1.0.0-blue)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![Platform](https://img.shields.io/badge/platform-Windows-lightgrey)
![License](https://img.shields.io/badge/license-MIT-green)

---

## 📸 Aperçu

StampDetector NG est une solution tout-en-un pour les collectionneurs de timbres qui permet de :
- ✅ Scanner des planches de timbres automatiquement
- ✅ Détecter et découper chaque timbre individuellement
- ✅ Reconnaître les étiquettes manuscrites de catalogage (OCR)
- ✅ Générer des noms de fichiers intelligents (ex: `GUAD_YT71aB_1881_150E.png`)
- ✅ Injecter des métadonnées EXIF complètes dans chaque image
- ✅ Interface moderne et intuitive (style Windows 11)

---

## 🎯 Fonctionnalités principales

### 1. Scan et Import
- **Scanner intégré** : Support natif des scanners Windows via WIA
- **Glisser-déposer** : Importez rapidement vos images déjà scannées
- **Profils de scan** : Préréglages (Haute qualité 1200 DPI, Standard 600 DPI, Rapide 300 DPI)
- **Traitement par lot** : Traitez plusieurs planches en une seule opération

### 2. Détection intelligente
- **OpenCV** : Détection robuste et précise des timbres par analyse de contours
- **Rotation automatique** : Redresse les timbres légèrement de travers
- **Aperçu interactif** :
  - Visualisez les détections avant découpe
  - Ajoutez, supprimez ou ajustez manuellement les rectangles
  - Glissez pour déplacer, coins pour redimensionner
- **Fusion automatique** : Élimine les détections en double

### 3. OCR des étiquettes manuscrites
- **EasyOCR** : Reconnaissance locale sans clé API requise
- **Support Tesseract** : Alternative disponible
- **APIs Cloud** (optionnel) : Google Vision et Azure Computer Vision
- **Parsing intelligent** :
  - Catégorie (ex: GUAD, COL GEN, FRANCE)
  - Année (ex: 1881)
  - Numéro Yvert & Tellier (ex: 71aB, 17-1)
  - Cote en euros (ex: 150€)
  - Prix de vente (ex: 38€)
- **Correction manuelle** : Interface pour corriger les erreurs OCR
- **Indicateurs de confiance** : Code couleur (vert/orange/rouge)

### 4. Export et Métadonnées
- **Nommage automatique** : Format `{CATEGORIE}_YT{NUMERO}_{ANNEE}_{COTE}.png`
- **Compression intelligente** : Ne dépasse jamais 10 Mo tout en préservant la qualité
- **Métadonnées EXIF** :
  - Date et heure du scan
  - Résolution DPI
  - Catégorie, année, numéro YT
  - Cote et prix de vente
  - Notes personnalisables
  - Angle de rotation appliqué

### 5. Gestion de projet
- **Profils personnalisables** : Créez et sauvegardez vos propres configurations
- **Historique complet** : Toutes vos sessions de scan sont enregistrées
- **Statistiques** : Nombre total de timbres, taux de succès OCR, etc.
- **Base de données SQLite** : Stockage local sécurisé

### 6. Interface utilisateur
- **Moderne et élégante** : Design Windows 11 avec thèmes clair/sombre
- **Raccourcis clavier** :
  - `Ctrl+S` : Scanner
  - `Ctrl+O` : Ouvrir une image
  - `Espace` : Lancer la détection
  - `Entrée` : Valider et découper
  - `Ctrl+P` : Gérer les profils
  - `Ctrl+T` : Basculer le thème
- **Drag & Drop** : Interface intuitive
- **Barres de progression** : Suivi en temps réel

---

## 🏗️ Architecture technique

### Technologies utilisées

**Choix justifiés :**

#### 1. Détection des timbres : **OpenCV**
✅ **Pourquoi ?**
- Robuste et fiable pour la détection de contours
- Léger (pas de modèle ML lourd à embarquer)
- Fonctionne 100% offline
- Excellente performance sur des objets bien définis comme les timbres
- Mature et bien documenté

❌ **Alternatives écartées :**
- YOLOv8 : Trop lourd, nécessite un modèle entraîné
- Segmentation sémantique : Overkill pour ce cas d'usage

#### 2. OCR manuscrit : **EasyOCR** (+ Tesseract en fallback)
✅ **Pourquoi ?**
- Meilleur pour le texte manuscrit que Tesseract
- Modèles légers embarqués (~40 MB)
- Pas de clé API requise (fonctionne offline)
- Multilingue et précis
- Option d'ajouter Google Vision / Azure CV comme upgrade premium

❌ **Alternatives écartées :**
- Tesseract seul : Moins bon sur le manuscrit
- Google Vision uniquement : Nécessite connexion Internet et clé API

#### 3. Interface graphique : **PySide6 (Qt6)**
✅ **Pourquoi ?**
- Moderne et native Windows 11
- Licence LGPL (commercialement viable)
- Excellente documentation
- Performance et stabilité

### Structure du projet

```
stampdetector-ng/
├── src/
│   ├── ui/                       # Interface graphique
│   │   ├── main_window.py        # Fenêtre principale
│   │   ├── preview_widget.py     # Aperçu interactif
│   │   ├── scan_dialog.py        # Dialogue de scan
│   │   ├── profile_dialog.py     # Gestion des profils
│   │   └── styles.py             # Thèmes Qt
│   ├── core/                     # Logique métier
│   │   ├── detector.py           # Détection OpenCV
│   │   ├── ocr_engine.py         # Moteur OCR
│   │   ├── parser.py             # Parsing des étiquettes
│   │   ├── image_processor.py    # Traitement d'images
│   │   ├── metadata_manager.py   # Gestion EXIF
│   │   └── scanner.py            # Interface WIA
│   ├── models/                   # Modèles de données
│   │   ├── stamp.py
│   │   ├── profile.py
│   │   └── session.py
│   ├── database/                 # Persistance SQLite
│   │   └── db_manager.py
│   ├── utils/                    # Utilitaires
│   │   ├── config.py
│   │   ├── logger.py
│   │   └── validators.py
│   └── main.py                   # Point d'entrée
├── resources/
│   └── styles/
│       ├── light_theme.qss
│       └── dark_theme.qss
├── tests/                        # Tests unitaires
├── build/                        # Scripts de build
│   └── build_installer.py
└── docs/                         # Documentation
    └── USER_GUIDE.md
```

---

## 🚀 Installation

### Prérequis

- **Windows 10/11** (64-bit)
- **Python 3.9+** (pour le développement)
- **Scanner compatible WIA** (optionnel)

### Option 1 : Installateur (Utilisateurs finaux)

1. Téléchargez `StampDetector-NG-Setup.exe` depuis les [Releases](../../releases)
2. Exécutez l'installateur
3. Suivez les instructions à l'écran
4. Lancez l'application depuis le menu Démarrer

### Option 2 : Installation depuis les sources (Développeurs)

```bash
# Cloner le dépôt
git clone https://github.com/stampdetector/stampdetector-ng.git
cd stampdetector-ng

# Créer un environnement virtuel
python -m venv venv
venv\Scripts\activate

# Installer les dépendances
pip install -r requirements.txt

# Installer Tesseract (optionnel)
# Télécharger depuis : https://github.com/UB-Mannheim/tesseract/wiki
# Ajouter au PATH : C:\Program Files\Tesseract-OCR

# Lancer l'application
python src/main.py
```

---

## 🛠️ Build de l'installateur

### Étapes

```bash
# 1. Activer l'environnement virtuel
venv\Scripts\activate

# 2. Installer PyInstaller
pip install pyinstaller

# 3. Lancer le script de build
python build/build_installer.py

# 4. L'exécutable sera dans : dist/StampDetector-NG/StampDetector-NG.exe
```

### Créer l'installateur Windows (optionnel)

```bash
# 1. Installer Inno Setup
# Télécharger depuis : https://jrsoftware.org/isdl.php

# 2. Compiler le script
iscc build/StampDetector-NG.iss

# 3. L'installateur sera dans : dist/StampDetector-NG-Setup.exe
```

---

## 📖 Guide d'utilisation rapide

### 1. Scanner une planche

1. Lancez StampDetector NG
2. Cliquez sur **"📷 Scanner une planche"**
3. Sélectionnez votre scanner
4. Choisissez la résolution (recommandé : 600 DPI)
5. Cliquez sur **"Scanner"**

### 2. Ou importer une image

1. Glissez-déposez une image sur la fenêtre
2. Ou **Fichier → Ouvrir une image** (`Ctrl+O`)

### 3. Détection automatique

- La détection se lance automatiquement
- Ajustez les rectangles si nécessaire :
  - **Clic gauche** : Déplacer un timbre
  - **Coins** : Redimensionner
  - **Clic droit** : Supprimer
  - **Glisser** : Ajouter manuellement

### 4. Vérifier l'OCR

- Les informations détectées s'affichent en couleur :
  - 🟢 **Vert** : Confiance élevée (>70%)
  - 🟠 **Orange** : Confiance moyenne (40-70%)
  - 🔴 **Rouge** : Confiance faible (<40%)
- Cliquez sur un timbre pour corriger manuellement

### 5. Découper et exporter

1. Cliquez sur **"✂️ Valider et découper"** (`Entrée`)
2. Choisissez le dossier de sortie
3. Les timbres sont sauvegardés avec nommage automatique !

**Pour plus de détails, consultez le [Guide utilisateur complet](docs/USER_GUIDE.md)**

---

## ⚙️ Configuration avancée

### Profils de scan personnalisés

1. **Outils → Profils de scan** (`Ctrl+P`)
2. Cliquez sur **"➕ Nouveau"**
3. Configurez :
   - Résolution DPI
   - Mode couleur
   - Qualité de compression
   - Moteur OCR
   - Seuil de confiance
4. Sauvegardez

### Optimiser la détection des étiquettes

**Conseils pour de meilleurs résultats OCR :**

✅ **Bon :**
- Écrire en MAJUSCULES pour la catégorie
- Écriture claire et lisible
- Contraste élevé (encre noire sur fond blanc)
- Étiquettes bien positionnées à droite des timbres

❌ **À éviter :**
- Écriture trop petite ou illisible
- Étiquettes trop éloignées ou mal alignées
- Faible contraste

### Utiliser Google Vision API (optionnel)

```bash
# 1. Installer le package
pip install google-cloud-vision

# 2. Configurer les credentials
# Suivre : https://cloud.google.com/vision/docs/setup

# 3. Dans l'application : Profils → Moteur OCR → "google"
```

---

## 🧪 Tests

```bash
# Lancer tous les tests
pytest tests/

# Avec couverture
pytest --cov=src tests/

# Tests spécifiques
pytest tests/test_detector.py
pytest tests/test_parser.py
```

---

## 📊 Statistiques du projet

- **Lignes de code** : ~5000
- **Modules** : 20+
- **Tests** : 30+
- **Langues supportées** : Français (extensible)
- **Formats supportés** : JPG, PNG, TIFF, BMP

---

## 🤝 Contribuer

Les contributions sont les bienvenues !

1. Fork le projet
2. Créez une branche (`git checkout -b feature/AmazingFeature`)
3. Committez (`git commit -m 'Add AmazingFeature'`)
4. Push (`git push origin feature/AmazingFeature`)
5. Ouvrez une Pull Request

---

## 🐛 Problèmes connus et FAQ

### Scanner non détecté
- Vérifiez que le scanner est allumé et connecté
- Essayez **"Scanner (dialogue Windows)"** comme alternative
- Assurez-vous que les pilotes WIA sont installés

### OCR peu précis
- Augmentez la résolution de scan (600-1200 DPI)
- Améliorez la qualité des étiquettes manuscrites
- Essayez un autre moteur OCR (Tesseract, Google Vision)

### Application lente
- Réduisez la résolution de scan
- Utilisez le profil "Rapide" (300 DPI)
- Fermez les autres applications gourmandes

---

## 📝 Changelog

### Version 1.0.0 (2025-01-XX)
- 🎉 Version initiale
- ✨ Détection automatique avec OpenCV
- ✨ OCR manuscrit avec EasyOCR
- ✨ Interface moderne PySide6
- ✨ Profils et historique
- ✨ Métadonnées EXIF complètes
- ✨ Thèmes clair/sombre

---

## 📜 Licence

Ce projet est sous licence MIT. Voir le fichier [LICENSE](LICENSE) pour plus de détails.

---

## 👏 Remerciements

- **OpenCV** : Détection d'images robuste
- **EasyOCR** : OCR multilingue puissant
- **PySide6** : Interface graphique moderne
- **Communauté Python** : Écosystème incroyable

---

## 📧 Contact

- **Issues** : [GitHub Issues](https://github.com/stampdetector/stampdetector-ng/issues)
- **Email** : contact@stampdetector.com
- **Documentation** : [docs/USER_GUIDE.md](docs/USER_GUIDE.md)

---

**Fait avec ❤️ pour les collectionneurs de timbres**
