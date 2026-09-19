import asyncio
import json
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


async def _upload_files_batch(files_data):
    """
    Загружает список файлов параллельно и
    возвращает список кортежей (url, name)
    """
    tasks = [_upload_file(fs) for fs in files_data]
    results = await asyncio.gather(*tasks)
    return list(results)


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
            data=file_storage.stream.read(),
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
            uploaded_files_data = _run_async(
                _upload_files_batch(form.files.data))
            for download_url, filename in uploaded_files_data:
                data_to_save = json.dumps({
                    'url': download_url,
                    'name': filename,
                })
                _save_short_link(data_to_save)
            db.session.commit()
        except (
            aiohttp.ClientError, KeyError, TypeError, RuntimeError
        ) as error:
            db.session.rollback()
            app.logger.error('File upload failed: %s', error)
            flash('Не удалось загрузить файлы. Попробуйте ещё раз.', 'danger')

    all_files = URLMap.query.all()
    files_to_show = []
    for file in all_files:
        try:
            data = json.loads(file.original)
            name = data['name']
        except (json.JSONDecodeError, KeyError):
            name = unquote(file.original.rsplit('/', 1)[-1])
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
    try:
        data = json.loads(url_map.original)
        return redirect(data['url'])
    except (json.JSONDecodeError, KeyError):
        return redirect(url_map.original)
