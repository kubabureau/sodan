#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# ///
"""Makes a new user's starter base from the template, in the user's language: the section headings, the type labels and the README.

starter_base.py make --target DIR --name NAME --language CODE [--words FILE]   copies the template into DIR (absent or empty)
starter_base.py languages                                                      prints the language codes the plugin has a dictionary for

A dictionary is `languages/<code>.json` in the template: `headings` (section id -> heading), `types` (type id -> label) and
`readme` (the README's text). For a language with no dictionary, the caller (setup, through the model) writes one and passes it as
`--words`. `git init`, the first commit and connecting the base stay with setup.
"""

from __future__ import annotations  # `X | None` in annotations on Python 3.9

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[1] / "starter"
LANGUAGES = "languages"  # the dictionaries live in the template but are not part of a made base
DECLARATION = Path(".kbdd") / "data" / "base.yaml"
FINDER = ".DS_Store"  # macOS Finder writes it into any folder it shows; a folder holding only it is empty to the user

# kbdd's form of a base name (and of an id): lowercase Latin letters, digits and dashes, starting with a letter.
_NAME = re.compile(r"^[a-z][a-z0-9-]*$")
# The template's lines this module rewrites. base.yaml is edited as text, not through a YAML dump, so its comments stay.
_NAME_LINE = re.compile(r"^name: .*$", re.M)
_LANGUAGE_LINE = re.compile(r"^language: .*$", re.M)
_SECTION = re.compile(r"^(?P<lead>    section: )(?P<value>.*)\n(?P<id>    id: (?P<key>\S+)\n)", re.M)
_LABEL = re.compile(r"^(?P<id>  - id: (?P<key>\S+)\n)(?P<lead>    label: )(?P<value>.*)$", re.M)
# A value of letters, digits, spaces and dashes, starting with a letter, reads in YAML as the same string, unless YAML takes it
# for a boolean or a null; any other value is written quoted.
_PLAIN = re.compile(r"^[^\W\d_][\w -]*\w$|^[^\W\d_]$")
_YAML_WORDS = {"y", "n", "yes", "no", "true", "false", "on", "off", "null"}


def available_languages(template: Path = TEMPLATE) -> list[str]:
    return sorted(p.stem for p in (template / LANGUAGES).glob("*.json"))


def make_starter(template: Path, target: Path, name: str, language: str, words: dict | None = None) -> None:
    """Copies the template into `target` and writes `name`, `language` and the words of the language into it.

    `words` replaces the plugin's dictionary; it is required for a language the plugin has none of. Raises ValueError for a bad
    name or incomplete words, and FileExistsError for a target that exists and is not an empty folder: setup never touches a
    base that exists.
    """
    words = check_answers(template, name, language, words)
    declaration = (template / DECLARATION).read_text(encoding="utf-8")
    if target.exists() and (not target.is_dir() or any(child.name != FINDER for child in target.iterdir())):
        raise FileExistsError(f"{target} exists and is not empty")

    declaration = _NAME_LINE.sub(f"name: {name}", declaration, count=1)
    declaration = _LANGUAGE_LINE.sub(f"language: {language}", declaration, count=1)
    declaration = _SECTION.sub(lambda m: m.group("lead") + _yaml_string(words["headings"][m.group("key")]) + "\n" + m.group("id"), declaration)
    declaration = _LABEL.sub(lambda m: m.group("id") + m.group("lead") + _yaml_string(words["types"][m.group("key")]), declaration)

    shutil.copytree(template, target, ignore=_not_copied(template), dirs_exist_ok=True)
    (target / DECLARATION).write_text(declaration, encoding="utf-8")
    (target / "README.md").write_text(words["readme"], encoding="utf-8")


