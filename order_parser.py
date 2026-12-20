import re
from typing import NamedTuple

from rapidfuzz import fuzz


MENU_ITEMS = [
    "nasi goreng",
    "mie goreng",
    "ayam geprek",
    "sate ayam",
    "bakso",
    "soto ayam",
    "es teh",
    "teh tawar",
    "kopi",
    "air mineral",
]

ORDER_MODIFIERS = (
    "gajadi",
    "kurang",
    "aja",
    "doang",
    "bungkus",
    "makan sini",
    "batal",
    "cancel",
)
NUMBER_WORDS = {
    "satu": 1,
    "dua": 2,
    "tiga": 3,
    "empat": 4,
    "lima": 5,
    "enam": 6,
    "tujuh": 7,
    "delapan": 8,
    "sembilan": 9,
    "sepuluh": 10,
    "sebelas": 11,
    "dua belas": 12,
    "tiga belas": 13,
    "empat belas": 14,
    "lima belas": 15,
    "enam belas": 16,
    "tujuh belas": 17,
    "delapan belas": 18,
    "sembilan belas": 19,
    "dua puluh": 20,
}

SPEECH_ALIASES = {
    "ayam geprek": (
        "ayam gumpur keprek",
        "emge break",
        "amg prek",
        "ayam keperek",
    ),
    "sate ayam": ("sati ayam", "sati am"),
}

_CANCELLATION_WORDS = {
    "batal",
    "cancel",
    "canceled",
    "cancelled",
    "gajadi",
    "jangan",
    "no",
    "not",
}
_CANCELLATION_PAIRS = {
    ("ga", "jadi"),
    ("gak", "jadi"),
    ("enggak", "jadi"),
    ("nggak", "jadi"),
    ("tidak", "jadi"),
    ("ga", "usah"),
    ("gak", "usah"),
    ("enggak", "usah"),
    ("nggak", "usah"),
    ("tidak", "usah"),
    ("ga", "perlu"),
    ("gak", "perlu"),
    ("enggak", "perlu"),
    ("nggak", "perlu"),
    ("tidak", "perlu"),
    ("never", "mind"),
}
_VALID_COMMAND_WORDS = _CANCELLATION_WORDS | {
    "aja",
    "batal",
    "bungkus",
    "cancel",
    "canceled",
    "cancelled",
    "deh",
    "doang",
    "enggak",
    "ga",
    "gak",
    "jadi",
    "jangan",
    "kurang",
    "mind",
    "never",
    "nggak",
    "no",
    "not",
    "perlu",
    "usah",
    "ya",
    "tidak",
}
_VALID_COMMAND_PAIRS = {("makan", "sini")}
_CONNECTORS = {"dan"}
_MENU_COMPACT = {
    item: re.sub(r"[^a-z0-9]", "", item)
    for item in MENU_ITEMS
}
_ALIAS_COMPACT = {
    item: tuple(
        re.sub(r"[^a-z0-9]", "", alias.casefold())
        for alias in SPEECH_ALIASES.get(item, ())
    )
    for item in MENU_ITEMS
}


class MenuMention(NamedTuple):
    start: int
    end: int
    item: str
    score: float
    inline_quantity: int | None = None


def _strip_enclitic(token: str) -> str:
    for suffix in ("nya", "dong", "deh", "ya"):
        stem = token[: -len(suffix)]
        if token.endswith(suffix) and len(stem) >= 3:
            return stem
    return token


def _normalize_tokens(text: str) -> list[str]:
    raw_tokens = re.findall(r"[a-z0-9]+", text.casefold())
    tokens = []
    index = 0
    while index < len(raw_tokens):
        phrase = " ".join(raw_tokens[index : index + 2])
        if phrase in NUMBER_WORDS:
            tokens.append(str(NUMBER_WORDS[phrase]))
            index += 2
        else:
            tokens.append(raw_tokens[index])
            index += 1

    normalized = []
    for raw_token in tokens:
        token = _strip_enclitic(raw_token)
        if token == "seporsi":
            normalized.append("1")
        elif token in NUMBER_WORDS:
            normalized.append(str(NUMBER_WORDS[token]))
        elif token in {"se", "satu"}:
            normalized.append("1")
        elif token.startswith("se") and len(token) > 4:
            remainder = token[2:]
            compact = re.sub(r"[^a-z0-9]", "", remainder)
            if max(
                (fuzz.ratio(compact, target) for target in _MENU_COMPACT.values()),
                default=0,
            ) >= 85:
                normalized.extend(("1", remainder))
            else:
                normalized.append(token)
        else:
            normalized.append(token)
    return normalized


