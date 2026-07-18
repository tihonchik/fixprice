import os
import json
import time
import random
from playwright.sync_api import sync_playwright
from core.config import ACCOUNTS_DIR
from core.utils import clear_console, get_saved_accounts

def show_saved_balances():
    """Просмотр сохраненных в JSON-файлах балансов."""
    clear_console()
    accounts = get_saved_accounts()
    if not accounts:
        print("Нет сохраненных аккаунтов.")
        return

    print("--- СОХРАНЕННЫЙ БАЛАНС АККАУНТОВ ---")
    for acc_file in accounts:
        acc_path = os.path.join(ACCOUNTS_DIR, acc_file)
        with open(acc_path, "r", encoding="utf-8") as f:
            acc_data = json.load(f)

        phone = acc_data.get("phone", acc_file.replace(".json", ""))
        first_name = acc_data.get("firstName", "Неизвестно")
        last_name = acc_data.get("lastName", "")
        card_number = acc_data.get("card", "Не найдена")
        balance = acc_data.get("balance", "Неизвестно")

        print(f"Аккаунт: {phone} ({first_name} {last_name}) | Карта: {card_number} | Баланс: {balance}")


def update_balances(accounts=None):
    """Обновление баланса аккаунтов через веб-интерфейс."""
    clear_console()
    if accounts is None:
        accounts = get_saved_accounts()

    if not accounts:
        print("Нет аккаунтов для обновления.")
        return

    print("Запрос баланса аккаунтов с веб-страниц...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)

        for idx, acc_file in enumerate(accounts):
            acc_path = os.path.join(ACCOUNTS_DIR, acc_file)
            with open(acc_path, "r", encoding="utf-8") as f:
                acc_data = json.load(f)

            phone = acc_data.get("phone", acc_file.replace(".json", ""))
            first_name = acc_data.get("firstName", "Неизвестно")
            last_name = acc_data.get("lastName", "")
            
            print(f"Загрузка страницы баланса для {phone}...")
            try:
                context = browser.new_context(
                    user_agent=acc_data.get("user_agent", ""),
                    viewport={"width": 1280, "height": 800}
                )
                context.add_cookies(acc_data["cookies"])
                page = context.new_page()

                # Открываем сайт для установки localStorage
                page.goto("https://fix-price.by")

                local_storage = acc_data.get("local_storage", {})
                page.evaluate("""(data) => {
                    for (const [key, value] of Object.entries(data)) {
                        localStorage.setItem(key, value);
                    }
                }""", local_storage)
                
                # Переходим в настройки профиля
                page.goto("https://fix-price.by/profile/settings")

                # Ожидаем появление элемента баланса
                balance_selector = "div.active-balance-value, .active-balance-value"
                page.wait_for_selector(balance_selector, timeout=15000)
                
                # Парсим баланс
                balance_text = page.locator(balance_selector).first.inner_text().strip()

                # Получаем номер карты из Nuxt
                card_number = page.evaluate("() => window.__NUXT__?.state?.user?.card || ''")
                if not card_number:
                    card_number = acc_data.get("card", "Не найдена")

                print(f"Аккаунт: {phone} ({first_name} {last_name}) | Карта: {card_number} | Получен баланс: {balance_text} руб.")

                # Обновляем сессию и сохраняем
                acc_data["cookies"] = [c for c in context.cookies() if "fix-price.by" in c.get("domain", "")]
                acc_data["local_storage"] = json.loads(page.evaluate("() => JSON.stringify(localStorage)"))
                acc_data["card"] = card_number
                acc_data["balance"] = balance_text
                
                with open(acc_path, "w", encoding="utf-8") as f:
                    json.dump(acc_data, f, ensure_ascii=False, indent=4)

                context.close()
            except Exception as e:
                print(f"Ошибка при получении баланса для {phone}: {e}")

            # Рандомная пауза от 30 до 90 секунд перед следующим аккаунтом (кроме последнего)
            if idx < len(accounts) - 1:
                sleep_time = random.randint(30, 90)
                print(f"Ожидание {sleep_time} сек. перед переходом к следующему аккаунту...")
                time.sleep(sleep_time)

        browser.close()


def update_single_balance():
    """Обновление баланса одного выбранного аккаунта."""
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
        balance = acc_data.get("balance", "Неизвестно")
        
        # Добавлен вывод сохраненного значения баланса в строке выбора аккаунта
        print(f"{idx}. {phone} ({first_name} {last_name}) | Сохраненный баланс: {balance}")

    try:
        choice = int(input("\nВыберите номер аккаунта для обновления баланса (или 0 для отмены): "))
        if choice == 0:
            return
        if 1 <= choice <= len(accounts):
            target_file = accounts[choice - 1]
            update_balances([target_file])
        else:
            print("Неверный выбор.")
    except ValueError:
        print("Введите число.")


def balance_menu():
    """Подменю управления балансом."""
    while True:
        clear_console()
        print("="*40)
        print("          РАБОТА С БАЛАНСОМ")
        print("="*40)
        print("1. Просмотреть сохраненный баланс")
        print("2. Обновить баланс ВСЕХ аккаунтов")
        print("3. Обновить баланс ОДНОГО аккаунта")
        print("4. Назад в главное меню")
        print("="*40)

        choice = input("Выберите пункт меню (1-4): ").strip()

        if choice == "1":
            show_saved_balances()
            input("\nНажмите Enter, чтобы вернуться в меню баланса...")
        elif choice == "2":
            update_balances()
            input("\nНажмите Enter, чтобы вернуться в меню баланса...")
        elif choice == "3":
            update_single_balance()
            input("\nНажмите Enter, чтобы вернуться в меню баланса...")
        elif choice == "4":
            break
        else:
            print("Пожалуйста, введите цифру от 1 до 4.")
            time.sleep(1.5)