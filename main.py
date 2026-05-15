import aiosqlite
from pathlib import Path

from astrbot.api.event import filter, AstrMessageEvent
from astrbot.api.star import Context, Star, register
from astrbot.api.provider import ProviderRequest
from astrbot.core.agent.message import TextPart
from astrbot.api import logger
from astrbot.core.utils.astrbot_path import get_astrbot_data_path

PLUGIN_NAME = "astrbot_plugin_sqlite_and_daily"


@register(
    PLUGIN_NAME,
    "YourName",
    "Provide a SQLite database and a default daily table for AI operations.",
    "1.0.0",
)
class SQLiteDailyPlugin(Star):
    def __init__(self, context: Context, config: dict = None):
        super().__init__(context)
        self.config = config or {}
        self.db_path: Path = None
        self.conn: aiosqlite.Connection = None

    async def initialize(self):
        data_dir = Path(get_astrbot_data_path()) / "plugin_data" / PLUGIN_NAME
        data_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = data_dir / "daily.db"

        self.conn = await aiosqlite.connect(self.db_path)
        await self._ensure_daily_table()
        logger.info(f"[{PLUGIN_NAME}] Database initialized at {self.db_path}")

    async def _ensure_daily_table(self):
        """Create the daily table and its auto-updatetime trigger if not exists."""
        await self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS daily (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT NOT NULL,
                content TEXT,
                createtime DATETIME DEFAULT (datetime('now')),
                updatetime DATETIME DEFAULT (datetime('now')),
                deleteflag INTEGER DEFAULT 0
            )
            """
        )

        # Auto-update updatetime only when it is not explicitly modified.
        # SQLite default recursive_triggers=OFF prevents infinite recursion.
        await self.conn.execute(
            """
            CREATE TRIGGER IF NOT EXISTS trg_daily_updatetime
            AFTER UPDATE ON daily
            FOR EACH ROW
            WHEN OLD.updatetime = NEW.updatetime
            BEGIN
                UPDATE daily SET updatetime = datetime('now') WHERE id = NEW.id;
            END
            """
        )
        await self.conn.commit()

    async def _check_and_rebuild_daily(self):
        """Rebuild the daily table if it has been dropped."""
        cursor = await self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='daily'"
        )
        row = await cursor.fetchone()
        if not row:
            logger.warning(f"[{PLUGIN_NAME}] daily table was dropped. Rebuilding...")
            await self._ensure_daily_table()

    @filter.llm_tool(name="execute_sql")
    async def execute_sql(self, event: AstrMessageEvent, sql: str) -> str:
        """Execute arbitrary SQL statements on the plugin's SQLite database.

        Supports SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, ALTER, PRAGMA, etc.

        Args:
            sql(string): The SQL statement to execute.
        """
        try:
            sql_stripped = sql.strip()
            if not sql_stripped:
                return "Error: Empty SQL statement."

            upper = sql_stripped.upper()
            is_query = upper.startswith("SELECT") or upper.startswith("PRAGMA")

            if is_query:
                cursor = await self.conn.execute(sql_stripped)
                rows = await cursor.fetchall()
                columns = [desc[0] for desc in cursor.description] if cursor.description else []

                if not rows:
                    return f"Query returned 0 rows.\nColumns: {', '.join(columns) if columns else 'N/A'}"

                lines = []
                lines.append("| " + " | ".join(columns) + " |")
                lines.append("| " + " | ".join(["---"] * len(columns)) + " |")
                for row in rows:
                    lines.append(
                        "| " + " | ".join(str(cell) if cell is not None else "NULL" for cell in row) + " |"
                    )
                return "\n".join(lines)
            else:
                cursor = await self.conn.execute(sql_stripped)
                await self.conn.commit()

                # If the daily table was dropped, recreate it automatically.
                await self._check_and_rebuild_daily()

                affected = cursor.rowcount
                if upper.startswith("INSERT"):
                    last_id = cursor.lastrowid
                    return f"OK. Rows affected: {affected}. Last inserted ID: {last_id}."
                return f"OK. Rows affected: {affected}."
        except Exception as e:
            logger.error(f"[{PLUGIN_NAME}] SQL execution error: {e}")
            return f"Error executing SQL: {e}"

    def _build_topic_tree(self, topics):
        """Build a compact hierarchical string from dot-separated topics."""
        tree = {}
        for t in topics:
            node = tree
            for part in t.split("."):
                node = node.setdefault(part, {})

        def _fmt(node):
            if not node:
                return ""
            parts = []
            for k in sorted(node.keys()):
                sub = _fmt(node[k])
                parts.append(f"{k}{sub}" if sub else k)
            return "{" + ",".join(parts) + "}"

        return _fmt(tree)

    @filter.on_llm_request()
    async def on_llm_request(self, event: AstrMessageEvent, req: ProviderRequest):
        """Inject transient database context into the current LLM request."""
        try:
            limit = self.config.get("topic_display_limit", 20)
            cursor = await self.conn.execute(
                """
                SELECT DISTINCT topic FROM daily
                WHERE deleteflag = 0
                ORDER BY updatetime DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = await cursor.fetchall()
            topics = [r[0] for r in rows if r[0]]
            tree_str = self._build_topic_tree(topics)

            prompt_text = (
                "[SQLite Database Context]\n"
                "This plugin provides a SQLite database. You can execute arbitrary SQL via the `execute_sql` tool.\n\n"
                "A default table `daily` exists with the following schema:\n"
                "- id: INTEGER PRIMARY KEY AUTOINCREMENT\n"
                "- topic: TEXT NOT NULL\n"
                "- content: TEXT\n"
                "- createtime: DATETIME (auto-set on creation)\n"
                "- updatetime: DATETIME (auto-updated on modification unless explicitly set)\n"
                "- deleteflag: INTEGER DEFAULT 0\n\n"
                "Hierarchical levels in `topic` are separated by `.` (dot).\n\n"
                "You may record today's entries in the `daily` table.\n\n"
            )

            if tree_str:
                prompt_text += (
                    f"Current topic hierarchy (sorted by most recent update time, max {limit} shown):\n"
                    f"{tree_str}\n"
                )
            else:
                prompt_text += f"No active topics found (limit: {limit}).\n"

            req.extra_user_content_parts.append(
                TextPart(text=prompt_text).mark_as_temp()
            )
        except Exception as e:
            logger.error(f"[{PLUGIN_NAME}] Failed to inject database context: {e}")

    async def terminate(self):
        if self.conn:
            await self.conn.close()
            logger.info(f"[{PLUGIN_NAME}] Database connection closed.")
