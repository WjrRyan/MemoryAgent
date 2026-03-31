"""SQLite storage backend for memory records."""

import logging
import sqlite3
from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from memoryagent.config.settings import Settings, get_settings
from memoryagent.models.memory import MemoryLayer, MemoryRecord, MemoryType

logger = logging.getLogger(__name__)


class SQLiteStore:
    """SQLite storage for memory records."""

    def __init__(self, settings: Optional[Settings] = None):
        """Initialize SQLite store."""
        self.settings = settings or get_settings()
        self.db_path = self.settings.sqlite_path
        self.conn: Optional[sqlite3.Connection] = None
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize database connection and schema."""
        if self._initialized:
            return

        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row

        await self._create_schema()
        self._initialized = True
        logger.info(f"SQLiteStore initialized: {self.db_path}")

    async def _create_schema(self) -> None:
        """Create database schema."""
        cursor = self.conn.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS memory_records (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                layer TEXT NOT NULL,
                memory_type TEXT NOT NULL,
                content TEXT NOT NULL,
                metadata TEXT,
                importance REAL DEFAULT 0.5,
                access_count INTEGER DEFAULT 0,
                last_accessed TEXT,
                created_at TEXT NOT NULL,
                expires_at TEXT,
                session_id TEXT,
                source TEXT
            )
        """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_user_id ON memory_records(user_id)
        """
        )
        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_layer ON memory_records(layer)
        """
        )
        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_memory_type ON memory_records(memory_type)
        """
        )
        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_created_at ON memory_records(created_at)
        """
        )

        self.conn.commit()

    async def close(self) -> None:
        """Close database connection."""
        if self.conn:
            self.conn.close()
            self.conn = None
        self._initialized = False
        logger.info("SQLiteStore closed")

    async def store_memory(self, record: MemoryRecord) -> bool:
        """Store a memory record."""
        try:
            cursor = self.conn.cursor()
            cursor.execute(
                """
                INSERT INTO memory_records (
                    id, user_id, layer, memory_type, content, metadata,
                    importance, access_count, last_accessed, created_at,
                    expires_at, session_id, source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    str(record.id),
                    record.user_id,
                    record.layer.value,
                    record.memory_type.value,
                    record.content,
                    record.model_dump_json(exclude={"embedding"}),
                    record.importance,
                    record.access_count,
                    record.last_accessed.isoformat() if record.last_accessed else None,
                    record.created_at.isoformat(),
                    record.expires_at.isoformat() if record.expires_at else None,
                    record.session_id,
                    record.source,
                ),
            )
            self.conn.commit()
            return True
        except Exception as e:
            logger.error(f"Error storing memory: {e}")
            return False

    async def get_memory(
        self, memory_id: str, user_id: str
    ) -> Optional[MemoryRecord]:
        """Get a memory record by ID."""
        try:
            cursor = self.conn.cursor()
            cursor.execute(
                """
                SELECT * FROM memory_records
                WHERE id = ? AND (user_id = ? OR ? = '')
            """,
                (memory_id, user_id, user_id),
            )
            row = cursor.fetchone()
            if row:
                return self._row_to_record(row)
            return None
        except Exception as e:
            logger.error(f"Error getting memory: {e}")
            return None

    async def update_memory(self, memory_id: str, updates: dict) -> bool:
        """Update a memory record."""
        try:
            allowed_fields = {
                "content", "importance", "metadata", "expires_at", "session_id"
            }
            update_fields = {
                k: v for k, v in updates.items() if k in allowed_fields
            }

            if not update_fields:
                return False

            set_clause = ", ".join(f"{k} = ?" for k in update_fields.keys())
            values = list(update_fields.values()) + [memory_id]

            cursor = self.conn.cursor()
            cursor.execute(
                f"UPDATE memory_records SET {set_clause} WHERE id = ?",
                values,
            )
            self.conn.commit()
            return cursor.rowcount > 0
        except Exception as e:
            logger.error(f"Error updating memory: {e}")
            return False

    async def delete_memory(self, memory_id: str, user_id: str) -> bool:
        """Delete a memory record."""
        try:
            cursor = self.conn.cursor()
            cursor.execute(
                "DELETE FROM memory_records WHERE id = ? AND user_id = ?",
                (memory_id, user_id),
            )
            self.conn.commit()
            return cursor.rowcount > 0
        except Exception as e:
            logger.error(f"Error deleting memory: {e}")
            return False

    async def increment_access(self, memory_id: str) -> None:
        """Increment access count for a memory."""
        try:
            cursor = self.conn.cursor()
            cursor.execute(
                """
                UPDATE memory_records
                SET access_count = access_count + 1, last_accessed = ?
                WHERE id = ?
            """,
                (datetime.utcnow().isoformat(), memory_id),
            )
            self.conn.commit()
        except Exception as e:
            logger.warning(f"Failed to increment access: {e}")

    async def get_stats(self, user_id: str) -> dict:
        """Get memory statistics for a user."""
        try:
            cursor = self.conn.cursor()

            # Total records
            cursor.execute(
                "SELECT COUNT(*) FROM memory_records WHERE user_id = ?", (user_id,)
            )
            total = cursor.fetchone()[0]

            # By layer
            cursor.execute(
                """
                SELECT layer, COUNT(*) FROM memory_records
                WHERE user_id = ? GROUP BY layer
            """,
                (user_id,),
            )
            by_layer = {row[0]: row[1] for row in cursor.fetchall()}

            # By type
            cursor.execute(
                """
                SELECT memory_type, COUNT(*) FROM memory_records
                WHERE user_id = ? GROUP BY memory_type
            """,
                (user_id,),
            )
            by_type = {row[0]: row[1] for row in cursor.fetchall()}

            # Average importance
            cursor.execute(
                "SELECT AVG(importance) FROM memory_records WHERE user_id = ?",
                (user_id,),
            )
            avg_importance = cursor.fetchone()[0] or 0.0

            return {
                "total_records": total,
                "by_layer": by_layer,
                "by_type": by_type,
                "avg_importance": avg_importance,
            }
        except Exception as e:
            logger.error(f"Error getting stats: {e}")
            return {}

    async def cleanup_expired(self) -> int:
        """Remove expired memory records."""
        try:
            cursor = self.conn.cursor()
            cursor.execute(
                """
                DELETE FROM memory_records
                WHERE expires_at IS NOT NULL AND expires_at < ?
            """,
                (datetime.utcnow().isoformat(),),
            )
            self.conn.commit()
            return cursor.rowcount
        except Exception as e:
            logger.error(f"Error cleaning up: {e}")
            return 0

    def _row_to_record(self, row: sqlite3.Row) -> MemoryRecord:
        """Convert database row to MemoryRecord."""
        import json

        return MemoryRecord(
            id=UUID(row["id"]),
            user_id=row["user_id"],
            layer=MemoryLayer(row["layer"]),
            memory_type=MemoryType(row["memory_type"]),
            content=row["content"],
            metadata=json.loads(row["metadata"]) if row["metadata"] else {},
            importance=row["importance"],
            access_count=row["access_count"],
            last_accessed=datetime.fromisoformat(row["last_accessed"])
            if row["last_accessed"]
            else None,
            created_at=datetime.fromisoformat(row["created_at"]),
            expires_at=datetime.fromisoformat(row["expires_at"])
            if row["expires_at"]
            else None,
            session_id=row["session_id"],
            source=row["source"],
        )
