"""
冲突检测服务
负责处理会议室预约的冲突检测、智能建议等功能
"""

from datetime import datetime, date, time, timedelta
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

from app import db
from app.models import MeetingRoom, Booking


class ConflictType(Enum):
    """冲突类型枚举"""
    TIME_OVERLAP = "time_overlap"  # 时间重叠
    ROOM_UNAVAILABLE = "room_unavailable"  # 会议室不可用
    CAPACITY_EXCEEDED = "capacity_exceeded"  # 容量超出
    PAST_TIME = "past_time"  # 时间已过
    INVALID_TIME_RANGE = "invalid_time_range"  # 无效时间范围
    MAINTENANCE = "maintenance"  # 维护中


@dataclass
class ConflictInfo:
    """冲突信息数据类"""
    conflict_type: ConflictType
    message: str
    conflicting_bookings: List[Dict] = None
    suggestion: str = None
    
    def to_dict(self) -> Dict:
        return {
            'conflict_type': self.conflict_type.value,
            'message': self.message,
            'conflicting_bookings': self.conflicting_bookings or [],
            'suggestion': self.suggestion
        }


@dataclass
class TimeSlot:
    """时间段数据类"""
    start: datetime
    end: datetime
    available: bool = True
    
    def duration_minutes(self) -> int:
        delta = self.end - self.start
        return int(delta.total_seconds() / 60)
    
    def overlaps_with(self, other: 'TimeSlot') -> bool:
        return self.start < other.end and self.end > other.start


