import asyncio
import os
from urllib.parse import unquote

import aiohttp
from flask import flash, redirect, render_template, request, session

from . import app, db
from .api_views import get_unique_short_id
from .constants import API_HOST
from .forms import FileDownloadForm, URLMapForm
from .models import URLMap

RESERVED_SHORT_IDS = {'files'}


async def _upload_file(file_storage):
    """Загрузка файла на диск. Возвращает кортеж (download_url, filename)."""
    filename = file_storage.filename
    disk_path = f'/{filename}'

    DISK_TOKEN = os.getenv('DISK_TOKEN'
                           ) or 'y0_nbfoiu3445tno35_fd09v854bn2_cs0e8hrb4k'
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
                download_url, filename = asyncio.run(
                    _upload_file(file_storage))
                short_link = _save_short_link(download_url)
                if 'new_files' not in session:
                    session['new_files'] = []
                session['new_files'].append({
                    'name': filename,
                    'short_link': short_link,
                })
            db.session.commit()
        except (aiohttp.ClientError, KeyError, TypeError) as error:
            db.session.rollback()
            app.logger.error('File upload failed: %s', error)
            flash('Не удалось загрузить файлы. Попробуйте ещё раз.', 'danger')

    all_records = URLMap.query.order_by(URLMap.timestamp.desc()).all()
    db_files = [
        {'name': 'file', 'short_link': f'{
            request.host_url.rstrip("/")}/{r.short}'}
        for r in all_records
    ]

    uploaded_files = list(session.pop('new_files', [])) + db_files

    return render_template(
        'upload.html',
        form=form,
        uploaded_files=uploaded_files,
    )


@app.route('/<string:short_id>')
def redirect_view(short_id):
    """Редирект на оригинальную ссылку по её идентификатору"""
    url_map = URLMap.query.filter_by(short=short_id).first_or_404()
    return redirect(url_map.original)
