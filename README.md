# home-network-visualizer

自宅ネット環境のホップ別レイテンシ・パケットロスを可視化するダッシュボード。
夕方〜夜間の速度低下をホップ単位で特定することを目的としている。

## スクリーンショット

> `make demo` で起動後、http://127.0.0.1:8000 にアクセス

![dashboard](docs/screenshot.png)

## 構成

```
.
├── collector.py      # mtr を定期実行して SQLite に保存
├── app.py            # FastAPI ダッシュボード & API
├── seed_mock.py      # デモ用モックデータ投入スクリプト
├── templates/
│   ├── base.html             # 共通 head・CSS・CDN（HTMX / Chart.js）
│   ├── index.html            # メインページ（base.html 継承・HTMX 属性）
│   └── partials/
│       └── latest_table.html # 最新測定結果テーブル行フラグメント
└── Makefile          # ショートカットコマンド
```

## セットアップ

```bash
# 依存パッケージのインストール
uv sync
```

## 使い方

### デモ（モックデータ）

```bash
make demo
```

24時間分のモックデータを生成してサーバーを起動する。
夕方〜夜間（18〜23時）に輻輳が発生するパターンを再現。

### 本番運用

**1. コレクター起動**（別ターミナル）

```bash
# デフォルト: 8.8.8.8 を 5分間隔で計測
sudo uv run python collector.py

# オプション例
sudo uv run python collector.py --target 1.1.1.1 --interval 60 --cycles 5
```

| オプション | デフォルト | 説明 |
|---|---|---|
| `--target` | `8.8.8.8` | 監視対象ホスト |
| `--interval` | `300` | 計測間隔（秒） |
| `--cycles` | `10` | mtr サイクル数 |
| `--db` | `network.db` | SQLite DB パス |
| `--once` | — | 1回だけ実行して終了 |

**2. ダッシュボード起動**

```bash
make run
```

http://127.0.0.1:8000 をブラウザで開く。

### その他

```bash
make seed    # モックデータだけ再生成（サーバー起動しない）
make clean   # DB削除
```

## API

| エンドポイント | 説明 |
|---|---|
| `GET /api/chart-data?hours=6` | グラフ用時系列データ（RTT・ロス率） |
| `GET /api/latest` | 最新測定結果（ホップ一覧・JSON） |
| `GET /api/stats` | 記録件数・期間などの統計 |
| `GET /partials/latest?hours=6` | 最新測定結果テーブル行（HTML フラグメント・HTMX 用） |

## 動作環境

- macOS（mtr は `sudo` で実行）
- Python 3.9+
- mtr (`brew install mtr`)
