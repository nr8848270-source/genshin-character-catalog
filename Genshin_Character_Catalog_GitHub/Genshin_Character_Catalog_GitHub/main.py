
import sys
import shlex
import uuid
import random
from abc import ABC, abstractmethod

from genshin_api import GenshinAPI, GenshinAPIError
from pathlib import Path
from cli_components import (
    ArgsParser,
    ConsoleRenderer,
    JSONCatalogStorage,
    InformationCommandStrategy,
    TransformativeCommandStrategy,
    InfrastructureCommandStrategy,
    TextInterfaceStrategy,
)
from business_logic import (
    BattleCharacter, CharacterViewModel, Game, GameCommandStrategy, GenshinCatalogService,
)



# ============================================================
# MODELS
# ============================================================

class Character:
    def __init__(self, name, hp, attack, rarity=None, element=None, description="", image_url=None):
        self.id = str(uuid.uuid4())[:8]
        self.name = name
        self.hp = int(hp)
        self.attack = int(attack)
        self.rarity = rarity
        self.element = element
        self.description = description
        self.image_url = image_url
        self.items = []
        self.abilities = []

    def __str__(self):
        return (
            f"Character: {self.name}\n"
            f"ID: {self.id}\n"
            f"HP: {self.hp}\n"
            f"Attack: {self.attack}\n"
            f"Rarity: {self.rarity if self.rarity is not None else 'Unknown'}\n"
            f"Element: {self.element or 'Unknown'}\n"
            f"Description: {self.description or 'No description'}\n"
            f"Items: {[x.name for x in self.items]}\n"
            f"Abilities: {[x.name for x in self.abilities]}"
        )


class Item:
    def __init__(self, name, description):
        self.id = str(uuid.uuid4())[:8]
        self.name = name
        self.description = description
        self.owner = None

    def __str__(self):
        return (
            f"Item: {self.name}\n"
            f"ID: {self.id}\n"
            f"Description: {self.description}\n"
            f"Owner: {self.owner.name if self.owner else 'None'}"
        )


class Ability:
    def __init__(self, name, power, description):
        self.id = str(uuid.uuid4())[:8]
        self.name = name
        self.power = int(power)
        self.description = description
        self.owner = None

    def __str__(self):
        return (
            f"Ability: {self.name}\n"
            f"ID: {self.id}\n"
            f"Power: {self.power}\n"
            f"Description: {self.description}\n"
            f"Owner: {self.owner.name if self.owner else 'None'}"
        )


class TextElement:
    def __init__(self, name, element_type, is_container):
        self.id = str(uuid.uuid4())[:8]
        self.name = name
        self.element_type = element_type
        self.is_container = is_container
        self.parent = None
        self.children = []

    def __str__(self):
        return f"{self.name} ({self.element_type}) [{self.id}]"


# ============================================================
# CHARACTERS SYSTEM
# ============================================================


# BEHAVIORAL PATTERN: STRATEGY
class ActionStrategy(ABC):
    @abstractmethod
    def calculate(self, actor, target, ability=None):
        pass


class AttackStrategy(ActionStrategy):
    def calculate(self, actor, target, ability=None):
        return max(0, target.hp - actor.attack), f"{actor.name} attacked {target.name}."


class HealStrategy(ActionStrategy):
    def calculate(self, actor, target, ability=None):
        hp = target.hp + 20
        return hp, f"{target.name} healed. HP: {hp}"


class AbilityStrategy(ActionStrategy):
    def calculate(self, actor, target, ability=None):
        return max(0, target.hp - ability.power), f"{actor.name} used {ability.name} on {target.name}."


# BEHAVIORAL PATTERN: OBSERVER
class GameEventObserver(ABC):
    @abstractmethod
    def on_event(self, event):
        pass


# BEHAVIORAL PATTERN: MEMENTO
class GameStateMemento:
    def __init__(self, state):
        self._state = dict(state)

    def get_state(self):
        return dict(self._state)


class GameStateCaretaker:
    def __init__(self):
        self._mementos = []

    def save(self, memento):
        self._mementos.append(memento)

    def get_last(self):
        return self._mementos[-1] if self._mementos else None


