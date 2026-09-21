from datetime import datetime
import random
import string

from flask import url_for

from . import db
from .constants import (
    LINK_LENGTH,
    SHORT_ID_LENGTH,
    SHORT_LINK_LENGTH,
    FORBIDDEN_NAMES
)


class URLMap(db.Model):
    """Модель для хранения соответствий коротких ссылок и их исходных"""
    id = db.Column(db.Integer, primary_key=True)
    original = db.Column(db.String(LINK_LENGTH), nullable=False)
    short = db.Column(db.String(SHORT_LINK_LENGTH), nullable=False)
    name = db.Column(db.String(LINK_LENGTH), nullable=True)
    timestamp = db.Column(db.DateTime, index=True, default=datetime.utcnow)

    @staticmethod
    def _is_valid_short_id(short_id):
        """Проверка, что short_id не запрещён и не занят."""
        return (
            short_id not in FORBIDDEN_NAMES
            and URLMap.query.filter_by(short=short_id).first() is None
        )

    @staticmethod
    def _generate_short_id():
        """Генерация уникального короткого идентификатора."""
        alphabet = string.ascii_letters + string.digits
        while True:
            short_id = ''.join(
                random.choice(alphabet) for _ in range(SHORT_ID_LENGTH)
            )
            if URLMap._is_valid_short_id(short_id):
                return short_id

    @classmethod
    def create_in_db(cls, original, custom_id=None, name=None):
        """Создание новой записи в базе данных."""
        short_id = custom_id or cls._generate_short_id()
        if custom_id is not None and not cls._is_valid_short_id(short_id):
            raise ValueError(
                'Предложенный вариант короткой ссылки уже существует.'
            )

        url_map = cls(original=original, short=short_id, name=name)
        db.session.add(url_map)
        db.session.commit()
        return url_map

    def to_dict(self):
        """Возвращает данные объекта для API-ответа."""
        return {
            'url': self.original,
            'short_link': url_for(
                'redirect_view', short_id=self.short, _external=True
            ),
        }

    @staticmethod
    def get_by_short_id(short_id):
        """Получение записи по короткому идентификатору."""
        return URLMap.query.filter_by(short=short_id).first()

    @staticmethod
    def is_short_id_available(short_id):
        """Проверка, что короткая ссылка свободна."""
        if short_id in FORBIDDEN_NAMES:
            return False
        return URLMap.query.filter_by(short=short_id).first() is None
