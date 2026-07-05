"""数据合并处理器"""

from __future__ import annotations

from typing import Any, Optional

from loguru import logger

from ..models.data import QueryResult


class DataMerger:
    """多数据源合并"""

    @staticmethod
    def merge(
        sources: list[QueryResult],
        merge_type: str = "concat",  # concat, join
        join_key: Optional[str] = None,
        join_type: str = "inner",  # inner, left, outer
    ) -> list[dict]:
        """合并多个查询结果"""
        if merge_type == "concat":
            return DataMerger._concat(sources)
        elif merge_type == "join":
            return DataMerger._join(sources, join_key, join_type)
        else:
            raise ValueError(f"Unknown merge type: {merge_type}")

    @staticmethod
    def _concat(sources: list[QueryResult]) -> list[dict]:
        records = []
        for src in sources:
            records.extend([row.cells for row in src.rows])
        logger.info(f"Merged {len(sources)} sources, total {len(records)} records")
        return records

    @staticmethod
    def _join(
        sources: list[QueryResult],
        key: Optional[str],
        join_type: str,
    ) -> list[dict]:
        if not key or len(sources) < 2:
            return DataMerger._concat(sources)

        left = [row.cells for row in sources[0].rows]
        right = [row.cells for row in sources[1].rows]

        left_index = {r.get(key): r for r in left}
        right_index = {r.get(key): r for r in right}

        merged = []

        if join_type == "inner":
            for k in left_index:
                if k in right_index:
                    merged.append({**left_index[k], **right_index[k]})

        elif join_type == "left":
            for k in left_index:
                merged.append({**left_index[k], **right_index.get(k, {})})

        elif join_type == "outer":
            all_keys = set(left_index) | set(right_index)
            for k in all_keys:
                merged.append(
                    {**left_index.get(k, {}), **right_index.get(k, {})}
                )

        logger.info(f"{join_type}-join completed: {len(merged)} records")
        return merged
