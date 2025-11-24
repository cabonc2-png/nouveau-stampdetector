"""
Gestionnaire de base de données SQLite pour StampDetector NG
Gère les profils et l'historique des sessions
"""
import sqlite3
import json
from typing import List, Optional, Dict, Any
from pathlib import Path
from contextlib import contextmanager

from ..models.profile import ScanProfile, DEFAULT_PROFILES
from ..models.session import ScanSession
from ..utils.config import config
from ..utils.logger import logger


class DatabaseManager:
    """Gestionnaire de la base de données SQLite"""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or config.db_file
        self._init_database()
        self._load_default_profiles()

    def _init_database(self):
        """Initialise la base de données avec les tables nécessaires"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()

                # Table des profils
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS profiles (
                        id TEXT PRIMARY KEY,
                        name TEXT NOT NULL,
                        dpi INTEGER,
                        color_mode TEXT,
                        auto_rotation BOOLEAN,
                        margin_mm REAL,
                        min_stamp_size_mm REAL,
                        max_stamp_size_mm REAL,
                        compression_quality INTEGER,
                        max_file_size_mb INTEGER,
                        enable_ocr BOOLEAN,
                        ocr_engine TEXT,
                        ocr_confidence_threshold REAL,
                        created_at TEXT,
                        last_used TEXT,
                        use_count INTEGER,
                        is_default BOOLEAN DEFAULT 0
                    )
                ''')

                # Table des sessions
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS sessions (
                        id TEXT PRIMARY KEY,
                        name TEXT NOT NULL,
                        source_image_path TEXT,
                        output_directory TEXT,
                        profile_id TEXT,
                        created_at TEXT,
                        completed_at TEXT,
                        duration_seconds REAL,
                        total_stamps_detected INTEGER,
                        total_stamps_saved INTEGER,
                        ocr_success_count INTEGER,
                        ocr_failure_count INTEGER,
                        status TEXT,
                        notes TEXT,
                        FOREIGN KEY (profile_id) REFERENCES profiles (id)
                    )
                ''')

                conn.commit()
                logger.info("Base de données initialisée avec succès")

        except Exception as e:
            logger.error(f"Erreur lors de l'initialisation de la DB : {e}", exc_info=True)
            raise

    @contextmanager
    def _get_connection(self):
        """Context manager pour les connexions à la base de données"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Permet d'accéder aux colonnes par nom
        try:
            yield conn
        finally:
            conn.close()

    def _load_default_profiles(self):
        """Charge les profils par défaut s'ils n'existent pas"""
        try:
            for profile_id, profile in DEFAULT_PROFILES.items():
                if not self.get_profile(profile_id):
                    self.save_profile(profile, is_default=True)
                    logger.info(f"Profil par défaut créé : {profile.name}")
        except Exception as e:
            logger.error(f"Erreur lors du chargement des profils par défaut : {e}")

    # ========== Gestion des profils ==========

    def save_profile(self, profile: ScanProfile, is_default: bool = False) -> bool:
        """Sauvegarde ou met à jour un profil"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()

                cursor.execute('''
                    INSERT OR REPLACE INTO profiles
                    (id, name, dpi, color_mode, auto_rotation, margin_mm,
                     min_stamp_size_mm, max_stamp_size_mm, compression_quality,
                     max_file_size_mb, enable_ocr, ocr_engine, ocr_confidence_threshold,
                     created_at, last_used, use_count, is_default)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    profile.id, profile.name, profile.dpi, profile.color_mode,
                    profile.auto_rotation, profile.margin_mm, profile.min_stamp_size_mm,
                    profile.max_stamp_size_mm, profile.compression_quality,
                    profile.max_file_size_mb, profile.enable_ocr, profile.ocr_engine,
                    profile.ocr_confidence_threshold, profile.created_at.isoformat(),
                    profile.last_used.isoformat(), profile.use_count, is_default
                ))

                conn.commit()
                logger.debug(f"Profil sauvegardé : {profile.name}")
                return True

        except Exception as e:
            logger.error(f"Erreur lors de la sauvegarde du profil : {e}", exc_info=True)
            return False

    def get_profile(self, profile_id: str) -> Optional[ScanProfile]:
        """Récupère un profil par son ID"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM profiles WHERE id = ?', (profile_id,))
                row = cursor.fetchone()

                if row:
                    return ScanProfile.from_dict(dict(row))
                return None

        except Exception as e:
            logger.error(f"Erreur lors de la récupération du profil : {e}")
            return None

    def get_all_profiles(self, include_defaults: bool = True) -> List[ScanProfile]:
        """Récupère tous les profils"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()

                if include_defaults:
                    cursor.execute('SELECT * FROM profiles ORDER BY is_default DESC, name')
                else:
                    cursor.execute('SELECT * FROM profiles WHERE is_default = 0 ORDER BY name')

                rows = cursor.fetchall()
                return [ScanProfile.from_dict(dict(row)) for row in rows]

        except Exception as e:
            logger.error(f"Erreur lors de la récupération des profils : {e}")
            return []

    def delete_profile(self, profile_id: str) -> bool:
        """Supprime un profil (sauf s'il est par défaut)"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()

                # Vérifier si c'est un profil par défaut
                cursor.execute('SELECT is_default FROM profiles WHERE id = ?', (profile_id,))
                row = cursor.fetchone()

                if row and row['is_default']:
                    logger.warning(f"Impossible de supprimer un profil par défaut : {profile_id}")
                    return False

                cursor.execute('DELETE FROM profiles WHERE id = ?', (profile_id,))
                conn.commit()
                logger.info(f"Profil supprimé : {profile_id}")
                return True

        except Exception as e:
            logger.error(f"Erreur lors de la suppression du profil : {e}")
            return False

    # ========== Gestion des sessions ==========

    def save_session(self, session: ScanSession) -> bool:
        """Sauvegarde ou met à jour une session"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()

                data = session.to_dict()
                cursor.execute('''
                    INSERT OR REPLACE INTO sessions
                    (id, name, source_image_path, output_directory, profile_id,
                     created_at, completed_at, duration_seconds,
                     total_stamps_detected, total_stamps_saved,
                     ocr_success_count, ocr_failure_count, status, notes)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    data['id'], data['name'], data['source_image_path'],
                    data['output_directory'], data['profile_id'],
                    data['created_at'], data['completed_at'], data['duration_seconds'],
                    data['total_stamps_detected'], data['total_stamps_saved'],
                    data['ocr_success_count'], data['ocr_failure_count'],
                    data['status'], data['notes']
                ))

                conn.commit()
                logger.debug(f"Session sauvegardée : {session.name}")
                return True

        except Exception as e:
            logger.error(f"Erreur lors de la sauvegarde de la session : {e}", exc_info=True)
            return False

    def get_session(self, session_id: str) -> Optional[ScanSession]:
        """Récupère une session par son ID"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM sessions WHERE id = ?', (session_id,))
                row = cursor.fetchone()

                if row:
                    data = dict(row)
                    # Récupérer le profil associé
                    profile = None
                    if data['profile_id']:
                        profile = self.get_profile(data['profile_id'])

                    return ScanSession.from_dict(data, profile)
                return None

        except Exception as e:
            logger.error(f"Erreur lors de la récupération de la session : {e}")
            return None

    def get_recent_sessions(self, limit: int = 20) -> List[ScanSession]:
        """Récupère les sessions récentes"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM sessions
                    ORDER BY created_at DESC
                    LIMIT ?
                ''', (limit,))

                rows = cursor.fetchall()
                sessions = []

                for row in rows:
                    data = dict(row)
                    profile = None
                    if data['profile_id']:
                        profile = self.get_profile(data['profile_id'])
                    sessions.append(ScanSession.from_dict(data, profile))

                return sessions

        except Exception as e:
            logger.error(f"Erreur lors de la récupération des sessions récentes : {e}")
            return []

    def delete_session(self, session_id: str) -> bool:
        """Supprime une session"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('DELETE FROM sessions WHERE id = ?', (session_id,))
                conn.commit()
                logger.info(f"Session supprimée : {session_id}")
                return True

        except Exception as e:
            logger.error(f"Erreur lors de la suppression de la session : {e}")
            return False

    def get_statistics(self) -> Dict[str, Any]:
        """Récupère des statistiques globales"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()

                # Nombre total de sessions
                cursor.execute('SELECT COUNT(*) as total FROM sessions')
                total_sessions = cursor.fetchone()['total']

                # Nombre total de timbres détectés
                cursor.execute('SELECT SUM(total_stamps_detected) as total FROM sessions')
                total_stamps = cursor.fetchone()['total'] or 0

                # Taux de succès OCR moyen
                cursor.execute('''
                    SELECT
                        AVG(CAST(ocr_success_count AS FLOAT) /
                            NULLIF(ocr_success_count + ocr_failure_count, 0)) as avg_success_rate
                    FROM sessions
                    WHERE status = 'completed'
                ''')
                avg_success_rate = cursor.fetchone()['avg_success_rate'] or 0

                return {
                    'total_sessions': total_sessions,
                    'total_stamps': total_stamps,
                    'avg_ocr_success_rate': avg_success_rate
                }

        except Exception as e:
            logger.error(f"Erreur lors de la récupération des statistiques : {e}")
            return {
                'total_sessions': 0,
                'total_stamps': 0,
                'avg_ocr_success_rate': 0
            }
