import os
import json
from core.config import ACCOUNTS_DIR
from core.utils import clear_console, get_saved_accounts

def delete_account():
    """Пункт 3: Удаление аккаунта."""
    clear_console()
    accounts = get_saved_accounts()
    if not accounts:
        print("Нет сохраненных аккаунтов.")
        return

    print("--- СПИСОК АККАУНТОВ ---")
    for idx, acc_file in enumerate(accounts, 1):
        acc_path = os.path.join(ACCOUNTS_DIR, acc_file)
        with open(acc_path, "r", encoding="utf-8") as f:
            acc_data = json.load(f)
        phone = acc_data.get("phone", "Неизвестно")
        first_name = acc_data.get("firstName", "")
        last_name = acc_data.get("lastName", "")
        print(f"{idx}. {phone} ({first_name} {last_name})")

    try:
        choice = int(input("\nВыберите номер аккаунта для удаления (или 0 для отмены): "))
        if choice == 0:
            return
        if 1 <= choice <= len(accounts):
            target_file = accounts[choice - 1]
            os.remove(os.path.join(ACCOUNTS_DIR, target_file))
            print("Аккаунт успешно удален.")
        else:
            print("Неверный выбор.")
    except ValueError:
        print("Введите число.")