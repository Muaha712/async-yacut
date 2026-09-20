LINK_LENGTH = 256
SHORT_LINK_LENGTH = 16
SHORT_ID_LENGTH = 6
API_HOST = 'https://cloud-api.yandex.net/v1/disk/resources'
DISK_INFO_URL = f'{API_HOST}/YaCut'
FILES_PREFIX = '/files'
SHORT_ID_PATTERN = r'^[A-Za-z0-9]+$'
FORBIDDEN_NAMES = (
    'admin', 'login', 'api', 'test', 'help',
    FILES_PREFIX.lstrip('/'),
)