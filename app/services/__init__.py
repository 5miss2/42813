"""
服务模块
包含系统的核心业务逻辑服务
"""

from .conflict_service import (
    ConflictDetector,
    ConflictType,
    ConflictInfo,
    TimeSlot,
    conflict_detector
)

__all__ = [
    'ConflictDetector',
    'ConflictType',
    'ConflictInfo',
    'TimeSlot',
    'conflict_detector'
]
