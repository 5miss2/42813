from flask import render_template, jsonify, request
from flask_login import login_required, current_user
from app.statistics import statistics
from app.models import MeetingRoom, Booking, Statistics, Checkin, Equipment, EquipmentBorrow
from app import db
from datetime import datetime, date, timedelta
from sqlalchemy import func, and_

@statistics.route('/')
@login_required
def index():
    # 只允许管理员和经理查看统计
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限访问统计页面', 'danger')
        return redirect(url_for('main.index'))
    
    # 获取今天日期
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    month_start = date(today.year, today.month, 1)
    
    # 基本统计数据
    total_rooms = MeetingRoom.query.count()
    available_rooms = MeetingRoom.query.filter_by(status='available').count()
    
    # 今日统计
    today_bookings = Booking.query.filter(
        db.func.date(Booking.start_time) == today,
        Booking.status != 'cancelled'
    ).count()
    
    today_completed = Booking.query.filter(
        db.func.date(Booking.start_time) == today,
        Booking.status == 'completed'
    ).count()
    
    # 本周统计
    week_bookings = Booking.query.filter(
        db.func.date(Booking.start_time) >= week_start,
        db.func.date(Booking.start_time) <= today,
        Booking.status != 'cancelled'
    ).count()
    
    week_cancelled = Booking.query.filter(
        db.func.date(Booking.start_time) >= week_start,
        db.func.date(Booking.start_time) <= today,
        Booking.status == 'cancelled'
    ).count()
    
    # 本月统计
    month_bookings = Booking.query.filter(
        db.func.date(Booking.start_time) >= month_start,
        db.func.date(Booking.start_time) <= today,
        Booking.status != 'cancelled'
    ).count()
    
    # 设备统计
    total_equipment = Equipment.query.count()
    available_equipment = Equipment.query.filter_by(status='available').count()
    in_use_equipment = Equipment.query.filter_by(status='in_use').count()
    
    # 获取最近7天的统计趋势
    last_7_days = []
    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        stat = Statistics.query.filter_by(date=day).first()
        
        if stat:
            last_7_days.append({
                'date': day.strftime('%Y-%m-%d'),
                'total': stat.total_bookings,
                'cancelled': stat.cancelled_bookings,
                'completed': stat.completed_bookings,
                'no_show': stat.no_show_bookings,
                'attendees': stat.total_attendees,
                'duration': stat.total_duration_minutes
            })
        else:
            # 从Booking表计算
            day_bookings = Booking.query.filter(
                db.func.date(Booking.start_time) == day
            ).all()
            
            total = len(day_bookings)
            cancelled = len([b for b in day_bookings if b.status == 'cancelled'])
            completed = len([b for b in day_bookings if b.status == 'completed'])
            no_show = len([b for b in day_bookings if b.status == 'no_show'])
            attendees = sum([b.attendees for b in day_bookings])
            duration = sum([b.get_duration_minutes() for b in day_bookings])
            
            last_7_days.append({
                'date': day.strftime('%Y-%m-%d'),
                'total': total,
                'cancelled': cancelled,
                'completed': completed,
                'no_show': no_show,
                'attendees': attendees,
                'duration': duration
            })
    
    return render_template('statistics/index.html',
                         total_rooms=total_rooms,
                         available_rooms=available_rooms,
                         today_bookings=today_bookings,
                         today_completed=today_completed,
                         week_bookings=week_bookings,
                         week_cancelled=week_cancelled,
                         month_bookings=month_bookings,
                         total_equipment=total_equipment,
                         available_equipment=available_equipment,
                         in_use_equipment=in_use_equipment,
                         last_7_days=last_7_days,
                         today=today)

