import os
import json
import time
import random
from playwright.sync_api import sync_playwright
from core.config import ACCOUNTS_DIR, get_current_promo, set_current_promo
from core.utils import clear_console, get_saved_accounts

def activate_promo_for_account(browser, acc_path, promo):
    """Активирует промокод для одного аккаунта."""
    with open(acc_path, "r", encoding="utf-8") as f:
        acc_data = json.load(f)

    phone = acc_data.get("phone", "Неизвестно")
    print(f"\nЗапуск активации на аккаунте {phone}...")

    if "promocodes" not in acc_data:
        acc_data["promocodes"] = {}

    try:
        context = browser.new_context(
            user_agent=acc_data.get("user_agent", ""),
            viewport={"width": 1280, "height": 800}
        )
        context.add_cookies(acc_data["cookies"])
        page = context.new_page()

        page.goto("https://fix-price.by")

        local_storage = acc_data.get("local_storage", {})
        page.evaluate("""(data) => {
            for (const [key, value] of Object.entries(data)) {
                localStorage.setItem(key, value);
            }
        }""", local_storage)

        page.goto("https://fix-price.by/profile/settings")

        input_selector = "input.input[autocomplete='on'], input.input"
        button_selector = "button.button-activate, button:has-text('Активировать')"

        page.wait_for_selector(input_selector, timeout=15000)
        page.click(input_selector)
        page.fill(input_selector, "")
        page.type(input_selector, promo)

        page.wait_for_selector(f"{button_selector}:not([disabled])", timeout=5000)

        promo_status = "Ошибка"
        promo_msg = "Запрос к API не зафиксирован"

        try:
            with page.expect_response(lambda r: "buyer/v2/profile/promocode" in r.url, timeout=15000) as response_info:
                page.click(button_selector)
            
            response = response_info.value
            status_code = response.status
            
            try:
                res_json = response.json()
            except Exception:
                res_json = {}

            if 200 <= status_code < 300:
                promo_status = "Успешно"
                promo_msg = res_json.get("comment", "") or res_json.get("message", "Промокод успешно активирован")
            else:
                promo_status = "Ошибка"
                promo_msg = res_json.get("message", "Неизвестная ошибка")

        except Exception as e:
            promo_status = "Ошибка"
            promo_msg = f"Таймаут или ошибка отправки: {str(e)}"

        print(f"Результат API: [{promo_status}] {promo_msg}")

        acc_data["promocodes"][promo] = {
            "status": promo_status,
            "message": promo_msg,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }

        time.sleep(2)

        print("Перезагрузка страницы для обновления баланса...")
        try:
            page.reload()
            balance_selector = "div.active-balance-value, .active-balance-value"
            page.wait_for_selector(balance_selector, timeout=15000)
            
            balance_text = page.locator(balance_selector).first.inner_text().strip()
            card_number = page.evaluate("() => window.__NUXT__?.state?.user?.card || ''")
            if not card_number:
                card_number = acc_data.get("card", "Не найдена")

            acc_data["balance"] = balance_text
            acc_data["card"] = card_number
            print(f"Новый баланс аккаунта: {balance_text} руб.")
        except Exception as balance_err:
            print(f"Не удалось обновить баланс после перезагрузки: {balance_err}")

        time.sleep(random.randint(2, 4))

        acc_data["cookies"] = [c for c in context.cookies() if "fix-price.by" in c.get("domain", "")]
        acc_data["local_storage"] = json.loads(page.evaluate("() => JSON.stringify(localStorage)"))
        
        with open(acc_path, "w", encoding="utf-8") as f:
            json.dump(acc_data, f, ensure_ascii=False, indent=4)

        context.close()
        return (promo_status == "Успешно"), promo_msg

    except Exception as e:
        error_text = f"Сбой процесса: {str(e)}"
        print(f"Ошибка работы сценария для {phone}: {error_text}")
        
        acc_data["promocodes"][promo] = {
            "status": "Ошибка",
            "message": error_text,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }
        with open(acc_path, "w", encoding="utf-8") as f:
            json.dump(acc_data, f, ensure_ascii=False, indent=4)
        return False, error_text


def get_promo_to_use(action_text):
    """Запрашивает промокод. Использует текущее сохраненное значение."""
    current_promo = get_current_promo()
    if current_promo:
        prompt = f"Введите промокод для {action_text} [{current_promo}]: "
        promo = input(prompt).strip()
        if not promo:
            return current_promo
        
        set_current_promo(promo)
        return promo
    else:
        promo = input(f"Введите промокод для {action_text}: ").strip()
        if promo:
            set_current_promo(promo)
        return promo