# BEHAVIORAL PATTERN: COMMAND
class GameActionCommand:
    def __init__(self, actor, target, strategy, ability=None):
        self.actor = actor
        self.target = target
        self.strategy = strategy
        self.ability = ability
        self.previous_hp = None
        self.executed = False

    def execute(self, callback=None):
        self.previous_hp = self.target.hp
        new_hp, message = self.strategy.calculate(
            self.actor, self.target, self.ability
        )
        self.target.hp = new_hp
        self.executed = True

        if callback:
            callback({
                "type": "hp_changed",
                "character": self.target,
                "old_hp": self.previous_hp,
                "new_hp": new_hp,
                "action": type(self.strategy).__name__,
            })

        return message, new_hp

    def undo(self, callback=None):
        if not self.executed:
            return False

        old_hp = self.target.hp
        self.target.hp = self.previous_hp
        self.executed = False

        if callback:
            callback({
                "type": "hp_changed",
                "character": self.target,
                "old_hp": old_hp,
                "new_hp": self.target.hp,
                "action": "undo",
            })

        return True


class CharactersSystem:
    def __init__(self):
        self.characters = []
        self.items = []
        self.abilities = []
        self.observers = []
        self.state_caretaker = GameStateCaretaker()
        self.command_history = []


    # OBSERVER: керування підписниками та сповіщення про події.
    def subscribe(self, observer):
        if observer not in self.observers:
            self.observers.append(observer)

    def unsubscribe(self, observer):
        if observer in self.observers:
            self.observers.remove(observer)

    def notify_observers(self, event):
        for observer in list(self.observers):
            if hasattr(observer, "on_event"):
                observer.on_event(event)
            else:
                observer(event)

    # MEMENTO: збереження та відновлення HP персонажів.
    def save_state(self):
        state = {character.id: character.hp for character in self.characters}
        memento = GameStateMemento(state)
        self.state_caretaker.save(memento)
        return memento

    def restore_state(self):
        memento = self.state_caretaker.get_last()
        if memento is None:
            return False

        saved_state = memento.get_state()
        for character in self.characters:
            if character.id in saved_state:
                old_hp = character.hp
                character.hp = saved_state[character.id]
                if old_hp != character.hp:
                    self.notify_observers({
                        "type": "hp_changed",
                        "character": character,
                        "old_hp": old_hp,
                        "new_hp": character.hp,
                        "action": "restore",
                    })
        return True

    # COMMAND: скасування останньої бойової команди.
    def undo_last_action(self):
        if not self.command_history:
            return False
        command = self.command_history.pop()
        return command.undo(self.notify_observers)

    def find(self, collection, identifier):
        for obj in collection:
            if obj.id == identifier or obj.name.lower() == identifier.lower():
                return obj
        return None

    def create_from_api(self, slug, api):
        data = api.get_character(slug)

        rarity = int(data.get("rarity") or 4)

        hp_ranges = {
            1: (500, 800),
            2: (650, 950),
            3: (800, 1100),
            4: (900, 1300),
            5: (1000, 1500),
        }

        attack_ranges = {
            1: (20, 35),
            2: (25, 40),
            3: (30, 45),
            4: (35, 55),
            5: (40, 60),
        }

        hp_min, hp_max = hp_ranges.get(rarity, (900, 1300))
        attack_min, attack_max = attack_ranges.get(rarity, (35, 55))

        hp = random.randint(hp_min, hp_max)
        attack = random.randint(attack_min, attack_max)

        character = Character(
            data["name"],
            hp,
            attack,
            rarity=rarity,
            element=data.get("vision"),
            description=data.get("description", ""),
        )
        character.api_slug = slug

        for skill in data.get("skillTalents", []):
            if not isinstance(skill, dict) or not skill.get("name"):
                continue

            power = random.randint(20, 60)

            ability = Ability(
                skill["name"],
                power,
                skill.get("description", ""),
            )

            ability.owner = character
            character.abilities.append(ability)
            self.abilities.append(ability)

        self.characters.append(character)
        return character
    def create(self, kind):
        if kind == "char":
            name = input("Character name: ")
            hp = input("HP: ")
            attack = input("Attack: ")

            obj = Character(name, hp, attack)
            self.characters.append(obj)

        elif kind == "item":
            name = input("Item name: ")
            description = input("Description: ")

            obj = Item(name, description)
            self.items.append(obj)

        elif kind == "ability":
            name = input("Ability name: ")
            power = input("Power: ")
            description = input("Description: ")

            obj = Ability(name, power, description)
            self.abilities.append(obj)

        else:
            print("Unknown object type.")
            return

        print(f"Created successfully. ID: {obj.id}")

    def add(self, args):
        char_id = args.get("--char_id")
        obj_id = args.get("--id")

        if not char_id or not obj_id:
            print("Usage: add --char_id <character> --id <item/ability>")
            return

        character = self.find(self.characters, char_id)

        if not character:
            print("Character not found.")
            return

        obj = self.find(self.items, obj_id)

        if obj:
            if obj.owner:
                print("Item already belongs to another character.")
                return

            obj.owner = character
            character.items.append(obj)
            print("Item added.")
            return

        obj = self.find(self.abilities, obj_id)

        if obj:
            if obj.owner:
                print("Ability already belongs to another character.")
                return

            obj.owner = character
            character.abilities.append(obj)
            print("Ability added.")
            return

        print("Item or ability not found.")

    def list_objects(self, kind, identifier=None):
        collections = {
            "char": self.characters,
            "item": self.items,
            "ability": self.abilities
        }

        if kind not in collections:
            print("Unknown category.")
            return

        collection = collections[kind]

        if identifier:
            obj = self.find(collection, identifier)

            if obj:
                print(obj)
            else:
                print("Object not found.")
            return

        if not collection:
            print("No objects found.")
            return

        for obj in collection:
            if kind == "char":
                print(f"{obj.id} | {obj.name} | HP: {obj.hp}")
            else:
                owner = obj.owner.name if obj.owner else "Nobody"
                print(f"{obj.id} | {obj.name} | Owner: {owner}")

    def act(self, args):
        if len(args) < 3:
            print("Usage: act <attack|heal|ability> <actor> <target> [--id <ability>]")
            return

        action, actor_id, target_id = args[:3]
        actor = self.find(self.characters, actor_id)
        target = self.find(self.characters, target_id)

        if not actor or not target:
            print("Actor or target not found.")
            return

        ability = None

        # STRATEGY: вибір алгоритму залежно від виду дії.
        if action == "attack":
            strategy = AttackStrategy()
        elif action == "heal":
            strategy = HealStrategy()
        elif action == "ability":
            ability_id = None
            if "--id" in args:
                index = args.index("--id")
                if index + 1 < len(args):
                    ability_id = args[index + 1]

            if not ability_id:
                print("Specify ability: --id <ability>")
                return

            ability = self.find(actor.abilities, ability_id)
            if not ability:
                print("Actor does not have this ability.")
                return

            strategy = AbilityStrategy()
        else:
            print("Unknown action.")
            return

        # COMMAND: дія виконується як окремий об'єкт.
        command = GameActionCommand(actor, target, strategy, ability)
        message, new_hp = command.execute(self.notify_observers)
        self.command_history.append(command)

        print(message)
        if action in ("attack", "ability"):
            print(f"Target HP: {new_hp}")