def normalize_transcript(text: str) -> str:
    """Lowercase text, remove punctuation, and normalize quantities and suffixes."""
    return " ".join(_normalize_tokens(text))


def _menu_mentions(tokens: list[str]) -> list[MenuMention]:
    candidates = []
    for start in range(len(tokens)):
        inline = re.fullmatch(r"st([1-9]\d?)", tokens[start])
        if inline:
            candidates.append(
                MenuMention(start, start + 1, "es teh", 100.0, int(inline.group(1)))
            )
        elif tokens[start] == "st":
            candidates.append(MenuMention(start, start + 1, "es teh", 100.0))
        for window_size in range(1, min(4, len(tokens) - start) + 1):
            window = tokens[start : start + window_size]
            if any(
                token.isdigit() or token in _VALID_COMMAND_WORDS | _CONNECTORS
                for token in window
            ):
                continue
            candidate = "".join(window)
            for item in MENU_ITEMS:
                if candidate in _ALIAS_COMPACT[item]:
                    candidates.append(
                        MenuMention(start, start + window_size, item, 100.0)
                    )
                    continue
                target = _MENU_COMPACT[item]
                if len(candidate) < 4 and candidate != target:
                    continue
                score = fuzz.ratio(candidate, target)
                if score >= 85:
                    candidates.append(
                        MenuMention(start, start + window_size, item, score)
                    )

    candidates.sort(
        key=lambda match: (-match.score, -(match.end - match.start), match.start)
    )
    selected = []
    for candidate in candidates:
        if any(
            candidate.start < existing.end and candidate.end > existing.start
            for existing in selected
        ):
            continue
        selected.append(candidate)
    return sorted(selected, key=lambda match: match.start)


def _is_valid_command_at(tokens: list[str], index: int) -> bool:
    token = tokens[index]
    if token in _VALID_COMMAND_WORDS:
        return True
    if index + 1 < len(tokens) and (token, tokens[index + 1]) in _VALID_COMMAND_PAIRS:
        return True
    if index > 0 and (tokens[index - 1], token) in _VALID_COMMAND_PAIRS:
        return True
    return False


def snap_transcript(transcript: str) -> str:
    """Keep only grounded menu names, quantities, and supported command words."""
    tokens = _normalize_tokens(transcript)
    mentions = _menu_mentions(tokens)
    starts = {mention.start: mention for mention in mentions}
    snapped = []
    index = 0
    while index < len(tokens):
        mention = starts.get(index)
        if mention is not None:
            snapped.extend(mention.item.split())
            if mention.inline_quantity is not None:
                snapped.append(str(mention.inline_quantity))
            index = mention.end
            continue
        token = tokens[index]
        if token.isdigit() or _is_valid_command_at(tokens, index):
            snapped.append(token)
        index += 1
    return " ".join(snapped)


def _quantity_tokens(tokens: list[str]) -> list[tuple[int, int]]:
    return [
        (index, int(token))
        for index, token in enumerate(tokens)
        if token.isdigit()
    ]


def _has_cancellation(tokens: list[str]) -> bool:
    return _cancellation_start(tokens) is not None


def _cancellation_start(tokens: list[str]) -> int | None:
    for index, token in enumerate(tokens):
        if token in _CANCELLATION_WORDS:
            return index
        if index + 1 < len(tokens) and (token, tokens[index + 1]) in _CANCELLATION_PAIRS:
            return index
    return None


