.PHONY: demo run collect seed clean

# モックデータを投入してサーバー起動
demo:
	uv run python seed_mock.py
	uv run uvicorn app:app --port 8000

# コレクターを実行（300秒間隔、対象: 8.8.8.8）
collect:
	uv run python collector.py

# 実データでサーバーだけ起動
run:
	uv run uvicorn app:app --port 8000

# モックデータだけ再生成（サーバー起動しない）
seed:
	uv run python seed_mock.py

# DBを削除してリセット
clean:
	rm -f network.db
