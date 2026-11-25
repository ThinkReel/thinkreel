# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

import json
import uuid
from datetime import datetime
from enum import Enum

def object_to_dict(obj):
    if isinstance(obj, (str, int, float, bool, type(None))):
        return obj
    elif isinstance(obj, datetime):
        return obj.isoformat()
    elif isinstance(obj, uuid.UUID):
        return str(obj)
    elif isinstance(obj, Enum):
        return obj.value
    elif isinstance(obj, dict):
        return {k: object_to_dict(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [object_to_dict(item) for item in obj]
    elif hasattr(obj, 'to_dict'):
        return obj.to_dict()
    elif hasattr(obj, '__dict__'):
        return {
            k: object_to_dict(v)
            for k, v in obj.__dict__.items()
            if not k.startswith('_')
        }
    else:
        # 最后兜底
        # Final fallback.
        return str(obj)

def object_to_json(obj):
    return json.dumps(obj, default=object_to_dict, ensure_ascii=False)


def serialize_with_aliases(obj):
    """统一序列化函数，兼容Pydantic对象和字典对象

    Args:
        obj: 可以是Pydantic BaseModel对象或字典对象

    Returns:
        序列化后的字典，保持别名格式

    Unified serialization supporting Pydantic objects and dictionaries.

    Args:
        obj: A Pydantic BaseModel or dictionary.

    Returns:
        Serialized dictionary preserving aliases.
    """
    if hasattr(obj, 'dict'):
        # 如果是Pydantic对象，使用别名序列化
        # Serialize Pydantic objects using aliases.
        return obj.dict(by_alias=True)
    elif isinstance(obj, dict):
        # 如果是字典对象，直接返回（假设已经是正确格式）
        # Return dictionaries directly, assuming they already have the correct format.
        return obj
    else:
        # 其他类型，尝试转换为字典
        # Try converting other types to dictionaries.
        try:
            return dict(obj)
        except (TypeError, ValueError):
            # 如果转换失败，返回原始对象
            # Return the original object if conversion fails.
            return obj

if __name__ == '__main__':
    _v = object_to_dict('hello')
    _v = object_to_dict(1)
    _v = object_to_dict(1.2)
    _v = object_to_dict({"key": "value"})
    v = json.dumps(_v) if isinstance(_v, dict) else _v
