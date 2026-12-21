"""Shared defaults for existing and new Aurora entries."""

PHRASE_LISTS = {
    "phrases": ("Секундочку.", "Сейчас попробую.", "Одну секунду."),
    "search_phrases": ("Сейчас поищу.", "Поищу в сети.", "Сейчас уточню."),
    "weather_phrases": (
        "Сверюсь с прогнозом.",
        "Сейчас посмотрю погоду.",
        "Проверю прогноз.",
    ),
}


def parse_phrases(text):
    lines = (line.strip() for line in text.splitlines())
    return list(dict.fromkeys(line for line in lines if line))


DEFAULTS = {
    "enabled": True,
    **PHRASE_LISTS,
    "randomize": True,
    "cache": True,
    "automatic": True,
    "margin": 0.65,
    "duration": 1.6,
    "max_duration": 6.0,
    "tts_timeout": 6.0,
    "play_timeout": 4.0,
}


def settings(options, sid=None):
    base = {key: options.get(key, value) for key, value in DEFAULTS.items()}
    base.update(options.get("speakers", {}).get(sid, {}))
    # Older HA profiles may contain saved copies of the original defaults.
    for key, defaults in PHRASE_LISTS.items():
        base[key] = [
            plain if (plain := phrase.replace("+", "")) in defaults else phrase
            for phrase in base[key]
        ]
    return base
