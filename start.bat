@echo off
echo ============================================
echo   会议室预约系统启动脚本
echo ============================================
echo.

REM 检查Python是否安装
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到Python，请先安装Python 3.8+
    echo 下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [1/4] 检查Python环境...
python --version
echo.

echo [2/4] 安装依赖包...
pip install -r requirements.txt -q
if errorlevel 1 (
    echo [警告] 部分依赖安装可能失败，请手动运行: pip install -r requirements.txt
)
echo.

echo [3/4] 初始化数据库...
python -c "
from app import create_app, db
from app.models import User, MeetingRoom, Equipment, RoomEquipment
from datetime import datetime

app = create_app('default')
with app.app_context():
    # 创建数据库表
    db.create_all()
    print('数据库表创建完成')
    
    # 检查是否已有数据
    if User.query.first() is None:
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
        
        user2 = User(
            username='lisi',
            email='lisi@company.com',
            password='123456',
            role='user'
        )
        db.session.add(user2)
        
        # 创建会议室
        room1 = MeetingRoom(
            name='小型会议室 A101',
            location='A栋1楼',
            capacity=6,
            description='小型研讨会议室，配备白板和投影仪',
            floor=1,
            building='A栋',
            status='available'
        )
        db.session.add(room1)
        
        room2 = MeetingRoom(
            name='中型会议室 B201',
            location='B栋2楼',
            capacity=12,
            description='中型会议会议室，配备视频会议系统',
            floor=2,
            building='B栋',
            status='available'
        )
        db.session.add(room2)
        
        room3 = MeetingRoom(
            name='大型会议室 C301',
            location='C栋3楼',
            capacity=30,
            description='大型多功能会议室，配备高级音响系统',
            floor=3,
            building='C栋',
            status='available'
        )
        db.session.add(room3)
        
        # 创建设备
        equipment1 = Equipment(
            name='松下投影仪 PT-X337C',
            type='projector',
            description='3300流明投影仪，支持HDMI和VGA接口',
            status='available'
        )
        db.session.add(equipment1)
        
        equipment2 = Equipment(
            name='电子白板 交互式',
            type='whiteboard',
            description='65英寸交互式电子白板，支持触控书写',
            status='available'
        )
        db.session.add(equipment2)
        
        equipment3 = Equipment(
            name='视频会议终端 华为Box300',
            type='video_conference',
            description='高清视频会议终端，支持1080P',
            status='available'
        )
        db.session.add(equipment3)
        
        equipment4 = Equipment(
            name='无线麦克风 舒尔',
            type='microphone',
            description='手持无线麦克风，UHF频段',
            status='available'
        )
        db.session.add(equipment4)
        
        db.session.commit()
        
        # 配置会议室设备
        re1 = RoomEquipment(meeting_room_id=1, equipment_id=1, quantity=1)
        re2 = RoomEquipment(meeting_room_id=1, equipment_id=2, quantity=1)
        re3 = RoomEquipment(meeting_room_id=2, equipment_id=1, quantity=1)
        re4 = RoomEquipment(meeting_room_id=2, equipment_id=3, quantity=1)
        re5 = RoomEquipment(meeting_room_id=3, equipment_id=1, quantity=2)
        re6 = RoomEquipment(meeting_room_id=3, equipment_id=3, quantity=1)
        re7 = RoomEquipment(meeting_room_id=3, equipment_id=4, quantity=4)
        
        db.session.add_all([re1, re2, re3, re4, re5, re6, re7])
        db.session.commit()
        
        print('示例数据已创建')
    else:
        print('数据库已有数据，跳过初始化')
"
echo.

echo [4/4] 启动Web服务器...
echo.
echo ============================================
echo   系统启动成功！
echo ============================================
echo.
echo 访问地址: http://localhost:5000
echo.
echo 默认账户:
echo   管理员: admin / admin123
echo   普通用户: zhangsan / 123456
echo               lisi / 123456
echo.
echo 按 Ctrl+C 停止服务器
echo ============================================
echo.

python run.py
