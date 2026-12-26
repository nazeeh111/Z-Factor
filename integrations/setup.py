#!/usr/bin/env python3
"""Register a trusted Z Factor checkout and save defaults for one project."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import shlex
from pathlib import Path
import stat
import sys
from tempfile import NamedTemporaryFile

ENGINE = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ENGINE))

from integrations import involvement, knowledge, legacy, stack_tools, vault

SKILL = Path(".agents", "skills", "z-factor")
HOST_SKILLS = {"codex": SKILL, "opencode": SKILL, "claude-code": Path(".claude", "skills", "z-factor")}
PREFERENCES = Path(".z-factor", "preferences.json")
STACK_OFFER = Path(".z-factor", "stack-tools.json")
OLD_SKILLS = ("x-factor", "project-z")
PROFILES = (PREFERENCES, *(Path("." + name, "preferences.json") for name in OLD_SKILLS))
MODES = {"involvement": involvement.MODES}
QUESTIONS = {
    "involvement": ("How involved would you like to be in the research?",
                    ("Let Z Factor run independently", "Send me updates", "Ask me when you need me to choose")),
}

ROUND_LIMITS = {"efficient": 2, "balanced": 4, "maximum": 12}
ADVANCED_MODES = {
    "effort": ("efficient", "balanced", "maximum", "custom"),
    "follow_up": ("focused", "related", "dynamic"),
    "knowledge": knowledge.MODES,
}
ADVANCED_QUESTIONS = {
    "effort": ("How much effort should a new investigation use?",
               tuple(f"{mode.title()} ({limit} rounds)" for mode, limit in ROUND_LIMITS.items()) + ("Custom round limit",)),
    "follow_up": ("If the question remains unresolved, what should Z Factor pursue?",
                  ("Stay focused on the original question", "Investigate related questions", "Choose based on the evidence")),
    "knowledge": ("Which past research may a new investigation use?",
                  ("Only this investigation", "Other investigations in this project", "This project and specific projects I authorize")),
}
ADVANCED_DEFAULTS = {"effort": "balanced", "follow_up": "dynamic", "knowledge": "project"}
PROFILE_LIMIT = 8192


def local_directory(path, *, create=False):
    try:
        info = path.lstat()
    except FileNotFoundError:
        if create:
            path.mkdir(mode=0o700 if path.name in {".z-factor", ".x-factor", ".project-z"} else 0o755)
        return
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError(f"{path} must be a local directory.")


def settings_path(project, record):
    """Keep one profile and its related settings in place across the rename."""
    project = Path(project)
    found = []
    for profile in PROFILES:
        path = project / profile
        local_directory(path.parent)
        if os.path.lexists(path):
            found.append(path)
    if len(found) > 1:
        paths = ", ".join(map(str, found))
        raise ValueError(f"Multiple project profiles found at {paths}. Review them before continuing.")
    return found[0].with_name(record.name) if found else project / record


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Preferences contain a repeated key.")
    return result


def validate_advanced(choices):
    for name, modes in ADVANCED_MODES.items():
        if name in choices and choices[name] not in modes:
            raise ValueError(f"Invalid {name} choice.")
    if choices.get("effort") == "custom":
        if type(choices.get("max_rounds")) is not int or choices["max_rounds"] < 1:
            raise ValueError("Custom effort requires a positive --max-rounds value.")
    elif "max_rounds" in choices:
        raise ValueError("--max-rounds requires custom effort.")
    if choices.get("knowledge") == "authorized":
        roots = choices.get("knowledge_projects")
        if isinstance(roots, list) and len(roots) > knowledge.MAX_PROJECTS:
            raise ValueError(f"Choose at most {knowledge.MAX_PROJECTS} knowledge projects.")
        if (not isinstance(roots, list) or not roots
                or any(not isinstance(root, str) or not Path(root).is_absolute()
                       or ".." in Path(root).parts or "\0" in root for root in roots)
                or len(set(roots)) != len(roots)):
            raise ValueError("Authorized knowledge requires at least one explicit --knowledge-project directory.")
    elif "knowledge_projects" in choices:
        raise ValueError("--knowledge-project requires authorized knowledge.")


def project_preferences(project: Path | str) -> dict:
    """Read the saved choices for new runs. An absent file yields no choices."""
    path = settings_path(project, PREFERENCES)
    local_directory(path.parent)
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return {}
    with os.fdopen(fd, "rb") as source:
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
            raise ValueError(f"{path} must be a local regular file.")
        body = source.read(PROFILE_LIMIT + 1)
    try:
        if len(body) > PROFILE_LIMIT:
            raise ValueError("Preferences exceed 8 KiB.")
        saved = json.loads(body, object_pairs_hook=unique_object)
    except ValueError as error:
        raise ValueError(f"Invalid preferences in {path}. Inspect the existing file.") from error
    required = {"version", *MODES}
    if (not isinstance(saved, dict) or not required <= saved.keys() or type(saved["version"]) is not int
            or any(saved[name] not in values for name, values in MODES.items())):
        raise ValueError(f"Unsupported preferences in {path}. Inspect the existing file.")
    version = saved.pop("version")
    if version != 3:
        saved = legacy.profile(saved, version, path)
    extra = saved.keys() - MODES.keys()
    if (version == 1 and extra) or extra - {*ADVANCED_MODES, "max_rounds", "knowledge_projects"}:
        raise ValueError(f"Unsupported preferences in {path}. Inspect the existing file.")
    try:
        validate_advanced(saved)
    except ValueError as error:
        raise ValueError(f"Invalid preferences in {path}. {error}") from error
    return saved


def preference_root(workdir):
    """Find the nearest existing profile, registered skill, or Git worktree."""
    start = Path(workdir).resolve()
    for directory in (start, *start.parents):
        if directory == Path.home() or directory == directory.parent:
            if directory == start and any((directory / p).is_file() for p in PROFILES):
                return directory
            break
        if (any(os.path.lexists(directory / p) for p in PROFILES)
                or (directory / ".git").exists()
                or (directory / SKILL).exists() or (directory / ".claude/skills/z-factor").exists()):
            return directory
    return None


def run_preferences(workdir, *, involvement=None, interactive=False):
    """Apply run overrides and initialize project defaults on a first interactive launch."""
    explicit = {"involvement": involvement}
    project = preference_root(workdir)
    try:
        saved = project_preferences(project) if project is not None else {}
    except ValueError:
        if all(explicit.values()):
            # The legacy override can bypass a damaged profile without expanding its knowledge scope.
            return {**explicit, "knowledge": "isolated"}
        raise
    if interactive and not saved and not any(explicit.values()):
        project = project or Path(workdir).resolve()
        if project != Path.home() and project != project.parent:
            return setup_project(project, interactive=True, skills_dir=None)
    return {**saved, **{name: value for name, value in explicit.items() if value is not None}}


def ask(name, default=None):
    if name in QUESTIONS:
        question, labels = QUESTIONS[name]
        choices = MODES[name]
    else:
        question, labels = ADVANCED_QUESTIONS[name]
        choices = ADVANCED_MODES[name]
    default = default or choices[0]
    print(question, file=sys.stderr)
    for number, label in enumerate(labels, 1):
        print(f"  {number}. {label}", file=sys.stderr)
    answers = {str(index): mode for index, mode in enumerate(choices, 1)}
    answers.update((label.casefold(), mode) for label, mode in zip(labels, choices))
    if name == "involvement":
        answers.update({"ask me about consequential choices": "consult",
                        "consult me on consequential decisions": "consult"})
    while True:
        print(f"Choose 1–{len(choices)} or type a choice [{default}]: ", end="", file=sys.stderr, flush=True)
        answer = input().strip().casefold()
        value = answers.get(answer, answer or default)
        if value in choices:
            return value
        print("Choose a listed number or mode.", file=sys.stderr)


def skill_directories(project, destination, *, create=False):
    directory = project
    for part in destination.parent.relative_to(project).parts:
        directory = directory / part
        local_directory(directory, create=create)


def skill_registered(project, destination, source):
    skill_directories(project, destination)
    try:
        destination.lstat()
    except FileNotFoundError:
        return False
    try:
        if destination.resolve(strict=True) == source:
            return True
    except (OSError, RuntimeError):
        pass
    raise ValueError(f"A different entry already occupies {destination}.")


def retire_registration(destination, source, name):
    """Drop only the former checkout link, including after a filesystem copy."""
    link = destination.with_name(name)
    old = source.with_name(name)
    if not link.is_symlink() or link.readlink() not in (old, Path(os.path.relpath(old, link.parent))):
        return
    # Filesystem copies can leave an empty directory where Git removed the skill.
    if not old.is_symlink() and (not old.exists() or old.is_dir() and not any(old.iterdir())):
        link.unlink()


def install(project, source, destination, registered, current, chosen):
    settings = settings_path(project, PREFERENCES)
    local_directory(settings.parent, create=True)
    temporary = None
    link = None
    try:
        if current != chosen:
            with NamedTemporaryFile(dir=settings.parent, prefix=".preferences-", mode="w",
                                    encoding="utf-8", delete=False) as out:
                temporary = Path(out.name)
                body = json.dumps(dict(version=3, **chosen), indent=2) + "\n"
                if len(body.encode()) > PROFILE_LIMIT:
                    raise ValueError("Preferences exceed 8 KiB.")
                out.write(body)
                out.flush()
                os.fsync(out.fileno())
        if not registered:
            skill_directories(project, destination, create=True)
            target = os.path.relpath(source, destination.parent) if source.is_relative_to(project) else source
            destination.symlink_to(target, target_is_directory=True)
            link = destination
        if temporary is not None:
            if project_preferences(project) != current:
                raise ValueError("Project preferences changed during setup. Run setup again to review them.")
            if current:
                temporary.replace(settings)
            else:
                os.link(temporary, settings)
    except (OSError, ValueError, KeyboardInterrupt):
        if link is not None:
            link.unlink()
        raise
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def choose_round_limit(previous):
    while True:
        hint = f" [{previous}]" if previous is not None else ""
        print(f"Maximum research rounds{hint}: ", end="", file=sys.stderr, flush=True)
        value = input().strip()
        if not value and previous is not None:
            return previous
        try:
            rounds = int(value)
        except ValueError:
            rounds = 0
        if rounds > 0:
            return rounds
        print("Enter a positive whole number.", file=sys.stderr)


def authorize_projects(project, paths):
    if len(paths) > knowledge.MAX_PROJECTS:
        raise ValueError(f"Choose at most {knowledge.MAX_PROJECTS} knowledge projects.")
    return list(dict.fromkeys(str(knowledge.directory(value, project)) for value in paths))


def choose_projects(project, previous):
    if previous:
        print("Currently authorized projects:", *previous, sep="\n  ", file=sys.stderr)
    print("Enter one project directory per line. A blank line finishes the list.", file=sys.stderr)
    paths = []
    while True:
        print("Project directory: ", end="", file=sys.stderr, flush=True)
        answer = input().strip()
        if answer:
            try:
                paths = authorize_projects(project, [*paths, answer])
            except (OSError, ValueError) as error:
                print(error, file=sys.stderr)
        elif paths or previous:
            return paths or previous
        else:
            print("Authorize at least one project directory.", file=sys.stderr)


def advanced_preferences(project, current, explicit, customize, max_rounds, knowledge_projects):
    chosen = {}
    for name, value in explicit.items():
        if value is None:
            value = ask(name, current.get(name, ADVANCED_DEFAULTS[name])) if customize else current.get(name)
        if value is not None:
            chosen[name] = value
        if name == "effort" and value == "custom" and max_rounds is None:
            max_rounds = current.get("max_rounds")
            if customize:
                max_rounds = choose_round_limit(max_rounds)
        if name == "knowledge" and value == "authorized" and knowledge_projects is None:
            previous = current.get("knowledge_projects", [])
            if customize or previous:
                knowledge_projects = choose_projects(project, previous) if customize else previous
    if max_rounds is not None:
        chosen["max_rounds"] = max_rounds
    if knowledge_projects is not None:
        chosen["knowledge_projects"] = authorize_projects(project, knowledge_projects)
    validate_advanced(chosen)
    return chosen


def setup_project(project, *, involvement=None, interactive=False, skills_dir=SKILL.parent, host=None,
                  customize=False, effort=None, max_rounds=None, follow_up=None, knowledge=None, knowledge_projects=None):
    project = Path(project).resolve(strict=True)
    if host is not None:
        if host not in HOST_SKILLS or skills_dir != SKILL.parent:
            raise ValueError("Choose a supported host shortcut or a project-relative skills directory.")
        skills_dir = HOST_SKILLS[host].parent
    destination = None
    if skills_dir is not None:
        directory = Path(skills_dir)
        if not str(skills_dir) or directory.is_absolute() or ".." in directory.parts:
            raise ValueError("The skills directory must be project-relative with no '..' components.")
        destination = project / directory / SKILL.name
    if customize and not interactive:
        raise ValueError("--customize requires an interactive terminal. Use the preference flags for unattended setup.")
    explicit = {"involvement": involvement}
    optional = {"effort": effort, "follow_up": follow_up, "knowledge": knowledge}
    source = (ENGINE / SKILL).resolve()
    if destination is not None and not (source / "SKILL.md").is_file():
        raise ValueError("This checkout is missing its Z Factor skill.")
    initial = project_preferences(project)
    directory = os.open(project, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX)
        registered = destination is None or skill_registered(project, destination, source)
        current = project_preferences(project)
        chosen = {}
        for name, values in MODES.items():
            value = explicit[name]
            if value is not None:
                if value not in values:
                    raise ValueError(f"Invalid {name} choice.")
                if initial.get(name) != current.get(name) and value != current.get(name):
                    raise ValueError(f"Another setup saved a different {name} choice. Review it before updating.")
            elif name in current:
                value = current[name]
            else:
                value = ask(name) if interactive else values[0]
            chosen[name] = value
        chosen.update(advanced_preferences(project, current, optional, customize, max_rounds, knowledge_projects))
        for key in {*ADVANCED_MODES, "max_rounds", "knowledge_projects"}:
            if initial.get(key) != current.get(key) and current.get(key) != chosen.get(key):
                raise ValueError(f"Another setup saved a different {key} choice. Review it before updating.")
        install(project, source, destination, registered, current, chosen)
        if destination is not None:
            for old_name in OLD_SKILLS:
                retire_registration(destination, source, old_name)
        if interactive and not current and not customize:
            print("You can also set a round budget, follow-up direction and past projects with --setup --customize.",
                  file=sys.stderr)
    finally:
        os.close(directory)
    return chosen


def ask_stack_tools():
    print("Would you like any project skills from Stack+, the wider AI toolkit?", file=sys.stderr)
    numbers = {}
    for index, (name, label) in enumerate(stack_tools.CHOICES.items(), 1):
        numbers[str(index)] = name
        print(f"  {index}. {label} ({name})", file=sys.stderr)
    while True:
        print("Choose numbers or names, separated by commas. Press Enter to skip: ",
              end="", file=sys.stderr, flush=True)
        try:
            answer = input().strip().casefold()
        except EOFError:
            return None
        if answer in ("", "none", "skip", "no"):
            return []
        if answer == "all":
            return list(stack_tools.CHOICES)
        items = [numbers.get(word, word) for word in answer.replace(",", " ").split()]
        if items and all(item in stack_tools.CHOICES for item in items):
            return list(dict.fromkeys(items))
        print("Choose a listed skill, all, or skip.", file=sys.stderr)


def setup_stack_tools(project, folder, names, interactive):
    marker = settings_path(project, STACK_OFFER)
    directory = os.open(project, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX)
        local_directory(marker.parent)
        try:
            fd = os.open(marker, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except FileNotFoundError:
            answered = False
        else:
            with os.fdopen(fd, "rb") as source:
                if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                    raise ValueError(f"{marker} must be a local regular file.")
                if json.loads(source.read(256)) != {"version": 1, "answered": True} or source.read(1):
                    raise ValueError(f"Unrecognized Stack+ setup record at {marker}.")
            answered = True
        if names is None and interactive and not answered:
            names = ask_stack_tools()
        if names is None:
            return {"stack_offer_answered": answered, "stack_tools": []}
        selected = list(dict.fromkeys(names))
        paths = []
        if selected and selected != ["none"]:
            try:
                paths = stack_tools.install(project, folder, selected)
            except (OSError, ValueError) as error:
                args = [str(ENGINE / "research"), "--setup", "--project", str(project), "--skills-dir", str(folder)]
                for name in selected:
                    args.extend(["--stack-tool", name])
                raise ValueError(f"Z Factor is ready. Stack+ installation did not finish. {error}\n"
                                 f"Retry with {shlex.join(args)}") from error
        if not answered:
            with NamedTemporaryFile(dir=marker.parent, mode="w", encoding="utf-8") as out:
                json.dump({"version": 1, "answered": True}, out)
                out.write("\n")
                out.flush()
                os.fsync(out.fileno())
                os.link(out.name, marker)
        return {"stack_offer_answered": True, "stack_tools": paths}
    finally:
        os.close(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--defaults", action="store_true",
                        help="Skip questions. Keep saved choices and use project defaults for missing ones.")
    parser.add_argument("--project", type=Path, help="Existing project directory (default: nearest project or current directory)")
    registration = parser.add_mutually_exclusive_group()
    registration.add_argument("--skills-dir", default=str(SKILL.parent), metavar="DIR",
                              help="Project-relative skill discovery directory (default: .agents/skills)")
    registration.add_argument("--host", choices=HOST_SKILLS, help="Register the skill in this host’s project directory")
    parser.add_argument("--involvement", choices=MODES["involvement"], help="Work independently (autonomous), send updates (updates), or ask when you need me to choose (consult)")
    parser.add_argument("--customize", action="store_true", help="Choose effort, follow-up work and knowledge scope interactively")
    parser.add_argument("--effort", choices=ADVANCED_MODES["effort"], help="Research effort for new investigations")
    parser.add_argument("--max-rounds", type=int, help="Positive round limit for custom effort")
    parser.add_argument("--follow-up", choices=ADVANCED_MODES["follow_up"], help="What to pursue when an objective remains unresolved")
    parser.add_argument("--knowledge", choices=ADVANCED_MODES["knowledge"], help="Scope of prior investigations to consult")
    parser.add_argument("--knowledge-project", dest="knowledge_projects", action="append", metavar="PATH",
                        help="Project directory to authorize for reading (repeat per directory, relative to the setup project)")
    parser.add_argument("--stack-tool", action="append", choices=["none", *stack_tools.CHOICES],
                        help="Add a Stack+ skill to this project (repeat to select several), or choose none")
    notes = parser.add_mutually_exclusive_group()
    notes.add_argument("--vault", metavar="DIR", help="Save requested Markdown handoffs to this existing folder")
    notes.add_argument("--create-vault", metavar="DIR", help="Create a new folder for requested Markdown handoffs")
    notes.add_argument("--no-vault", action="store_true", help="Skip or disconnect the project vault")
    args = parser.parse_args()
    if args.stack_tool and "none" in args.stack_tool and set(args.stack_tool) != {"none"}:
        parser.error("Choose individual --stack-tool skills or none.")
    project = args.project or preference_root(Path.cwd()) or Path.cwd()
    folder = HOST_SKILLS[args.host].parent if args.host else args.skills_dir
    if args.defaults and args.customize:
        parser.error("Choose --defaults or --customize.")
    interactive = not args.defaults and sys.stdin.isatty() and sys.stderr.isatty()
    try:
        chosen = setup_project(project, involvement=args.involvement,
                               interactive=interactive, skills_dir=folder,
                               customize=args.customize, effort=args.effort, max_rounds=args.max_rounds,
                               follow_up=args.follow_up, knowledge=args.knowledge, knowledge_projects=args.knowledge_projects)
        extras = setup_stack_tools(project.resolve(), folder, args.stack_tool, interactive)
        mode = ("skip" if args.no_vault else "existing" if args.vault is not None else
                "create" if args.create_vault is not None else None)
        try:
            extras.update(vault.configure(project.resolve(), mode, args.vault or args.create_vault,
                                          interactive and extras["stack_offer_answered"]))
        except (OSError, ValueError) as error:
            raise ValueError(f"Z Factor is ready. Could not configure the vault. {error}") from error
    except (EOFError, KeyboardInterrupt):
        parser.exit(1, "Setup stopped. Run setup again when you are ready.\n")
    except (OSError, ValueError) as error:
        parser.exit(1, f"Setup failed. {error}\n")
    print(json.dumps({"project": str(project.resolve()), "skill": str(Path(folder) / SKILL.name), **chosen, **extras}, indent=2))


if __name__ == "__main__":
    main()
