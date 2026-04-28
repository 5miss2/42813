from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.main import main
from app.models import MeetingRoom, Booking, Statistics
from datetime import datetime, date, timedelta
from app import db

@main.route('/')
@login_required
def index():
    today = date.today()
    
    rooms_count = MeetingRoom.query.filter_by(status='available').count()
    today_bookings = Booking.query.filter(
        db.func.date(Booking.start_time) == today,
        Booking.status != 'cancelled'
    ).count()
    
    upcoming_bookings = Booking.query.filter(
        Booking.user_id == current_user.id,
        Booking.start_time > datetime.now(),
        Booking.status != 'cancelled'
    ).order_by(Booking.start_time.asc()).limit(5).all()
    
    recent_statistics = Statistics.query.order_by(Statistics.date.desc()).limit(7).all()
    
    return render_template('index.html', 
                         rooms_count=rooms_count,
                         today_bookings=today_bookings,
                         upcoming_bookings=upcoming_bookings,
                         recent_statistics=recent_statistics)

@main.route('/dashboard')
@login_required
def dashboard():
    today = date.today()
    
    rooms = MeetingRoom.query.filter_by(status='available').all()
    
    today_bookings = Booking.query.filter(
        db.func.date(Booking.start_time) == today,
        Booking.status != 'cancelled'
    ).order_by(Booking.start_time.asc()).all()
    
    return render_template('dashboard.html',
                         rooms=rooms,
                         today_bookings=today_bookings,
                         today=today)
