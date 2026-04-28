from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app.reminder import reminder
from app.models import Reminder, Booking, EquipmentBorrow, Equipment, Checkin
from app import db
from datetime import datetime, timedelta
import threading
import time
import schedule

@reminder.route('/')
@login_required
def list():
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限访问提醒管理页面', 'danger')
        return redirect(url_for('main.index'))
    
    now = datetime.now()
    
    # 获取未发送的提醒
    pending_reminders = Reminder.query.filter_by(
        sent=False
    ).order_by(Reminder.reminder_time.asc()).all()
    
    # 获取已发送的提醒（最近24小时）
    last_24h = now - timedelta(hours=24)
    recent_reminders = Reminder.query.filter(
        Reminder.sent == True,
        Reminder.sent_time >= last_24h
    ).order_by(Reminder.sent_time.desc()).all()
    
    # 获取逾期未还的设备
    overdue_equipment = EquipmentBorrow.query.filter(
        EquipmentBorrow.status == 'borrowed',
        EquipmentBorrow.expected_return_time < now
    ).all()
    
    # 获取即将开始的会议
    upcoming_meetings = Booking.query.filter(
        Booking.status == 'confirmed',
        Booking.start_time > now,
        Booking.start_time <= now + timedelta(hours=2)
    ).order_by(Booking.start_time.asc()).all()
    
    return render_template('reminder/list.html',
                         pending_reminders=pending_reminders,
                         recent_reminders=recent_reminders,
                         overdue_equipment=overdue_equipment,
                         upcoming_meetings=upcoming_meetings,
                         now=now)

@reminder.route('/send/<int:reminder_id>', methods=['POST'])
@login_required
def send_reminder(reminder_id):
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限发送提醒', 'danger')
        return redirect(url_for('reminder.list'))
    
    reminder_obj = Reminder.query.get_or_404(reminder_id)
    
    if reminder_obj.sent:
        flash('该提醒已发送', 'info')
        return redirect(url_for('reminder.list'))
    
    # 标记为已发送
    reminder_obj.sent = True
    reminder_obj.sent_time = datetime.now()
    
    db.session.commit()
    
    # 这里可以集成实际的通知系统（邮件、短信、APP推送等）
    # 目前只是简单的日志记录
    
    flash(f'提醒已发送：{reminder_obj.message}', 'success')
    return redirect(url_for('reminder.list'))

@reminder.route('/check-upcoming', methods=['POST'])
@login_required
def check_upcoming():
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('reminder.list'))
    
    # 检查即将开始的会议
    now = datetime.now()
    upcoming_time = now + timedelta(minutes=15)
    
    upcoming_bookings = Booking.query.filter(
        Booking.status == 'confirmed',
        Booking.start_time > now,
        Booking.start_time <= upcoming_time
    ).all()
    
    for booking in upcoming_bookings:
        # 检查是否已创建提醒
        existing_reminder = Reminder.query.filter_by(
            booking_id=booking.id,
            reminder_type='upcoming',
            sent=False
        ).first()
        
        if not existing_reminder:
            # 创建提醒
            reminder = Reminder(
                booking_id=booking.id,
                reminder_type='upcoming',
                reminder_time=now,
                message=f'您预约的会议「{booking.title}」将在15分钟后开始，请准时参加',
                sent=True,
                sent_time=now
            )
            db.session.add(reminder)
    
    db.session.commit()
    
    flash(f'已检查并创建 {len(upcoming_bookings)} 条即将开始的会议提醒', 'success')
    return redirect(url_for('reminder.list'))

@reminder.route('/check-overdue', methods=['POST'])
@login_required
def check_overdue():
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限执行此操作', 'danger')
        return redirect(url_for('reminder.list'))
    
    now = datetime.now()
    
    # 检查逾期未还的设备
    overdue_equipment = EquipmentBorrow.query.filter(
        EquipmentBorrow.status == 'borrowed',
        EquipmentBorrow.expected_return_time < now
    ).all()
    
    for borrow in overdue_equipment:
        # 更新状态为逾期
        borrow.status = 'overdue'
    
    db.session.commit()
    
    flash(f'已检查并标记 {len(overdue_equipment)} 台逾期未还的设备', 'success')
    return redirect(url_for('reminder.list'))

