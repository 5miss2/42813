from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app.checkin import checkin
from app.models import Booking, Checkin, User
from app import db
from datetime import datetime, timedelta

@checkin.route('/')
@login_required
def index():
    # 获取当前用户的签到历史
    user_checkins = Checkin.query.filter_by(
        user_id=current_user.id
    ).order_by(Checkin.checkin_time.desc()).all()
    
    # 管理员可以查看所有签到记录
    if current_user.role in ['admin', 'manager']:
        all_checkins = Checkin.query.order_by(Checkin.checkin_time.desc()).all()
    else:
        all_checkins = user_checkins
    
    return render_template('checkin/list.html',
                         user_checkins=user_checkins,
                         all_checkins=all_checkins)

@checkin.route('/scan', methods=['GET', 'POST'])
@login_required
def scan():
    if request.method == 'POST':
        qr_code = request.form.get('qr_code')
        booking_id = request.form.get('booking_id')
        
        if not qr_code and not booking_id:
            flash('请提供二维码信息或选择会议', 'danger')
            return redirect(url_for('checkin.scan'))
        
        # 查找预约记录
        if qr_code:
            booking = Booking.query.filter_by(qr_code=qr_code).first()
        else:
            booking = Booking.query.get(booking_id)
        
        if not booking:
            flash('未找到对应的预约记录', 'danger')
            return redirect(url_for('checkin.scan'))
        
        # 检查预约状态
        if booking.status == 'cancelled':
            flash('该预约已被取消', 'danger')
            return redirect(url_for('checkin.scan'))
        
        # 检查时间
        now = datetime.now()
        start_time = booking.start_time
        end_time = booking.end_time
        
        # 允许提前30分钟签到，迟到15分钟内算迟到
        early_checkin_limit = start_time - timedelta(minutes=30)
        late_checkin_limit = start_time + timedelta(minutes=15)
        
        if now < early_checkin_limit:
            flash('签到时间未到，最早可提前30分钟签到', 'warning')
            return redirect(url_for('checkin.scan'))
        
        if now > end_time:
            flash('会议已结束，无法签到', 'danger')
            return redirect(url_for('checkin.scan'))
        
        # 检查是否已签到
        existing_checkin = Checkin.query.filter_by(
            booking_id=booking.id,
            user_id=current_user.id
        ).first()
        
        if existing_checkin:
            flash('您已签到过了', 'info')
            return redirect(url_for('checkin.detail', checkin_id=existing_checkin.id))
        
        # 确定签到状态
        checkin_status = 'success'
        if now > late_checkin_limit:
            checkin_status = 'late'
        
        # 创建签到记录
        new_checkin = Checkin(
            booking_id=booking.id,
            user_id=current_user.id,
            checkin_time=now,
            checkin_type='qr_code' if qr_code else 'manual',
            status=checkin_status
        )
        
        db.session.add(new_checkin)
        db.session.commit()
        
        status_text = '迟到' if checkin_status == 'late' else '成功'
        flash(f'签到{status_text}！会议：{booking.title}', 'success')
        return redirect(url_for('checkin.detail', checkin_id=new_checkin.id))
    
    # 获取当前用户今天的预约
    today = datetime.now().date()
    today_bookings = Booking.query.filter(
        Booking.user_id == current_user.id,
        db.func.date(Booking.start_time) == today,
        Booking.status != 'cancelled'
    ).order_by(Booking.start_time.asc()).all()
    
    # 获取即将开始的预约（未来2小时内）
    upcoming_bookings = Booking.query.filter(
        Booking.user_id == current_user.id,
        Booking.start_time > datetime.now(),
        Booking.start_time <= datetime.now() + timedelta(hours=2),
        Booking.status != 'cancelled'
    ).order_by(Booking.start_time.asc()).all()
    
    return render_template('checkin/scan.html',
                         today_bookings=today_bookings,
                         upcoming_bookings=upcoming_bookings)

@checkin.route('/<int:checkin_id>')
@login_required
def detail(checkin_id):
    checkin_obj = Checkin.query.get_or_404(checkin_id)
    
    # 检查权限
    if current_user.id != checkin_obj.user_id and current_user.role not in ['admin', 'manager']:
        flash('您没有权限查看此签到记录', 'danger')
        return redirect(url_for('checkin.index'))
    
    return render_template('checkin/detail.html', checkin=checkin_obj)

