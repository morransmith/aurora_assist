"""HA configuration, shared preferences and optional per-satellite profiles."""

import probatio
from homeassistant.config_entries import ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    NumberSelector,
    NumberSelectorMode,
    TextSelector,
)

from . import DOMAIN
from .phrases import DEFAULTS, PHRASE_LISTS, parse_phrases, settings


class AuroraFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return AuroraOptionsFlow()

    async def async_step_user(self, user_input=None):
        return await self._source(user_input, None)

    async def async_step_reconfigure(self, user_input=None):
        return await self._source(user_input, self._get_reconfigure_entry())

    async def _source(self, data, entry):
        reg = er.async_get(self.hass)
        errors = {}
        if data:
            item = reg.async_get(data["source"])
            if (
                item
                and item.domain == "conversation"
                and item.platform == "llama_cpp"
                and not item.disabled
            ):
                if not entry or item.unique_id != entry.unique_id:
                    await self.async_set_unique_id(item.unique_id)
                    self._abort_if_unique_id_configured()
                if entry:
                    return self.async_update_reload_and_abort(
                        entry, unique_id=item.unique_id, data=data
                    )
                return self.async_create_entry(title="Aurora Assist", data=data)
            errors["source"] = "invalid"
        current = entry and reg.async_get_entity_id(
            "conversation", "llama_cpp", entry.unique_id
        )
        field = (
            probatio.Required("source", default=current)
            if current
            else probatio.Required("source")
        )
        return self.async_show_form(
            step_id="reconfigure" if entry else "user",
            errors=errors,
            data_schema=probatio.Schema(
                {
                    field: EntitySelector(
                        {
                            "filter": {
                                "domain": "conversation",
                                "integration": "llama_cpp",
                            }
                        }
                    )
                }
            ),
        )


def seconds(minimum=0, maximum=30):
    return NumberSelector(
        {
            "min": minimum,
            "max": maximum,
            "step": 0.05,
            "unit_of_measurement": "s",
            "mode": NumberSelectorMode.BOX,
        }
    )


class AuroraOptionsFlow(OptionsFlow):
    _sid = None

    async def async_step_init(self, user_input=None):
        return self.async_show_menu(
            step_id="init", menu_options=["general", "satellite", "restore"]
        )

    async def async_step_general(self, user_input=None):
        return self._edit(user_input, None)

    async def async_step_satellite(self, user_input=None):
        if user_input:
            self._sid = user_input["satellite"]
            return self.async_show_menu(
                step_id="profile", menu_options=["custom", "inherit"]
            )
        return self.async_show_form(
            step_id="satellite",
            data_schema=probatio.Schema(
                {
                    probatio.Required("satellite"): EntitySelector(
                        {"filter": {"domain": "assist_satellite"}}
                    )
                }
            ),
        )

    async def async_step_custom(self, user_input=None):
        return self._edit(user_input, self._sid)

    async def async_step_inherit(self, user_input=None):
        if user_input is None:
            return self.async_show_form(
                step_id="inherit",
                data_schema=probatio.Schema({}),
                description_placeholders={"speaker": self._sid},
            )
        return self._save({}, self._sid)

    async def async_step_restore(self, user_input=None):
        if user_input is not None:
            return self._save(DEFAULTS, None)
        return self.async_show_form(step_id="restore", data_schema=probatio.Schema({}))

    def _save(self, values, sid):
        options = dict(self.config_entry.options)
        if sid:
            profiles = dict(options.get("speakers", {}))
            if values:
                profiles[sid] = values
            else:
                profiles.pop(sid, None)
            options["speakers"] = profiles
        else:
            options.update(values)
        return self.async_create_entry(title="", data=options)

    def _edit(self, data, sid):
        values = settings(self.config_entry.options, sid)
        for key in PHRASE_LISTS:
            values[key] = "\n".join(values[key])
        errors = {}
        if data is not None:
            values.update(data)
            lists = {key: parse_phrases(values[key]) for key in PHRASE_LISTS}
            errors = {
                key: "empty_phrases" for key, phrases in lists.items() if not phrases
            }
            if not errors:
                return self._save(values | lists, sid)

        selectors = {
            "enabled": BooleanSelector(),
            **{key: TextSelector({"multiline": True}) for key in PHRASE_LISTS},
            "randomize": BooleanSelector(),
            "cache": BooleanSelector(),
            "automatic": BooleanSelector(),
            "margin": seconds(0, 10),
            "duration": seconds(),
            "max_duration": seconds(0.1),
            "tts_timeout": seconds(0.1, 60),
            "play_timeout": seconds(0.1, 60),
        }
        schema = {
            probatio.Required(k, default=values[k]): v for k, v in selectors.items()
        }
        return self.async_show_form(
            step_id="custom" if sid else "general",
            errors=errors,
            description_placeholders={"speaker": sid} if sid else {},
            data_schema=probatio.Schema(schema),
        )
