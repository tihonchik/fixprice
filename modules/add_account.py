import os
import json
import time
from playwright.sync_api import sync_playwright
from core.config import ACCOUNTS_DIR
from core.utils import clear_console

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