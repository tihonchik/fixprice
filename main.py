import os
import json
import time
import random
from playwright.sync_api import sync_playwright

ACCOUNTS_DIR = "accounts"

if not os.path.exists(ACCOUNTS_DIR):
    os.makedirs(ACCOUNTS_DIR)


def get_saved_accounts():
    """Возвращает список файлов сохраненных аккаунтов."""
    if not os.path.exists(ACCOUNTS_DIR):
        return []
    return [f for f in os.listdir(ACCOUNTS_DIR) if f.endswith(".json")]


def add_account():
    """Пункт 1: Добавление аккаунта."""
    print("\n--- ДОБАВЛЕНИЕ АККАУНТА ---")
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
        "user_agent": user_agent,
        "cookies": cookies,
        "local_storage": local_storage
    }

    file_path = os.path.join(ACCOUNTS_DIR, f"{phone}.json")
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(account_data, f, ensure_ascii=False, indent=4)

    print(f"Аккаунт {phone} успешно сохранен!")


def enter_promocode():
    """Пункт 2: Ввод промокода на всех аккаунтах с рандомной задержкой."""
    accounts = get_saved_accounts()
    if not accounts:
        print("Нет сохраненных аккаунтов.")
        return

    promo = input("Введите промокод для активации: ").strip()
    if not promo:
        print("Промокод не может быть пустым.")
        return

    failed_accounts = []

    print("\nНачинается процесс активации промокода...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)

        for idx, acc_file in enumerate(accounts):
            acc_path = os.path.join(ACCOUNTS_DIR, acc_file)
            with open(acc_path, "r", encoding="utf-8") as f:
                acc_data = json.load(f)

            phone = acc_data.get("phone", acc_file.replace(".json", ""))
            print(f"Обработка аккаунта {phone}...")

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
                page.click(button_selector)

                # Имитация ожидания обработки действия сервером
                time.sleep(random.randint(3, 6))

                # Сохраняем обновленные куки и localStorage
                acc_data["cookies"] = [c for c in context.cookies() if "fix-price.by" in c.get("domain", "")]
                acc_data["local_storage"] = json.loads(page.evaluate("() => JSON.stringify(localStorage)"))
                with open(acc_path, "w", encoding="utf-8") as f:
                    json.dump(acc_data, f, ensure_ascii=False, indent=4)

                print(f"Активация на аккаунте {phone} завершена.")
                context.close()

            except Exception as e:
                print(f"Ошибка на аккаунте {phone}: {e}")
                failed_accounts.append(phone)

            # Рандомная пауза от 30 до 90 секунд перед следующим аккаунтом (кроме последнего)
            if idx < len(accounts) - 1:
                sleep_time = random.randint(30, 90)
                print(f"Ожидание {sleep_time} сек. перед переходом к следующему аккаунту...")
                time.sleep(sleep_time)

        browser.close()

    if failed_accounts:
        print("\nНе удалось активировать промокод на следующих аккаунтах:")
        for fa in failed_accounts:
            print(f"- {fa}")
    else:
        print("\nПроцесс завершен без ошибок.")


def delete_account():
    """Пункт 3: Удаление аккаунта."""
    accounts = get_saved_accounts()
    if not accounts:
        print("Нет сохраненных аккаунтов.")
        return

    print("\n--- СПИСОК АККАУНТОВ ---")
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


def view_balances():
    """Пункт 4: Просмотр баланса аккаунтов через интерфейс сайта с рандомной задержкой."""
    accounts = get_saved_accounts()
    if not accounts:
        print("Нет сохраненных аккаунтов.")
        return

    print("\nЗапрос баланса аккаунтов с веб-страниц...")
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

                print(f"Аккаунт: {phone} ({first_name} {last_name}) | Карта: {card_number} | Баланс: {balance_text} руб.")

                # Обновляем сессию и сохраняем карту в файл
                acc_data["cookies"] = [c for c in context.cookies() if "fix-price.by" in c.get("domain", "")]
                acc_data["local_storage"] = json.loads(page.evaluate("() => JSON.stringify(localStorage)"))
                acc_data["card"] = card_number
                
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


def main():
    while True:
        print("\n" + "="*40)
        print("          МЕНЮ УПРАВЛЕНИЯ")
        print("="*40)
        print("1. Добавить аккаунт")
        print("2. Ввести промокод")
        print("3. Удалить аккаунт")
        print("4. Просмотреть баланс аккаунтов")
        print("5. Выйти")
        print("="*40)

        choice = input("Выберите пункт меню (1-5): ").strip()

        if choice == "1":
            add_account()
        elif choice == "2":
            enter_promocode()
        elif choice == "3":
            delete_account()
        elif choice == "4":
            view_balances()
        elif choice == "5":
            print("Завершение работы программы.")
            break
        else:
            print("Пожалуйста, введите цифру от 1 до 5.")


if __name__ == "__main__":
    main()