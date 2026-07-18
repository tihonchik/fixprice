import time
from core.utils import clear_console
from modules.add_account import add_account
from modules.promo import promocode_menu
from modules.delete_account import delete_account
from modules.balance import balance_menu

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