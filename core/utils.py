import os
from core.config import ACCOUNTS_DIR

def clear_console():
    """Очищает консоль в зависимости от операционной системы."""
    os.system('cls' if os.name == 'nt' else 'clear')

def get_saved_accounts():
    """Возвращает список файлов сохраненных аккаунтов."""
    if not os.path.exists(ACCOUNTS_DIR):
        return []
    return [f for f in os.listdir(ACCOUNTS_DIR) if f.endswith(".json")]