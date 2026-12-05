import pytest

from main import (
    Character,
    Item,
    Ability,
    TextElement,
    CharactersSystem,
    TextSystem,
    Command,
    CLI,
)


# ============================================================
# FIXTURES
# ============================================================

@pytest.fixture
def characters_system():
    return CharactersSystem()


@pytest.fixture
def text_system():
    return TextSystem()


@pytest.fixture
def sample_characters():
    first = Character("Aragorn", 100, 25)
    second = Character("Goblin", 40, 8)
    return first, second


# ============================================================
# MODEL TESTS
# ============================================================

def test_character_initialization():
    character = Character("Aragorn", "100", "25")

    assert character.name == "Aragorn"
    assert character.hp == 100
    assert character.attack == 25
    assert character.items == []
    assert character.abilities == []
    assert isinstance(character.id, str)
    assert len(character.id) == 8


def test_character_string_representation():
    character = Character("Aragorn", 100, 25)

    assert "Character: Aragorn" in str(character)
    assert "HP: 100" in str(character)
    assert "Attack: 25" in str(character)


def test_item_initialization():
    item = Item("Sword", "A steel sword")

    assert item.name == "Sword"
    assert item.description == "A steel sword"
    assert item.owner is None
    assert len(item.id) == 8


def test_item_string_representation():
    item = Item("Sword", "A steel sword")

    assert "Item: Sword" in str(item)
    assert "Description: A steel sword" in str(item)
    assert "Owner: None" in str(item)


def test_ability_initialization():
    ability = Ability("Fireball", "30", "Fire attack")

    assert ability.name == "Fireball"
    assert ability.power == 30
    assert ability.description == "Fire attack"
    assert ability.owner is None
    assert len(ability.id) == 8


def test_ability_string_representation():
    ability = Ability("Fireball", 30, "Fire attack")

    assert "Ability: Fireball" in str(ability)
    assert "Power: 30" in str(ability)
    assert "Owner: None" in str(ability)


def test_text_element_initialization():
    element = TextElement("Chapter", "folder", True)

    assert element.name == "Chapter"
    assert element.element_type == "folder"
    assert element.is_container is True
    assert element.parent is None
    assert element.children == []
    assert len(element.id) == 8


def test_text_element_string_representation():
    element = TextElement("Chapter", "folder", True)

    assert str(element) == f"Chapter (folder) [{element.id}]"


# ============================================================
# CHARACTERS SYSTEM TESTS
# ============================================================

def test_characters_system_starts_empty(characters_system):
    assert characters_system.characters == []
    assert characters_system.items == []
    assert characters_system.abilities == []


def test_find_by_id(characters_system, sample_characters):
    first, second = sample_characters
    characters_system.characters.extend([first, second])

    assert characters_system.find(characters_system.characters, first.id) is first


def test_find_by_name_case_insensitive(characters_system, sample_characters):
    first, second = sample_characters
    characters_system.characters.extend([first, second])

    assert characters_system.find(characters_system.characters, "aRaGoRn") is first


def test_find_returns_none_when_missing(characters_system):
    assert characters_system.find([], "missing") is None


@pytest.mark.parametrize(
    ("kind", "answers", "collection_name", "expected_name"),
    [
        ("char", ["Aragorn", "100", "25"], "characters", "Aragorn"),
        ("item", ["Sword", "Steel sword"], "items", "Sword"),
        ("ability", ["Fireball", "30", "Fire attack"], "abilities", "Fireball"),
    ],
)
def test_create_valid_object(
    characters_system, monkeypatch, capsys,
    kind, answers, collection_name, expected_name
):
    answers_iter = iter(answers)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers_iter))

    characters_system.create(kind)

    collection = getattr(characters_system, collection_name)
    assert len(collection) == 1
    assert collection[0].name == expected_name
    assert "Created successfully" in capsys.readouterr().out


def test_create_unknown_kind(characters_system, capsys):
    characters_system.create("unknown")

    assert "Unknown object type." in capsys.readouterr().out
    assert characters_system.characters == []
    assert characters_system.items == []
    assert characters_system.abilities == []


