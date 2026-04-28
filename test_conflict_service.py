#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
冲突检测服务测试脚本
"""

import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from datetime import datetime, date, time, timedelta
from app import create_app, db
from app.models import MeetingRoom, Booking, User
from app.services import conflict_detector, ConflictType, ConflictInfo


def test_conflict_detection():
    """测试冲突检测功能"""
    print("=" * 60)
    print("测试冲突检测服务")
    print("=" * 60)
    
    app = create_app('default')
    
    with app.app_context():
        # 创建数据库表
        db.create_all()
        
        # 清理测试数据
        Booking.query.delete()
        MeetingRoom.query.delete()
        User.query.delete()
        db.session.commit()
        
        # 创建测试用户
        user = User(
            username='test_user',
            email='test@test.com',
            password='123456',
            role='user'
        )
        db.session.add(user)
        db.session.commit()
        
        # 创建测试会议室
        room = MeetingRoom(
            name='测试会议室 A101',
            location='A栋1楼',
            capacity=10,
            status='available'
        )
        db.session.add(room)
        db.session.commit()
        
        # 创建明天的日期（确保时间在工作时间内）
        tomorrow = date.today() + timedelta(days=1)
        
        # 测试1: 基础时间验证
        print("\n[测试1] 基础时间验证")
        print("-" * 40)
        
        # 测试1a: 结束时间早于开始时间
        start_time = datetime.combine(tomorrow, time(10, 0))
        end_time = datetime.combine(tomorrow, time(9, 0))  # 结束时间更早
        
        has_conflict, conflicts = conflict_detector.check_all_conflicts(
            room_id=room.id,
            start_time=start_time,
            end_time=end_time,
            attendees=5
        )
        
        print(f"  开始时间: {start_time.strftime('%H:%M')}")
        print(f"  结束时间: {end_time.strftime('%H:%M')}")
        print(f"  是否有冲突: {has_conflict}")
        if has_conflict:
            for conflict in conflicts:
                print(f"  冲突类型: {conflict.conflict_type.value}")
                print(f"  冲突消息: {conflict.message}")
        
        assert has_conflict, "应该检测到时间范围无效"
        print("  ✓ 测试通过：正确检测到结束时间早于开始时间")
        
        # 测试1b: 时间已过
        print("\n[测试1b] 时间已过验证")
        print("-" * 40)
        
        # 使用昨天的时间
        yesterday = date.today() - timedelta(days=1)
        start_time = datetime.combine(yesterday, time(10, 0))
        end_time = datetime.combine(yesterday, time(11, 0))
        
        has_conflict, conflicts = conflict_detector.check_all_conflicts(
            room_id=room.id,
            start_time=start_time,
            end_time=end_time,
            attendees=5
        )
        
        print(f"  开始时间: {start_time.strftime('%Y-%m-%d %H:%M')} (已过)")
        print(f"  是否有冲突: {has_conflict}")
        
        assert has_conflict, "应该检测到时间已过"
        print("  ✓ 测试通过：正确检测到时间已过")
        
        # 测试2: 容量验证
        print("\n[测试2] 容量验证")
        print("-" * 40)
        
        # 使用明天工作时间内的时间
        start_time = datetime.combine(tomorrow, time(9, 0))
        end_time = datetime.combine(tomorrow, time(10, 0))
        
        # 测试2a: 容量超出
        has_conflict, conflicts = conflict_detector.check_all_conflicts(
            room_id=room.id,
            start_time=start_time,
            end_time=end_time,
            attendees=15  # 超过容量10
        )
        
        print(f"  会议室容量: {room.capacity}人")
        print(f"  参会人数: 15人")
        print(f"  预约时间: {start_time.strftime('%H:%M')} - {end_time.strftime('%H:%M')}")
        print(f"  是否有冲突: {has_conflict}")
        
        assert has_conflict, "应该检测到容量超出"
        print("  ✓ 测试通过：正确检测到容量超出")
        
        # 测试2b: 容量正常
        has_conflict, conflicts = conflict_detector.check_all_conflicts(
            room_id=room.id,
            start_time=start_time,
            end_time=end_time,
            attendees=5  # 正常容量
        )
        
        print(f"\n  会议室容量: {room.capacity}人")
        print(f"  参会人数: 5人")
        print(f"  预约时间: {start_time.strftime('%H:%M')} - {end_time.strftime('%H:%M')}")
        print(f"  是否有冲突: {has_conflict}")
        if has_conflict:
            for conflict in conflicts:
                print(f"  冲突类型: {conflict.conflict_type.value}")
                print(f"  冲突消息: {conflict.message}")
        
        assert not has_conflict, "容量正常应该没有冲突"
        print("  ✓ 测试通过：容量正常时没有冲突")
        
        # 测试3: 工作时间验证
        print("\n[测试3] 工作时间验证")
        print("-" * 40)
        
        # 测试3a: 早于工作时间
        start_time = datetime.combine(tomorrow, time(7, 0))  # 7:00
        end_time = datetime.combine(tomorrow, time(8, 0))  # 8:00
        
        has_conflict, conflicts = conflict_detector.check_all_conflicts(
            room_id=room.id,
            start_time=start_time,
            end_time=end_time,
            attendees=5
        )
        
        print(f"  预约时间: {start_time.strftime('%H:%M')} - {end_time.strftime('%H:%M')}")
        print(f"  工作时间: 8:00 - 22:00")
        print(f"  是否有冲突: {has_conflict}")
        
        assert has_conflict, "应该检测到不在工作时间内"
        print("  ✓ 测试通过：正确检测到不在工作时间内")
        
        # 测试3b: 正常工作时间
        start_time = datetime.combine(tomorrow, time(9, 0))  # 9:00
        end_time = datetime.combine(tomorrow, time(10, 0))  # 10:00
        
        has_conflict, conflicts = conflict_detector.check_all_conflicts(
            room_id=room.id,
            start_time=start_time,
            end_time=end_time,
            attendees=5
        )
        
        print(f"\n  预约时间: {start_time.strftime('%H:%M')} - {end_time.strftime('%H:%M')}")
        print(f"  是否有冲突: {has_conflict}")
        
        assert not has_conflict, "工作时间内应该没有冲突"
        print("  ✓ 测试通过：工作时间内没有冲突")
        
        # 测试4: 时间重叠检测
        print("\n[测试4] 时间重叠检测")
        print("-" * 40)
        
        # 创建一个已存在的预约
        existing_booking = Booking(
            meeting_room_id=room.id,
            user_id=user.id,
            title='已存在的会议',
            start_time=datetime.combine(tomorrow, time(10, 0)),
            end_time=datetime.combine(tomorrow, time(12, 0)),
            status='confirmed',
            qr_code='test_booking_1'
        )
        db.session.add(existing_booking)
        db.session.commit()
        
        print(f"  已存在预约: 10:00 - 12:00")
        
        # 测试4a: 完全重叠
        start_time = datetime.combine(tomorrow, time(10, 30))
        end_time = datetime.combine(tomorrow, time(11, 30))
        
        has_conflict, conflicts = conflict_detector.check_all_conflicts(
            room_id=room.id,
            start_time=start_time,
            end_time=end_time,
            attendees=5
        )
        
        print(f"\n  测试4a: 完全重叠 (10:30 - 11:30)")
        print(f"  是否有冲突: {has_conflict}")
        
        assert has_conflict, "应该检测到时间重叠"
        print("  ✓ 测试通过：正确检测到时间重叠")
        
        # 测试4b: 部分重叠（开始时间在已有预约内）
        start_time = datetime.combine(tomorrow, time(11, 0))
        end_time = datetime.combine(tomorrow, time(13, 0))
        
        has_conflict, conflicts = conflict_detector.check_all_conflicts(
            room_id=room.id,
            start_time=start_time,
            end_time=end_time,
            attendees=5
        )
        
        print(f"\n  测试4b: 部分重叠 (11:00 - 13:00)")
        print(f"  是否有冲突: {has_conflict}")
        
        assert has_conflict, "应该检测到时间重叠"
        print("  ✓ 测试通过：正确检测到部分时间重叠")
        
        # 测试4c: 边界情况（刚好衔接）
        start_time = datetime.combine(tomorrow, time(12, 0))
        end_time = datetime.combine(tomorrow, time(13, 0))
        
        has_conflict, conflicts = conflict_detector.check_all_conflicts(
            room_id=room.id,
            start_time=start_time,
            end_time=end_time,
            attendees=5
        )
        
        print(f"\n  测试4c: 边界情况 (12:00 - 13:00，刚好衔接)")
        print(f"  是否有冲突: {has_conflict}")
        
        assert not has_conflict, "边界衔接应该没有冲突"
        print("  ✓ 测试通过：边界衔接没有冲突")
        
        # 测试4d: 完全不重叠
        start_time = datetime.combine(tomorrow, time(14, 0))
        end_time = datetime.combine(tomorrow, time(15, 0))
        
        has_conflict, conflicts = conflict_detector.check_all_conflicts(
            room_id=room.id,
            start_time=start_time,
            end_time=end_time,
            attendees=5
        )
        
        print(f"\n  测试4d: 完全不重叠 (14:00 - 15:00)")
        print(f"  是否有冲突: {has_conflict}")
        
        assert not has_conflict, "完全不重叠应该没有冲突"
        print("  ✓ 测试通过：完全不重叠没有冲突")
        
        # 测试5: 可用时间段查找
        print("\n[测试5] 可用时间段查找")
        print("-" * 40)
        
        available_slots = conflict_detector.find_available_slots(
            room_id=room.id,
            check_date=tomorrow,
            duration_minutes=60  # 需要60分钟
        )
        
        print(f"  查找明天可用的60分钟时间段:")
        for i, slot in enumerate(available_slots):
            print(f"    {i+1}. {slot.start.strftime('%H:%M')} - {slot.end.strftime('%H:%M')}")
        
        assert len(available_slots) > 0, "应该找到可用时间段"
        print(f"  ✓ 测试通过：找到 {len(available_slots)} 个可用时间段")
        
        # 测试6: 会议室状态检测
        print("\n[测试6] 会议室状态检测")
        print("-" * 40)
        
        # 将会议室设置为维护中
        room.status = 'maintenance'
        db.session.commit()
        
        start_time = datetime.combine(tomorrow, time(9, 0))
        end_time = datetime.combine(tomorrow, time(10, 0))
        
        has_conflict, conflicts = conflict_detector.check_all_conflicts(
            room_id=room.id,
            start_time=start_time,
            end_time=end_time,
            attendees=5
        )
        
        print(f"  会议室状态: 维护中")
        print(f"  是否有冲突: {has_conflict}")
        
        assert has_conflict, "维护中的会议室应该不可用"
        print("  ✓ 测试通过：正确检测到维护中的会议室")
        
        # 恢复会议室状态
        room.status = 'available'
        db.session.commit()
        
        # 测试7: 预约时长限制
        print("\n[测试7] 预约时长限制")
        print("-" * 40)
        
        # 测试7a: 预约时长太短（少于15分钟）
        start_time = datetime.combine(tomorrow, time(9, 0))
        end_time = datetime.combine(tomorrow, time(9, 10))  # 只有10分钟
        
        has_conflict, conflicts = conflict_detector.check_all_conflicts(
            room_id=room.id,
            start_time=start_time,
            end_time=end_time,
            attendees=5
        )
        
        print(f"  预约时长: 10分钟 (少于15分钟)")
        print(f"  是否有冲突: {has_conflict}")
        
        assert has_conflict, "应该检测到预约时长太短"
        print("  ✓ 测试通过：正确检测到预约时长太短")
        
        # 测试7b: 预约时长太长（超过8小时）
        start_time = datetime.combine(tomorrow, time(9, 0))
        end_time = datetime.combine(tomorrow, time(18, 0))  # 9小时
        
        has_conflict, conflicts = conflict_detector.check_all_conflicts(
            room_id=room.id,
            start_time=start_time,
            end_time=end_time,
            attendees=5
        )
        
        print(f"\n  预约时长: 9小时 (超过8小时)")
        print(f"  是否有冲突: {has_conflict}")
        
        assert has_conflict, "应该检测到预约时长太长"
        print("  ✓ 测试通过：正确检测到预约时长太长")
        
        print("\n" + "=" * 60)
        print("所有测试通过！")
        print("=" * 60)
        
        # 清理测试数据
        Booking.query.delete()
        MeetingRoom.query.delete()
        User.query.delete()
        db.session.commit()


def test_conflict_types():
    """测试冲突类型枚举"""
    print("\n" + "=" * 60)
    print("测试冲突类型枚举")
    print("=" * 60)
    
    # 验证所有冲突类型
    conflict_types = [
        (ConflictType.TIME_OVERLAP, "time_overlap"),
        (ConflictType.ROOM_UNAVAILABLE, "room_unavailable"),
        (ConflictType.CAPACITY_EXCEEDED, "capacity_exceeded"),
        (ConflictType.PAST_TIME, "past_time"),
        (ConflictType.INVALID_TIME_RANGE, "invalid_time_range"),
        (ConflictType.MAINTENANCE, "maintenance"),
    ]
    
    for conflict_type, expected_value in conflict_types:
        assert conflict_type.value == expected_value, f"冲突类型值错误: {conflict_type.name}"
        print(f"  ✓ {conflict_type.name} = {expected_value}")
    
    print("\n  ✓ 所有冲突类型枚举正确")


def main():
    """主测试函数"""
    print("\n" + "#" * 60)
    print("#    冲突检测服务测试")
    print("#" * 60)
    
    try:
        # 测试冲突类型
        test_conflict_types()
        
        # 测试冲突检测功能
        test_conflict_detection()
        
        print("\n" + "#" * 60)
        print("#    所有测试完成！")
        print("#" * 60)
        
    except Exception as e:
        print(f"\n测试过程中出现错误: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