def _cancellation_end(tokens: list[str], cancellation_index: int) -> int:
    if (
        cancellation_index + 1 < len(tokens)
        and (tokens[cancellation_index], tokens[cancellation_index + 1])
        in _CANCELLATION_PAIRS
    ):
        return cancellation_index + 2
    return cancellation_index + 1


def _has_trailing_cancel_particle(
    tokens: list[str], cancellation_index: int
) -> bool:
    for token in tokens[_cancellation_end(tokens, cancellation_index) :]:
        if token.isdigit():
            return False
        if token in {"deh", "dong", "ya", "aja"}:
            return True
    return False


def _prefix_cancels_item(tokens: list[str], has_previous_item: bool) -> bool:
    cancellation_index = _cancellation_start(tokens)
    if cancellation_index is None:
        return False
    if not has_previous_item:
        return True
    return not _has_trailing_cancel_particle(tokens, cancellation_index)


def _trailing_cancels_item(tokens: list[str], has_next_item: bool) -> bool:
    cancellation_index = _cancellation_start(tokens)
    if cancellation_index is None:
        return False
    if not has_next_item:
        return True
    return _has_trailing_cancel_particle(tokens, cancellation_index)


def _assign_quantities(
    tokens: list[str], mentions: list[MenuMention]
) -> dict[int, tuple[int, int]]:
    quantities = _quantity_tokens(tokens)
    assigned_quantities: dict[int, tuple[int, int]] = {}

    for quantity_position, quantity in quantities:
        previous = [
            index
            for index, mention in enumerate(mentions)
            if mention.end <= quantity_position
        ]
        following = [
            index
            for index, mention in enumerate(mentions)
            if mention.start > quantity_position
        ]
        previous_index = previous[-1] if previous else None
        following_index = following[0] if following else None
        if previous_index is None:
            owner = following_index
        elif following_index is None:
            owner = previous_index
        else:
            previous_end = mentions[previous_index].end
            between_previous = tokens[previous_end:quantity_position]
            connector_before = any(
                token in _CONNECTORS for token in between_previous
            )
            cancellation_before = _has_cancellation(between_previous)
            following_start = mentions[following_index].start
            between_following = tokens[quantity_position + 1 : following_start]
            connector_after = any(
                token in _CONNECTORS for token in between_following
            )
            cancellation_after = _has_cancellation(between_following)
            decrement_follows = "kurang" in between_previous
            exact_quantity_follows = _has_trailing_exact_modifier(
                between_following
            )
            prefer_previous = (
                previous_index not in assigned_quantities
                and not cancellation_before
                and (
                    decrement_follows
                    or exact_quantity_follows
                    or cancellation_after
                    or mentions[following_index].inline_quantity is not None
                    or (connector_after and not connector_before)
                )
            )
            owner = previous_index if prefer_previous else following_index
        if (
            owner is not None
            and mentions[owner].inline_quantity is None
            and owner not in assigned_quantities
        ):
            assigned_quantities[owner] = (quantity_position, quantity)
    return assigned_quantities


def transcript_segments(transcript: str) -> list[dict[str, str]]:
    """Return menu-centered command phrases with their cart intent."""
    segments = []
    for clause in re.split(r"[;,]+", transcript):
        segments.extend(_transcript_clause_segments(clause))
    return segments


def _has_trailing_exact_modifier(tokens: list[str]) -> bool:
    cancel_index = _cancellation_start(tokens)
    search_tokens = tokens if cancel_index is None else tokens[:cancel_index]
    for token in search_tokens:
        if token.isdigit():
            return False
        if token in {"aja", "doang"}:
            return True
    return False


def _pre_item_kurang_index(
    left: list[str],
    previous_end: int,
    previous_assigned_position: int | None,
    limit: int | None = None,
) -> int | None:
    start = 0
    if previous_assigned_position is not None and previous_assigned_position >= previous_end:
        start = previous_assigned_position - previous_end + 1
    end = len(left) if limit is None else min(limit, len(left))
    if end - 1 >= start and left[end - 1] == "kurang":
        return end - 1
    return None