class ConflictDetector:
    """
    冲突检测器
    提供统一的冲突检测接口
    """
    
    def __init__(self):
        self.min_booking_minutes = 15  # 最小预约时长15分钟
        self.max_booking_minutes = 480  # 最大预约时长8小时
        self.booking_start_hour = 8  # 最早预约时间8:00
        self.booking_end_hour = 22  # 最晚预约时间22:00
    
    def check_all_conflicts(
        self,
        room_id: int,
        start_time: datetime,
        end_time: datetime,
        attendees: int = 1,
        exclude_booking_id: Optional[int] = None
    ) -> Tuple[bool, List[ConflictInfo]]:
        """
        检查所有可能的冲突
        
        Args:
            room_id: 会议室ID
            start_time: 开始时间
            end_time: 结束时间
            attendees: 参会人数
            exclude_booking_id: 要排除的预约ID（用于编辑时）
            
        Returns:
            (是否有冲突, 冲突信息列表)
        """
        conflicts = []
        
        # 1. 检查时间范围有效性
        time_conflict = self._check_time_range_validity(start_time, end_time)
        if time_conflict:
            conflicts.append(time_conflict)
        
        # 2. 检查会议室是否可用
        room_conflict = self._check_room_availability(room_id)
        if room_conflict:
            conflicts.append(room_conflict)
        
        # 3. 检查参会人数
        capacity_conflict = self._check_capacity(room_id, attendees)
        if capacity_conflict:
            conflicts.append(capacity_conflict)
        
        # 4. 检查时间重叠冲突
        if not conflicts:  # 只有没有基础冲突时才检查时间重叠
            time_overlap_conflicts = self._check_time_overlap(
                room_id, start_time, end_time, exclude_booking_id
            )
            conflicts.extend(time_overlap_conflicts)
        
        return len(conflicts) > 0, conflicts
    
    def _check_time_range_validity(
        self, 
        start_time: datetime, 
        end_time: datetime
    ) -> Optional[ConflictInfo]:
        """检查时间范围有效性"""
        now = datetime.now()
        
        # 检查开始时间是否已过
        if start_time < now:
            return ConflictInfo(
                conflict_type=ConflictType.PAST_TIME,
                message="预约时间不能早于当前时间",
                suggestion="请选择未来的时间进行预约"
            )
        
        # 检查结束时间是否晚于开始时间
        if start_time >= end_time:
            return ConflictInfo(
                conflict_type=ConflictType.INVALID_TIME_RANGE,
                message="结束时间必须晚于开始时间",
                suggestion="请调整开始时间和结束时间"
            )
        
        # 检查预约时长
        duration_minutes = int((end_time - start_time).total_seconds() / 60)
        
        if duration_minutes < self.min_booking_minutes:
            return ConflictInfo(
                conflict_type=ConflictType.INVALID_TIME_RANGE,
                message=f"预约时长不能少于{self.min_booking_minutes}分钟",
                suggestion=f"请延长预约时间至至少{self.min_booking_minutes}分钟"
            )
        
        if duration_minutes > self.max_booking_minutes:
            return ConflictInfo(
                conflict_type=ConflictType.INVALID_TIME_RANGE,
                message=f"预约时长不能超过{self.max_booking_minutes}分钟（{self.max_booking_minutes//60}小时）",
                suggestion="请缩短预约时间或分多次预约"
            )
        
        # 检查是否在工作时间内
        if not self._is_within_working_hours(start_time, end_time):
            return ConflictInfo(
                conflict_type=ConflictType.INVALID_TIME_RANGE,
                message=f"预约时间必须在工作时间内（{self.booking_start_hour}:00 - {self.booking_end_hour}:00）",
                suggestion=f"请选择{self.booking_start_hour}:00到{self.booking_end_hour}:00之间的时间"
            )
        
        return None
    
    def _is_within_working_hours(
        self, 
        start_time: datetime, 
        end_time: datetime
    ) -> bool:
        """检查是否在工作时间内"""
        # 检查开始时间
        if start_time.hour < self.booking_start_hour:
            return False
        
        # 检查结束时间
        if end_time.hour > self.booking_end_hour or \
           (end_time.hour == self.booking_end_hour and end_time.minute > 0):
            return False
        
        return True
    
    def _check_room_availability(self, room_id: int) -> Optional[ConflictInfo]:
        """检查会议室是否可用"""
        room = MeetingRoom.query.get(room_id)
        
        if not room:
            return ConflictInfo(
                conflict_type=ConflictType.ROOM_UNAVAILABLE,
                message="会议室不存在",
                suggestion="请选择其他会议室"
            )
        
        if room.status == 'disabled':
            return ConflictInfo(
                conflict_type=ConflictType.ROOM_UNAVAILABLE,
                message="该会议室已被禁用",
                suggestion="请选择其他会议室"
            )
        
        if room.status == 'maintenance':
            return ConflictInfo(
                conflict_type=ConflictType.MAINTENANCE,
                message="该会议室正在维护中",
                suggestion="请选择其他会议室或稍后再试"
            )
        
        return None
    
    def _check_capacity(self, room_id: int, attendees: int) -> Optional[ConflictInfo]:
        """检查参会人数是否超出会议室容量"""
        room = MeetingRoom.query.get(room_id)
        
        if not room:
            return None  # 已经在room_availability中检查过
        
        if attendees > room.capacity:
            return ConflictInfo(
                conflict_type=ConflictType.CAPACITY_EXCEEDED,
                message=f"参会人数（{attendees}人）超出会议室容量（{room.capacity}人）",
                suggestion=f"请选择容量更大的会议室或减少参会人数"
            )
        
        return None
    
    def _check_time_overlap(
        self,
        room_id: int,
        start_time: datetime,
        end_time: datetime,
        exclude_booking_id: Optional[int] = None
    ) -> List[ConflictInfo]:
        """检查时间重叠冲突"""
        conflicts = []
        
        # 查询冲突的预约
        query = Booking.query.filter(
            Booking.meeting_room_id == room_id,
            Booking.status != 'cancelled',
            # 时间重叠条件：新预约的开始时间 < 已有预约的结束时间 
            # 且 新预约的结束时间 > 已有预约的开始时间
            db.or_(
                db.and_(
                    Booking.start_time < end_time,
                    Booking.end_time > start_time
                )
            )
        )
        
        # 排除当前预约（编辑时）
        if exclude_booking_id:
            query = query.filter(Booking.id != exclude_booking_id)
        
        conflicting_bookings = query.all()
        
        if conflicting_bookings:
            # 构建冲突信息
            conflict_details = []
            for booking in conflicting_bookings:
                conflict_details.append({
                    'id': booking.id,
                    'title': booking.title,
                    'start_time': booking.start_time.strftime('%Y-%m-%d %H:%M'),
                    'end_time': booking.end_time.strftime('%Y-%m-%d %H:%M'),
                    'user': booking.user.username
                })
            
            # 生成智能建议
            suggestion = self._generate_smart_suggestion(
                room_id, start_time, end_time, conflicting_bookings
            )
            
            conflicts.append(ConflictInfo(
                conflict_type=ConflictType.TIME_OVERLAP,
                message=f"所选时间段已有{len(conflicting_bookings)}个预约",
                conflicting_bookings=conflict_details,
                suggestion=suggestion
            ))
        
        return conflicts
    
    def _generate_smart_suggestion(
        self,
        room_id: int,
        start_time: datetime,
        end_time: datetime,
        conflicting_bookings: List[Booking]
    ) -> str:
        """生成智能建议"""
        suggestions = []
        
        # 获取冲突时间段
        conflict_slots = []
        for booking in conflicting_bookings:
            conflict_slots.append(TimeSlot(booking.start_time, booking.end_time, available=False))
        
        # 计算需要的时长
        requested_duration = int((end_time - start_time).total_seconds() / 60)
        
        # 查找同一天的可用时间段
        available_slots = self.find_available_slots(
            room_id, 
            start_time.date(), 
            requested_duration
        )
        
        if available_slots:
            suggestions.append("建议选择以下可用时间段：")
            for i, slot in enumerate(available_slots[:3]):  # 只显示前3个建议
                suggestions.append(
                    f"  {i+1}. {slot.start.strftime('%H:%M')} - {slot.end.strftime('%H:%M')}"
                )
        else:
            suggestions.append("该会议室当天已满，请选择其他日期或会议室")
        
        # 检查是否可以调整时间
        if len(conflicting_bookings) == 1:
            conflict = conflicting_bookings[0]
            # 检查是否可以安排在冲突之前
            if start_time.time() < conflict.start_time.time():
                suggestions.append(f"或尝试安排在 {conflict.start_time.strftime('%H:%M')} 之前结束")
            # 检查是否可以安排在冲突之后
            if end_time.time() > conflict.end_time.time():
                suggestions.append(f"或尝试安排在 {conflict.end_time.strftime('%H:%M')} 之后开始")
        
        return "\n".join(suggestions)
    
    def find_available_slots(
        self,
        room_id: int,
        check_date: date,
        duration_minutes: int,
        start_hour: int = None,
        end_hour: int = None
    ) -> List[TimeSlot]:
        """
        查找指定日期的可用时间段
        
        Args:
            room_id: 会议室ID
            check_date: 要检查的日期
            duration_minutes: 需要的时长（分钟）
            start_hour: 开始小时（默认8）
            end_hour: 结束小时（默认22）
            
        Returns:
            可用时间段列表
        """
        start_hour = start_hour or self.booking_start_hour
        end_hour = end_hour or self.booking_end_hour
        
        # 获取当天的所有预约
        bookings = Booking.query.filter(
            Booking.meeting_room_id == room_id,
            db.func.date(Booking.start_time) == check_date,
            Booking.status != 'cancelled'
        ).order_by(Booking.start_time.asc()).all()
        
        # 构建已占用的时间段
        occupied_slots = []
        for booking in bookings:
            occupied_slots.append(TimeSlot(
                booking.start_time,
                booking.end_time,
                available=False
            ))
        
        # 生成工作时间段
        available_slots = []
        
        # 工作时间开始
        current_time = datetime.combine(check_date, time(start_hour, 0))
        work_end_time = datetime.combine(check_date, time(end_hour, 0))
        
        # 按时间顺序处理每个已占用时间段
        for occupied in occupied_slots:
            # 如果当前时间到占用开始时间之间有空隙
            if current_time < occupied.start:
                # 检查空隙是否足够长
                gap_minutes = int((occupied.start - current_time).total_seconds() / 60)
                if gap_minutes >= duration_minutes:
                    # 计算可以容纳多少个时间段
                    num_slots = gap_minutes // duration_minutes
                    for i in range(num_slots):
                        slot_start = current_time + timedelta(minutes=i * duration_minutes)
                        slot_end = slot_start + timedelta(minutes=duration_minutes)
                        
                        # 确保不超过占用开始时间
                        if slot_end <= occupied.start:
                            available_slots.append(TimeSlot(slot_start, slot_end))
            
            # 更新当前时间为占用结束时间
            if occupied.end > current_time:
                current_time = occupied.end
        
        # 检查最后一个占用时间段之后的时间
        if current_time < work_end_time:
            remaining_minutes = int((work_end_time - current_time).total_seconds() / 60)
            if remaining_minutes >= duration_minutes:
                num_slots = remaining_minutes // duration_minutes
                for i in range(num_slots):
                    slot_start = current_time + timedelta(minutes=i * duration_minutes)
                    slot_end = slot_start + timedelta(minutes=duration_minutes)
                    
                    # 确保不超过工作结束时间
                    if slot_end <= work_end_time:
                        available_slots.append(TimeSlot(slot_start, slot_end))
        
        return available_slots
    
    def get_room_availability_matrix(
        self,
        room_id: int,
        check_date: date,
        interval_minutes: int = 30
    ) -> List[Dict]:
        """
        获取会议室可用性矩阵（用于前端显示）
        
        Args:
            room_id: 会议室ID
            check_date: 检查日期
            interval_minutes: 时间间隔（分钟）
            
        Returns:
            时间段可用性列表
        """
        availability = []
        
        # 获取当天的所有预约
        bookings = Booking.query.filter(
            Booking.meeting_room_id == room_id,
            db.func.date(Booking.start_time) == check_date,
            Booking.status != 'cancelled'
        ).all()
        
        # 生成时间段
        for hour in range(self.booking_start_hour, self.booking_end_hour):
            for minute in [0, 30] if interval_minutes == 30 else [0]:
                slot_start = datetime.combine(check_date, time(hour, minute))
                slot_end = slot_start + timedelta(minutes=interval_minutes)
                
                # 检查是否被占用
                is_available = True
                conflicting_booking = None
                
                for booking in bookings:
                    # 时间重叠检测
                    if slot_start < booking.end_time and slot_end > booking.start_time:
                        is_available = False
                        conflicting_booking = booking
                        break
                
                availability.append({
                    'start': slot_start.strftime('%H:%M'),
                    'end': slot_end.strftime('%H:%M'),
                    'available': is_available,
                    'booking': {
                        'id': conflicting_booking.id,
                        'title': conflicting_booking.title,
                        'user': conflicting_booking.user.username
                    } if conflicting_booking else None
                })
        
        return availability
    
    def check_batch_conflicts(
        self,
        room_ids: List[int],
        start_time: datetime,
        end_time: datetime,
        attendees: int = 1
    ) -> Dict[int, Tuple[bool, List[ConflictInfo]]]:
        """
        批量检查多个会议室的冲突
        
        Args:
            room_ids: 会议室ID列表
            start_time: 开始时间
            end_time: 结束时间
            attendees: 参会人数
            
        Returns:
            字典，key为会议室ID，value为(是否有冲突, 冲突列表)
        """
        results = {}
        
        for room_id in room_ids:
            has_conflict, conflicts = self.check_all_conflicts(
                room_id, start_time, end_time, attendees
            )
            results[room_id] = (has_conflict, conflicts)
        
        return results


# 创建全局冲突检测器实例
conflict_detector = ConflictDetector()
