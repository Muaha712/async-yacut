import random
import re
import string
from http import HTTPStatus

from flask import jsonify, request

from . import app, db
from .constants import LINK_LENGTH, SHORT_LINK_LENGTH, SHORT_ID_LENGTH
from .exceptions import APIError
from .models import URLMap

SHORT_ID_PATTERN = re.compile(r'^[A-Za-z0-9]+$')


def get_unique_short_id():
    """Создание уникального идентификатора для сокращенной ссылки"""
    alphabet = string.ascii_letters + string.digits
    while True:
        short_id = ''.join(
            random.choice(alphabet) for _ in range(SHORT_ID_LENGTH)
        )
        if URLMap.query.filter_by(short=short_id).first() is None:
            return short_id


def _short_link(short_id):
    """Вернуть короткую ссылку."""
    return f'{request.host_url.rstrip("/")}/{short_id}'


def _invalid_custom_id(custom_id):
    """Проверка на корректность кастомного ID"""
    return (
        not isinstance(custom_id, str)
        or len(custom_id) > SHORT_LINK_LENGTH
        or not SHORT_ID_PATTERN.fullmatch(custom_id)
    )


@app.route('/api/id/', methods=['POST'])
def create_id():
    """Формирование короткой ссылки"""
    data = request.get_json(silent=True)
    if not data:
        raise APIError(
            "Отсутствует тело запроса", HTTPStatus.BAD_REQUEST
        )  # код 400

    original = data.get('url')
    if not isinstance(original, str) or not original:
        raise APIError(
            '"url" является обязательным полем!', HTTPStatus.BAD_REQUEST
        )  # код 400

    if len(original) > LINK_LENGTH:
        raise APIError(
            'Некорректная длина оригинальной ссылки', HTTPStatus.BAD_REQUEST
        )  # код 400

    custom_id = data.get('custom_id')
    if custom_id == '':
        custom_id = None

    if custom_id is not None and _invalid_custom_id(custom_id):
        raise APIError(
            'Указано недопустимое имя для короткой ссылки',
            HTTPStatus.BAD_REQUEST
        )  # код 400

    short_id = custom_id or get_unique_short_id()
    if URLMap.query.filter_by(short=short_id).first() is not None:
        raise APIError(
            'Предложенный вариант короткой ссылки уже существует.',
            HTTPStatus.BAD_REQUEST
        )  # код 400

    url_map = URLMap(original=original, short=short_id)
    db.session.add(url_map)
    db.session.commit()

    return jsonify(
        url=original,
        short_link=_short_link(short_id),
    ), HTTPStatus.CREATED  # код 201


@app.route('/api/id/<string:short_id>/', methods=['GET'])
def get_url(short_id):
    """Получение исходной ссылки."""
    url_map = URLMap.query.filter_by(short=short_id).first()
    if url_map is None:
        raise APIError(
            'Указанный id не найден', HTTPStatus.NOT_FOUND)  # код 404
    return jsonify(url=url_map.original)