def _resolve_quantity_intent(
    mention: MenuMention,
    assigned_quantity: tuple[int, int] | None,
    previous_end: int,
    left: list[str],
    right: list[str],
    previous_assigned_position: int | None = None,
) -> tuple[str, int]:
    if mention.inline_quantity is not None:
        intent = "set_exact" if _has_trailing_exact_modifier(right) else "add"
        return intent, mention.inline_quantity
    if assigned_quantity is None:
        if _pre_item_kurang_index(left, previous_end, previous_assigned_position) is not None:
            return "decrement", 1
        intent = "set_exact" if _has_trailing_exact_modifier(right) else "add"
        return intent, 1

    quantity_position, quantity = assigned_quantity
    after_item = quantity_position >= mention.end
    quantity_context = right if after_item else left
    relative_quantity_position = (
        quantity_position - mention.end
        if after_item
        else quantity_position - previous_end
    )
    before_quantity = quantity_context[:relative_quantity_position]
    after_quantity = quantity_context[relative_quantity_position + 1 :]
    if after_item and "kurang" in before_quantity:
        return "decrement", quantity
    if (
        not after_item
        and _pre_item_kurang_index(
            left,
            previous_end,
            previous_assigned_position,
            limit=relative_quantity_position,
        )
        is not None
    ):
        return "decrement", quantity
    if _has_trailing_exact_modifier(after_quantity) or (
        not after_item and _has_trailing_exact_modifier(right)
    ):
        return "set_exact", quantity
    return "add", quantity


def _transcript_clause_segments(transcript: str) -> list[dict[str, str]]:
    tokens = _normalize_tokens(transcript)
    mentions = _menu_mentions(tokens)
    assigned_quantities = _assign_quantities(tokens, mentions)
    segments = []

    for index, mention in enumerate(mentions):
        previous_end = mentions[index - 1].end if index else 0
        next_start = (
            mentions[index + 1].start
            if index + 1 < len(mentions)
            else len(tokens)
        )
        left = tokens[previous_end : mention.start]
        right = tokens[mention.end : next_start]
        prefix_cancel = _prefix_cancels_item(left, index > 0)
        trailing_cancel = _trailing_cancels_item(
            right, index + 1 < len(mentions)
        )
        prefix_cancel_start = _cancellation_start(left)
        trailing_cancel_start = _cancellation_start(right)
        assigned_quantity = assigned_quantities.get(index)
        previous_assigned = assigned_quantities.get(index - 1) if index else None
        previous_assigned_position = (
            previous_assigned[0] if previous_assigned is not None else None
        )
        next_assigned = assigned_quantities.get(index + 1)
        next_assigned_start = (
            next_assigned[0]
            if next_assigned is not None
            and mention.end <= next_assigned[0] < next_start
            else None
        )
        next_kurang_stop = None
        if index + 1 < len(mentions):
            next_limit = (
                next_assigned_start - mention.end
                if next_assigned_start is not None
                else None
            )
            if next_assigned_start is not None or (
                assigned_quantity is None or assigned_quantity[0] < mention.end
            ):
                next_kurang_offset = _pre_item_kurang_index(
                    right,
                    mention.end,
                    assigned_quantity[0] if assigned_quantity is not None else None,
                    limit=next_limit,
                )
                if next_kurang_offset is not None and (
                    next_assigned_start is not None
                    or assigned_quantity is None
                    or assigned_quantity[0] < mention.end
                ):
                    next_kurang_stop = mention.end + next_kurang_offset
        phrase_tokens = []

        prefix_cancel_abs = (
            previous_end + prefix_cancel_start
            if prefix_cancel and prefix_cancel_start is not None
            else None
        )
        if (
            assigned_quantity is not None
            and assigned_quantity[0] < mention.start
            and (
                prefix_cancel_abs is None
                or assigned_quantity[0] < prefix_cancel_abs
            )
        ):
            relative_left_position = assigned_quantity[0] - previous_end
            if (
                _pre_item_kurang_index(
                    left,
                    previous_end,
                    previous_assigned_position,
                    limit=relative_left_position,
                )
                is not None
            ):
                phrase_tokens.append("kurang")
            phrase_tokens.append(str(assigned_quantity[1]))
            stop_left = (
                prefix_cancel_start
                if prefix_cancel_abs is not None
                else len(left)
            )
            for token in left[relative_left_position + 1 : stop_left]:
                if token in {"aja", "doang"}:
                    phrase_tokens.append(token)
        elif (
            assigned_quantity is None
            and prefix_cancel_abs is None
            and _pre_item_kurang_index(left, previous_end, previous_assigned_position)
            is not None
        ):
            phrase_tokens.append("kurang")
        if prefix_cancel_abs is not None and prefix_cancel_start is not None:
            for offset, token in enumerate(left[prefix_cancel_start:]):
                position = prefix_cancel_abs + offset
                if (
                    assigned_quantity is not None
                    and position == assigned_quantity[0]
                ) or _is_valid_command_at(tokens, position):
                    phrase_tokens.append(token)
        phrase_tokens.extend(mention.item.split())

        if mention.inline_quantity is not None:
            phrase_tokens.append(str(mention.inline_quantity))
        for offset, token in enumerate(right):
            position = mention.end + offset
            if (
                next_assigned_start is not None
                and position >= next_assigned_start
            ):
                break
            if next_kurang_stop is not None and position >= next_kurang_stop:
                break
            if (
                not trailing_cancel
                and trailing_cancel_start is not None
                and offset >= trailing_cancel_start
            ):
                break
            if (
                mention.inline_quantity is None
                and assigned_quantity is not None
                and position == assigned_quantity[0]
            ):
                phrase_tokens.append(token)
            elif _is_valid_command_at(tokens, position) and (
                token not in _CANCELLATION_WORDS or trailing_cancel
            ) and (
                token != "kurang"
                or (
                    assigned_quantity is not None
                    and assigned_quantity[0] >= mention.end
                    and position < assigned_quantity[0]
                )
            ):
                phrase_tokens.append(token)

        if prefix_cancel or trailing_cancel:
            intent = "remove_all"
        else:
            intent, _ = _resolve_quantity_intent(
                mention,
                assigned_quantity,
                previous_end,
                left,
                right,
                previous_assigned_position,
            )

        segments.append({"text": " ".join(phrase_tokens), "intent": intent})

    return segments


