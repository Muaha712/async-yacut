from flask import jsonify, render_template, request

from .exceptions import APIError


def register_error_handlers(app):
    """Register error handlers for both UI and API."""
    @app.errorhandler(404)
    def not_found_error(error):
        if request.path.startswith('/api/'):
            return jsonify(message='Страница не найдена'), 404
        return render_template('404.html'), 404

    @app.errorhandler(500)
    def internal_error(error):
        if request.path.startswith('/api/'):
            return jsonify(message='Внутренняя ошибка сервера'), 500
        return render_template('500.html'), 500

    @app.errorhandler(APIError)
    def handle_api_error(error):
        """Единый обработчик ошибок API"""
        response = jsonify({"message": error.message})
        response.status_code = error.status_code
        return response
