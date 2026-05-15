# astrbot_plugin_sqlite_and_daily

AstrBot plugin that provides a SQLite database for AI operations, along with a default `daily` table for recording daily content.

## Features

- **SQLite Database**: AI can execute arbitrary SQL via the `execute_sql` tool.
- **Daily Table**: A default `daily` table with automatic `createtime`, `updatetime`, and `deleteflag` management.
- **Topic Hierarchy**: Topics support dot-separated levels (e.g., `a.b.c`), displayed hierarchically in the AI context.
- **Dynamic Context Injection**: Automatically injects table schema and recent topics into each LLM request without polluting conversation history.
- **Auto-Recovery**: If the `daily` table is accidentally dropped, it is recreated automatically.

## Configuration

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `topic_display_limit` | int | 20 | Maximum number of recently updated topics to show in the AI context. |

## Daily Table Schema

| Column | Type | Constraints |
|--------|------|-------------|
| `id` | INTEGER | PRIMARY KEY AUTOINCREMENT |
| `topic` | TEXT | NOT NULL |
| `content` | TEXT | - |
| `createtime` | DATETIME | auto-set on creation |
| `updatetime` | DATETIME | auto-updated on modification |
| `deleteflag` | INTEGER | DEFAULT 0 |

## License

MIT
