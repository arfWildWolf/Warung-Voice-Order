import re
from difflib import SequenceMatcher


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
}

SPEECH_ALIASES = {
    "ayam geprek": (
        "i am good prick",
        "ayam gumpur keprek",
        "emge break",
        "amg prek",
        "ayam keperek",
    ),
    "sate ayam": ("sati ayam", "sati am"),
    "es teh": ("esti",),
}

FUZZY_STOP_WORDS = {
    "aku",
    "am",
    "dan",
    "deh",
    "enggak",
    "ga",
    "gak",
    "gue",
    "gua",
    "mau",
    "nya",
    "pesan",
    "saya",
    "satu",
    "the",
    "tidak",
    *NUMBER_WORDS,
}


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]", " ", text.casefold()).strip()


def _consonants(text: str) -> str:
    return re.sub(r"[aeiou]", "", text)


def _similarity(left: str, right: str) -> float:
    return SequenceMatcher(None, left, right).ratio()


def _fuzzy_mentions(text: str) -> list[tuple[int, int, str, int | None]]:
    tokens = list(re.finditer(r"\b[a-z0-9]+\b", text))
    exact_matches = []
    patterns = [
        (item, alias)
        for item in MENU_ITEMS
        for alias in (item, *SPEECH_ALIASES.get(item, ()))
    ]
    for item, alias in patterns:
        pattern = re.compile(rf"\b{re.escape(alias)}(?:nya)?\b")
        exact_matches.extend(
            (match.start(), match.end(), item, None, 1.0)
            for match in pattern.finditer(text)
        )
    exact_matches.extend(
        (
            match.start(),
            match.end(),
            "es teh",
            int(match.group(1)) if match.group(1) else None,
            1.0,
        )
        for match in re.finditer(r"\bst([1-9]\d?)?\b", text)
    )

    candidates = list(exact_matches)
    for window_size in (1, 2):
        for index in range(len(tokens) - window_size + 1):
            window = tokens[index : index + window_size]
            words = [token.group() for token in window]
            if any(word in FUZZY_STOP_WORDS or word.isdigit() for word in words):
                continue
            start, end = window[0].start(), window[-1].end()
            if any(
                start < exact_end and end > exact_start
                for exact_start, exact_end, *_ in exact_matches
            ):
                continue

            candidate = "".join(words)
            candidate_consonants = _consonants(candidate)
            if len(candidate_consonants) < 3:
                continue

            for item in MENU_ITEMS:
                target = item.replace(" ", "")
                target_consonants = _consonants(target)
                spelling_score = _similarity(candidate, target)
                sound_score = _similarity(candidate_consonants, target_consonants)
                score = max(spelling_score, sound_score)
                if spelling_score >= 0.84 or (
                    len(target_consonants) >= 3 and sound_score >= 0.82
                ):
                    candidates.append((start, end, item, None, score))

    # Resolve overlapping alternatives by the strongest spelling or sound match.
    candidates.sort(key=lambda match: (-match[4], match[1] - match[0], match[0]))
    selected = []
    for candidate in candidates:
        start, end, _, _, _ = candidate
        if any(
            start < selected_end and end > selected_start
            for selected_start, selected_end, *_ in selected
        ):
            continue
        selected.append(candidate)
    return [
        (start, end, item, quantity)
        for start, end, item, quantity, _ in sorted(selected, key=lambda match: match[0])
    ]


def _has_menu_mention(text: str) -> bool:
    return bool(_fuzzy_mentions(text))


def _is_canceled(text: str, start: int, end: int) -> bool:
    context = text[max(0, start - 60) : start]
    canceled_before = bool(
        re.search(r"\b(?:no|not|cancel|canceled|cancelled|batal|jangan)\s+(?:(?:the|itu|yang)\s+)?$", context)
        or re.search(r"\bnever\s+mind(?:\s+the)?\s+$", context)
        or re.search(r"\b(?:nggak|enggak|gak|ga|tidak)\s+(?:jadi|usah?|perlu)\s+$", context)
    )
    following_context = text[end : end + 60]
    trailing_cancel = re.match(
        r"\s+(?:nggak|enggak|gak|ga|tidak)\s+(?:jadi|usah?|perlu)\b"
        r"|\s+(?:batal|cancel(?:led)?|jangan)\b",
        following_context,
    )
    trailing_text = (
        following_context[trailing_cancel.end() :] if trailing_cancel else ""
    )
    closed_cancel = bool(re.match(r"\s*(?:deh|aja|saja|ya|dong)\b", trailing_text))
    canceled_after = bool(
        trailing_cancel
        and (closed_cancel or not _has_menu_mention(trailing_text))
    )
    return canceled_before or canceled_after


def parse_order(transcript: str) -> list[dict[str, int | str]]:
    """Extract menu items, recover a common ASR rendering, and honor cancellations."""
    normalized = _normalize(transcript)
    mentions = _fuzzy_mentions(normalized)

    number_pattern = r"\d+|" + "|".join(NUMBER_WORDS)
    quantity_tokens = list(
        re.finditer(rf"\b({number_pattern})\b", normalized)
    )
    assigned_quantities: dict[int, int] = {}
    for quantity_match in quantity_tokens:
        following_mentions = []
        preceding_mentions = []
        for mention_index, (start, end, _, inline_quantity) in enumerate(mentions):
            if inline_quantity is not None:
                continue
            if quantity_match.end() <= start:
                gap_text = normalized[quantity_match.end() : start]
                gap_words = gap_text.split()
                if not gap_words or gap_words == ["porsi"]:
                    following_mentions.append((len(gap_text), mention_index))
            elif end <= quantity_match.start():
                gap_text = normalized[end : quantity_match.start()]
                gap_words = gap_text.split()
                if not gap_words or gap_words == ["dan"]:
                    preceding_mentions.append((len(gap_text), mention_index))
        candidates = following_mentions or preceding_mentions
        nearest_mention = min(candidates)[1] if candidates else None
        if nearest_mention is not None:
            value = quantity_match.group(1)
            assigned_quantities[nearest_mention] = (
                int(value) if value.isdigit() else NUMBER_WORDS[value]
            )

    found: dict[str, tuple[int, int]] = {}
    for mention_index, (start, end, item, inline_quantity) in enumerate(mentions):
        if _is_canceled(normalized, start, end):
            found.pop(item, None)
            continue
        explicit_total, implicit_count = found.get(item, (0, 0))
        if inline_quantity is not None:
            explicit_total += inline_quantity
        elif mention_index in assigned_quantities:
            explicit_total += assigned_quantities[mention_index]
        else:
            implicit_count += 1
        found[item] = (explicit_total, implicit_count)

    return [
        {"item": item, "quantity": explicit_total or implicit_count}
        for item, (explicit_total, implicit_count) in found.items()
    ]
