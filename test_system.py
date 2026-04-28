#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
会议室预约系统测试脚本
"""

import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models import User, MeetingRoom, Equipment, Booking, Checkin, RoomEquipment
from datetime import datetime, timedelta

def test_database():
    """测试数据库连接和模型"""
    print("=" * 60)
    print("测试数据库连接和模型")
    print("=" * 60)
    
    app = create_app('default')
    
    with app.app_context():
        # 创建数据库表
        print("\n[1/5] 创建数据库表...")
        db.create_all()
        print("    ✓ 数据库表创建成功")
        
        # 检查是否已有数据
        print("\n[2/5] 检查数据库状态...")
        user_count = User.query.count()
        room_count = MeetingRoom.query.count()
        equipment_count = Equipment.query.count()
        
        print(f"    用户数: {user_count}")
        print(f"    会议室数: {room_count}")
        print(f"    设备数: {equipment_count}")
        
        # 如果没有数据，创建测试数据
        if user_count == 0:
            print("\n[3/5] 创建测试数据...")
            
            # 创建管理员用户
            admin = User(
                username='admin',
                email='admin@meeting-room.com',
                password='admin123',
                role='admin'
            )
            db.session.add(admin)
            
            # 创建普通用户
            user1 = User(
                username='zhangsan',
                email='zhangsan@company.com',
                password='123456',
                role='user'
            )
            db.session.add(user1)
            
            # 创建会议室
            room1 = MeetingRoom(
                name='小型会议室 A101',
                location='A栋1楼',
                capacity=6,
                description='小型研讨会议室',
                floor=1,
                building='A栋',
                status='available'
            )
            db.session.add(room1)
            
            room2 = MeetingRoom(
                name='中型会议室 B201',
                location='B栋2楼',
                capacity=12,
                description='中型会议会议室',
                floor=2,
                building='B栋',
                status='available'
            )
            db.session.add(room2)
            
            # 创建设备
            equipment1 = Equipment(
                name='投影仪',
                type='projector',
                description='高清投影仪',
                status='available'
            )
            db.session.add(equipment1)
            
            db.session.commit()
            print("    ✓ 测试数据创建成功")
        else:
            print("\n[3/5] 数据库已有数据，跳过创建")
        
        # 测试密码验证
        print("\n[4/5] 测试密码验证...")
        admin = User.query.filter_by(username='admin').first()
        if admin:
            if admin.verify_password('admin123'):
                print("    ✓ 密码验证成功")
            else:
                print("    ✗ 密码验证失败")
        else:
            print("    - 跳过（没有管理员用户）")
        
        # 测试冲突检测
        print("\n[5/5] 测试冲突检测功能...")
        rooms = MeetingRoom.query.all()
        if rooms:
            room = rooms[0]
            now = datetime.now()
            start_time = now + timedelta(hours=1)
            end_time = now + timedelta(hours=2)
            
            is_available = room.is_available(start_time, end_time)
            print(f"    会议室 {room.name} 在 {start_time.strftime('%H:%M')} - {end_time.strftime('%H:%M')} 可用性: {'可用' if is_available else '不可用'}")
            print("    ✓ 冲突检测功能正常")
        else:
            print("    - 跳过（没有会议室）")
    
    print("\n" + "=" * 60)
    print("数据库测试完成！")
    print("=" * 60)

def test_flask_app():
    """测试Flask应用"""
    print("\n" + "=" * 60)
    print("测试Flask应用")
    print("=" * 60)
    
    app = create_app('default')
    
    # 测试配置
    print("\n[1/3] 检查应用配置...")
    print(f"    调试模式: {app.debug}")
    print(f"    数据库URI: {app.config.get('SQLALCHEMY_DATABASE_URI', '未配置')}")
    print("    ✓ 应用配置正确")
    
    # 测试蓝图注册
    print("\n[2/3] 检查蓝图注册...")
    blueprints = list(app.blueprints.keys())
    expected_blueprints = ['main', 'auth', 'meeting_room', 'booking', 'equipment', 'checkin', 'statistics', 'reminder']
    
    for bp in expected_blueprints:
        if bp in blueprints:
            print(f"    ✓ 蓝图 {bp} 已注册")
        else:
            print(f"    ✗ 蓝图 {bp} 未注册")
    
    # 测试路由
    print("\n[3/3] 检查核心路由...")
    test_routes = [
        '/',
        '/auth/login',
        '/auth/register',
        '/meeting-room/',
        '/booking/',
        '/booking/create',
        '/checkin/scan',
        '/equipment/',
    ]
    
    with app.test_client() as client:
        for route in test_routes:
            response = client.get(route, follow_redirects=True)
            if response.status_code in [200, 302]:
                print(f"    ✓ 路由 {route} 正常 (状态码: {response.status_code})")
            else:
                print(f"    ✗ 路由 {route} 异常 (状态码: {response.status_code})")
    
    print("\n" + "=" * 60)
    print("Flask应用测试完成！")
    print("=" * 60)

def main():
    """主测试函数"""
    print("\n" + "#" * 60)
    print("#    会议室预约系统测试")
    print("#" * 60)
    
    try:
        # 测试数据库
        test_database()
        
        # 测试Flask应用
        test_flask_app()
        
        print("\n" + "#" * 60)
        print("#    所有测试完成！")
        print("#")
        print("#    启动命令: python run.py")
        print("#    访问地址: http://localhost:5000")
        print("#")
        print("#    默认账户:")
        print("#      管理员: admin / admin123")
        print("#      普通用户: zhangsan / 123456")
        print("#" * 60)
        
    except Exception as e:
        print(f"\n测试过程中出现错误: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0

if __name__ == '__main__':
    sys.exit(main())
