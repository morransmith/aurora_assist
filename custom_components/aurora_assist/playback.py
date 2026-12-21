"""Resolve a local announcement endpoint per request. Never target by area."""

import asyncio
import logging
from io import BytesIO

import mutagen
from homeassistant.components import tts
from homeassistant.components.assist_pipeline import async_get_pipeline
from homeassistant.components.assist_satellite.const import DATA_COMPONENT
from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.helpers import entity_registry as er

_LOGGER = logging.getLogger(__name__)


def _player(hass, sid):
    registry = er.async_get(hass)
    entry = registry.async_get(sid)
    if not entry or not entry.device_id:
        return None
    players = []
    for item in er.async_entries_for_device(registry, entry.device_id):
        if item.domain != "media_player" or item.disabled:
            continue
        state = hass.states.get(item.entity_id)
        if (
            state
            and state.attributes.get("supported_features", 0)
            & MediaPlayerEntityFeature.MEDIA_ANNOUNCE
        ):
            players.append(state)
    if len(players) != 1 or players[0].state in ("unknown", "unavailable", "off"):
        return None
    return players[0].entity_id


def _duration(data):
    try:
        seconds = mutagen.File(BytesIO(data)).info.length
        if 0 < seconds < float("inf"):
            return seconds
    except (mutagen.MutagenError, AttributeError, ValueError, OSError):
        pass
    return None


async def announce(hass, request, phrase, config):
    sid = request.satellite_id
    try:
        player = _player(hass, sid)
        if not player:
            _LOGGER.warning("No unique announcement player on device of %s", sid)
            return
        satellite = hass.data[DATA_COMPONENT].get_entity(sid)
        if satellite is None:
            return
        pipeline = async_get_pipeline(hass, satellite._resolve_pipeline())
        if not pipeline.tts_engine:
            return
        options = {"voice": pipeline.tts_voice} if pipeline.tts_voice else {}
        options.update(satellite.tts_options or {})
        media = tts.generate_media_source_id(
            hass,
            phrase,
            engine=pipeline.tts_engine,
            language=pipeline.tts_language,
            options=options,
            cache=config["cache"],
        )
        seconds = config["duration"]
        if config["automatic"]:
            async with asyncio.timeout(config["tts_timeout"]):
                _, data = await tts.async_get_media_source_audio(hass, media)
                if not data:
                    return
                measured = await hass.async_add_executor_job(_duration, data)
                if measured is not None:
                    seconds = min(measured, config["max_duration"])
        if _player(hass, sid) != player:
            return
        _LOGGER.debug("Announcement %s -> %s, estimated %.2fs", sid, player, seconds)
        async with asyncio.timeout(config["play_timeout"]):
            await hass.services.async_call(
                "media_player",
                "play_media",
                {
                    "entity_id": player,
                    "media_content_type": "music",
                    "media_content_id": media,
                    "announce": True,
                },
                blocking=True,
                context=request.context,
            )
        await asyncio.sleep(seconds + config["margin"])
    except Exception:
        _LOGGER.warning("Skipped preamble on %s", sid, exc_info=True)