@reminder.route('/auto-reminders', methods=['GET'])
@login_required
def auto_reminders():
    if current_user.role not in ['admin', 'manager']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('main.index'))
    
    # 显示自动提醒的配置和状态
    return render_template('reminder/auto.html')

@reminder.route('/api/check-and-send', methods=['POST'])
@login_required
def api_check_and_send():
    if current_user.role not in ['admin', 'manager']:
        return jsonify({'error': '权限不足'}), 403
    
    now = datetime.now()
    sent_count = 0
    
    # 1. 检查需要发送的提醒
    pending_reminders = Reminder.query.filter(
        Reminder.sent == False,
        Reminder.reminder_time <= now
    ).all()
    
    for reminder in pending_reminders:
        reminder.sent = True
        reminder.sent_time = now
        sent_count += 1
    
    # 2. 检查逾期未还的设备
    overdue_equipment = EquipmentBorrow.query.filter(
        EquipmentBorrow.status == 'borrowed',
        EquipmentBorrow.expected_return_time < now
    ).all()
    
    for borrow in overdue_equipment:
        borrow.status = 'overdue'
    
    # 3. 检查需要标记为完成/未出现的会议
    # 会议结束后2小时，检查是否有签到记录
    check_time = now - timedelta(hours=2)
    
    completed_bookings = Booking.query.filter(
        Booking.status == 'confirmed',
        Booking.end_time < check_time
    ).all()
    
    for booking in completed_bookings:
        # 检查是否有签到记录
        checkin_count = Checkin.query.filter_by(booking_id=booking.id).count()
        
        if checkin_count > 0:
            booking.status = 'completed'
        else:
            booking.status = 'no_show'
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'reminders_sent': sent_count,
        'overdue_equipment': len(overdue_equipment),
        'bookings_updated': len(completed_bookings)
    })

# 定时任务调度器
class ReminderScheduler:
    def __init__(self):
        self.scheduler_thread = None
        self.running = False
    
    def check_reminders(self):
        """检查并发送提醒"""
        try:
            from app import create_app
            app = create_app('default')
            with app.app_context():
                from app.models import Reminder, Booking, EquipmentBorrow, Checkin
                from app import db
                from datetime import datetime, timedelta
                
                now = datetime.now()
                
                # 1. 发送待发送的提醒
                pending_reminders = Reminder.query.filter(
                    Reminder.sent == False,
                    Reminder.reminder_time <= now
                ).all()
                
                for reminder in pending_reminders:
                    reminder.sent = True
                    reminder.sent_time = now
                    # 这里可以添加实际的通知发送逻辑
                
                # 2. 检查逾期设备
                overdue_equipment = EquipmentBorrow.query.filter(
                    EquipmentBorrow.status == 'borrowed',
                    EquipmentBorrow.expected_return_time < now
                ).all()
                
                for borrow in overdue_equipment:
                    borrow.status = 'overdue'
                
                # 3. 自动更新会议状态
                check_time = now - timedelta(hours=2)
                completed_bookings = Booking.query.filter(
                    Booking.status == 'confirmed',
                    Booking.end_time < check_time
                ).all()
                
                for booking in completed_bookings:
                    checkin_count = Checkin.query.filter_by(booking_id=booking.id).count()
                    if checkin_count > 0:
                        booking.status = 'completed'
                    else:
                        booking.status = 'no_show'
                
                db.session.commit()
                
                print(f'[{now}] 提醒检查完成：发送 {len(pending_reminders)} 条提醒，检查 {len(overdue_equipment)} 台逾期设备')
                
        except Exception as e:
            print(f'提醒检查出错：{e}')
    
    def run(self):
        """运行定时任务"""
        while self.running:
            self.check_reminders()
            # 每分钟检查一次
            time.sleep(60)
    
    def start(self):
        """启动调度器"""
        if not self.running:
            self.running = True
            self.scheduler_thread = threading.Thread(target=self.run)
            self.scheduler_thread.daemon = True
            self.scheduler_thread.start()
            print('提醒调度器已启动')
    
    def stop(self):
        """停止调度器"""
        self.running = False
        print('提醒调度器已停止')

# 创建全局调度器实例
reminder_scheduler = ReminderScheduler()

def start_reminder_service():
    """启动提醒服务"""
    reminder_scheduler.start()