@statistics.route('/rooms')
@login_required
def rooms():
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限访问统计页面', 'danger')
        return redirect(url_for('main.index'))
    
    # 获取所有会议室的统计
    rooms = MeetingRoom.query.all()
    room_stats = []
    
    today = date.today()
    month_start = date(today.year, today.month, 1)
    year_start = date(today.year, 1, 1)
    
    for room in rooms:
        # 本月统计
        month_bookings = Booking.query.filter(
            Booking.meeting_room_id == room.id,
            db.func.date(Booking.start_time) >= month_start,
            db.func.date(Booking.start_time) <= today,
            Booking.status != 'cancelled'
        ).count()
        
        # 本年统计
        year_bookings = Booking.query.filter(
            Booking.meeting_room_id == room.id,
            db.func.date(Booking.start_time) >= year_start,
            db.func.date(Booking.start_time) <= today,
            Booking.status != 'cancelled'
        ).count()
        
        # 总时长
        total_duration = db.session.query(
            func.sum(func.strftime('%s', Booking.end_time) - func.strftime('%s', Booking.start_time))
        ).filter(
            Booking.meeting_room_id == room.id,
            Booking.status != 'cancelled'
        ).scalar() or 0
        
        total_duration_hours = round(total_duration / 3600, 1)
        
        # 使用率（假设每天可用12小时，每月22个工作日）
        # 计算本月工作日数量
        workdays = 0
        current = month_start
        while current <= today:
            if current.weekday() < 5:  # 周一到周五
                workdays += 1
            current += timedelta(days=1)
        
        available_hours = workdays * 12 if workdays > 0 else 22 * 12
        used_hours = total_duration_hours if total_duration_hours > 0 else 0
        utilization_rate = round((used_hours / available_hours * 100), 1) if available_hours > 0 else 0
        
        room_stats.append({
            'room': room,
            'month_bookings': month_bookings,
            'year_bookings': year_bookings,
            'total_duration_hours': total_duration_hours,
            'utilization_rate': utilization_rate
        })
    
    # 按使用率排序
    room_stats.sort(key=lambda x: x['utilization_rate'], reverse=True)
    
    return render_template('statistics/rooms.html', room_stats=room_stats)

@statistics.route('/users')
@login_required
def users():
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限访问统计页面', 'danger')
        return redirect(url_for('main.index'))
    
    # 获取用户预约统计
    today = date.today()
    month_start = date(today.year, today.month, 1)
    
    # 查询本月预约最多的用户
    user_stats = db.session.query(
        Booking.user_id,
        func.count(Booking.id).label('booking_count'),
        func.sum(func.strftime('%s', Booking.end_time) - func.strftime('%s', Booking.start_time)).label('total_duration')
    ).filter(
        db.func.date(Booking.start_time) >= month_start,
        db.func.date(Booking.start_time) <= today,
        Booking.status != 'cancelled'
    ).group_by(Booking.user_id).order_by(func.count(Booking.id).desc()).limit(20).all()
    
    # 转换为字典列表
    user_stats_list = []
    for stat in user_stats:
        from app.models import User
        user = User.query.get(stat.user_id)
        if user:
            user_stats_list.append({
                'user': user,
                'booking_count': stat.booking_count,
                'total_duration_hours': round((stat.total_duration or 0) / 3600, 1)
            })
    
    return render_template('statistics/users.html', user_stats=user_stats_list)

@statistics.route('/checkin-stats')
@login_required
def checkin_stats():
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限访问统计页面', 'danger')
        return redirect(url_for('main.index'))
    
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    month_start = date(today.year, today.month, 1)
    
    # 本周签到统计
    week_checkins = Checkin.query.filter(
        db.func.date(Checkin.checkin_time) >= week_start,
        db.func.date(Checkin.checkin_time) <= today
    ).all()
    
    week_on_time = len([c for c in week_checkins if c.status == 'success'])
    week_late = len([c for c in week_checkins if c.status == 'late'])
    
    # 本月签到统计
    month_checkins = Checkin.query.filter(
        db.func.date(Checkin.checkin_time) >= month_start,
        db.func.date(Checkin.checkin_time) <= today
    ).all()
    
    month_on_time = len([c for c in month_checkins if c.status == 'success'])
    month_late = len([c for c in month_checkins if c.status == 'late'])
    
    # 每日签到趋势（最近7天）
    daily_checkins = []
    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        day_checkins = Checkin.query.filter(
            db.func.date(Checkin.checkin_time) == day
        ).all()
        
        on_time = len([c for c in day_checkins if c.status == 'success'])
        late = len([c for c in day_checkins if c.status == 'late'])
        
        daily_checkins.append({
            'date': day.strftime('%Y-%m-%d'),
            'total': len(day_checkins),
            'on_time': on_time,
            'late': late
        })
    
    return render_template('statistics/checkin.html',
                         week_on_time=week_on_time,
                         week_late=week_late,
                         week_total=len(week_checkins),
                         month_on_time=month_on_time,
                         month_late=month_late,
                         month_total=len(month_checkins),
                         daily_checkins=daily_checkins)

