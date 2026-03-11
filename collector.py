"""
ネットワークホップ監視コレクター
mtr を定期実行して SQLite に保存する
"""
import subprocess
import json
import sqlite3
import time
import argparse
from datetime import datetime

DB_PATH = "network.db"


def init_db(db_path: str):
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS measurements (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            target    TEXT NOT NULL,
            cycles    INTEGER NOT NULL
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS hops (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            measurement_id INTEGER NOT NULL,
            hop_num        INTEGER NOT NULL,
            hostname       TEXT,
            loss_pct       REAL,
            avg_rtt        REAL,
            best_rtt       REAL,
            worst_rtt      REAL,
            stdev_rtt      REAL,
            FOREIGN KEY (measurement_id) REFERENCES measurements(id)
        )
    """)
    conn.commit()
    conn.close()


def run_mtr(target: str, cycles: int) -> dict:
    cmd = [
        "sudo", "mtr",
        "--report",
        "--json",
        f"--report-cycles={cycles}",
        target,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise RuntimeError(f"mtr failed: {result.stderr.strip()}")
    return json.loads(result.stdout)


def save_measurement(db_path: str, target: str, cycles: int, mtr_data: dict) -> tuple[str, int]:
    timestamp = datetime.now().isoformat(timespec="seconds")
    hubs = mtr_data["report"]["hubs"]

    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute(
        "INSERT INTO measurements (timestamp, target, cycles) VALUES (?, ?, ?)",
        (timestamp, target, cycles),
    )
    measurement_id = c.lastrowid

    for hub in hubs:
        c.execute(
            """
            INSERT INTO hops
                (measurement_id, hop_num, hostname, loss_pct, avg_rtt, best_rtt, worst_rtt, stdev_rtt)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                measurement_id,
                hub["count"],
                hub.get("host", "???"),
                hub.get("Loss%", 0.0),
                hub.get("Avg", 0.0),
                hub.get("Best", 0.0),
                hub.get("Wrst", 0.0),
                hub.get("StDev", 0.0),
            ),
        )
    conn.commit()
    conn.close()
    return timestamp, len(hubs)


def main():
    parser = argparse.ArgumentParser(description="Network hop monitor collector")
    parser.add_argument("--target",   default="8.8.8.8", help="監視対象ホスト (default: 8.8.8.8)")
    parser.add_argument("--interval", type=int, default=300, help="実行間隔（秒）(default: 300)")
    parser.add_argument("--cycles",   type=int, default=10,  help="mtr サイクル数 (default: 10)")
    parser.add_argument("--db",       default=DB_PATH,       help="SQLite DB パス")
    parser.add_argument("--once",     action="store_true",   help="1回だけ実行して終了")
    args = parser.parse_args()

    init_db(args.db)
    print(f"Collector 起動: target={args.target}, interval={args.interval}s, cycles={args.cycles}")
    print(f"DB: {args.db}")

    while True:
        try:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] mtr 実行中...", flush=True)
            data = run_mtr(args.target, args.cycles)
            ts, hop_count = save_measurement(args.db, args.target, args.cycles, data)
            print(f"[{datetime.now().strftime('%H:%M:%S')}] 保存完了: {hop_count} ホップ @ {ts}", flush=True)
        except Exception as e:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] エラー: {e}", flush=True)

        if args.once:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
