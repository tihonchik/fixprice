import os
import json
import time
import random
from playwright.sync_api import sync_playwright

ACCOUNTS_DIR = "accounts"
SETTINGS_FILE = "app_settings.json"

if not os.path.exists(ACCOUNTS_DIR):
    os.makedirs(ACCOUNTS_DIR)


def clear_console():
    """Очищает консоль в зависимости от операционной системы."""
    os.system('cls' if os.name == 'nt' else 'clear')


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


# Инициализируем настройки при запуске программы
app_settings = load_settings()
CURRENT_PROMO = app_settings.get("current_promo", "")


def get_saved_accounts():
    """Возвращает список файлов сохраненных аккаунтов."""
    if not os.path.exists(ACCOUNTS_DIR):
        return []
    return [f for f in os.listdir(ACCOUNTS_DIR) if f.endswith(".json")]


def add_account():
    """Пункт 1: Добавление аккаунта."""
    clear_console()
    print("--- ДОБАВЛЕНИЕ АККАУНТА ---")
    print("Открывается окно браузера. Пожалуйста, авторизуйтесь на сайте.")
    print("Когда вы успешно войдете в личный кабинет, просто ЗАКРОЙТЕ окно браузера.")

    cookies = []
    local_storage = {}
    user_agent = ""
    profile_info = None

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()
        page.goto("https://fix-price.by")

        # Получаем User-Agent текущего сеанса
        user_agent = page.evaluate("navigator.userAgent")

        while True:
            try:
                if page.is_closed():
                    break
                
                # Обновляем куки
                current_cookies = context.cookies()
                if current_cookies:
                    cookies = [c for c in current_cookies if "fix-price.by" in c.get("domain", "")]
                
                # Обновляем localStorage
                try:
                    ls_str = page.evaluate("() => JSON.stringify(localStorage)")
                    if ls_str:
                        local_storage = json.loads(ls_str)
                except Exception:
                    pass

                # Пытаемся получить профиль, если он еще не сохранен
                if not profile_info:
                    try:
                        res = page.evaluate("""async () => {
                            try {
                                // Вариант А: Чтение напрямую из глобального состояния Nuxt
                                const nuxtUser = window.__NUXT__?.state?.user;
                                if (nuxtUser && nuxtUser.phone) {
                                    return {
                                        status: "success",
                                        data: {
                                            phone: nuxtUser.phone,
                                            firstName: nuxtUser.firstName || "",
                                            lastName: nuxtUser.lastName || "",
                                            card: nuxtUser.card || ""
                                        }
                                    };
                                }

                                // Вариант Б: Запрос к API (резервный)
                                let xKey = "";
                                for (let i = 0; i < localStorage.length; i++) {
                                    const k = localStorage.key(i);
                                    if (k.startsWith('cache-client:')) {
                                        const parts = k.split('_');
                                        for (const part of parts) {
                                            if (part.includes(':') && part.length > 40) {
                                                xKey = part;
                                                break;
                                            }
                                        }
                                    }
                                    if (xKey) break;
                                }
                                
                                if (!xKey) {
                                    xKey = localStorage.getItem('x-key') || '';
                                }

                                if (!xKey) {
                                    return { status: "waiting_for_login" };
                                }

                                const headers = { 
                                    'Accept': 'application/json, text/plain, */*',
                                    'x-language': 'ru',
                                    'x-logged': '1',
                                    'x-city': '14'
                                };
                                headers['x-key'] = xKey;

                                const res = await fetch('https://api.fix-price.by/buyer/v2/profile/personal', { headers });
                                if (res.ok) {
                                    const data = await res.json();
                                    return { status: "success", data: data };
                                }
                                return { status: "api_error", http_status: res.status };
                            } catch (e) {
                                return { status: "js_error", message: e.message };
                            }
                        }""")
                        
                        if res and res.get("status") == "success":
                            profile_info = res.get("data")
                            print(f"-> Профиль успешно распознан: {profile_info.get('phone')} ({profile_info.get('firstName', '')})")
                    except Exception:
                        pass

                time.sleep(1)
            except Exception:
                break

        browser.close()

    if not cookies:
        print("Ошибка: не удалось извлечь куки сессии.")
        return

    card = ""
    # Задаем имя файлу на основе полученных данных
    if profile_info and "phone" in profile_info:
        phone = profile_info["phone"]
        first_name = profile_info.get("firstName", "Без имени")
        last_name = profile_info.get("lastName", "")
        card = profile_info.get("card", "")
    else:
        print("\nПредупреждение: Не удалось автоматически прочитать профиль во время работы браузера.")
        phone = input("Введите номер телефона этого аккаунта вручную (для названия файла): ").strip()
        if not phone:
            phone = f"user_{int(time.time())}"
        first_name = "Вручную"
        last_name = ""

    account_data = {
        "phone": phone,
        "firstName": first_name,
        "lastName": last_name,
        "card": card,
        "balance": "Неизвестно",
        "promocodes": {},
        "user_agent": user_agent,
        "cookies": cookies,
        "local_storage": local_storage
    }

    file_path = os.path.join(ACCOUNTS_DIR, f"{phone}.json")
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(account_data, f, ensure_ascii=False, indent=4)

    print(f"Аккаунт {phone} успешно сохранен!")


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


