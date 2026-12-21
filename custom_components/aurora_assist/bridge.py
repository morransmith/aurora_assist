"""One independent preamble per voice request, before dispatching tools."""

from homeassistant.exceptions import HomeAssistantError

WEB_TOOLS = {"WebSearch", "WebFetch"}


def phrase_list(tool):
    if tool in WEB_TOOLS:
        return "search_phrases"
    if tool == "GetWeather":
        return "weather_phrases"
    return "phrases"


class VoiceLog:
    def __init__(self, log, announce):
        self._log = log
        self._announce = announce
        self._started = announce is None
        self._web = False

    def __getattr__(self, name):
        return getattr(self._log, name)

    async def _stream(self, stream):
        async for delta in stream:
            calls = delta.get("tool_calls") or ()
            for call in calls:
                if call.tool_name in WEB_TOOLS:
                    self._web = True
                elif self._web and call.tool_name != "GetWeather":
                    raise HomeAssistantError(
                        "После поиска дайте команду для дома отдельной репликой."
                    )
            if (delta.get("content") or "").strip():
                self._started = True
            if not self._started and calls:
                self._started = True
                await self._announce(phrase_list(calls[0].tool_name))
            yield delta

    def async_add_delta_content_stream(self, agent_id, stream):
        return self._log.async_add_delta_content_stream(agent_id, self._stream(stream))
