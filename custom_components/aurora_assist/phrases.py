"""Shared defaults for existing and new Aurora entries."""

PHRASE_LISTS = {
    "phrases": ("Сек+ундочку.", "Сейч+ас попр+обую.", "Одн+у сек+унду."),
    "search_phrases": ("Сейч+ас поищ+у.", "Поищ+у в сет+и.", "Сейч+ас уточн+ю."),
    "weather_phrases": (
        "Свер+юсь с прогн+озом.",
        "Сейч+ас посмотр+ю пог+оду.",
        "Пров+ерю прогн+оз.",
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
    return {**base, **options.get("speakers", {}).get(sid, {})}
