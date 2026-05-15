# astrbot_plugin_sqlite_and_daily

AstrBot 插件，为 AI 提供 SQLite 数据库操作能力，并内置 `daily` 表用于记录每日内容。

## 功能

- **SQLite 数据库**：AI 可通过 `execute_sql` 工具执行任意 SQL。
- **Daily 表**：内置 `daily` 表，自动维护 `createtime`、`updatetime` 和 `deleteflag`。
- **Topic 层级**：支持使用 `.` 分割的多级 topic，并在 AI 上下文中以层级树形式展示。
- **动态上下文注入**：每轮对话自动向 AI 注入表结构和近期 topic，且**不污染对话历史**。
- **自动恢复**：若 `daily` 表被误删，插件会自动重建。

## 配置

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `topic_display_limit` | int | 20 | 每轮对话展示给 AI 的最近更新 topic 数量上限 |

## Daily 表结构

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | INTEGER | 主键，自增 |
| `topic` | TEXT | 主题，必填，建议用 `.` 表示层级 |
| `content` | TEXT | 内容 |
| `createtime` | DATETIME | 创建时间，自动填充 |
| `updatetime` | DATETIME | 更新时间，自动维护 |
| `deleteflag` | INTEGER | 软删除标记，默认 0 |

## 许可证

MIT
