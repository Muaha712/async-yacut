import asyncio
import os
from urllib.parse import unquote

import aiohttp
from flask import flash, redirect, render_template, request

from . import app, db
from .constants import API_HOST, FILES_PREFIX
from .forms import FileDownloadForm, URLMapForm
from .models import URLMap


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


@app.route('/', methods=['GET', 'POST'])
def index_view():
    """Главная страница приложения"""
    form = URLMapForm()
    short_link = None

    if not form.validate_on_submit():
        return render_template('index.html', form=form, short_link=short_link)

    custom_id = form.custom_id.data or None
    if not URLMap.is_short_id_available(custom_id):
        flash(
            'Предложенный вариант короткой ссылки уже существует.',
            'danger',
        )
    else:
        url_map = URLMap.create_in_db(
            form.original_link.data, custom_id
        )
        base_url = request.host_url.rstrip('/')
        short_link = f'{base_url}/{url_map.short}'

    return render_template(
        'index.html',
        form=form,
        short_link=short_link,
    )


@app.route(f'/{FILES_PREFIX}', methods=['GET', 'POST'])
def files_view():
    """Обработка загрузки файлов и отображения списка загруженных ссылок"""
    form = FileDownloadForm()

    if not form.validate_on_submit():
        all_files = URLMap.query.all()
        files_to_show = [
            {
                'name': file.name or unquote(file.original.rsplit('/', 1)[-1]),
                'short_link': f'{request.host_url.rstrip("/")}/{file.short}',
            }
            for file in all_files
        ]
        return render_template(
            'upload.html',
            form=form,
            files_to_show=files_to_show,
        )

    try:
        uploaded_files_data = _run_async(
            _upload_files_batch(form.files.data))
        for download_url, filename in uploaded_files_data:
            URLMap.create_in_db(download_url, name=filename)
        db.session.commit()
    except (
        aiohttp.ClientError, KeyError, TypeError, RuntimeError
    ) as error:
        db.session.rollback()
        app.logger.error('File upload failed: %s', error)
        flash('Не удалось загрузить файлы. Попробуйте ещё раз.', 'danger')

    all_files = URLMap.query.all()
    files_to_show = [
        {
            'name': file.name or unquote(file.original.rsplit('/', 1)[-1]),
            'short_link': f'{request.host_url.rstrip("/")}/{file.short}',
        }
        for file in all_files
    ]
    return render_template(
        'upload.html',
        form=form,
        files_to_show=files_to_show,
    )


@app.route('/<string:short_id>')
def redirect_view(short_id):
    """Редирект на оригинальную ссылку по её идентификатору"""
    url_map = URLMap.query.filter_by(short=short_id).first_or_404()
    return redirect(url_map.original)
