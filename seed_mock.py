"""モックデータを SQLite に投入するスクリプト"""
import sqlite3
import random
from datetime import datetime, timedelta

DB_PATH = "network.db"

HOPS = [
    (1, "192.168.1.1"),
    (2, "10.0.0.1"),
    (3, "softbank-router.example.net"),
    (4, "bb-west.isp.example.net"),
    (5, "peer-tokyo.example.net"),
    (6, "8.8.8.8"),
]

# 夕方〜夜間に帯域輻輳を演出
def rtt_for(hop: int, dt: datetime) -> float:
    base = [2.0, 5.0, 15.0, 30.0, 45.0, 50.0][hop - 1]
    hour = dt.hour
    # 18〜23時は混雑ボーナス（hop 3以降に顕著）
    congestion = 0.0
    if 18 <= hour <= 23 and hop >= 3:
        congestion = random.uniform(20, 80) * (hop / 6)
    return base + congestion + random.gauss(0, base * 0.1)

def loss_for(hop: int, dt: datetime) -> float:
    hour = dt.hour
    if 18 <= hour <= 23 and hop >= 3:
        return random.choice([0, 0, 0, random.uniform(0.5, 5.0)])
    return 0.0


def main():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS measurements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            target TEXT NOT NULL,
            cycles INTEGER NOT NULL
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS hops (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            measurement_id INTEGER NOT NULL,
            hop_num INTEGER NOT NULL,
            hostname TEXT,
            loss_pct REAL,
            avg_rtt REAL,
            best_rtt REAL,
            worst_rtt REAL,
            stdev_rtt REAL,
            FOREIGN KEY (measurement_id) REFERENCES measurements(id)
        )
    """)

    now = datetime.now()
    start = now - timedelta(hours=24)
    dt = start
    count = 0

    while dt <= now:
        ts = dt.isoformat(timespec="seconds")
        c.execute(
            "INSERT INTO measurements (timestamp, target, cycles) VALUES (?, ?, ?)",
            (ts, "8.8.8.8", 10),
        )
        mid = c.lastrowid

        for hop_num, hostname in HOPS:
            avg = max(0.1, rtt_for(hop_num, dt))
            loss = loss_for(hop_num, dt)
            stdev = avg * random.uniform(0.05, 0.2)
            c.execute(
                """INSERT INTO hops
                   (measurement_id, hop_num, hostname, loss_pct, avg_rtt, best_rtt, worst_rtt, stdev_rtt)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (mid, hop_num, hostname, loss, avg,
                 avg - stdev, avg + stdev * 2, stdev),
            )
        dt += timedelta(minutes=5)
        count += 1

    conn.commit()
    conn.close()
    print(f"モックデータ投入完了: {count} 件の測定レコード（24時間分, 5分間隔）")


if __name__ == "__main__":
    main()
