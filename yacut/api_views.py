import re
from http import HTTPStatus

from flask import jsonify, request

from . import app
from .constants import LINK_LENGTH, SHORT_LINK_LENGTH, SHORT_ID_PATTERN
from .exceptions import APIError
from .models import URLMap


def _invalid_custom_id(custom_id):
    """Проверка на корректность кастомного ID"""
    return (
        not isinstance(custom_id, str)
        or len(custom_id) > SHORT_LINK_LENGTH
        or not re.compile(SHORT_ID_PATTERN).fullmatch(custom_id)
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

    try:
        url_map = URLMap.create_in_db(original, custom_id)
    except ValueError:
        raise APIError(
            'Предложенный вариант короткой ссылки уже существует.',
            HTTPStatus.BAD_REQUEST
        )

    return jsonify(url_map.to_dict()), HTTPStatus.CREATED  # код 201


@app.route('/api/id/<string:short_id>/', methods=['GET'])
def get_url(short_id):
    """Получение исходной ссылки."""
    url_map = URLMap.get_by_short_id(short_id)
    if url_map is None:
        raise APIError(
            'Указанный id не найден', HTTPStatus.NOT_FOUND
        )  # код 404
    return jsonify(url=url_map.original)