def test_add_item_to_character(characters_system, capsys):
    character = Character("Aragorn", 100, 25)
    item = Item("Sword", "Steel sword")
    characters_system.characters.append(character)
    characters_system.items.append(item)

    characters_system.add({"--char_id": character.id, "--id": item.id})

    assert item.owner is character
    assert item in character.items
    assert "Item added." in capsys.readouterr().out


def test_add_ability_to_character(characters_system, capsys):
    character = Character("Aragorn", 100, 25)
    ability = Ability("Fireball", 30, "Fire attack")
    characters_system.characters.append(character)
    characters_system.abilities.append(ability)

    characters_system.add({"--char_id": character.id, "--id": ability.id})

    assert ability.owner is character
    assert ability in character.abilities
    assert "Ability added." in capsys.readouterr().out


def test_add_requires_both_ids(characters_system, capsys):
    characters_system.add({"--char_id": "123"})

    assert "Usage:" in capsys.readouterr().out


def test_add_reports_missing_character(characters_system, capsys):
    item = Item("Sword", "Steel sword")
    characters_system.items.append(item)

    characters_system.add({"--char_id": "missing", "--id": item.id})

    assert "Character not found." in capsys.readouterr().out
    assert item.owner is None


def test_add_prevents_item_from_belonging_to_two_characters(characters_system, capsys):
    first = Character("First", 100, 10)
    second = Character("Second", 100, 10)
    item = Item("Sword", "Steel sword")
    characters_system.characters.extend([first, second])
    characters_system.items.append(item)

    characters_system.add({"--char_id": first.id, "--id": item.id})
    capsys.readouterr()
    characters_system.add({"--char_id": second.id, "--id": item.id})

    assert item.owner is first
    assert item in first.items
    assert item not in second.items
    assert "already belongs" in capsys.readouterr().out


def test_add_reports_missing_item_or_ability(characters_system, capsys):
    character = Character("Aragorn", 100, 25)
    characters_system.characters.append(character)

    characters_system.add({"--char_id": character.id, "--id": "missing"})

    assert "Item or ability not found." in capsys.readouterr().out


def test_list_objects_unknown_category(characters_system, capsys):
    characters_system.list_objects("unknown")

    assert "Unknown category." in capsys.readouterr().out


def test_list_objects_empty_collection(characters_system, capsys):
    characters_system.list_objects("char")

    assert "No objects found." in capsys.readouterr().out


def test_list_objects_by_identifier(characters_system, capsys):
    character = Character("Aragorn", 100, 25)
    characters_system.characters.append(character)

    characters_system.list_objects("char", "aragorn")

    output = capsys.readouterr().out
    assert "Character: Aragorn" in output


def test_list_objects_reports_missing_identifier(characters_system, capsys):
    characters_system.list_objects("char", "missing")

    assert "Object not found." in capsys.readouterr().out


def test_list_objects_prints_character_summary(characters_system, capsys):
    character = Character("Aragorn", 100, 25)
    characters_system.characters.append(character)

    characters_system.list_objects("char")

    output = capsys.readouterr().out
    assert character.id in output
    assert "Aragorn" in output
    assert "HP: 100" in output


def test_act_attack_reduces_target_hp(characters_system, capsys):
    attacker = Character("Hero", 100, 30)
    target = Character("Enemy", 50, 5)
    characters_system.characters.extend([attacker, target])

    characters_system.act(["attack", attacker.id, target.id])

    assert target.hp == 20
    assert "Target HP: 20" in capsys.readouterr().out


def test_act_attack_does_not_make_hp_negative(characters_system):
    attacker = Character("Hero", 100, 100)
    target = Character("Enemy", 20, 5)
    characters_system.characters.extend([attacker, target])

    characters_system.act(["attack", attacker.id, target.id])

    assert target.hp == 0


def test_act_heal_adds_twenty_hp(characters_system, capsys):
    healer = Character("Healer", 100, 10)
    target = Character("Ally", 30, 5)
    characters_system.characters.extend([healer, target])

    characters_system.act(["heal", healer.id, target.id])

    assert target.hp == 50
    assert "HP: 50" in capsys.readouterr().out


