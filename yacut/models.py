from datetime import datetime

from . import db
from .constants import LINK_LENGTH


class URLMap(db.Model):
    """Модель для хранения соответствий коротких ссылок и их исходных"""
    id = db.Column(db.Integer, primary_key=True)
    original = db.Column(db.String(LINK_LENGTH), nullable=False)
    short = db.Column(db.String(LINK_LENGTH), nullable=False)
    timestamp = db.Column(db.DateTime, index=True, default=datetime.utcnow)