@statistics.route('/equipment-stats')
@login_required
def equipment_stats():
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限访问统计页面', 'danger')
        return redirect(url_for('main.index'))
    
    today = date.today()
    month_start = date(today.year, today.month, 1)
    
    # 设备状态统计
    equipment_status = {
        'available': Equipment.query.filter_by(status='available').count(),
        'in_use': Equipment.query.filter_by(status='in_use').count(),
        'maintenance': Equipment.query.filter_by(status='maintenance').count(),
        'damaged': Equipment.query.filter_by(status='damaged').count()
    }
    
    # 本月设备借用统计
    month_borrows = EquipmentBorrow.query.filter(
        db.func.date(EquipmentBorrow.borrow_time) >= month_start,
        db.func.date(EquipmentBorrow.borrow_time) <= today
    ).all()
    
    month_returned = len([b for b in month_borrows if b.status == 'returned'])
    month_overdue = len([b for b in month_borrows if b.status == 'overdue'])
    month_borrowed = len([b for b in month_borrows if b.status == 'borrowed'])
    
    # 热门设备
    popular_equipment = db.session.query(
        EquipmentBorrow.equipment_id,
        func.count(EquipmentBorrow.id).label('borrow_count')
    ).filter(
        db.func.date(EquipmentBorrow.borrow_time) >= month_start,
        db.func.date(EquipmentBorrow.borrow_time) <= today
    ).group_by(EquipmentBorrow.equipment_id).order_by(func.count(EquipmentBorrow.id).desc()).limit(10).all()
    
    popular_list = []
    for item in popular_equipment:
        equipment = Equipment.query.get(item.equipment_id)
        if equipment:
            popular_list.append({
                'equipment': equipment,
                'borrow_count': item.borrow_count
            })
    
    return render_template('statistics/equipment.html',
                         equipment_status=equipment_status,
                         month_borrows=len(month_borrows),
                         month_returned=month_returned,
                         month_overdue=month_overdue,
                         month_borrowed=month_borrowed,
                         popular_list=popular_list)

@statistics.route('/api/trend')
@login_required
def api_trend():
    if current_user.role not in ['admin', 'manager']:
        return jsonify({'error': '权限不足'}), 403
    
    days = request.args.get('days', 30, type=int)
    today = date.today()
    
    trend_data = []
    for i in range(days - 1, -1, -1):
        day = today - timedelta(days=i)
        
        # 从Statistics表获取，如果没有则计算
        stat = Statistics.query.filter_by(date=day).first()
        
        if stat:
            trend_data.append({
                'date': day.strftime('%Y-%m-%d'),
                'total_bookings': stat.total_bookings,
                'cancelled': stat.cancelled_bookings,
                'completed': stat.completed_bookings,
                'no_show': stat.no_show_bookings,
                'total_attendees': stat.total_attendees
            })
        else:
            day_bookings = Booking.query.filter(
                db.func.date(Booking.start_time) == day
            ).all()
            
            total = len(day_bookings)
            cancelled = len([b for b in day_bookings if b.status == 'cancelled'])
            completed = len([b for b in day_bookings if b.status == 'completed'])
            no_show = len([b for b in day_bookings if b.status == 'no_show'])
            attendees = sum([b.attendees for b in day_bookings])
            
            trend_data.append({
                'date': day.strftime('%Y-%m-%d'),
                'total_bookings': total,
                'cancelled': cancelled,
                'completed': completed,
                'no_show': no_show,
                'total_attendees': attendees
            })
    
    return jsonify(trend_data)