def test_act_with_ability_reduces_target_hp(characters_system, capsys):
    actor = Character("Mage", 100, 5)
    target = Character("Enemy", 50, 5)
    ability = Ability("Fireball", 35, "Fire attack")
    ability.owner = actor
    actor.abilities.append(ability)
    characters_system.characters.extend([actor, target])

    characters_system.act(
        ["ability", actor.id, target.id, "--id", ability.id]
    )

    assert target.hp == 15
    assert "used Fireball" in capsys.readouterr().out


def test_act_requires_three_arguments(characters_system, capsys):
    characters_system.act(["attack", "only-one"])

    assert "Usage:" in capsys.readouterr().out


def test_act_reports_missing_actor_or_target(characters_system, capsys):
    characters_system.act(["attack", "missing-actor", "missing-target"])

    assert "Actor or target not found." in capsys.readouterr().out


def test_act_ability_requires_id(characters_system, capsys):
    actor = Character("Mage", 100, 5)
    target = Character("Enemy", 50, 5)
    characters_system.characters.extend([actor, target])

    characters_system.act(["ability", actor.id, target.id])

    assert "Specify ability" in capsys.readouterr().out


def test_act_ability_rejects_unowned_ability(characters_system, capsys):
    actor = Character("Mage", 100, 5)
    target = Character("Enemy", 50, 5)
    characters_system.characters.extend([actor, target])

    characters_system.act(["ability", actor.id, target.id, "--id", "missing"])

    assert "does not have this ability" in capsys.readouterr().out


def test_act_unknown_action(characters_system, capsys):
    actor = Character("Hero", 100, 10)
    target = Character("Enemy", 50, 5)
    characters_system.characters.extend([actor, target])

    characters_system.act(["dance", actor.id, target.id])

    assert "Unknown action." in capsys.readouterr().out


# ============================================================
# TEXT SYSTEM TESTS
# ============================================================

def test_text_system_starts_at_root(text_system):
    assert text_system.current is text_system.root
    assert text_system.root.name == "Document"
    assert text_system.path() == "/"


def test_text_system_path_for_nested_elements(text_system):
    folder = TextElement("Chapter", "folder", True)
    subsection = TextElement("Section", "folder", True)
    folder.parent = text_system.root
    subsection.parent = folder
    text_system.root.children.append(folder)
    folder.children.append(subsection)
    text_system.current = subsection

    assert text_system.path() == "/Chapter/Section"


def test_find_child_by_name_case_insensitive(text_system):
    child = TextElement("Chapter", "folder", True)
    child.parent = text_system.root
    text_system.root.children.append(child)

    assert text_system.find_child(text_system.root, "chapter") is child


def test_find_child_returns_none(text_system):
    assert text_system.find_child(text_system.root, "missing") is None


def test_add_container(text_system, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda prompt="": "Chapter")

    text_system.add("container", "folder")

    assert len(text_system.root.children) == 1
    child = text_system.root.children[0]
    assert child.name == "Chapter"
    assert child.is_container is True
    assert child.parent is text_system.root
    assert "Element created." in capsys.readouterr().out


def test_add_leaf(text_system, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt="": "Introduction")

    text_system.add("leaf", "text")

    child = text_system.root.children[0]
    assert child.name == "Introduction"
    assert child.is_container is False


def test_add_rejects_unknown_kind(text_system, capsys):
    text_system.add("unknown", "text")

    assert "Type must be container or leaf." in capsys.readouterr().out
    assert text_system.root.children == []


def test_add_rejects_container_as_leaf_type(text_system, capsys):
    text_system.add("leaf", "container")

    assert "Invalid leaf type." in capsys.readouterr().out
    assert text_system.root.children == []


def test_add_rejects_empty_name(text_system, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda prompt="": "   ")

    text_system.add("container", "folder")

    assert "Name cannot be empty." in capsys.readouterr().out
    assert text_system.root.children == []


