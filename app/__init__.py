from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from config import config

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.session_protection = 'strong'
login_manager.login_message = '请先登录后再访问此页面'

def create_app(config_name):
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    config[config_name].init_app(app)
    
    db.init_app(app)
    login_manager.init_app(app)
    
    # 注册蓝图
    from .main import main as main_blueprint
    app.register_blueprint(main_blueprint)
    
    from .auth import auth as auth_blueprint
    app.register_blueprint(auth_blueprint, url_prefix='/auth')
    
    from .meeting_room import meeting_room as meeting_room_blueprint
    app.register_blueprint(meeting_room_blueprint, url_prefix='/meeting-room')
    
    from .booking import booking as booking_blueprint
    app.register_blueprint(booking_blueprint, url_prefix='/booking')
    
    from .equipment import equipment as equipment_blueprint
    app.register_blueprint(equipment_blueprint, url_prefix='/equipment')
    
    from .checkin import checkin as checkin_blueprint
    app.register_blueprint(checkin_blueprint, url_prefix='/checkin')
    
    from .statistics import statistics as statistics_blueprint
    app.register_blueprint(statistics_blueprint, url_prefix='/statistics')
    
    from .reminder import reminder as reminder_blueprint
    app.register_blueprint(reminder_blueprint, url_prefix='/reminder')
    
    return app
