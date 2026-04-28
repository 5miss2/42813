import os
from app import create_app, db
from app.models import User, MeetingRoom, Equipment, Booking, Checkin, EquipmentBorrow, Reminder, Statistics, RoomEquipment, TimeSlot
from flask_migrate import Migrate
from datetime import datetime, date, time

app = create_app(os.getenv('FLASK_CONFIG') or 'default')
migrate = Migrate(app, db)

@app.shell_context_processor
def make_shell_context():
    return dict(db=db, 
                User=User, 
                MeetingRoom=MeetingRoom, 
                Equipment=Equipment,
                Booking=Booking,
                Checkin=Checkin,
                EquipmentBorrow=EquipmentBorrow,
                Reminder=Reminder,
                Statistics=Statistics,
                RoomEquipment=RoomEquipment,
                TimeSlot=TimeSlot)

@app.cli.command()
def initdb():
    """Initialize the database."""
    db.create_all()
    print('Database initialized!')

@app.cli.command()
def seeddb():
    """Seed the database with sample data."""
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
    room_equipment1 = RoomEquipment(
        meeting_room_id=1,
        equipment_id=1,
        quantity=1
    )
    db.session.add(room_equipment1)
    
    room_equipment2 = RoomEquipment(
        meeting_room_id=1,
        equipment_id=2,
        quantity=1
    )
    db.session.add(room_equipment2)
    
    room_equipment3 = RoomEquipment(
        meeting_room_id=2,
        equipment_id=1,
        quantity=1
    )
    db.session.add(room_equipment3)
    
    room_equipment4 = RoomEquipment(
        meeting_room_id=2,
        equipment_id=3,
        quantity=1
    )
    db.session.add(room_equipment4)
    
    room_equipment5 = RoomEquipment(
        meeting_room_id=3,
        equipment_id=1,
        quantity=2
    )
    db.session.add(room_equipment5)
    
    room_equipment6 = RoomEquipment(
        meeting_room_id=3,
        equipment_id=3,
        quantity=1
    )
    db.session.add(room_equipment6)
    
    room_equipment7 = RoomEquipment(
        meeting_room_id=3,
        equipment_id=4,
        quantity=4
    )
    db.session.add(room_equipment7)
    
    db.session.commit()
    
    print('Sample data seeded successfully!')
    print('Default admin account: admin / admin123')
    print('Default user accounts: zhangsan / 123456, lisi / 123456')

if __name__ == '__main__':
    # 启动提醒服务
    with app.app_context():
        from app.reminder.views import start_reminder_service
        start_reminder_service()
    
    app.run(debug=True, host='0.0.0.0', port=5000)
