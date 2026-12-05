
import json
from abc import ABC, abstractmethod
from pathlib import Path


class ParsedArgs:
    """Результат розбору команди користувача."""

    def __init__(self, command, arguments, positionals, options, flags):
        self.command = command
        self.arguments = arguments
        self.positionals = positionals
        self.options = options
        self.flags = flags


class ArgsParser:
    """Розбирає команду, позиційні аргументи та опції."""

    @staticmethod
    def parse(raw_string):
        import shlex

        tokens = shlex.split(raw_string)

        if not tokens:
            return None

        command = tokens[0].lower()
        arguments = tokens[1:]
        positionals = []
        options = {}
        flags = set()

        index = 0

        while index < len(arguments):
            token = arguments[index]

            if token.startswith("--"):
                if "=" in token:
                    key, value = token.split("=", 1)
                    options[key] = value
                elif (
                    index + 1 < len(arguments)
                    and not arguments[index + 1].startswith("--")
                ):
                    options[token] = arguments[index + 1]
                    index += 1
                else:
                    flags.add(token)
            else:
                positionals.append(token)

            index += 1

        return ParsedArgs(
            command,
            arguments,
            positionals,
            options,
            flags
        )


class Renderer(ABC):
    """Інтерфейс для представлення інформації."""

    @abstractmethod
    def render(self, value):
        pass

    @abstractmethod
    def display(self, value):
        pass


class ConsoleRenderer(Renderer):
    """Стандартизований вивід даних у консоль."""

    def render(self, value):
        if value is None:
            return ""

        if hasattr(value, "hp") and hasattr(value, "attack"):
            lines = [
                f"Character: {value.name}",
                f"ID: {value.id}",
                f"HP: {value.hp}",
                f"Attack: {value.attack}",
                f"Rarity: {value.rarity}",
                f"Element: {value.element}",
                f"Description: {value.description}",
            ]

            image_url = getattr(value, "image_url", None)
            if image_url:
                lines.append(f"Image: {image_url}")

            return "\n".join(lines)

        if isinstance(value, dict):
            return "\n".join(
                f"{key}: {item}" for key, item in value.items()
            )

        return str(value)

    def display(self, value):
        rendered = self.render(value)
        if rendered:
            print(rendered)


class CommandStrategy(ABC):
    """Базова стратегія реєстрації групи команд."""

    commands = ()

    def register(self, cli):
        for name, handler_name, description in self.commands:
            cli.register(
                name,
                getattr(cli, handler_name),
                description
            )


class InformationCommandStrategy(CommandStrategy):
    """Команди перегляду інформації."""

    commands = (
        ("ls", "ls", "List characters, items or abilities"),
        ("profile", "profile", "Show character profile"),
        ("show", "show_character", "Show detailed character information"),
    )


class TransformativeCommandStrategy(CommandStrategy):
    """Команди створення та зміни об'єктів."""

    commands = (
        ("create", "create", "Create character, item or ability"),
        ("add", "add", "Add item or ability to character"),
        ("act", "act", "Perform character action"),
        ("undo", "undo", "Undo the last character action"),
        ("image", "set_image", "Set character image URL"),
    )


class InfrastructureCommandStrategy(CommandStrategy):
    """Команди зовнішніх сервісів і збереження."""

    commands = (
        ("api-list", "api_list", "List objects available in Genshin API"),
        ("api-create", "api_create", "Create character from Genshin API"),
        ("save", "save", "Save temporary game state"),
        ("restore", "restore", "Restore temporary game state"),
        ("save-data", "save_data", "Save catalog to JSON"),
        ("load-data", "load_data", "Load catalog from JSON"),
    )


class TextInterfaceStrategy(CommandStrategy):
    """Команди текстової системи."""

    commands = (
        ("pwd", "pwd", "Show current path"),
        ("print", "print_text", "Print document"),
        ("add", "add_text", "Add container or leaf"),
        ("rm", "rm", "Remove element"),
        ("up", "up", "Go to parent"),
        ("cd", "cd", "Change directory"),
    )


class JSONCatalogStorage:
    """Постійне збереження каталогу персонажів у JSON."""

    def __init__(self, path):
        self.path = Path(path)

    def save(self, system):
        data = {
            "version": 1,
            "characters": [],
            "items": [],
            "abilities": [],
        }

        for character in system.characters:
            data["characters"].append({
                "id": character.id,
                "name": character.name,
                "hp": character.hp,
                "attack": character.attack,
                "rarity": character.rarity,
                "element": character.element,
                "description": character.description,
                "image_url": getattr(character, "image_url", None),
            })

        for item in system.items:
            data["items"].append({
                "id": item.id,
                "name": item.name,
                "description": item.description,
                "owner_id": item.owner.id if item.owner else None,
            })

        for ability in system.abilities:
            data["abilities"].append({
                "id": ability.id,
                "name": ability.name,
                "power": ability.power,
                "description": ability.description,
                "owner_id": ability.owner.id if ability.owner else None,
            })

        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self.path.with_suffix(".tmp")

        temporary_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
        temporary_path.replace(self.path)

    def load(self, system, model_classes=None):
        if not self.path.exists():
            return False

        data = json.loads(self.path.read_text(encoding="utf-8"))

        if model_classes is None:
            from main import Character, Item, Ability
        else:
            Character, Item, Ability = model_classes

        characters = []
        items = []
        abilities = []

        characters_by_id = {}

        for record in data.get("characters", []):
            character = Character(
                record["name"],
                record["hp"],
                record["attack"],
                record.get("rarity"),
                record.get("element"),
                record.get("description", ""),
                record.get("image_url"),
            )
            character.id = record["id"]
            characters.append(character)
            characters_by_id[character.id] = character

        for record in data.get("items", []):
            item = Item(record["name"], record.get("description", ""))
            item.id = record["id"]
            items.append(item)

            owner = characters_by_id.get(record.get("owner_id"))
            if owner:
                item.owner = owner
                owner.items.append(item)

        for record in data.get("abilities", []):
            ability = Ability(
                record["name"],
                record["power"],
                record.get("description", "")
            )
            ability.id = record["id"]
            abilities.append(ability)

            owner = characters_by_id.get(record.get("owner_id"))
            if owner:
                ability.owner = owner
                owner.abilities.append(ability)

        system.characters = characters
        system.items = items
        system.abilities = abilities

        return True