def test_add_rejects_duplicate_name(text_system, monkeypatch, capsys):
    existing = TextElement("Chapter", "folder", True)
    existing.parent = text_system.root
    text_system.root.children.append(existing)
    monkeypatch.setattr("builtins.input", lambda prompt="": "Chapter")

    text_system.add("container", "folder")

    assert len(text_system.root.children) == 1
    assert "already exists." in capsys.readouterr().out


def test_print_tree_shows_nested_structure(text_system, capsys):
    folder = TextElement("Chapter", "folder", True)
    leaf = TextElement("Introduction", "text", False)
    folder.children.append(leaf)
    leaf.parent = folder
    text_system.root.children.append(folder)
    folder.parent = text_system.root

    text_system.print_tree(text_system.root)

    output = capsys.readouterr().out
    assert "Document (document)" in output
    assert "  Chapter (folder)" in output
    assert "    Introduction (text)" in output


def test_print_tree_can_show_ids(text_system, capsys):
    child = TextElement("Chapter", "folder", True)
    text_system.root.children.append(child)

    text_system.print_tree(text_system.root, show_id=True)

    assert f"[{text_system.root.id}]" in capsys.readouterr().out


def test_print_current_prints_only_current_node(text_system, capsys):
    folder = TextElement("Chapter", "folder", True)
    text_system.root.children.append(folder)
    text_system.current = folder

    text_system.print_current()

    output = capsys.readouterr().out
    assert "Chapter (folder)" in output
    assert "Document (document)" not in output


def test_print_current_whole_document(text_system, capsys):
    folder = TextElement("Chapter", "folder", True)
    text_system.root.children.append(folder)

    text_system.print_current(whole=True)

    output = capsys.readouterr().out
    assert "Document (document)" in output
    assert "Chapter (folder)" in output


def test_remove_named_element(text_system, monkeypatch, capsys):
    child = TextElement("Chapter", "folder", True)
    text_system.root.children.append(child)
    monkeypatch.setattr("builtins.input", lambda prompt="": "yes")

    text_system.remove("Chapter")

    assert child not in text_system.root.children
    assert "Element deleted." in capsys.readouterr().out


def test_remove_named_element_cancelled(text_system, monkeypatch, capsys):
    child = TextElement("Chapter", "folder", True)
    text_system.root.children.append(child)
    monkeypatch.setattr("builtins.input", lambda prompt="": "no")

    text_system.remove("Chapter")

    assert child in text_system.root.children
    assert "Cancelled." in capsys.readouterr().out


def test_remove_missing_named_element(text_system, capsys):
    text_system.remove("missing")

    assert "Element not found." in capsys.readouterr().out


def test_remove_root_is_not_allowed(text_system, capsys):
    text_system.remove()

    assert text_system.current is text_system.root
    assert "Cannot delete root document." in capsys.readouterr().out


def test_remove_current_element_returns_to_parent(text_system, monkeypatch, capsys):
    folder = TextElement("Chapter", "folder", True)
    folder.parent = text_system.root
    text_system.root.children.append(folder)
    text_system.current = folder
    monkeypatch.setattr("builtins.input", lambda prompt="": "yes")

    text_system.remove()

    assert text_system.current is text_system.root
    assert folder not in text_system.root.children
    assert "Returned to parent." in capsys.readouterr().out


def test_up_moves_to_parent(text_system, capsys):
    folder = TextElement("Chapter", "folder", True)
    folder.parent = text_system.root
    text_system.root.children.append(folder)
    text_system.current = folder

    text_system.up()

    assert text_system.current is text_system.root
    assert "/" in capsys.readouterr().out


def test_up_at_root_does_not_change_current(text_system, capsys):
    text_system.up()

    assert text_system.current is text_system.root
    assert "Already at root." in capsys.readouterr().out


def test_cd_to_root(text_system):
    folder = TextElement("Chapter", "folder", True)
    folder.parent = text_system.root
    text_system.root.children.append(folder)
    text_system.current = folder

    text_system.cd("/")

    assert text_system.current is text_system.root


