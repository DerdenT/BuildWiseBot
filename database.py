# database.py
import aiosqlite
from config import DB_NAME

async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute('''
            CREATE TABLE IF NOT EXISTS builds (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                goal TEXT NOT NULL,
                name TEXT NOT NULL,
                description TEXT,
                price_rub INTEGER,
                fps_estimate INTEGER,
                image_id TEXT,
                components TEXT NOT NULL
            )
        ''')
        await db.execute('''
            CREATE TABLE IF NOT EXISTS proposals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                username TEXT,
                goal TEXT,
                name TEXT,
                budget_min INTEGER,
                budget_max INTEGER,
                components TEXT,
                image_id TEXT,
                status TEXT DEFAULT 'pending'
            )
        ''')
        await db.execute('''
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                build_id INTEGER,
                amount INTEGER,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        await db.execute('''
            CREATE TABLE IF NOT EXISTS build_ratings (
                user_id INTEGER NOT NULL,
                build_id INTEGER NOT NULL,
                rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
                PRIMARY KEY (user_id, build_id)
            )
        ''')
        await db.execute('''
            CREATE TABLE IF NOT EXISTS full_access (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                username TEXT,
                activated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        await db.commit()

async def get_builds_by_goal(goal: str):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM builds WHERE goal=?", (goal,))
        return await cursor.fetchall()

async def get_builds_by_goal_sorted(goal: str):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        if goal == "games":
            cursor = await db.execute("""
                SELECT * FROM builds 
                WHERE goal=?
                ORDER BY 
                    CASE WHEN fps_estimate > 0 THEN (price_rub * 1.0 / fps_estimate) ELSE 999999 END ASC,
                    price_rub ASC
            """, (goal,))
        else:
            cursor = await db.execute("SELECT * FROM builds WHERE goal=? ORDER BY price_rub ASC", (goal,))
        return await cursor.fetchall()

async def get_all_builds():
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM builds ORDER BY goal, price_rub")
        return await cursor.fetchall()

async def get_build_by_id(build_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM builds WHERE id=?", (build_id,))
        return await cursor.fetchone()

async def add_build(goal, name, description, price, fps, image_id, components):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute('''
            INSERT INTO builds (goal, name, description, price_rub, fps_estimate, image_id, components)
            VALUES (?,?,?,?,?,?,?)
        ''', (goal, name, description, price, fps, image_id, components))
        await db.commit()

async def update_build(build_id, **kwargs):
    allowed = ['goal', 'name', 'description', 'price_rub', 'fps_estimate', 'image_id', 'components']
    updates = {k: v for k, v in kwargs.items() if k in allowed}
    if not updates:
        return
    set_clause = ", ".join(f"{k}=?" for k in updates)
    values = list(updates.values()) + [build_id]
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(f"UPDATE builds SET {set_clause} WHERE id=?", values)
        await db.commit()

async def delete_build(build_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM builds WHERE id=?", (build_id,))
        await db.commit()

async def add_proposal(user_id, username, goal, name, budget_min, budget_max, components, image_id=None):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute('''
            INSERT INTO proposals (user_id, username, goal, name, budget_min, budget_max, components, image_id)
            VALUES (?,?,?,?,?,?,?,?)
        ''', (user_id, username, goal, name, budget_min, budget_max, components, image_id))
        await db.commit()

async def get_pending_proposals():
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM proposals WHERE status='pending'")
        return await cursor.fetchall()

async def update_proposal_status(proposal_id, status):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE proposals SET status=? WHERE id=?", (status, proposal_id))
        await db.commit()

async def save_order(user_id, build_id, amount):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT INTO orders (user_id, build_id, amount) VALUES (?,?,?)",
                         (user_id, build_id, amount))
        await db.commit()

async def get_user_orders(user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("""
            SELECT o.id, o.amount, o.timestamp, b.name, b.goal, b.price_rub
            FROM orders o LEFT JOIN builds b ON o.build_id = b.id
            WHERE o.user_id = ?
            ORDER BY o.timestamp DESC
        """, (user_id,))
        return await cursor.fetchall()

async def add_or_update_rating(user_id: int, build_id: int, rating: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute('''
            INSERT INTO build_ratings (user_id, build_id, rating)
            VALUES (?,?,?)
            ON CONFLICT(user_id, build_id) DO UPDATE SET rating=excluded.rating
        ''', (user_id, build_id, rating))
        await db.commit()

async def get_average_rating(build_id: int) -> float:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT AVG(rating) FROM build_ratings WHERE build_id=?", (build_id,)
        )
        row = await cursor.fetchone()
        return round(row[0], 1) if row[0] is not None else 0.0

async def get_user_rating(user_id: int, build_id: int) -> int | None:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT rating FROM build_ratings WHERE user_id=? AND build_id=?", (user_id, build_id)
        )
        row = await cursor.fetchone()
        return row[0] if row else None

async def delete_user_rating(user_id: int, build_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "DELETE FROM build_ratings WHERE user_id=? AND build_id=?",
            (user_id, build_id)
        )
        await db.commit()

async def get_admin_stats() -> dict:
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT COUNT(*) FROM builds")
        total_builds = (await cur.fetchone())[0]

        cur = await db.execute("SELECT COUNT(*) FROM proposals WHERE status='pending'")
        total_proposals = (await cur.fetchone())[0]

        cur = await db.execute("SELECT COUNT(*) FROM full_access")
        total_orders = (await cur.fetchone())[0]

        cur = await db.execute("SELECT COUNT(DISTINCT user_id) FROM full_access WHERE user_id != 0")
        unique_buyers = (await cur.fetchone())[0]

        total_revenue = total_orders * 100

        return {
            "total_builds": total_builds,
            "total_proposals": total_proposals,
            "total_orders": total_orders,
            "unique_buyers": unique_buyers,
            "total_revenue": total_revenue
        }

# ---------- Полный доступ ----------
async def has_full_access(user_id: int, username: str = "") -> bool:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT id FROM full_access WHERE user_id=? OR username=?",
            (user_id, username)
        )
        row = await cursor.fetchone()
        return row is not None

async def activate_full_access(user_id: int, username: str):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("SELECT id FROM full_access WHERE username=?", (username,))
        existing = await cursor.fetchone()
        if existing:
            await db.execute("UPDATE full_access SET user_id=? WHERE username=?", (user_id, username))
        else:
            await db.execute(
                "INSERT INTO full_access (user_id, username) VALUES (?,?)",
                (user_id, username)
            )
        await db.commit()

async def deactivate_full_access(user_id_or_username):
    async with aiosqlite.connect(DB_NAME) as db:
        if isinstance(user_id_or_username, int):
            await db.execute("DELETE FROM full_access WHERE user_id=?", (user_id_or_username,))
        else:
            await db.execute("DELETE FROM full_access WHERE username=?", (user_id_or_username,))
        await db.commit()

async def get_full_access_users():
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM full_access ORDER BY activated_at DESC")
        return await cursor.fetchall()

async def get_user_by_username(username: str):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM full_access WHERE username=?",
            (username,)
        )
        return await cursor.fetchone()