# ============================================================
# TEXT SYSTEM
# ============================================================




# ============================================================
# CREATIONAL PATTERN: ABSTRACT FACTORY
# ============================================================

class TextElementFactory(ABC):
    """Abstract factory for creating related text tree elements."""

    @abstractmethod
    def create_container(self, name, element_type):
        pass

    @abstractmethod
    def create_leaf(self, name, element_type):
        pass


class DocumentElementFactory(TextElementFactory):
    """Factory for ordinary document tree elements."""

    def create_container(self, name, element_type):
        return TextElement(name, element_type, True)

    def create_leaf(self, name, element_type):
        return TextElement(name, element_type, False)


class ProfileElementFactory(TextElementFactory):
    """Factory for character profile tree elements."""

    def create_container(self, name, element_type):
        return TextElement(name, element_type, True)

    def create_leaf(self, name, element_type):
        return TextElement(name, element_type, False)


# ============================================================
# CREATIONAL PATTERN: BUILDER
# ============================================================

class CharacterProfileBuilder:
    """
    Builder creates a character profile tree step by step.
    It separates tree construction from TextSystem.
    """

    def __init__(self, factory=None):
        self.profile = None
        self.factory = factory or ProfileElementFactory()

    def start(self, character):
        self.profile = self.factory.create_container(
            character.name,
            "character"
        )
        return self

    def add_basic_info(self, character):
        fields = [
            ("HP", str(character.hp)),
            ("Attack", str(character.attack)),
            ("Rarity", str(character.rarity or "Unknown")),
            ("Element", character.element or "Unknown"),
            ("Description", character.description or "No description"),
        ]

        for label, value in fields:
            node = self.factory.create_leaf(f"{label}: {value}", "text")
            node.parent = self.profile
            self.profile.children.append(node)

        return self

    def add_abilities(self, character):
        if not character.abilities:
            return self

        section = self.factory.create_container("Abilities", "section")
        section.parent = self.profile
        self.profile.children.append(section)

        for ability in character.abilities:
            node = self.factory.create_container(ability.name, "ability")
            node.parent = section

            power_node = self.factory.create_leaf(
                f"Power: {ability.power}",
                "text"
            )
            power_node.parent = node
            node.children.append(power_node)

            section.children.append(node)

        return self

    def add_items(self, character):
        if not character.items:
            return self

        section = self.factory.create_container("Items", "section")
        section.parent = self.profile
        self.profile.children.append(section)

        for item in character.items:
            node = self.factory.create_leaf(item.name, "item")
            node.parent = section
            section.children.append(node)

        return self

    def build(self):
        if self.profile is None:
            raise ValueError("Profile has not been started.")

        return self.profile