def test_cd_to_nested_container_by_path(text_system):
    folder = TextElement("Chapter", "folder", True)
    subsection = TextElement("Section", "folder", True)
    folder.parent = text_system.root
    subsection.parent = folder
    text_system.root.children.append(folder)
    folder.children.append(subsection)

    text_system.cd("/Chapter/Section")

    assert text_system.current is subsection
    assert text_system.path() == "/Chapter/Section"


def test_cd_rejects_leaf_in_path(text_system, capsys):
    leaf = TextElement("Intro", "text", False)
    leaf.parent = text_system.root
    text_system.root.children.append(leaf)

    text_system.cd("/Intro")

    assert text_system.current is text_system.root
    assert "Path not found: Intro" in capsys.readouterr().out


def test_cd_by_id(text_system, capsys):
    folder = TextElement("Chapter", "folder", True)
    folder.parent = text_system.root
    text_system.root.children.append(folder)

    text_system.cd(identifier=folder.id)

    assert text_system.current is folder
    assert "/Chapter" in capsys.readouterr().out


def test_cd_by_id_rejects_leaf(text_system, capsys):
    leaf = TextElement("Intro", "text", False)
    leaf.parent = text_system.root
    text_system.root.children.append(leaf)

    text_system.cd(identifier=leaf.id)

    assert text_system.current is text_system.root
    assert "Container not found." in capsys.readouterr().out


def test_cd_without_arguments(text_system, capsys):
    text_system.cd()

    assert "Usage:" in capsys.readouterr().out


def test_find_recursive_finds_nested_element(text_system):
    folder = TextElement("Chapter", "folder", True)
    leaf = TextElement("Intro", "text", False)
    folder.children.append(leaf)
    text_system.root.children.append(folder)

    assert text_system.find_recursive(text_system.root, leaf.id) is leaf


def test_find_recursive_returns_none(text_system):
    assert text_system.find_recursive(text_system.root, "missing") is None


# ============================================================
# COMMAND AND CLI TESTS
# ============================================================

def test_command_stores_values():
    handler = lambda args: None
    command = Command("help", handler, "Show commands")

    assert command.name == "help"
    assert command.handler is handler
    assert command.description == "Show commands"


def test_cli_initialization():
    cli = CLI()

    assert isinstance(cli.characters, CharactersSystem)
    assert isinstance(cli.text, TextSystem)
    assert cli.mode is None
    assert "help" in cli.commands
    assert "exit" in cli.commands


def test_cli_register_adds_command():
    cli = CLI()
    handler = lambda args: None

    cli.register("test", handler, "Test command")

    assert "test" in cli.commands
    assert cli.commands["test"].handler is handler
    assert cli.commands["test"].description == "Test command"


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        (["--char_id", "abc", "--id", "xyz"], {"--char_id": "abc", "--id": "xyz"}),
        (["--id", "123"], {"--id": "123"}),
        (["plain", "--id", "123"], {"--id": "123"}),
        ([], {}),
        (["--flag"], {}),
    ],
)
def test_parse_options(args, expected):
    assert CLI.parse_options(args) == expected


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        (["chars"], "chars"),
        (["--CHARS"], "chars"),
        (["text"], "text"),
        (["--TEXT"], "text"),
        (["unknown"], None),
    ],
)
def test_select_mode_from_arguments(args, expected, capsys):
    cli = CLI()

    assert cli.select_mode(args) == expected

    if expected is None:
        assert "Unknown mode." in capsys.readouterr().out


@pytest.mark.parametrize(
    ("choice", "expected"),
    [
        ("1", "chars"),
        ("2", "text"),
        ("3", None),
    ],
)
def test_select_mode_from_input(monkeypatch, capsys, choice, expected):
    cli = CLI()
    monkeypatch.setattr("builtins.input", lambda prompt="": choice)

    assert cli.select_mode([]) == expected

    if expected is None:
        assert "Invalid choice." in capsys.readouterr().out


def test_register_mode_commands_for_chars():
    cli = CLI()
    cli.mode = "chars"

    cli.register_mode_commands()

    for name in ("create", "add", "act", "ls"):
        assert name in cli.commands