def activate_promo_on_all():
    """Ввод промокода на всех аккаунтах."""
    clear_console()
    accounts = get_saved_accounts()
    if not accounts:
        print("Нет сохраненных аккаунтов.")
        return

    promo = get_promo_to_use("активации на ВСЕХ аккаунтах")
    if not promo:
        print("Промокод не может быть пустым.")
        return

    failed_accounts = []
    success_accounts = []

    print("\nНачинается процесс активации промокода...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)

        for idx, acc_file in enumerate(accounts):
            acc_path = os.path.join(ACCOUNTS_DIR, acc_file)
            
            with open(acc_path, "r", encoding="utf-8") as f:
                acc_data = json.load(f)

            phone = acc_data.get("phone", acc_file.replace(".json", ""))
            
            history = acc_data.get("promocodes", {}).get(promo, {})
            if history.get("status") == "Успешно":
                print(f"Аккаунт {phone}: Промокод уже был успешно применен ранее. Пропускаем.")
                success_accounts.append(phone)
                continue

            success, msg = activate_promo_for_account(browser, acc_path, promo)
            if success:
                success_accounts.append(phone)
            else:
                failed_accounts.append((phone, msg))

            if idx < len(accounts) - 1:
                sleep_time = random.randint(30, 90)
                print(f"Ожидание {sleep_time} сек. перед переходом к следующему аккаунту...")
                time.sleep(sleep_time)

        browser.close()

    print("\n--- ИТОГИ АКТИВАЦИИ И ОБНОВЛЕНИЯ БАЛАНСОВ ---")
    print(f"Успешно/Ранее активировано: {len(success_accounts)}")
    if failed_accounts:
        print("Не удалось активировать на следующих аккаунтах:")
        for phone, err in failed_accounts:
            print(f"- {phone}: {err}")


def activate_promo_on_single():
    """Ввод промокода на одном выбранном аккаунте."""
    clear_console()
    accounts = get_saved_accounts()
    if not accounts:
        print("Нет сохраненных аккаунтов.")
        return

    print("--- ВЫБОР АККАУНТА ---")
    for idx, acc_file in enumerate(accounts, 1):
        acc_path = os.path.join(ACCOUNTS_DIR, acc_file)
        with open(acc_path, "r", encoding="utf-8") as f:
            acc_data = json.load(f)
        phone = acc_data.get("phone", "Неизвестно")
        first_name = acc_data.get("firstName", "")
        last_name = acc_data.get("lastName", "")
        print(f"{idx}. {phone} ({first_name} {last_name})")

    try:
        choice = int(input("\nВыберите номер аккаунта: "))
        if not (1 <= choice <= len(accounts)):
            print("Неверный выбор.")
            return
    except ValueError:
        print("Введите число.")
        return

    acc_file = accounts[choice - 1]
    acc_path = os.path.join(ACCOUNTS_DIR, acc_file)

    promo = get_promo_to_use("активации на одном аккаунте")
    if not promo:
        print("Промокод не может быть пустым.")
        return

    with open(acc_path, "r", encoding="utf-8") as f:
        acc_data = json.load(f)

    promo_history = acc_data.get("promocodes", {}).get(promo)

    print("\n--- ИСТОРИЯ ДЛЯ ЭТОГО ПРОМОКОДА ---")
    if promo_history:
        print(f"Этот промокод уже вводился на аккаунте {acc_data.get('phone')}.")
        print(f"Статус: [{promo_history.get('status')}]")
        print(f"Ответ API: {promo_history.get('message')}")
        print(f"Время попытки: {promo_history.get('timestamp')}")
    else:
        print("Этот промокод ранее еще не вводился на данном аккаунте.")

    confirm = input("\nОтправить запрос на активацию? (y/n): ").strip().lower()
    if confirm not in ('y', 'yes'):
        print("Отменено.")
        return

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        activate_promo_for_account(browser, acc_path, promo)
        browser.close()


def promocode_menu():
    """Подменю управления промокодами."""
    while True:
        clear_console()
        current_promo = get_current_promo()
        print("="*40)
        print("          РАБОТА С ПРОМОКОДАМИ")
        print(f" Текущий сохраненный промокод: {f'[{current_promo}]' if current_promo else 'НЕ ЗАДАН'}")
        print("="*40)
        print("1. Задать/изменить текущий промокод")
        print("2. Ввести промокод на ВСЕХ аккаунтах")
        print("3. Ввести промокод на ОДНОМ аккаунте")
        print("4. Назад в главное меню")
        print("="*40)

        choice = input("Выберите пункт меню (1-4): ").strip()

        if choice == "1":
            new_promo = input("\nВведите промокод для сохранения в настройки программы: ").strip()
            if new_promo:
                set_current_promo(new_promo)
                print(f"Промокод '{new_promo}' успешно зафиксирован.")
            else:
                set_current_promo("")
                print("Текущий промокод сброшен.")
            time.sleep(1.5)
        elif choice == "2":
            activate_promo_on_all()
            input("\nНажмите Enter, чтобы вернуться в меню промокодов...")
        elif choice == "3":
            activate_promo_on_single()
            input("\nНажмите Enter, чтобы вернуться в меню промокодов...")
        elif choice == "4":
            break
        else:
            print("Пожалуйста, введите цифру от 1 до 4.")
            time.sleep(1.5)