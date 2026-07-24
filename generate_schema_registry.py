import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BASE_DIR.parent
sys.path.insert(0, str(ROOT_DIR))
sys.path.insert(0, str(BASE_DIR / "agent_versions" / "v3_local"))

import main_v3_local_agent as agent  # noqa: E402
from cofat_chat_api.services.schema_registry import (  # noqa: E402
    build_registry_from_rows,
    query_information_schema,
    save_schema_registry,
)


DATABASES = ["CWMS_MP", "EDI_CWH_NOG", "UserManagementDB"]


def run() -> None:
    rows = query_information_schema(lambda sql: agent.sql_query_raw(sql, max_rows=1000), DATABASES)
    registry = build_registry_from_rows(rows)
    save_schema_registry(registry)
    print(f"schema_registry tables={registry['table_count']} columns={registry['column_count']}")


if __name__ == "__main__":
    run()