@checkin.route('/booking/<int:booking_id>')
@login_required
def booking_checkins(booking_id):
    now = datetime.now()
    booking = Booking.query.get_or_404(booking_id)
    
    # 检查权限：只有预约者、管理员或经理可以查看
    if current_user.id != booking.user_id and current_user.role not in ['admin', 'manager']:
        flash('您没有权限查看此会议的签到记录', 'danger')
        return redirect(url_for('checkin.index'))
    
    # 获取所有签到记录
    checkins = Checkin.query.filter_by(booking_id=booking_id).order_by(Checkin.checkin_time.asc()).all()
    
    # 统计
    total_attendees = booking.attendees
    checked_in = len(checkins)
    on_time = len([c for c in checkins if c.status == 'success'])
    late = len([c for c in checkins if c.status == 'late'])
    
    return render_template('checkin/booking_checkins.html',
                         booking=booking,
                         checkins=checkins,
                         total_attendees=total_attendees,
                         checked_in=checked_in,
                         on_time=on_time,
                         late=late,
                         now=now)

@checkin.route('/api/verify', methods=['POST'])
@login_required
def api_verify():
    data = request.get_json()
    qr_code = data.get('qr_code')
    
    if not qr_code:
        return jsonify({
            'success': False,
            'message': '请提供二维码信息'
        })
    
    # 查找预约记录
    booking = Booking.query.filter_by(qr_code=qr_code).first()
    
    if not booking:
        return jsonify({
            'success': False,
            'message': '未找到对应的预约记录'
        })
    
    # 检查预约状态
    if booking.status == 'cancelled':
        return jsonify({
            'success': False,
            'message': '该预约已被取消'
        })
    
    # 检查时间
    now = datetime.now()
    start_time = booking.start_time
    end_time = booking.end_time
    
    early_checkin_limit = start_time - timedelta(minutes=30)
    late_checkin_limit = start_time + timedelta(minutes=15)
    
    if now < early_checkin_limit:
        return jsonify({
            'success': False,
            'message': '签到时间未到，最早可提前30分钟签到',
            'can_checkin': False
        })
    
    if now > end_time:
        return jsonify({
            'success': False,
            'message': '会议已结束，无法签到',
            'can_checkin': False
        })
    
    # 检查是否已签到
    existing_checkin = Checkin.query.filter_by(
        booking_id=booking.id,
        user_id=current_user.id
    ).first()
    
    if existing_checkin:
        return jsonify({
            'success': False,
            'message': '您已签到过了',
            'already_checked': True
        })
    
    # 确定签到状态
    checkin_status = 'success'
    status_text = '准时'
    if now > late_checkin_limit:
        checkin_status = 'late'
        status_text = '迟到'
    
    # 创建签到记录
    new_checkin = Checkin(
        booking_id=booking.id,
        user_id=current_user.id,
        checkin_time=now,
        checkin_type='qr_code',
        status=checkin_status
    )
    
    db.session.add(new_checkin)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': f'签到{status_text}！',
        'checkin_id': new_checkin.id,
        'booking': {
            'id': booking.id,
            'title': booking.title,
            'start_time': booking.start_time.strftime('%Y-%m-%d %H:%M'),
            'room': booking.meeting_room.name
        },
        'checkin_time': new_checkin.checkin_time.strftime('%Y-%m-%d %H:%M:%S'),
        'status': checkin_status
    })

@checkin.route('/manual/<int:booking_id>', methods=['POST'])
@login_required
def manual_checkin(booking_id):
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限执行手动签到', 'danger')
        return redirect(url_for('checkin.index'))
    
    booking = Booking.query.get_or_404(booking_id)
    user_id = request.form.get('user_id')
    
    if not user_id:
        flash('请选择签到用户', 'danger')
        return redirect(url_for('checkin.booking_checkins', booking_id=booking_id))
    
    user = User.query.get(user_id)
    if not user:
        flash('用户不存在', 'danger')
        return redirect(url_for('checkin.booking_checkins', booking_id=booking_id))
    
    # 检查是否已签到
    existing_checkin = Checkin.query.filter_by(
        booking_id=booking.id,
        user_id=user.id
    ).first()
    
    if existing_checkin:
        flash('该用户已签到过了', 'info')
        return redirect(url_for('checkin.booking_checkins', booking_id=booking_id))
    
    # 创建签到记录
    new_checkin = Checkin(
        booking_id=booking.id,
        user_id=user.id,
        checkin_time=datetime.now(),
        checkin_type='manual',
        status='success'
    )
    
    db.session.add(new_checkin)
    db.session.commit()
    
    flash(f'{user.username} 手动签到成功！', 'success')
    return redirect(url_for('checkin.booking_checkins', booking_id=booking_id))
