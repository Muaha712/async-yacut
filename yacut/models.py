from datetime import datetime
import random
import string

from . import db
from .constants import LINK_LENGTH, SHORT_ID_LENGTH

FORBIDDEN_NAMES = ("admin", "login", "api", "test", "help")


class URLMap(db.Model):
    """Модель для хранения соответствий коротких ссылок и их исходных"""
    id = db.Column(db.Integer, primary_key=True)
    original = db.Column(db.String(LINK_LENGTH), nullable=False)
    short = db.Column(db.String(LINK_LENGTH), nullable=False)
    timestamp = db.Column(db.DateTime, index=True, default=datetime.utcnow)

    def get_unique_short_id():
        """Создание уникального идентификатора для сокращенной ссылки"""
        alphabet = string.ascii_letters + string.digits
        while True:
            short_id = ''.join(
                random.choice(alphabet) for _ in range(SHORT_ID_LENGTH)
            )
            if (
                URLMap.query.filter_by(short=short_id).first() is None
            ) or short_id not in FORBIDDEN_NAMES:
                return short_id