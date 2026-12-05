# Genshin Character Catalog

Консольний застосунок для створення та керування каталогом персонажів.

## Можливості
- Створення персонажів, предметів і здібностей.
- Перегляд характеристик і профілів персонажів.
- Виконання ігрових дій.
- Додавання посилань на зображення.
- Отримання даних через Genshin API.
- Збереження каталогу у JSON.
- Відновлення попереднього стану гри.

## Режими роботи

Characters mode:
python main.py chars

Text mode:
python main.py text

## Основні команди

- help — список команд.
- create — створення об'єктів.
- ls — перегляд списків.
- show — детальна інформація.
- profile — профіль персонажа.
- add — додавання предметів і здібностей.
- act — виконання ігрових дій.
- undo — скасування останньої дії.
- image — встановлення посилання на зображення.
- api-list — список персонажів з API.
- api-create — створення персонажа з API.
- save-data — збереження каталогу.
- load-data — завантаження каталогу.
- exit — вихід.

## Архітектура

- CLI — фасад консольного інтерфейсу.
- ArgsParser — парсер команд.
- ParsedArgs — структура аргументів.
- Command — об'єкт команди.
- CommandStrategy — базова стратегія команд.
- InformationCommandStrategy — інформаційні команди.
- TransformativeCommandStrategy — команди зміни даних.
- InfrastructureCommandStrategy — інфраструктурні команди.
- TextInterfaceStrategy — команди текстового режиму.
- ConsoleRenderer — стандартизований вивід.
- JSONCatalogStorage — збереження каталогу.

## Патерни проєктування

Strategy, Command, Observer, Memento, Facade.

## Зовнішній API

Використовується Genshin API через модуль genshin_api.py.

## Запуск тестів

python -m pytest .\tests -v

Остання перевірка: 113 успішних тестів.