class TextSystem:
    def __init__(self):
        self.factory = DocumentElementFactory()
        self.root = self.factory.create_container("Document", "document")
        self.current = self.root

    def build_character_presentation(self, character):
        """Build a character profile using the Builder pattern."""

        builder = CharacterProfileBuilder()

        profile = (
            builder
            .start(character)
            .add_basic_info(character)
            .add_abilities(character)
            .add_items(character)
            .build()
        )

        profile.parent = self.current
        self.current.children.append(profile)

        return profile

    def path(self):
        parts = []
        node = self.current

        while node and node != self.root:
            parts.append(node.name)
            node = node.parent

        return "/" + "/".join(reversed(parts))

    def find_child(self, parent, identifier):
        for child in parent.children:
            if child.id == identifier or child.name.lower() == identifier.lower():
                return child
        return None

    def add(self, kind, element_type):
        if kind not in ("container", "leaf"):
            print("Type must be container or leaf.")
            return

        if kind == "leaf" and element_type == "container":
            print("Invalid leaf type.")
            return

        name = input("Element name: ")

        if not name.strip():
            print("Name cannot be empty.")
            return

        if self.find_child(self.current, name):
            print("Element with this name already exists.")
            return

        if kind == "container":
            element = self.factory.create_container(name, element_type)
        else:
            element = self.factory.create_leaf(name, element_type)

        element.parent = self.current
        self.current.children.append(element)

        print(f"Element created. ID: {element.id}")

    def print_tree(self, node, level=0, show_id=False):
        prefix = "  " * level
        identifier = f" [{node.id}]" if show_id else ""

        print(f"{prefix}{node.name} ({node.element_type}){identifier}")

        for child in node.children:
            self.print_tree(child, level + 1, show_id)

    def print_current(self, whole=False, show_id=False):
        if whole:
            self.print_tree(self.root, show_id=show_id)
            return

        self.print_tree(self.current, show_id=show_id)

    def remove(self, name=None):
        if name:
            element = self.find_child(self.current, name)

            if not element:
                print("Element not found.")
                return

            confirm = input(f"Delete '{element.name}'? (yes/no): ")

            if confirm.lower() != "yes":
                print("Cancelled.")
                return

            self.current.children.remove(element)
            print("Element deleted.")

        else:
            if self.current == self.root:
                print("Cannot delete root document.")
                return

            confirm = input(
                f"Delete current element '{self.current.name}'? (yes/no): "
            )

            if confirm.lower() != "yes":
                print("Cancelled.")
                return

            parent = self.current.parent
            parent.children.remove(self.current)
            self.current = parent
            print("Element deleted. Returned to parent.")

    def up(self):
        if self.current.parent:
            self.current = self.current.parent
            print(self.path())
        else:
            print("Already at root.")

    def cd(self, path=None, identifier=None):
        if identifier:
            result = self.find_recursive(self.root, identifier)

            if result and result.is_container:
                self.current = result
                print(self.path())
            else:
                print("Container not found.")
            return

        if not path:
            print("Usage: cd <path> or cd --id <id>")
            return

        if path == "/":
            self.current = self.root
            print(self.path())
            return

        node = self.root

        for part in path.strip("/").split("/"):
            if not part:
                continue

            child = self.find_child(node, part)

            if not child or not child.is_container:
                print(f"Path not found: {part}")
                return

            node = child

        self.current = node
        print(self.path())

    def find_recursive(self, node, identifier):
        if node.id == identifier:
            return node

        for child in node.children:
            result = self.find_recursive(child, identifier)

            if result:
                return result

        return None