def check_answers(template: Path, name: str, language: str, words: dict | None = None) -> dict:
    """The words the base will be made with, or ValueError for a bad name, a language with no words, or incomplete words.

    Writes nothing, so setup's plan can say before the user's "yes" that an answer will not do.
    """
    if not _NAME.match(name):
        raise ValueError(f"the base's name {name!r} must be lowercase Latin letters, digits and dashes, starting with a letter")
    declaration = (template / DECLARATION).read_text(encoding="utf-8")
    if words is None:
        words = _dictionary(template, language)
    _check_words(words, ids=[m.group("key") for m in _SECTION.finditer(declaration)], types=[m.group("key") for m in _LABEL.finditer(declaration)])
    return words


def _dictionary(template: Path, language: str) -> dict:
    # A regional code (`ru-RU`, `en-GB`) takes its language's dictionary when it has none of its own.
    for code in (language, language.split("-")[0]):
        path = template / LANGUAGES / f"{code}.json"
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    raise ValueError(f"no dictionary for {language}: pass words with the headings, the type labels and the README in it")


def _check_words(words: dict, ids: list[str], types: list[str]) -> None:
    """Refuses words that leave a heading, a label or the README out, or that give two sections one heading (kbdd refuses that)."""
    if not isinstance(words, dict):
        raise ValueError("the words must be a JSON object with headings, types and readme")
    headings, labels = _mapping(words.get("headings")), _mapping(words.get("types"))
    missing = [f"headings.{i}" for i in ids if not _text(headings.get(i))]
    missing += [f"types.{t}" for t in types if not _text(labels.get(t))]
    if not _text(words.get("readme")):
        missing.append("readme")
    if missing:
        raise ValueError(f"the words leave out: {', '.join(missing)}")
    seen: dict[str, str] = {}
    for id_ in ids:
        heading = words["headings"][id_]
        if heading in seen:
            raise ValueError(f"the sections {seen[heading]} and {id_} share the heading {heading!r}")
        seen[heading] = id_


def _mapping(value: object) -> dict:
    return value if isinstance(value, dict) else {}


def _text(value: object) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _yaml_string(value: str) -> str:
    # A JSON string is a valid double-quoted YAML scalar, so a heading with a colon or a hash stays one string.
    plain = _PLAIN.match(value) and value.lower() not in _YAML_WORDS
    return value if plain else json.dumps(value, ensure_ascii=False)


def _not_copied(template: Path):
    """What stays in the plugin: the dictionaries, and the pages `kbdd build` makes, which the made base builds for itself."""

    def ignore(folder: str, names: list[str]) -> set[str]:
        here = Path(folder)
        skipped = {n for n in names if n == FINDER}
        if here == template:
            skipped |= {LANGUAGES} & set(names)
        if here == template / ".kbdd":
            # Knows kbdd's internals (pages as .kbdd/*.html), not its contract: accepted until kbdd says what it builds; `kbdd check` runs.
            skipped |= {n for n in names if n.endswith(".html")}
        return skipped

    return ignore


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="starter_base.py")
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("make")
    make.add_argument("--target", type=Path, required=True)
    make.add_argument("--name", required=True)
    make.add_argument("--language", required=True, help="a BCP 47 code, such as en or ru")
    make.add_argument("--words", type=Path, help="a JSON file with headings, types and readme, for a language with no dictionary")
    make.add_argument("--template", type=Path, default=TEMPLATE, help=argparse.SUPPRESS)  # for the tests
    languages = commands.add_parser("languages")
    languages.add_argument("--template", type=Path, default=TEMPLATE, help=argparse.SUPPRESS)  # for the tests
    args = parser.parse_args(argv)

    if args.command == "languages":
        print("\n".join(available_languages(args.template)))
        return 0
    try:
        words = json.loads(args.words.read_text(encoding="utf-8")) if args.words else None
        make_starter(args.template, args.target.expanduser(), args.name, args.language, words)
    except (ValueError, FileExistsError, OSError) as e:
        print(f"starter base not made: {e}", file=sys.stderr)
        return 2
    print(f"starter base made in {args.target}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
