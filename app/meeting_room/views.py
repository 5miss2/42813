from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app.meeting_room import meeting_room
from app.models import MeetingRoom, RoomEquipment, Equipment, Booking
from app import db
from datetime import date, datetime, time

@meeting_room.route('/')
@login_required
def list():
    rooms = MeetingRoom.query.order_by(MeetingRoom.id.asc()).all()
    return render_template('meeting_room/list.html', rooms=rooms)

@meeting_room.route('/add', methods=['GET', 'POST'])
@login_required
def add():
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限添加会议室', 'danger')
        return redirect(url_for('meeting_room.list'))
    
    if request.method == 'POST':
        name = request.form.get('name')
        location = request.form.get('location')
        capacity = request.form.get('capacity')
        description = request.form.get('description')
        floor = request.form.get('floor')
        building = request.form.get('building')
        status = request.form.get('status', 'available')
        
        if not name:
            flash('会议室名称不能为空', 'danger')
            return redirect(url_for('meeting_room.add'))
        
        room = MeetingRoom(
            name=name,
            location=location,
            capacity=int(capacity) if capacity else 10,
            description=description,
            floor=int(floor) if floor else None,
            building=building,
            status=status
        )
        
        db.session.add(room)
        db.session.commit()
        
        flash('会议室添加成功！', 'success')
        return redirect(url_for('meeting_room.list'))
    
    return render_template('meeting_room/add.html')

@meeting_room.route('/edit/<int:room_id>', methods=['GET', 'POST'])
@login_required
def edit(room_id):
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限编辑会议室', 'danger')
        return redirect(url_for('meeting_room.list'))
    
    room = MeetingRoom.query.get_or_404(room_id)
    
    if request.method == 'POST':
        room.name = request.form.get('name')
        room.location = request.form.get('location')
        room.capacity = int(request.form.get('capacity')) if request.form.get('capacity') else 10
        room.description = request.form.get('description')
        room.floor = int(request.form.get('floor')) if request.form.get('floor') else None
        room.building = request.form.get('building')
        room.status = request.form.get('status', 'available')
        
        db.session.commit()
        flash('会议室更新成功！', 'success')
        return redirect(url_for('meeting_room.list'))
    
    return render_template('meeting_room/edit.html', room=room)

@meeting_room.route('/delete/<int:room_id>', methods=['POST'])
@login_required
def delete(room_id):
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限删除会议室', 'danger')
        return redirect(url_for('meeting_room.list'))
    
    room = MeetingRoom.query.get_or_404(room_id)
    
    # 检查是否有未完成的预约
    active_bookings = Booking.query.filter(
        Booking.meeting_room_id == room_id,
        Booking.status.notin_(['cancelled', 'completed'])
    ).count()
    
    if active_bookings > 0:
        flash('该会议室有未完成的预约，无法删除', 'danger')
        return redirect(url_for('meeting_room.list'))
    
    # 删除关联的会议室设备
    RoomEquipment.query.filter_by(meeting_room_id=room_id).delete()
    
    db.session.delete(room)
    db.session.commit()
    
    flash('会议室删除成功！', 'success')
    return redirect(url_for('meeting_room.list'))

@meeting_room.route('/detail/<int:room_id>')
@login_required
def detail(room_id):
    room = MeetingRoom.query.get_or_404(room_id)
    
    today = date.today()
    today_bookings = Booking.query.filter(
        Booking.meeting_room_id == room_id,
        db.func.date(Booking.start_time) == today,
        Booking.status != 'cancelled'
    ).order_by(Booking.start_time.asc()).all()
    
    # 获取会议室设备
    room_equipments = RoomEquipment.query.filter_by(meeting_room_id=room_id).all()
    
    return render_template('meeting_room/detail.html', 
                         room=room,
                         today_bookings=today_bookings,
                         room_equipments=room_equipments)

@meeting_room.route('/<int:room_id>/equipment', methods=['GET', 'POST'])
@login_required
def equipment(room_id):
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限管理会议室设备', 'danger')
        return redirect(url_for('meeting_room.list'))
    
    room = MeetingRoom.query.get_or_404(room_id)
    
    if request.method == 'POST':
        equipment_id = request.form.get('equipment_id')
        quantity = request.form.get('quantity', 1)
        
        # 检查是否已存在
        existing = RoomEquipment.query.filter_by(
            meeting_room_id=room_id,
            equipment_id=equipment_id
        ).first()
        
        if existing:
            existing.quantity = int(quantity)
        else:
            room_equipment = RoomEquipment(
                meeting_room_id=room_id,
                equipment_id=equipment_id,
                quantity=int(quantity)
            )
            db.session.add(room_equipment)
        
        db.session.commit()
        flash('设备添加成功！', 'success')
        return redirect(url_for('meeting_room.equipment', room_id=room_id))
    
    # 获取所有可用设备
    all_equipments = Equipment.query.filter_by(status='available').all()
    room_equipments = RoomEquipment.query.filter_by(meeting_room_id=room_id).all()
    
    return render_template('meeting_room/equipment.html',
                         room=room,
                         all_equipments=all_equipments,
                         room_equipments=room_equipments)

@meeting_room.route('/<int:room_id>/equipment/remove/<int:re_id>', methods=['POST'])
@login_required
def remove_equipment(room_id, re_id):
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限管理会议室设备', 'danger')
        return redirect(url_for('meeting_room.list'))
    
    room_equipment = RoomEquipment.query.get_or_404(re_id)
    db.session.delete(room_equipment)
    db.session.commit()
    
    flash('设备移除成功！', 'success')
    return redirect(url_for('meeting_room.equipment', room_id=room_id))

@meeting_room.route('/<int:room_id>/availability', methods=['GET'])
@login_required
def availability(room_id):
    room = MeetingRoom.query.get_or_404(room_id)
    check_date = request.args.get('date', date.today().strftime('%Y-%m-%d'))
    check_date = datetime.strptime(check_date, '%Y-%m-%d').date()
    
    # 获取当天的所有预约
    bookings = Booking.query.filter(
        Booking.meeting_room_id == room_id,
        db.func.date(Booking.start_time) == check_date,
        Booking.status != 'cancelled'
    ).order_by(Booking.start_time.asc()).all()
    
    # 生成时间段（从8:00到22:00，每30分钟一个时段）
    time_slots = []
    start_hour = 8
    end_hour = 22
    
    for hour in range(start_hour, end_hour):
        for minute in [0, 30]:
            slot_start = time(hour, minute)
            slot_end = time(hour + 1 if minute == 30 else hour, 0 if minute == 30 else 30)
            
            # 检查是否被预约占用
            is_available = True
            for booking in bookings:
                booking_start = booking.start_time.time()
                booking_end = booking.end_time.time()
                
                if (slot_start < booking_end and slot_end > booking_start):
                    is_available = False
                    break
            
            time_slots.append({
                'start': slot_start.strftime('%H:%M'),
                'end': slot_end.strftime('%H:%M'),
                'available': is_available
            })
    
    return jsonify({
        'room': {
            'id': room.id,
            'name': room.name,
            'capacity': room.capacity
        },
        'date': check_date.strftime('%Y-%m-%d'),
        'time_slots': time_slots
    })