# ============================================================
# COMMAND INTERFACE
# ============================================================

class Command:
    def __init__(self, name, handler, description):
        self.name = name
        self.handler = handler
        self.description = description


class CLI:
    def __init__(self):
        self.characters = CharactersSystem()
        self.text = TextSystem()
        self.mode = None
        self.commands = {}
        self.genshin_api = GenshinAPI()
        self.catalog_service = GenshinCatalogService(self.genshin_api)
        self.game = None
        self.parser = ArgsParser()
        self.renderer = ConsoleRenderer()
        self.storage = JSONCatalogStorage(
            Path(__file__).resolve().parent / "data" / "character_catalog.json"
        )

        self.register("help", self.help, "Show commands")
        self.register("exit", self.exit, "Exit application")

    def register(self, name, handler, description):
        self.commands[name] = Command(name, handler, description)

    def useStrategy(self, strategy):
        """???????? ??????? ? ????????? ?????????."""
        strategy.register(self)
        return strategy

    def display(self, value):
        """????? ????? ????????????????? ??????."""
        self.renderer.display(value)

    def execCommand(self, raw_string):
        """???????? ?? ??????? ???? ???????."""
        parsed = self.parser.parse(raw_string)

        if parsed is None:
            return None

        command = self.commands.get(parsed.command)

        if command is None:
            self.display("Unknown command. Type 'help'.")
            return None

        result = command.handler(parsed.arguments)

        persistent_commands = {
            "create", "add", "act", "api-create",
            "image", "undo", "restore"
        }

        if self.mode == "chars" and parsed.command in persistent_commands:
            try:
                self.storage.save(self.characters)
            except (OSError, TypeError, ValueError) as error:
                self.display(f"Warning: catalog was not saved: {error}")

        return result

    def register_mode_commands(self):
        if self.mode == "chars":
            self.useStrategy(InformationCommandStrategy())
            self.useStrategy(TransformativeCommandStrategy())
            self.useStrategy(InfrastructureCommandStrategy())
            self.useStrategy(GameCommandStrategy())

        elif self.mode == "text":
            self.useStrategy(TextInterfaceStrategy())

    def help(self, args):
        print("\nAvailable commands:")

        for command in self.commands.values():
            print(f"  {command.name:10} - {command.description}")

    def exit(self, args):
        print("Goodbye!")
        sys.exit(0)

    def create(self, args):
        if len(args) != 1:
            print("Usage: create <char|item|ability>")
            return

        self.characters.create(args[0])

    def add(self, args):
        options = self.parse_options(args)
        self.characters.add(options)

    def act(self, args):
        self.characters.act(args)

    def ls(self, args):
        if not args:
            print("Usage: ls <char|item|ability> [--id <id/name>]")
            return

        kind = args[0]
        options = self.parse_options(args[1:])

        self.characters.list_objects(kind, options.get("--id"))

    @staticmethod
    def _rarity_ranges(rarity):
        try:
            rarity = int(rarity)
        except (TypeError, ValueError):
            rarity = 4
        rarity = max(1, min(5, rarity))
        return {
            "hp": (700 + rarity * 60, 900 + rarity * 80),
            "attack": (25 + rarity * 5, 35 + rarity * 7),
            "ability": (20 + rarity * 5, 35 + rarity * 8),
        }

    def create_character_from_api(self, slug, api=None):
        api = api or self.genshin_api
        data = api.get_character(slug)
        rarity = data.get("rarity", 4)
        bounds = self._rarity_ranges(rarity)
        character = Character(
            data.get("name", slug.title()),
            random.randint(*bounds["hp"]),
            random.randint(*bounds["attack"]),
            rarity=rarity,
            element=data.get("vision") or data.get("element"),
            description=data.get("description", ""),
        )
        skills = data.get("skillTalents") or data.get("skills") or []
        for skill in skills:
            if not isinstance(skill, dict) or not skill.get("name"):
                continue
            ability = Ability(
                skill["name"],
                random.randint(*bounds["ability"]),
                skill.get("description", ""),
            )
            ability.owner = character
            character.abilities.append(ability)
        self.characters.characters.append(character)
        return character

    def api_view(self, args):
        if len(args) != 1:
            print("Usage: api-view <character-slug>")
            return
        try:
            view_model = self.catalog_service.get_view_model(args[0])
            self.display(view_model.to_dict())
        except (GenshinAPIError, ValueError) as error:
            self.display(f"Could not build ViewModel: {error}")

    def api_list(self, args):
        kind = args[0].lower() if args else "characters"
        try:
            if kind in ("char", "chars", "character", "characters"):
                identifiers = self.genshin_api.get_character_ids()
            elif kind in ("weapon", "weapons", "item", "items"):
                identifiers = self.genshin_api.get_weapon_ids()
            else:
                print("Usage: api-list [characters|weapons]")
                return
            for identifier in identifiers:
                print(identifier)
        except GenshinAPIError as error:
            print(f"Genshin API error: {error}")

    def api_create(self, args):
        if len(args) != 1:
            print("Usage: api-create <character-slug>")
            return
        try:
            character = self.create_character_from_api(args[0])
            print(f"Character created from API. ID: {character.id}")
            print(character)
        except (GenshinAPIError, ValueError) as error:
            print(f"Could not create character: {error}")

    def profile(self, args):
        if not args:
            print("Usage: profile <character-id-or-name>")
            return
        character = self.characters.find(self.characters.characters, args[0])
        if not character:
            print("Character not found.")
            return
        profile = self.text.build_character_presentation(character)
        self.text.print_tree(profile, show_id=True)

    def show_character(self, args):
        if len(args) != 1:
            print("Usage: show <character-id-or-name>")
            return

        character = self.characters.find(self.characters.characters, args[0])
        if not character:
            self.display("Character not found.")
            return

        self.display(character)

    def set_image(self, args):
        if len(args) != 2:
            print("Usage: image <character-id-or-name> <image-url>")
            return

        character = self.characters.find(self.characters.characters, args[0])
        if not character:
            self.display("Character not found.")
            return

        character.image_url = args[1]
        self.display(f"Image URL updated for {character.name}.")

    def battle_start(self, args):
        if len(args) < 2:
            print("Usage: battle-start <character> <character> [...]")
            return
        participants = []
        for identifier in args:
            character = self.characters.find(self.characters.characters, identifier)
            if character is None:
                print(f"Character not found: {identifier}")
                return
            participants.append(BattleCharacter.from_character(character))
        try:
            self.game = Game(participants)
            turn = self.game.start_round()
            print(f"Battle started. Round {turn.number}.")
            self.battle_order([])
        except (ValueError, RuntimeError) as error:
            print(f"Could not start battle: {error}")

    def battle_add_api(self, args):
        if len(args) != 1:
            print("Usage: battle-add <api-character-slug>")
            return
        if self.game is None:
            print("Start a battle first with battle-start.")
            return
        try:
            profile = self.catalog_service.get_profile(args[0])
            participant = BattleCharacter.from_profile(profile)
            self.game.add_character(participant)
            print(f"Added {participant.name} to battle.")
        except (GenshinAPIError, ValueError) as error:
            print(f"Could not add character: {error}")

    def battle_order(self, args):
        if self.game is None or self.game.active_turn is None:
            print("No active battle. Use battle-start.")
            return
        order = self.game.get_turn_order()
        print(f"Round {self.game.active_turn.number} order: " + " -> ".join(order))
        actor = self.game.current_actor()
        print(f"Current actor: {actor.name}" if actor else "Round complete. Use battle-next.")

    def battle_next(self, args):
        if self.game is None:
            print("No active battle.")
            return
        try:
            turn = self.game.start_round()
            print(f"Started round {turn.number}.")
            self.battle_order([])
        except RuntimeError as error:
            print(error)

    def battle_act(self, args):
        if len(args) not in (3, 4):
            print("Usage: battle-act <actor> <target> <attack|magic|heal> [power]")
            return
        if self.game is None:
            print("No active battle.")
            return
        try:
            amount = float(args[3]) if len(args) == 4 else None
            result = self.game.perform_action(args[0], args[1], args[2], amount)
            print(f"{result['actor']} -> {result['target']}: {result['action']} {result['amount']}; HP={result['hp_after']}")
            self.battle_order([])
        except (ValueError, RuntimeError) as error:
            print(f"Action rejected: {error}")

    def battle_history(self, args):
        print(self.game.format_history() if self.game else "No active battle.")

    def battle_save(self, args):
        if self.game is None:
            print("No active battle to save.")
            return
        if len(args) > 1:
            print("Usage: battle-save [path]")
            return
        path = args[0] if args else Path(__file__).resolve().parent / "data" / "game_save.json"
        try:
            print(f"Battle saved: {self.game.save(path)}")
        except (OSError, ValueError) as error:
            print(f"Could not save battle: {error}")

    def battle_load(self, args):
        if len(args) > 1:
            print("Usage: battle-load [path]")
            return
        path = args[0] if args else Path(__file__).resolve().parent / "data" / "game_save.json"
        try:
            self.game = Game.load(path)
            print("Battle loaded.")
            self.battle_order([])
        except (OSError, ValueError, TypeError, KeyError) as error:
            print(f"Could not load battle: {error}")

    def undo(self, args):
        if self.characters.undo_last_action():
            print("Last action undone.")
        else:
            print("No action to undo.")

    def save(self, args):
        self.characters.save_state()
        print("Game state saved.")

    def restore(self, args):
        if self.characters.restore_state():
            print("Game state restored.")
        else:
            print("No saved game state.")

    def save_data(self, args):
        try:
            self.storage.save(self.characters)
            self.display(f"Catalog saved: {self.storage.path}")
            return True
        except (OSError, TypeError, ValueError) as error:
            self.display(f"Could not save catalog: {error}")
            return False

    def load_data(self, args):
        try:
            loaded = self.storage.load(
                self.characters,
                (Character, Item, Ability)
            )
            if loaded:
                self.display("Catalog loaded successfully.")
            else:
                self.display("No saved catalog found.")
            return loaded
        except (OSError, ValueError, KeyError, TypeError) as error:
            self.display(f"Could not load catalog: {error}")
            return False

    def pwd(self, args):
        print(self.text.path())

    def print_text(self, args):
        whole = "--whole" in args
        show_id = "--id" in args

        self.text.print_current(whole, show_id)

    def add_text(self, args):
        if len(args) != 2:
            print("Usage: add <container|leaf> <type>")
            return

        self.text.add(args[0], args[1])

    def rm(self, args):
        self.text.remove(args[0] if args else None)

    def up(self, args):
        self.text.up()

    def cd(self, args):
        if "--id" in args:
            index = args.index("--id")

            if index + 1 < len(args):
                self.text.cd(identifier=args[index + 1])
                return

        if args:
            self.text.cd(path=args[0])
        else:
            print("Usage: cd <path> or cd --id <id>")

    @staticmethod
    def parse_options(args):
        options = {}

        i = 0

        while i < len(args):
            if args[i].startswith("--") and i + 1 < len(args):
                options[args[i]] = args[i + 1]
                i += 2
            else:
                i += 1

        return options

    def select_mode(self, args):
        if args:
            mode = args[0].replace("--", "").lower()

            if mode in ("text", "chars"):
                return mode

            print("Unknown mode.")
            return None

        print("Select application mode:")
        print("1. Characters")
        print("2. Text")

        choice = input("> ").strip()

        if choice == "1":
            return "chars"

        if choice == "2":
            return "text"

        print("Invalid choice.")
        return None

    def run(self):
        self.mode = self.select_mode(sys.argv[1:])

        if not self.mode:
            return

        if self.mode == "chars" and self.storage.path.exists():
            try:
                if self.storage.load(
                    self.characters,
                    (Character, Item, Ability)
                ):
                    print("Saved character catalog loaded.")
            except (OSError, ValueError, KeyError, TypeError) as error:
                print(f"Could not load saved catalog: {error}")

        self.register_mode_commands()

        print(f"\nStarted {self.mode.upper()} mode.")
        print("Type 'help' to see available commands.")
        print("Type 'exit' to quit.\n")

        while True:
            try:
                command_line = input("> ").strip()

                if not command_line:
                    continue

                self.execCommand(command_line)

            except ValueError as error:
                print(f"Input error: {error}")

            except KeyboardInterrupt:
                print("\nUse 'exit' to quit.")

            except Exception as error:
                print(f"Error: {error}")


# ============================================================
# APPLICATION ENTRY POINT
# ============================================================

if __name__ == "__main__":
    app = CLI()
    app.run()
