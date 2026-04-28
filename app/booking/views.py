from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app.booking import booking
from app.models import MeetingRoom, Booking, Equipment, EquipmentBorrow, Reminder, Checkin
from app import db
from datetime import datetime, date, time, timedelta
import qrcode
import io
import base64
import uuid

@booking.route('/')
@login_required
def list():
    # 获取当前用户的所有预约
    user_bookings = Booking.query.filter_by(
        user_id=current_user.id
    ).order_by(Booking.start_time.desc()).all()
    
    # 如果是管理员或经理，显示所有预约
    if current_user.role in ['admin', 'manager']:
        all_bookings = Booking.query.order_by(Booking.start_time.desc()).all()
    else:
        all_bookings = user_bookings
    
    return render_template('booking/list.html', 
                         user_bookings=user_bookings,
                         all_bookings=all_bookings)

@booking.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    rooms = MeetingRoom.query.filter_by(status='available').all()
    
    if request.method == 'POST':
        room_id = request.form.get('room_id')
        title = request.form.get('title')
        description = request.form.get('description')
        attendees = request.form.get('attendees', 1)
        start_date = request.form.get('start_date')
        start_time = request.form.get('start_time')
        end_date = request.form.get('end_date')
        end_time = request.form.get('end_time')
        
        # 验证必填字段
        if not room_id or not title or not start_date or not start_time or not end_date or not end_time:
            flash('请填写所有必填字段', 'danger')
            return redirect(url_for('booking.create'))
        
        # 解析日期时间
        try:
            start_datetime = datetime.strptime(f'{start_date} {start_time}', '%Y-%m-%d %H:%M')
            end_datetime = datetime.strptime(f'{end_date} {end_time}', '%Y-%m-%d %H:%M')
        except ValueError:
            flash('日期时间格式错误', 'danger')
            return redirect(url_for('booking.create'))
        
        # 验证时间逻辑
        if start_datetime >= end_datetime:
            flash('结束时间必须晚于开始时间', 'danger')
            return redirect(url_for('booking.create'))
        
        if start_datetime < datetime.now():
            flash('预约时间不能早于当前时间', 'danger')
            return redirect(url_for('booking.create'))
        
        # 检查会议室容量
        room = MeetingRoom.query.get(room_id)
        if int(attendees) > room.capacity:
            flash(f'参会人数超过会议室容量（最大容量：{room.capacity}人）', 'danger')
            return redirect(url_for('booking.create'))
        
        # 创建预约对象用于冲突检测
        temp_booking = Booking(
            meeting_room_id=room_id,
            start_time=start_datetime,
            end_time=end_datetime
        )
        
        # 冲突检测
        if temp_booking.check_conflict():
            flash('所选时间段已有预约，请选择其他时间', 'danger')
            return redirect(url_for('booking.create'))
        
        # 生成二维码内容
        qr_content = f'booking_{uuid.uuid4().hex}'
        
        # 创建实际的预约
        new_booking = Booking(
            meeting_room_id=room_id,
            user_id=current_user.id,
            title=title,
            description=description,
            attendees=int(attendees),
            start_time=start_datetime,
            end_time=end_datetime,
            status='confirmed',
            qr_code=qr_content
        )
        
        db.session.add(new_booking)
        db.session.commit()
        
        # 创建提醒
        # 会议开始前15分钟提醒
        reminder1 = Reminder(
            booking_id=new_booking.id,
            reminder_type='upcoming',
            reminder_time=start_datetime - timedelta(minutes=15),
            message=f'您预约的会议「{title}」将在15分钟后开始'
        )
        
        # 会议结束前5分钟提醒（超时提醒）
        reminder2 = Reminder(
            booking_id=new_booking.id,
            reminder_type='overdue',
            reminder_time=end_datetime - timedelta(minutes=5),
            message=f'您预约的会议「{title}」将在5分钟后结束'
        )
        
        db.session.add(reminder1)
        db.session.add(reminder2)
        db.session.commit()
        
        flash('预约创建成功！', 'success')
        return redirect(url_for('booking.detail', booking_id=new_booking.id))
    
    # 获取所有可用会议室
    available_rooms = MeetingRoom.query.filter_by(status='available').all()
    
    return render_template('booking/create.html', 
                         rooms=available_rooms,
                         today=date.today())

