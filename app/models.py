from datetime import datetime, date, time
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db, login_manager

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, index=True)
    email = db.Column(db.String(120), unique=True, index=True)
    password_hash = db.Column(db.String(128))
    role = db.Column(db.String(20), default='user')  # admin, manager, user
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    
    bookings = db.relationship('Booking', backref='user', lazy='dynamic')
    checkins = db.relationship('Checkin', backref='user', lazy='dynamic')
    equipment_borrows = db.relationship('EquipmentBorrow', backref='user', lazy='dynamic')
    
    @property
    def password(self):
        raise AttributeError('password is not a readable attribute')
    
    @password.setter
    def password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def verify_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def __repr__(self):
        return '<User %r>' % self.username

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class MeetingRoom(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    location = db.Column(db.String(200))
    capacity = db.Column(db.Integer, default=10)
    description = db.Column(db.Text)
    floor = db.Column(db.Integer)
    building = db.Column(db.String(100))
    status = db.Column(db.String(20), default='available')  # available, maintenance, disabled
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    equipments = db.relationship('RoomEquipment', backref='meeting_room', lazy='dynamic')
    bookings = db.relationship('Booking', backref='meeting_room', lazy='dynamic')
    time_slots = db.relationship('TimeSlot', backref='meeting_room', lazy='dynamic')
    
    def is_available(self, start_time, end_time, exclude_booking_id=None):
        query = Booking.query.filter(
            Booking.meeting_room_id == self.id,
            Booking.status != 'cancelled',
            db.or_(
                db.and_(Booking.start_time < end_time, Booking.end_time > start_time)
            )
        )
        if exclude_booking_id:
            query = query.filter(Booking.id != exclude_booking_id)
        return query.first() is None
    
    def get_available_time_slots(self, date):
        slots = TimeSlot.query.filter_by(
            meeting_room_id=self.id,
            date=date
        ).all()
        available_slots = []
        for slot in slots:
            if slot.status == 'available':
                available_slots.append(slot)
        return available_slots
    
    def __repr__(self):
        return '<MeetingRoom %r>' % self.name

class Equipment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    type = db.Column(db.String(50))  # projector, whiteboard, video_conference, etc.
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default='available')  # available, in_use, maintenance, damaged
    purchase_date = db.Column(db.Date)
    last_maintenance = db.Column(db.Date)
    next_maintenance = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    room_equipments = db.relationship('RoomEquipment', backref='equipment', lazy='dynamic')
    borrows = db.relationship('EquipmentBorrow', backref='equipment', lazy='dynamic')
    
    def __repr__(self):
        return '<Equipment %r>' % self.name

class RoomEquipment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    meeting_room_id = db.Column(db.Integer, db.ForeignKey('meeting_room.id'))
    equipment_id = db.Column(db.Integer, db.ForeignKey('equipment.id'))
    quantity = db.Column(db.Integer, default=1)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return '<RoomEquipment room:%d, equipment:%d>' % (self.meeting_room_id, self.equipment_id)

class TimeSlot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    meeting_room_id = db.Column(db.Integer, db.ForeignKey('meeting_room.id'))
    date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    status = db.Column(db.String(20), default='available')  # available, booked, reserved
    booking_id = db.Column(db.Integer, db.ForeignKey('booking.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return '<TimeSlot %s %s-%s>' % (self.date, self.start_time, self.end_time)

class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    meeting_room_id = db.Column(db.Integer, db.ForeignKey('meeting_room.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    attendees = db.Column(db.Integer, default=1)
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, confirmed, cancelled, completed, no_show
    qr_code = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    checkins = db.relationship('Checkin', backref='booking', lazy='dynamic')
    equipment_borrows = db.relationship('EquipmentBorrow', backref='booking', lazy='dynamic')
    time_slots = db.relationship('TimeSlot', backref='booking', lazy='dynamic')
    reminders = db.relationship('Reminder', backref='booking', lazy='dynamic')
    
    def check_conflict(self):
        conflicting_bookings = Booking.query.filter(
            Booking.meeting_room_id == self.meeting_room_id,
            Booking.id != self.id,
            Booking.status != 'cancelled',
            db.or_(
                db.and_(Booking.start_time < self.end_time, Booking.end_time > self.start_time)
            )
        ).all()
        return len(conflicting_bookings) > 0
    
    def get_duration_minutes(self):
        delta = self.end_time - self.start_time
        return int(delta.total_seconds() / 60)
    
    def __repr__(self):
        return '<Booking %r>' % self.title

class Checkin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey('booking.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    checkin_time = db.Column(db.DateTime, default=datetime.utcnow)
    checkin_type = db.Column(db.String(20), default='qr_code')  # qr_code, manual, system
    status = db.Column(db.String(20), default='success')  # success, failed, late
    notes = db.Column(db.Text)
    
    def __repr__(self):
        return '<Checkin booking:%d, user:%d>' % (self.booking_id, self.user_id)

class EquipmentBorrow(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    equipment_id = db.Column(db.Integer, db.ForeignKey('equipment.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    booking_id = db.Column(db.Integer, db.ForeignKey('booking.id'))
    borrow_time = db.Column(db.DateTime, default=datetime.utcnow)
    expected_return_time = db.Column(db.DateTime)
    actual_return_time = db.Column(db.DateTime)
    status = db.Column(db.String(20), default='borrowed')  # borrowed, returned, overdue, lost
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return '<EquipmentBorrow equipment:%d, user:%d>' % (self.equipment_id, self.user_id)

class Reminder(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey('booking.id'))
    reminder_type = db.Column(db.String(20), default='upcoming')  # upcoming, overdue, cancellation
    reminder_time = db.Column(db.DateTime, nullable=False)
    sent = db.Column(db.Boolean, default=False)
    sent_time = db.Column(db.DateTime)
    message = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return '<Reminder booking:%d, type:%s>' % (self.booking_id, self.reminder_type)

class Statistics(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, unique=True, nullable=False)
    total_bookings = db.Column(db.Integer, default=0)
    cancelled_bookings = db.Column(db.Integer, default=0)
    completed_bookings = db.Column(db.Integer, default=0)
    no_show_bookings = db.Column(db.Integer, default=0)
    total_attendees = db.Column(db.Integer, default=0)
    total_duration_minutes = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return '<Statistics %s>' % self.date
