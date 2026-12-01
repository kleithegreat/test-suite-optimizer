"""Small text helpers used by the storefront."""

import re


def slugify(text: str) -> str:
    text = re.sub(r"[^a-z0-9]+", "-", text.lower())

    return text.strip("-")


def truncate(text: str, width: int, ellipsis: str = "...") -> str:

    if len(text) <= width:

        return text

    if width <= len(ellipsis):

        return ellipsis[:width]

    return text[: width - len(ellipsis)].rstrip() + ellipsis


def pluralize(word: str, n: int) -> str:

    if n == 1:

        return word

    if word.endswith("y") and word[-2:-1] not in "aeiou":

        return word[:-1] + "ies"

    if word.endswith(("s", "x", "ch", "sh")):

        return word + "es"

    return word + "s"