@booking.route('/<int:booking_id>')
@login_required
def detail(booking_id):
    booking_obj = Booking.query.get_or_404(booking_id)
    
    # 检查权限：只有预约者、管理员或经理可以查看
    if current_user.id != booking_obj.user_id and current_user.role not in ['admin', 'manager']:
        flash('您没有权限查看此预约', 'danger')
        return redirect(url_for('booking.list'))
    
    # 获取相关的签到记录
    checkins = Checkin.query.filter_by(booking_id=booking_id).all()
    
    # 获取相关的设备借用
    equipment_borrows = EquipmentBorrow.query.filter_by(booking_id=booking_id).all()
    
    # 生成二维码图片
    qr_img = None
    if booking_obj.qr_code:
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(booking_obj.qr_code)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        
        # 转换为base64
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        buffer.seek(0)
        qr_img = base64.b64encode(buffer.getvalue()).decode('utf-8')
    
    return render_template('booking/detail.html',
                         booking=booking_obj,
                         checkins=checkins,
                         equipment_borrows=equipment_borrows,
                         qr_img=qr_img)

@booking.route('/<int:booking_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(booking_id):
    booking_obj = Booking.query.get_or_404(booking_id)
    
    # 检查权限
    if current_user.id != booking_obj.user_id and current_user.role not in ['admin', 'manager']:
        flash('您没有权限编辑此预约', 'danger')
        return redirect(url_for('booking.list'))
    
    # 检查是否可以编辑已开始的会议
    if booking_obj.start_time < datetime.now() and current_user.role not in ['admin', 'manager']:
        flash('会议已开始，无法编辑', 'danger')
        return redirect(url_for('booking.detail', booking_id=booking_id))
    
    rooms = MeetingRoom.query.filter_by(status='available').all()
    
    if request.method == 'POST':
        room_id = request.form.get('room_id')
        title = request.form.get('title')
        description = request.form.get('description')
        attendees = request.form.get('attendees', 1)
        start_date = request.form.get('start_date')
        start_time = request.form.get('start_time')
        end_date = request.form.get('end_date')
        end_time = request.form.get('end_time')
        
        # 验证必填字段
        if not room_id or not title or not start_date or not start_time or not end_date or not end_time:
            flash('请填写所有必填字段', 'danger')
            return redirect(url_for('booking.edit', booking_id=booking_id))
        
        # 解析日期时间
        try:
            start_datetime = datetime.strptime(f'{start_date} {start_time}', '%Y-%m-%d %H:%M')
            end_datetime = datetime.strptime(f'{end_date} {end_time}', '%Y-%m-%d %H:%M')
        except ValueError:
            flash('日期时间格式错误', 'danger')
            return redirect(url_for('booking.edit', booking_id=booking_id))
        
        # 验证时间逻辑
        if start_datetime >= end_datetime:
            flash('结束时间必须晚于开始时间', 'danger')
            return redirect(url_for('booking.edit', booking_id=booking_id))
        
        if start_datetime < datetime.now():
            flash('预约时间不能早于当前时间', 'danger')
            return redirect(url_for('booking.edit', booking_id=booking_id))
        
        # 检查会议室容量
        room = MeetingRoom.query.get(room_id)
        if int(attendees) > room.capacity:
            flash(f'参会人数超过会议室容量（最大容量：{room.capacity}人）', 'danger')
            return redirect(url_for('booking.edit', booking_id=booking_id))
        
        # 冲突检测（排除当前预约）
        conflicting_bookings = Booking.query.filter(
            Booking.meeting_room_id == room_id,
            Booking.id != booking_id,
            Booking.status != 'cancelled',
            db.or_(
                db.and_(Booking.start_time < end_datetime, Booking.end_time > start_datetime)
            )
        ).all()
        
        if len(conflicting_bookings) > 0:
            flash('所选时间段已有预约，请选择其他时间', 'danger')
            return redirect(url_for('booking.edit', booking_id=booking_id))
        
        # 更新预约信息
        booking_obj.meeting_room_id = room_id
        booking_obj.title = title
        booking_obj.description = description
        booking_obj.attendees = int(attendees)
        booking_obj.start_time = start_datetime
        booking_obj.end_time = end_datetime
        
        db.session.commit()
        
        flash('预约更新成功！', 'success')
        return redirect(url_for('booking.detail', booking_id=booking_id))
    
    return render_template('booking/edit.html',
                         booking=booking_obj,
                         rooms=rooms)

@booking.route('/<int:booking_id>/cancel', methods=['POST'])
@login_required
def cancel(booking_id):
    booking_obj = Booking.query.get_or_404(booking_id)
    
    # 检查权限
    if current_user.id != booking_obj.user_id and current_user.role not in ['admin', 'manager']:
        flash('您没有权限取消此预约', 'danger')
        return redirect(url_for('booking.list'))
    
    # 检查是否可以取消已开始的会议
    if booking_obj.start_time < datetime.now() and current_user.role not in ['admin', 'manager']:
        flash('会议已开始，无法取消', 'danger')
        return redirect(url_for('booking.detail', booking_id=booking_id))
    
    booking_obj.status = 'cancelled'
    db.session.commit()
    
    flash('预约已取消', 'success')
    return redirect(url_for('booking.list'))

@booking.route('/check-conflict', methods=['POST'])
@login_required
def check_conflict():
    room_id = request.form.get('room_id')
    start_date = request.form.get('start_date')
    start_time = request.form.get('start_time')
    end_date = request.form.get('end_date')
    end_time = request.form.get('end_time')
    booking_id = request.form.get('booking_id')
    
    try:
        start_datetime = datetime.strptime(f'{start_date} {start_time}', '%Y-%m-%d %H:%M')
        end_datetime = datetime.strptime(f'{end_date} {end_time}', '%Y-%m-%d %H:%M')
    except ValueError:
        return jsonify({
            'conflict': True,
            'message': '日期时间格式错误'
        })
    
    if start_datetime >= end_datetime:
        return jsonify({
            'conflict': True,
            'message': '结束时间必须晚于开始时间'
        })
    
    # 冲突检测查询
    query = Booking.query.filter(
        Booking.meeting_room_id == room_id,
        Booking.status != 'cancelled',
        db.or_(
            db.and_(Booking.start_time < end_datetime, Booking.end_time > start_datetime)
        )
    )
    
    if booking_id:
        query = query.filter(Booking.id != int(booking_id))
    
    conflicting_bookings = query.all()
    
    if len(conflicting_bookings) > 0:
        conflicts = []
        for b in conflicting_bookings:
            conflicts.append({
                'id': b.id,
                'title': b.title,
                'start_time': b.start_time.strftime('%Y-%m-%d %H:%M'),
                'end_time': b.end_time.strftime('%Y-%m-%d %H:%M')
            })
        
        return jsonify({
            'conflict': True,
            'message': '所选时间段已有预约',
            'conflicts': conflicts
        })
    
    return jsonify({
        'conflict': False,
        'message': '时间段可用'
    })

@booking.route('/<int:booking_id>/borrow-equipment', methods=['GET', 'POST'])
@login_required
def borrow_equipment(booking_id):
    booking_obj = Booking.query.get_or_404(booking_id)
    
    # 检查权限
    if current_user.id != booking_obj.user_id and current_user.role not in ['admin', 'manager']:
        flash('您没有权限为此预约借用设备', 'danger')
        return redirect(url_for('booking.detail', booking_id=booking_id))
    
    # 获取所有可用设备
    available_equipments = Equipment.query.filter_by(status='available').all()
    
    # 获取当前预约已借用的设备
    borrowed_equipments = EquipmentBorrow.query.filter_by(
        booking_id=booking_id,
        status='borrowed'
    ).all()
    
    if request.method == 'POST':
        equipment_id = request.form.get('equipment_id')
        expected_return_time = request.form.get('expected_return_time')
        
        if not equipment_id:
            flash('请选择设备', 'danger')
            return redirect(url_for('booking.borrow_equipment', booking_id=booking_id))
        
        equipment = Equipment.query.get(equipment_id)
        if not equipment or equipment.status != 'available':
            flash('所选设备不可用', 'danger')
            return redirect(url_for('booking.borrow_equipment', booking_id=booking_id))
        
        try:
            return_time = datetime.strptime(expected_return_time, '%Y-%m-%d %H:%M') if expected_return_time else booking_obj.end_time
        except ValueError:
            flash('预计归还时间格式错误', 'danger')
            return redirect(url_for('booking.borrow_equipment', booking_id=booking_id))
        
        # 创建设备借用记录
        borrow = EquipmentBorrow(
            equipment_id=equipment_id,
            user_id=current_user.id,
            booking_id=booking_id,
            expected_return_time=return_time,
            status='borrowed'
        )
        
        # 更新设备状态
        equipment.status = 'in_use'
        
        db.session.add(borrow)
        db.session.commit()
        
        flash('设备借用成功！', 'success')
        return redirect(url_for('booking.detail', booking_id=booking_id))
    
    return render_template('booking/borrow_equipment.html',
                         booking=booking_obj,
                         available_equipments=available_equipments,
                         borrowed_equipments=borrowed_equipments)