def _apply_clause_order(clause: str, cart: dict[str, int]) -> None:
    tokens = _normalize_tokens(clause)
    mentions = _menu_mentions(tokens)
    assigned_quantities = _assign_quantities(tokens, mentions)

    for index, mention in enumerate(mentions):
        previous_end = mentions[index - 1].end if index else 0
        next_start = (
            mentions[index + 1].start
            if index + 1 < len(mentions)
            else len(tokens)
        )
        left = tokens[previous_end : mention.start]
        right = tokens[mention.end : next_start]
        has_next_item = index + 1 < len(mentions)
        if _prefix_cancels_item(left, index > 0) or _trailing_cancels_item(
            right, has_next_item
        ):
            cart.pop(mention.item, None)
            continue

        previous_assigned = assigned_quantities.get(index - 1) if index else None
        previous_assigned_position = (
            previous_assigned[0] if previous_assigned is not None else None
        )
        intent, quantity = _resolve_quantity_intent(
            mention,
            assigned_quantities.get(index),
            previous_end,
            left,
            right,
            previous_assigned_position,
        )
        if intent == "decrement":
            remaining = cart.get(mention.item, 0) - quantity
            if remaining > 0:
                cart[mention.item] = remaining
            else:
                cart.pop(mention.item, None)
        elif intent == "set_exact":
            cart[mention.item] = quantity
        else:
            cart[mention.item] = cart.get(mention.item, 0) + quantity


def parse_order(transcript: str) -> list[dict[str, int | str]]:
    """Snap menu mentions and apply deterministic quantity and cancellation intents."""
    cart: dict[str, int] = {}
    for clause in re.split(r"[;,]+", transcript):
        _apply_clause_order(clause, cart)

    return [
        {"item": item, "quantity": quantity}
        for item, quantity in cart.items()
        if quantity > 0
    ]
