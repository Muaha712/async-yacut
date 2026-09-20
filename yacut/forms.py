from flask_wtf import FlaskForm
from flask_wtf.file import MultipleFileField
from wtforms import StringField, SubmitField, URLField
from wtforms.validators import DataRequired, Length, Optional, Regexp, URL

from .constants import LINK_LENGTH, SHORT_LINK_LENGTH, SHORT_ID_PATTERN


class URLMapForm(FlaskForm):
    """Форма для создания короткой ссылки."""
    original_link = URLField(
        'Длинная ссылка',
        validators=[
            DataRequired(message='Введите длинную ссылку.'),
            URL(message='Введите корректную ссылку.'),
            Length(max=LINK_LENGTH),
        ],
    )
    custom_id = StringField(
        'Ваш вариант короткой ссылки',
        validators=[
            Optional(),
            Length(
                max=SHORT_LINK_LENGTH,
                message=(
                    f'Короткая ссылка не должна быть длиннее '
                    f'{SHORT_LINK_LENGTH} символов.'
                ),
            ),
            Regexp(
                SHORT_ID_PATTERN,
                message='Допустимы только латинские буквы и цифры.',
            ),
        ],
    )
    submit = SubmitField('Создать')


class FileDownloadForm(FlaskForm):
    """Форма для загрузки файла."""
    files = MultipleFileField(
        'Файлы',
        validators=[DataRequired(message='Выберите хотя бы один файл.')],
    )
    submit = SubmitField('Загрузить')