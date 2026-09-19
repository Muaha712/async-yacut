import asyncio
import os
from urllib.parse import unquote

import aiohttp
from flask import flash, redirect, render_template, request

from . import app, db
from .api_views import get_unique_short_id
from .constants import API_HOST
from .forms import FileDownloadForm, URLMapForm
from .models import URLMap

RESERVED_SHORT_IDS = {'files'}


def _run_async(coro):
    """Запуск асинхронной функции в синхронном контексте."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return loop.run_until_complete(coro)


async def _upload_file(file_storage):
    """Загрузка файла на диск. Возвращает кортеж (download_url, filename)."""
    filename = file_storage.filename
    disk_path = f'/{filename}'

    DISK_TOKEN = os.getenv('DISK_TOKEN',
                           'y0_nbfoiu3445tno35_fd09v854bn2_cs0e8hrb4k')
    headers = {
        'Authorization': f'OAuth {DISK_TOKEN}',
        'Accept': 'application/json',
    }

    async with aiohttp.ClientSession() as session:
        upload_url = (
            f'{API_HOST}/upload?path={disk_path}&overwrite=true'
        )
        async with session.get(
            upload_url,
            headers=headers,
        ) as response:
            response.raise_for_status()
            upload_data = await response.json()

        async with session.put(
            upload_data['href'],
            data=file_storage.stream,
        ) as response:
            response.raise_for_status()
            location = response.headers.get('Location', '')
            if location:
                filename = unquote(location.rsplit('/', 1)[-1])

        async with session.get(
            f'{API_HOST}/download?path=/{filename}',
            headers=headers,
        ) as response:
            response.raise_for_status()
            download_data = await response.json()

    return download_data['href'], filename


def _save_short_link(original):
    """Сохранение новой короткой ссылки в БД"""
    short_id = get_unique_short_id()
    url_map = URLMap(original=original, short=short_id)
    db.session.add(url_map)
    base_url = request.host_url.rstrip('/')
    return f'{base_url}/{short_id}'


@app.route('/', methods=['GET', 'POST'])
def index_view():
    """Главная страница приложения"""
    form = URLMapForm()
    short_link = None

    if form.validate_on_submit():
        custom_id = form.custom_id.data or get_unique_short_id()
        if (
            custom_id in RESERVED_SHORT_IDS
            or URLMap.query.filter_by(short=custom_id).first() is not None
        ):
            flash(
                'Предложенный вариант короткой ссылки уже существует.',
                'danger',
            )
        else:
            url_map = URLMap(
                original=form.original_link.data,
                short=custom_id,
            )
            db.session.add(url_map)
            db.session.commit()
            base_url = request.host_url.rstrip('/')
            short_link = f'{base_url}/{custom_id}'

    return render_template(
        'index.html',
        form=form,
        short_link=short_link,
    )


@app.route('/files', methods=['GET', 'POST'])
def files_view():
    """Обработка загрузки файлов и отображения списка загруженных ссылок"""
    form = FileDownloadForm()

    if form.validate_on_submit():
        try:
            for file_storage in form.files.data:
                download_url, filename = _run_async(
                    _upload_file(file_storage))
                # Сохраняем имя файла вместе с URL для корректного отображения
                original_with_name = f'{download_url}|||{filename}'
                _save_short_link(original_with_name)
            db.session.commit()
        except (aiohttp.ClientError, KeyError, TypeError) as error:
            db.session.rollback()
            app.logger.error('File upload failed: %s', error)
            flash('Не удалось загрузить файлы. Попробуйте ещё раз.', 'danger')

    # Всегда берём актуальный список из БД — источник правды
    all_files = URLMap.query.all()
    files_to_show = []
    for file in all_files:
        parts = file.original.split('|||', 1)
        if len(parts) == 2:
            name = parts[1]
            original_url = parts[0]
        else:
            name = unquote(file.original.rsplit('/', 1)[-1])
            original_url = file.original
        files_to_show.append({
            'name': name,
            'short_link': f'{request.host_url.rstrip("/")}/{file.short}',
        })

    return render_template(
        'upload.html',
        form=form,
        files_to_show=files_to_show,
    )


@app.route('/<string:short_id>')
def redirect_view(short_id):
    """Редирект на оригинальную ссылку по её идентификатору"""
    url_map = URLMap.query.filter_by(short=short_id).first_or_404()
    original = url_map.original.split('|||', 1)[0]
    return redirect(original)
