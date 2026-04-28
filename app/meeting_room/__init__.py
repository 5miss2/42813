from flask import Blueprint

meeting_room = Blueprint('meeting_room', __name__)

from . import views
