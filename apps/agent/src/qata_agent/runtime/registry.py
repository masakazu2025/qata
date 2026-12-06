"""機能の登録の表。features/ のファイルを並べて読み、各ファイルの FEATURE を集める。"""

from __future__ import annotations

import importlib
import pkgutil

from .. import features
from ..core.feature import Feature


def load_features() -> dict[str, Feature]:
    """features/ の各ファイルの FEATURE を、機能の名前で引ける表にする。"""
    table: dict[str, Feature] = {}
    for module_info in pkgutil.iter_modules(features.__path__):
        module = importlib.import_module(f"{features.__name__}.{module_info.name}")
        feature = getattr(module, "FEATURE", None)
        if isinstance(feature, Feature):
            if feature.name in table:
                raise ValueError(f"機能の名前が重なっている: {feature.name}")
            table[feature.name] = feature
    return table
