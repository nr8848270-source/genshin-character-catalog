from main import (
    Character,
    Ability,
    CharactersSystem,
    AttackStrategy,
    HealStrategy,
    AbilityStrategy,
    GameActionCommand,
    GameStateMemento,
)


def create_system():
    system = CharactersSystem()
    actor = Character("Hero", 100, 25)
    target = Character("Enemy", 100, 10)
    system.characters.extend([actor, target])
    return system, actor, target


def test_attack_strategy():
    system, actor, target = create_system()
    strategy = AttackStrategy()
    hp, message = strategy.calculate(actor, target)
    assert hp == 75
    assert "attacked" in message


def test_heal_strategy():
    system, actor, target = create_system()
    strategy = HealStrategy()
    hp, message = strategy.calculate(actor, target)
    assert hp == 120
    assert "healed" in message


def test_ability_strategy():
    system, actor, target = create_system()
    ability = Ability("Fireball", 40, "Fire attack")
    strategy = AbilityStrategy()
    hp, message = strategy.calculate(actor, target, ability)
    assert hp == 60
    assert "Fireball" in message


def test_observer_receives_event():
    system, actor, target = create_system()
    events = []
    system.subscribe(events.append)

    command = GameActionCommand(actor, target, AttackStrategy())
    command.execute(system.notify_observers)

    assert len(events) == 1
    assert events[0]["type"] == "hp_changed"
    assert events[0]["old_hp"] == 100
    assert events[0]["new_hp"] == 75


def test_observer_unsubscribe():
    system, actor, target = create_system()
    events = []
    system.subscribe(events.append)
    system.unsubscribe(events.append)

    system.notify_observers({"type": "test"})
    assert events == []


def test_memento_save_and_restore():
    system, actor, target = create_system()
    system.save_state()

    target.hp = 15
    assert system.restore_state() is True
    assert target.hp == 100


def test_command_undo():
    system, actor, target = create_system()
    command = GameActionCommand(actor, target, AttackStrategy())

    command.execute()
    assert target.hp == 75

    assert command.undo() is True
    assert target.hp == 100


def test_system_undo_last_action():
    system, actor, target = create_system()
    command = GameActionCommand(actor, target, AttackStrategy())
    command.execute(system.notify_observers)
    system.command_history.append(command)

    assert system.undo_last_action() is True
    assert target.hp == 100
