## Guide utilisateur - StampDetector NG

**Guide complet d'utilisation de StampDetector NG**

---

## Table des matières

1. [Introduction](#introduction)
2. [Premier lancement](#premier-lancement)
3. [Scanner une planche](#scanner-une-planche)
4. [Importer une image](#importer-une-image)
5. [Détection et édition](#détection-et-édition)
6. [Reconnaissance OCR](#reconnaissance-ocr)
7. [Découpe et export](#découpe-et-export)
8. [Profils de scan](#profils-de-scan)
9. [Historique](#historique)
10. [Raccourcis clavier](#raccourcis-clavier)
11. [Conseils et astuces](#conseils-et-astuces)
12. [Résolution de problèmes](#résolution-de-problèmes)

---

## Introduction

StampDetector NG est une application professionnelle qui vous permet de numériser vos collections de timbres de manière efficace et organisée.

### Workflow typique

```
1. Scanner ou importer une planche de timbres
         ↓
2. Détection automatique des timbres (OpenCV)
         ↓
3. Édition interactive (ajouter/supprimer/ajuster)
         ↓
4. Reconnaissance OCR des étiquettes manuscrites
         ↓
5. Vérification et correction
         ↓
6. Découpe et export avec nommage automatique
```

---

## Premier lancement

### Écran d'accueil

Au premier lancement, vous verrez :

- **Zone de glisser-déposer** : Pour importer rapidement une image
- **Bouton "Scanner"** : Pour lancer un scan depuis votre scanner
- **Bouton "Ouvrir"** : Pour parcourir vos fichiers
- **Bouton "Historique"** : Pour consulter vos sessions précédentes

### Configuration initiale recommandée

1. **Menu → Outils → Profils de scan**
2. Vérifiez le profil "Standard" (600 DPI)
3. Ajustez si nécessaire selon vos besoins

---

## Scanner une planche

### Étape 1 : Préparer la planche

**Recommandations :**
- Placez la planche bien à plat sur le scanner
- Évitez les bords trop près des extrémités (marge de 1-2 cm)
- Si vous utilisez des étiquettes, collez-les **à droite** de chaque timbre
- Assurez-vous que l'éclairage du scanner est uniforme

### Étape 2 : Lancer le scan

1. Cliquez sur **"📷 Scanner une planche"** ou `Ctrl+S`
2. La fenêtre de configuration s'ouvre

### Étape 3 : Configurer le scan

**Paramètres disponibles :**

| Paramètre | Options | Recommandation |
|-----------|---------|----------------|
| **Scanner** | Liste des scanners détectés | Sélectionnez votre scanner |
| **Résolution** | 150 / 300 / 600 / 1200 DPI | **600 DPI** (bon compromis) |
| **Mode couleur** | Couleur / Niveaux de gris / N&B | **Couleur** |

**Résolutions :**
- **150 DPI** : Aperçu rapide, petits fichiers (non recommandé)
- **300 DPI** : Rapide, qualité acceptable
- **600 DPI** : ⭐ **Recommandé** - Excellent équilibre
- **1200 DPI** : Haute qualité, fichiers volumineux, lent

### Étape 4 : Scanner

**Option A : Scan avec dialogue Windows**
- Cliquez sur **"Scanner (dialogue Windows)"**
- Utilisez l'interface native de Windows
- Plus simple mais moins de contrôle

**Option B : Scan direct**
- Cliquez sur **"Scanner"**
- Le scan démarre avec vos paramètres
- Plus rapide et automatisé

### Étape 5 : Attendre la fin

- Une barre de progression s'affiche
- Le scan peut prendre 30 secondes à quelques minutes selon la résolution
- **Ne déplacez pas la planche pendant le scan**

---

## Importer une image

### Méthode 1 : Glisser-déposer

1. Ouvrez votre explorateur de fichiers
2. Localisez votre image (JPG, PNG, TIFF)
3. Glissez-la sur la zone de dépôt de StampDetector NG
4. La détection démarre automatiquement

### Méthode 2 : Menu Fichier

1. **Fichier → Ouvrir une image** ou `Ctrl+O`
2. Parcourez vos dossiers
3. Sélectionnez l'image
4. Cliquez **"Ouvrir"**

### Formats supportés

- ✅ **PNG** (recommandé)
- ✅ **JPEG / JPG**
- ✅ **TIFF / TIF**
- ✅ **BMP**

---

## Détection et édition

### Détection automatique

Après l'import ou le scan, la détection se lance automatiquement :

1. **Analyse de l'image** : OpenCV identifie les contours
2. **Filtrage** : Élimine les fausses détections
3. **Affichage** : Les timbres détectés apparaissent avec des rectangles

### Code couleur des rectangles

- 🟢 **Vert** : OCR réussi avec confiance élevée (>70%)
- 🟠 **Orange** : OCR réussi avec confiance moyenne (40-70%)
- 🔴 **Rouge** : Pas d'OCR ou confiance faible (<40%)
- 🔵 **Bleu** : Timbre sélectionné

### Édition interactive

**Déplacer un timbre :**
1. Cliquez gauche sur le rectangle
2. Maintenez et glissez
3. Relâchez à la nouvelle position

**Redimensionner un timbre :**
1. Approchez le curseur d'un coin
2. Le curseur change en ↔️ ou ↕️
3. Cliquez et glissez pour redimensionner

**Supprimer un timbre :**
1. Clic droit sur le rectangle
2. Le timbre est supprimé immédiatement

**Ajouter un timbre manuellement :**
1. Cliquez et glissez sur une zone vide
2. Un rectangle temporaire apparaît
3. Relâchez pour créer le timbre

### Relancer la détection

Si vous n'êtes pas satisfait :
1. **Édition → Détecter les timbres** ou `Espace`
2. La détection redémarre (efface les modifications)

---

## Reconnaissance OCR

### Principe

StampDetector NG cherche automatiquement une étiquette manuscrite **à droite** de chaque timbre.

### Format attendu des étiquettes

```
┌─────────────┐
│    GUAD     │  ← Catégorie (1ère ligne)
│    1881     │  ← Année (optionnelle)
│    71aB     │  ← Numéro Yvert & Tellier
│    150€     │  ← Cote
│    38€      │  ← Prix de vente
└─────────────┘
```

### Informations extraites

| Champ | Description | Exemple | Obligatoire |
|-------|-------------|---------|-------------|
| **Catégorie** | Pays ou collection | GUAD, COL GEN, FRANCE | ✅ Oui |
| **Année** | Année d'émission | 1881 | ❌ Non |
| **Numéro YT** | Référence catalogue | 71aB, 17-1 | ✅ Oui |
| **Cote** | Valeur catalogue | 150€ | ❌ Non |
| **Prix vente** | Prix proposé | 38€ | ❌ Non |

### Vérification de l'OCR

Après la détection, les informations OCR s'affichent :

**Confiance élevée (vert) :**
- L'OCR est probablement correct
- Vérifiez quand même visuellement

**Confiance moyenne (orange) :**
- Vérifiez attentivement
- Corrigez si nécessaire

**Confiance faible (rouge) :**
- OCR probablement incorrect
- **Correction manuelle recommandée**

### Corriger l'OCR (à implémenter dans l'UI)

*Note : Dans la version actuelle, la correction manuelle se fait via un dialogue modal au moment de la validation. Une future version ajoutera un panneau latéral pour corriger en direct.*

---

## Découpe et export

### Lancer l'export

1. Vérifiez que tous les timbres sont correctement détectés
2. Cliquez sur **"✂️ Valider et découper"** ou `Entrée`
3. Choisissez le dossier de destination

### Dossier de sortie

**Recommandations :**
- Créez un dossier dédié (ex: `C:\Mes Documents\Timbres\Export_2025-01`)
- Évitez les chemins trop longs
- Assurez-vous d'avoir les permissions d'écriture

### Traitement

Pour chaque timbre :

1. **Découpe** avec marge de 1mm
2. **Rotation automatique** (si activée)
3. **Recadrage** des bords blancs
4. **Compression** intelligente (max 10 Mo)
5. **Nommage** automatique
6. **Injection EXIF** des métadonnées

### Format des noms de fichiers

**Format :** `{CATEGORIE}_YT{NUMERO}_{ANNEE}_{COTE}.png`

**Exemples :**
- `GUAD_YT71aB_1881_150E.png`
- `COL-GEN_YT17-1_1871_160E.png`
- `FRANCE_YT245_45E.png` (sans année)
- `stamp_abc123_20250115_143022.png` (fallback si pas d'OCR)

### Métadonnées EXIF injectées

Chaque PNG contient :

```
📋 Métadonnées:
  - Date et heure du scan
  - Résolution DPI
  - Catégorie
  - Année
  - Numéro Yvert & Tellier
  - Cote (€)
  - Prix de vente (€)
  - Notes personnalisables
  - Angle de rotation appliqué
```

Vous pouvez consulter ces données avec :
- Explorateur Windows → Propriétés → Détails
- Logiciels de gestion de photos (Adobe Bridge, XnView, etc.)

---

## Profils de scan

### Profils prédéfinis

StampDetector NG inclut 3 profils par défaut :

#### 1. Haute qualité
- **DPI** : 1200
- **Qualité** : 98%
- **Taille max** : 15 MB
- **Usage** : Timbres rares, conservation longue durée

#### 2. Standard ⭐ (recommandé)
- **DPI** : 600
- **Qualité** : 95%
- **Taille max** : 10 MB
- **Usage** : Catalogage général

#### 3. Rapide
- **DPI** : 300
- **Qualité** : 90%
- **Taille max** : 5 MB
- **Usage** : Aperçu rapide, catalogage basique

### Créer un profil personnalisé

1. **Menu → Outils → Profils** ou `Ctrl+P`
2. Cliquez **"➕ Nouveau"**
3. Configurez :

**Paramètres principaux :**
- **Nom** : Nom descriptif
- **Résolution** : 150 à 1200 DPI
- **Mode couleur** : color / grayscale / bw

**Détection :**
- **Rotation auto** : ✅ Recommandé
- **Marge** : 0.5 à 5 mm (défaut : 1 mm)

**Compression :**
- **Qualité** : 50 à 100% (défaut : 95%)
- **Taille max** : 1 à 50 MB (défaut : 10 MB)

**OCR :**
- **Activer** : ✅ / ❌
- **Moteur** : EasyOCR / Tesseract / Google / Azure
- **Seuil confiance** : 0.0 à 1.0 (défaut : 0.7)

4. Cliquez **"💾 Sauvegarder"**

### Utiliser un profil

**Méthode 1 : Avant le scan**
1. Sélectionnez le profil dans le dialogue de scan
2. Le scan utilisera ces paramètres

**Méthode 2 : Changer le profil actif**
1. **Outils → Profils**
2. Sélectionnez un profil
3. Cliquez **"Sélectionner ce profil"**

---

## Historique

### Consulter l'historique

**Menu → Outils → Historique** ou `Ctrl+H`

### Informations affichées

| Colonne | Description |
|---------|-------------|
| **Date** | Date et heure de la session |
| **Nom** | Nom de la session |
| **Image source** | Fichier original |
| **Profil** | Profil utilisé |
| **Timbres détectés** | Nombre total détecté |
| **Timbres sauvegardés** | Nombre exporté |
| **Statut** | ✅ Terminé / ⏳ En cours / ❌ Échoué |

### Statistiques globales

En haut de la fenêtre :
- **Sessions** : Nombre total de sessions
- **Timbres extraits** : Total cumulé
- **Taux OCR moyen** : Pourcentage de succès

### Actions disponibles

**📋 Détails :**
- Affiche les informations complètes de la session
- Statistiques détaillées
- Notes éventuelles

**🔄 Rouvrir :**
- Rouvre une session pour la retraiter
- *Fonctionnalité en développement*

**🗑️ Supprimer :**
- Supprime la session de l'historique
- **⚠️ Les fichiers de timbres ne sont pas supprimés**

---

## Raccourcis clavier

### Fichier
- `Ctrl+S` : Scanner une planche
- `Ctrl+O` : Ouvrir une image
- `Ctrl+Q` : Quitter

### Édition
- `Espace` : Détecter les timbres
- `Entrée` : Valider et découper
- `Ctrl+Z` : Annuler (prévu pour future version)

### Outils
- `Ctrl+P` : Gérer les profils
- `Ctrl+H` : Afficher l'historique

### Affichage
- `Ctrl+T` : Basculer thème clair/sombre

---

## Conseils et astuces

### Pour une meilleure détection

✅ **Faire :**
- Scanner à 600 DPI minimum
- Assurer un bon contraste
- Espacer légèrement les timbres
- Utiliser un fond uni (blanc de préférence)

❌ **Éviter :**
- Timbres trop collés
- Fond texturé ou coloré
- Ombres portées
- Résolution < 300 DPI

### Pour un meilleur OCR

✅ **Écrire :**
- En **MAJUSCULES** pour la catégorie
- Lisiblement (mieux que beau)
- À l'encre noire sur fond blanc
- Assez gros (hauteur min : 4-5mm)

❌ **Éviter :**
- Écriture trop petite
- Faible contraste (crayon gris)
- Étiquettes froissées
- Positionnement irrégulier

### Organisation des fichiers

**Recommandations :**

```
📁 Ma collection de timbres/
  ├── 📁 Scans_originaux/
  │   ├── planche_001.jpg
  │   └── planche_002.jpg
  ├── 📁 Timbres_extraits/
  │   ├── 📁 France/
  │   ├── 📁 Colonies/
  │   └── 📁 DOM-TOM/
  └── 📁 StampDetector_Database/
      └── historique.db
```

### Traitement par lot

Pour traiter plusieurs planches :

1. Scannez toutes les planches d'abord
2. Sauvegardez dans un dossier dédié
3. Importez et traitez une par une
4. *Traitement batch automatique prévu pour v2.0*

---

## Résolution de problèmes

### Scanner non détecté

**Symptômes :** "Aucun scanner trouvé"

**Solutions :**
1. Vérifiez que le scanner est allumé
2. Reconnectez le câble USB
3. Redémarrez le scanner
4. Vérifiez les pilotes WIA (Gestionnaire de périphériques)
5. Utilisez **"Scanner (dialogue Windows)"** comme alternative

### OCR peu précis

**Symptômes :** Nombreuses erreurs de reconnaissance

**Solutions :**
1. Augmentez la résolution (600-1200 DPI)
2. Améliorez la qualité des étiquettes :
   - Écriture plus grosse
   - Meilleur contraste
   - Fond plus propre
3. Essayez un autre moteur OCR :
   - Profils → Moteur OCR → Tesseract
   - Ou Google Vision (nécessite clé API)

### Application lente

**Symptômes :** Détection ou découpe très lente

**Solutions :**
1. Utilisez le profil "Rapide" (300 DPI)
2. Réduisez la résolution d'import
3. Fermez les autres applications
4. Vérifiez la RAM disponible (>4 GB recommandé)

### Fichiers trop volumineux

**Symptômes :** PNG > 10 MB

**Solutions :**
- L'application compresse automatiquement
- Si le problème persiste :
  1. Profils → Compression qualité → Réduire à 90%
  2. Profils → Taille max → Réduire à 5 MB

### Timbres mal détectés

**Symptômes :** Timbres manquants ou fausses détections

**Solutions :**
1. Ajustez manuellement dans l'aperçu :
   - Supprimez les fausses détections (clic droit)
   - Ajoutez les manquants (glisser-déposer)
2. Relancez la détection avec une meilleure image
3. Vérifiez que les timbres ne sont pas trop collés

### Crash ou erreur

**En cas de plantage :**
1. Consultez les logs : `%USERPROFILE%\.stampdetector\stampdetector.log`
2. Notez le message d'erreur
3. Signalez sur GitHub Issues avec :
   - Version de Windows
   - Message d'erreur complet
   - Étapes pour reproduire

---

## Support et communauté

### Obtenir de l'aide

- 📖 **Documentation** : Ce guide
- 🐛 **Bug reports** : [GitHub Issues](https://github.com/stampdetector/stampdetector-ng/issues)
- 💬 **Discussions** : [GitHub Discussions](https://github.com/stampdetector/stampdetector-ng/discussions)
- 📧 **Email** : contact@stampdetector.com

### Contribuer

Vous souhaitez améliorer StampDetector NG ?

- 🌟 Donnez une étoile sur GitHub
- 🐛 Signalez les bugs
- 💡 Proposez des fonctionnalités
- 🛠️ Contribuez au code

---

**Bon catalogage ! 📮**
