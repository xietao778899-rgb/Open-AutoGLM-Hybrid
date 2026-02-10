"""
AutoGLM API Server - 数据库模块
管理设备注册、任务记录等持久化数据
"""

import os
import sqlite3
import time
import uuid
from contextlib import contextmanager
from typing import Optional, List, Dict, Any

from config import get_settings


DB_PATH = os.path.join(os.path.dirname(__file__), "autoglm.db")


def get_db_path() -> str:
    """获取数据库文件路径"""
    settings = get_settings()
    url = settings.database_url
    if url.startswith("sqlite:///"):
        path = url.replace("sqlite:///", "")
        if not os.path.isabs(path):
            path = os.path.join(os.path.dirname(__file__), path)
        return path
    return DB_PATH


@contextmanager
def get_connection():
    """获取数据库连接"""
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """初始化数据库表"""
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS devices (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                device_token TEXT UNIQUE NOT NULL,
                platform TEXT DEFAULT 'android',
                status TEXT DEFAULT 'offline',
                last_seen REAL,
                created_at REAL NOT NULL,
                extra_info TEXT DEFAULT '{}'
            );

            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                device_id TEXT NOT NULL,
                instruction TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                result TEXT DEFAULT '',
                steps TEXT DEFAULT '[]',
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL,
                FOREIGN KEY (device_id) REFERENCES devices(id)
            );

            CREATE TABLE IF NOT EXISTS api_usage_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL,
                endpoint TEXT NOT NULL,
                model TEXT,
                prompt_tokens INTEGER DEFAULT 0,
                completion_tokens INTEGER DEFAULT 0,
                total_tokens INTEGER DEFAULT 0,
                created_at REAL NOT NULL,
                FOREIGN KEY (device_id) REFERENCES devices(id)
            );

            CREATE INDEX IF NOT EXISTS idx_devices_token ON devices(device_token);
            CREATE INDEX IF NOT EXISTS idx_tasks_device ON tasks(device_id);
            CREATE INDEX IF NOT EXISTS idx_usage_device ON api_usage_log(device_id);
        """)


# ==========================
# 设备管理
# ==========================

def create_device(name: str, platform: str = "android", extra_info: str = "{}") -> Dict[str, Any]:
    """注册新设备，返回设备信息和 token"""
    device_id = str(uuid.uuid4())
    device_token = f"aglm_{uuid.uuid4().hex}"
    now = time.time()

    with get_connection() as conn:
        conn.execute(
            "INSERT INTO devices (id, name, device_token, platform, status, last_seen, created_at, extra_info) "
            "VALUES (?, ?, ?, ?, 'offline', ?, ?, ?)",
            (device_id, name, device_token, platform, now, now, extra_info)
        )

    return {
        "id": device_id,
        "name": name,
        "device_token": device_token,
        "platform": platform,
        "status": "offline",
        "created_at": now,
    }


def get_device_by_token(token: str) -> Optional[Dict[str, Any]]:
    """通过 token 查找设备"""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM devices WHERE device_token = ?", (token,)
        ).fetchone()
        if row:
            return dict(row)
    return None


def get_device_by_id(device_id: str) -> Optional[Dict[str, Any]]:
    """通过 ID 查找设备"""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM devices WHERE id = ?", (device_id,)
        ).fetchone()
        if row:
            return dict(row)
    return None


def list_devices() -> List[Dict[str, Any]]:
    """列出所有设备"""
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM devices ORDER BY created_at DESC").fetchall()
        return [dict(row) for row in rows]


def update_device_status(device_id: str, status: str):
    """更新设备状态"""
    with get_connection() as conn:
        conn.execute(
            "UPDATE devices SET status = ?, last_seen = ? WHERE id = ?",
            (status, time.time(), device_id)
        )


def delete_device(device_id: str) -> bool:
    """删除设备"""
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM devices WHERE id = ?", (device_id,))
        return cursor.rowcount > 0


# ==========================
# 任务管理
# ==========================

def create_task(device_id: str, instruction: str) -> Dict[str, Any]:
    """创建新任务"""
    task_id = str(uuid.uuid4())
    now = time.time()

    with get_connection() as conn:
        conn.execute(
            "INSERT INTO tasks (id, device_id, instruction, status, created_at, updated_at) "
            "VALUES (?, ?, ?, 'pending', ?, ?)",
            (task_id, device_id, instruction, now, now)
        )

    return {
        "id": task_id,
        "device_id": device_id,
        "instruction": instruction,
        "status": "pending",
        "created_at": now,
    }


def get_task(task_id: str) -> Optional[Dict[str, Any]]:
    """获取任务详情"""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()
        if row:
            return dict(row)
    return None


def update_task(task_id: str, **kwargs):
    """更新任务状态"""
    kwargs["updated_at"] = time.time()
    set_clause = ", ".join(f"{k} = ?" for k in kwargs.keys())
    values = list(kwargs.values()) + [task_id]

    with get_connection() as conn:
        conn.execute(
            f"UPDATE tasks SET {set_clause} WHERE id = ?",
            values
        )


def list_tasks(device_id: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
    """列出任务"""
    with get_connection() as conn:
        if device_id:
            rows = conn.execute(
                "SELECT * FROM tasks WHERE device_id = ? ORDER BY created_at DESC LIMIT ?",
                (device_id, limit)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?",
                (limit,)
            ).fetchall()
        return [dict(row) for row in rows]


# ==========================
# API 使用记录
# ==========================

def log_api_usage(device_id: str, endpoint: str, model: str = "",
                  prompt_tokens: int = 0, completion_tokens: int = 0, total_tokens: int = 0):
    """记录 API 使用"""
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO api_usage_log (device_id, endpoint, model, prompt_tokens, "
            "completion_tokens, total_tokens, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (device_id, endpoint, model, prompt_tokens, completion_tokens, total_tokens, time.time())
        )


def get_usage_stats(device_id: Optional[str] = None) -> Dict[str, Any]:
    """获取 API 使用统计"""
    with get_connection() as conn:
        if device_id:
            row = conn.execute(
                "SELECT COUNT(*) as total_calls, "
                "COALESCE(SUM(prompt_tokens), 0) as total_prompt_tokens, "
                "COALESCE(SUM(completion_tokens), 0) as total_completion_tokens, "
                "COALESCE(SUM(total_tokens), 0) as total_tokens "
                "FROM api_usage_log WHERE device_id = ?",
                (device_id,)
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT COUNT(*) as total_calls, "
                "COALESCE(SUM(prompt_tokens), 0) as total_prompt_tokens, "
                "COALESCE(SUM(completion_tokens), 0) as total_completion_tokens, "
                "COALESCE(SUM(total_tokens), 0) as total_tokens "
                "FROM api_usage_log"
            ).fetchone()

        return dict(row) if row else {
            "total_calls": 0,
            "total_prompt_tokens": 0,
            "total_completion_tokens": 0,
            "total_tokens": 0,
        }
