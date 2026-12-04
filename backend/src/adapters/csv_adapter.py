"""
CSV Adapter — reads a CSV file into memory and exposes it as a data source.
"""
import csv
from typing import Any, AsyncIterator, Dict, List, Optional

from src.adapters.base_adapter import BaseDataAdapter
from src.models.reconciliation import DataSourceConfig


class CSVAdapter(BaseDataAdapter):
    """
    Reads a CSV file into memory on connect and implements the full
    BaseDataAdapter interface so it can be used in any reconciliation pipeline.
    """

    def __init__(self, config: DataSourceConfig, csv_file: str):
        super().__init__(config)
        self.csv_file = csv_file
        self.data: List[Dict[str, Any]] = []

    async def connect(self) -> bool:
        # utf-8-sig strips the BOM that Windows tools sometimes prepend to UTF-8 files
        with open(self.csv_file, "r", newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            self.data = list(reader)
        self._is_connected = True
        return True

    async def disconnect(self) -> None:
        self._is_connected = False

    async def test_connection(self) -> Dict[str, Any]:
        return {"success": True, "file": self.csv_file, "connected": self._is_connected}

    async def fetch_data(
        self,
        filters: Optional[Dict[str, Any]] = None,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        return self.data[offset : offset + limit] if limit else self.data[offset:]

    async def fetch_data_stream(
        self,
        filters: Optional[Dict[str, Any]] = None,
        batch_size: int = 1000,
    ) -> AsyncIterator[List[Dict[str, Any]]]:
        for i in range(0, len(self.data), batch_size):
            yield self.data[i : i + batch_size]

    async def get_record_count(self, filters: Optional[Dict[str, Any]] = None) -> int:
        return len(self.data)

    async def get_schema(self) -> Dict[str, Any]:
        if not self.data:
            return {"columns": []}
        return {"columns": list(self.data[0].keys())}
