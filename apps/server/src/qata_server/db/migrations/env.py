"""Alembic の実行の場所。接続は open_database() が渡す。

ログの設定（fileConfig）は読まない。qata-server のログの形を変えないため。
新しい機能の表を足すときは、その store.py をここで import して、表を Base に載せる。
"""

import importlib

from alembic import context

from qata_server.db.base import Base

# 表を Base に載せる（新しい機能の表は、ここに足す）
importlib.import_module("qata_server.procedures.store")
importlib.import_module("qata_server.translation.store")

connection = context.config.attributes.get("connection")
if connection is None:
    raise RuntimeError("接続は open_database() が渡す")

context.configure(
    connection=connection,
    target_metadata=Base.metadata,
    render_as_batch=True,
)
with context.begin_transaction():
    context.run_migrations()