def update_balances():
    """Обновление баланса аккаунтов через веб-интерфейс."""
    clear_console()
    accounts = get_saved_accounts()
    if not accounts:
        print("Нет сохраненных аккаунтов.")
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
                balance_text = page.locator(balance_selector).first.inner_text()
                balance_text = balance_text.strip()

                # Получаем номер карты из глобального состояния Nuxt
                card_number = page.evaluate("() => window.__NUXT__?.state?.user?.card || ''")
                if not card_number:
                    card_number = acc_data.get("card", "Не найдена")

                print(f"Аккаунт: {phone} ({first_name} {last_name}) | Карта: {card_number} | Получен баланс: {balance_text} руб.")

                # Обновляем сессию и сохраняем карту, а также новый баланс в файл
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


def balance_menu():
    """Подменю управления балансом."""
    while True:
        clear_console()
        print("="*40)
        print("          РАБОТА С БАЛАНСОМ")
        print("="*40)
        print("1. Просмотреть сохраненный баланс")
        print("2. Обновить баланс (через браузер)")
        print("3. Назад в главное меню")
        print("="*40)

        choice = input("Выберите пункт меню (1-3): ").strip()

        if choice == "1":
            show_saved_balances()
            input("\nНажмите Enter, чтобы вернуться в меню баланса...")
        elif choice == "2":
            update_balances()
            input("\nНажмите Enter, чтобы вернуться в меню баланса...")
        elif choice == "3":
            break
        else:
            print("Пожалуйста, введите цифру от 1 до 3.")
            time.sleep(1.5)


def activate_promo_for_account(browser, acc_path, promo):
    """
    Активирует промокод для одного аккаунта, затем перезагружает страницу, 
    получает обновленный баланс и сохраняет все новые данные.
    """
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
            # Перехват запроса к API при клике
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

        # Сохраняем промокод в историю локально
        acc_data["promocodes"][promo] = {
            "status": promo_status,
            "message": promo_msg,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }

        # Пауза перед обновлением баланса
        time.sleep(2)

        # Перезагрузка страницы для обновления баланса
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

        # Имитация ожидания перед закрытием сессии
        time.sleep(random.randint(2, 4))

        # Обновляем куки и localStorage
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
    """
    Запрашивает промокод. 
    Если сохраненный промокод найден, выводит его в квадратных скобках.
    Нажатие Enter без ввода текста выбирает значение из скобок.
    При вводе нового значения, настройки автоматически обновляются.
    """
    global CURRENT_PROMO
    if CURRENT_PROMO:
        prompt = f"Введите промокод для {action_text} [{CURRENT_PROMO}]: "
        promo = input(prompt).strip()
        if not promo:
            return CURRENT_PROMO
        
        # Если введен новый промокод, обновляем настройки
        CURRENT_PROMO = promo
        app_settings = load_settings()
        app_settings["current_promo"] = CURRENT_PROMO
        save_settings(app_settings)
        return promo
    else:
        promo = input(f"Введите промокод для {action_text}: ").strip()
        if promo:
            CURRENT_PROMO = promo
            app_settings = load_settings()
            app_settings["current_promo"] = CURRENT_PROMO
            save_settings(app_settings)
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
            
            # Проверяем историю локально перед запуском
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

            # Рандомная пауза от 30 до 90 секунд перед следующим аккаунтом (кроме последнего)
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

    # Получаем историю ввода промокода на данном аккаунте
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
    global CURRENT_PROMO
    while True:
        clear_console()
        print("="*40)
        print("          РАБОТА С ПРОМОКОДАМИ")
        print(f" Текущий сохраненный промокод: {f'[{CURRENT_PROMO}]' if CURRENT_PROMO else 'НЕ ЗАДАН'}")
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
                CURRENT_PROMO = new_promo
                print(f"Промокод '{CURRENT_PROMO}' успешно зафиксирован.")
            else:
                CURRENT_PROMO = ""
                print("Текущий промокод сброшен.")
            
            # Сохраняем новое значение промокода в файл
            app_settings = load_settings()
            app_settings["current_promo"] = CURRENT_PROMO
            save_settings(app_settings)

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


def main():
    while True:
        clear_console()
        print("="*40)
        print("          МЕНЮ УПРАВЛЕНИЯ")
        print("="*40)
        print("1. Добавить аккаунт")
        print("2. Промокоды (Ввод / История)")
        print("3. Удалить аккаунт")
        print("4. Баланс (Просмотр / Обновление)")
        print("5. Выйти")
        print("="*40)

        choice = input("Выберите пункт меню (1-5): ").strip()

        if choice == "1":
            add_account()
            input("\nНажмите Enter, чтобы вернуться в главное меню...")
        elif choice == "2":
            promocode_menu()
        elif choice == "3":
            delete_account()
            input("\nНажмите Enter, чтобы вернуться в главное меню...")
        elif choice == "4":
            balance_menu()
        elif choice == "5":
            print("Завершение работы программы.")
            break
        else:
            print("Пожалуйста, введите цифру от 1 до 5.")
            time.sleep(1.5)


if __name__ == "__main__":
    main()