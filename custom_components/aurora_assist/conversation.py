"""Delegate to Core's llama.cpp without modifying Core or registering a global hook."""

import random
from functools import partial

from homeassistant.components import conversation
from homeassistant.const import MATCH_ALL
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from .bridge import VoiceLog
from .phrases import settings
from .playback import announce


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Aurora(entry)])


class Aurora(conversation.ConversationEntity, conversation.AbstractConversationAgent):
    _attr_name = "Aurora Assist"
    _attr_supports_streaming = True
    _attr_supported_features = conversation.ConversationEntityFeature.CONTROL

    def __init__(self, entry):
        self._entry = entry
        self._positions = {}
        self._attr_unique_id = entry.entry_id

    @property
    def supported_languages(self):
        return MATCH_ALL

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        conversation.async_set_agent(self.hass, self._entry, self)

    async def async_will_remove_from_hass(self):
        conversation.async_unset_agent(self.hass, self._entry)
        await super().async_will_remove_from_hass()

    async def _async_handle_message(self, user_input, chat_log):
        source = er.async_get(self.hass).async_get_entity_id(
            "conversation", "llama_cpp", self._entry.unique_id
        )
        agent = conversation.async_get_agent(self.hass, source) if source else None
        if not agent or not agent.available:
            raise HomeAssistantError(
                "Aurora Assist: исходный агент llama.cpp недоступен"
            )
        sid = user_input.satellite_id
        config = settings(self._entry.options, sid)
        speak = None
        if sid and config["enabled"]:
            speak = partial(self._speak, user_input, config)
        chat_log = VoiceLog(chat_log, speak)
        return await agent._async_handle_message(user_input, chat_log)

    async def _speak(self, user_input, config, category):
        key = (user_input.satellite_id, category)
        phrases = tuple(config[category])
        if not phrases:
            return
        if config["randomize"]:
            phrase = random.choice(phrases)
        else:
            previous, index = self._positions.get(key, ((), 0))
            if previous != phrases:
                index = 0
            phrase = phrases[index]
            self._positions[key] = (phrases, (index + 1) % len(phrases))
        await announce(self.hass, user_input, phrase, config)