def test_register_mode_commands_for_text():
    cli = CLI()
    cli.mode = "text"

    cli.register_mode_commands()

    for name in ("pwd", "print", "add", "rm", "up", "cd"):
        assert name in cli.commands


def test_cli_help_prints_registered_commands(capsys):
    cli = CLI()

    cli.help([])

    output = capsys.readouterr().out
    assert "Available commands:" in output
    assert "help" in output
    assert "exit" in output


def test_cli_create_rejects_wrong_number_of_arguments(capsys):
    cli = CLI()

    cli.create([])

    assert "Usage:" in capsys.readouterr().out


def test_cli_create_delegates_to_characters_system(monkeypatch):
    cli = CLI()
    called = []
    monkeypatch.setattr(cli.characters, "create", lambda kind: called.append(kind))

    cli.create(["char"])

    assert called == ["char"]


def test_cli_add_delegates_to_characters_system(monkeypatch):
    cli = CLI()
    called = []
    monkeypatch.setattr(cli.characters, "add", lambda options: called.append(options))

    cli.add(["--char_id", "c1", "--id", "i1"])

    assert called == [{"--char_id": "c1", "--id": "i1"}]


def test_cli_act_delegates_to_characters_system(monkeypatch):
    cli = CLI()
    called = []
    monkeypatch.setattr(cli.characters, "act", lambda args: called.append(args))

    cli.act(["attack", "a", "b"])

    assert called == [["attack", "a", "b"]]


def test_cli_ls_delegates_to_characters_system(monkeypatch):
    cli = CLI()
    called = []
    monkeypatch.setattr(
        cli.characters,
        "list_objects",
        lambda kind, identifier=None: called.append((kind, identifier)),
    )

    cli.ls(["char", "--id", "c1"])

    assert called == [("char", "c1")]


def test_cli_pwd_prints_current_path(capsys):
    cli = CLI()

    cli.pwd([])

    assert "/" in capsys.readouterr().out


def test_cli_print_text_passes_flags(monkeypatch):
    cli = CLI()
    called = []
    monkeypatch.setattr(
        cli.text, "print_current",
        lambda whole=False, show_id=False: called.append((whole, show_id)),
    )

    cli.print_text(["--whole", "--id"])

    assert called == [(True, True)]


def test_cli_add_text_rejects_wrong_number_of_arguments(capsys):
    cli = CLI()

    cli.add_text(["container"])

    assert "Usage:" in capsys.readouterr().out


def test_cli_add_text_delegates_to_text_system(monkeypatch):
    cli = CLI()
    called = []
    monkeypatch.setattr(
        cli.text, "add",
        lambda kind, element_type: called.append((kind, element_type)),
    )

    cli.add_text(["container", "folder"])

    assert called == [("container", "folder")]


def test_cli_rm_delegates_to_text_system(monkeypatch):
    cli = CLI()
    called = []
    monkeypatch.setattr(cli.text, "remove", lambda name=None: called.append(name))

    cli.rm(["Chapter"])

    assert called == ["Chapter"]


def test_cli_up_delegates_to_text_system(monkeypatch):
    cli = CLI()
    called = []
    monkeypatch.setattr(cli.text, "up", lambda: called.append(True))

    cli.up([])

    assert called == [True]


def test_cli_cd_by_id_delegates_to_text_system(monkeypatch):
    cli = CLI()
    called = []
    monkeypatch.setattr(
        cli.text, "cd",
        lambda path=None, identifier=None: called.append((path, identifier)),
    )

    cli.cd(["--id", "abc"])

    assert called == [(None, "abc")]


def test_cli_cd_by_path_delegates_to_text_system(monkeypatch):
    cli = CLI()
    called = []
    monkeypatch.setattr(
        cli.text, "cd",
        lambda path=None, identifier=None: called.append((path, identifier)),
    )

    cli.cd(["/Chapter"])

    assert called == [("/Chapter", None)]


def test_cli_cd_without_arguments_prints_usage(capsys):
    cli = CLI()

    cli.cd([])

    assert "Usage:" in capsys.readouterr().out
