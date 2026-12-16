from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import flet as ft


@dataclass
class MediaCommandEvent(ft.Event["RadioMediaSession"]):
    """Click on a notification/lock-screen/headset button: "next" or "previous"."""

    command: str = ""


@ft.control("RadioMediaSession")
class RadioMediaSession(ft.Service):
    """Flet service that controls the native Android Media3 radio player."""

    on_media_command: Optional[ft.EventHandler[MediaCommandEvent]] = None

    async def play(self, url: str, title: str = "RADIO-WORLD-FREE", country: str = "") -> None:
        if not isinstance(url, str) or not url.strip():
            raise ValueError("A non-empty radio stream URL is required")
        await self._invoke_method(
            "play",
            {
                "url": url.strip(),
                "title": str(title or "RADIO-WORLD-FREE"),
                "country": str(country or ""),
            },
        )

    async def pause(self) -> None:
        await self._invoke_method("pause")

    async def stop(self) -> None:
        await self._invoke_method("stop")

    async def request_notification_permission(self) -> str:
        """Android 13+: show the "Allow notifications?" dialog.

        Returns "granted", "denied", "not_required" (older Android) or similar.
        """
        result = await self._invoke_method("request_notification_permission", timeout=120)
        return str(result or "")

    async def notifications_enabled(self) -> bool:
        return bool(await self._invoke_method("notifications_enabled", timeout=10))

    async def open_notification_settings(self) -> None:
        await self._invoke_method("open_notification_settings", timeout=10)
