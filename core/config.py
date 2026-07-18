import os
import json

ACCOUNTS_DIR = "accounts"
SETTINGS_FILE = "app_settings.json"

if not os.path.exists(ACCOUNTS_DIR):
    os.makedirs(ACCOUNTS_DIR)

def load_settings():
    """Загружает настройки приложения из файла app_settings.json."""
    if not os.path.exists(SETTINGS_FILE):
        default_settings = {"current_promo": ""}
        try:
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(default_settings, f, ensure_ascii=False, indent=4)
        except Exception:
            pass
        return default_settings
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"current_promo": ""}

def save_settings(settings):
    """Сохраняет настройки приложения в файл app_settings.json."""
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(settings, f, ensure_ascii=False, indent=4)
    except Exception as e:
        print(f"Ошибка при сохранении настроек: {e}")

def get_current_promo():
    """Получает сохраненный промокод."""
    settings = load_settings()
    return settings.get("current_promo", "")

def set_current_promo(promo):
    """Обновляет промокод в настройках."""
    settings = load_settings()
    settings["current_promo"] = promo
    save_settings(settings)