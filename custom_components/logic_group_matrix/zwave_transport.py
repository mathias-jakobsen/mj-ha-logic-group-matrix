"""Optimized Z-Wave JS transport with per-node queuing, coalescing, and LED caching."""

from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass, field
import logging
from typing import TYPE_CHECKING

from homeassistant.exceptions import HomeAssistantError

from .const import (
    CC_CONFIGURATION,
    CC_SWITCH_COLOR,
    DEFAULT_LEGACY_TWO_STEP_RESET,
    DEFAULT_MAX_CONCURRENT_NODES,
    DEFAULT_OVERLAY_PACING_MS,
    DEFAULT_STATUS_PACING_MS,
    DOMAIN,
    LED_MODE_OVERRIDE,
    PARAM_CENTRAL_SCENE,
    PARAM_DEBOUNCE_TIME,
    PARAM_ENHANCED_LED,
    PARAM_GLOBAL_RGB_LEVEL,
    PARAM_HOLD_THRESHOLD,
    PARAM_LED_INDICATION_ENDPOINTS,
    PARAM_PRESS_THRESHOLD,
    ZWAVE_JS_DOMAIN,
)
from .led import LedCommand, clamp_int
from .profiles import MatrixDeviceProfile

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

type BatchResult = tuple[int, int, int]  # (commands_sent, commands_skipped, commands_failed)


@dataclass(slots=True)
class TransportConfig:
    """Runtime transport tuning parameters."""

    overlay_pacing_ms: int = DEFAULT_OVERLAY_PACING_MS
    status_pacing_ms: int = DEFAULT_STATUS_PACING_MS
    max_concurrent_nodes: int = DEFAULT_MAX_CONCURRENT_NODES
    legacy_two_step_reset: bool = DEFAULT_LEGACY_TWO_STEP_RESET


@dataclass(slots=True)
class TransportStats:
    """Diagnostic traffic statistics for Z-Wave optimization visibility."""

    commands_sent: int = 0
    commands_skipped_cache: int = 0
    commands_coalesced: int = 0
    commands_failed: int = 0
    external_invalidations: int = 0
    config_parameters_sent: int = 0

    def as_dict(self) -> dict[str, int]:
        """Serialize stats to a plain dictionary."""
        return {
            "commands_sent": self.commands_sent,
            "commands_skipped_cache": self.commands_skipped_cache,
            "commands_coalesced": self.commands_coalesced,
            "commands_failed": self.commands_failed,
            "external_invalidations": self.external_invalidations,
            "config_parameters_sent": self.config_parameters_sent,
        }


@dataclass(slots=True)
class _HighPriorityJob:
    """High-priority interactive LED job (overlays / direct feedback)."""

    commands: dict[int, LedCommand]
    force: bool
    future: asyncio.Future[BatchResult] | None = None


@dataclass(slots=True)
class _DeviceWorkerState:
    """Per-node queue, latest-wins coalescing buffer, and worker handle."""

    high_queue: deque[_HighPriorityJob] = field(default_factory=deque)
    pending_status: dict[int, tuple[LedCommand, bool]] = field(default_factory=dict)
    status_waiters: list[asyncio.Future[BatchResult]] = field(default_factory=list)
    wake_event: asyncio.Event = field(default_factory=asyncio.Event)
    task: asyncio.Task[None] | None = None


class ZwaveLedTransport:
    """Per-node prioritized Z-Wave CC 51 transport with caching and global concurrency control."""

    def __init__(
        self,
        hass: HomeAssistant,
        config: TransportConfig | None = None,
    ) -> None:
        """Initialize the transport engine."""
        self._hass = hass
        self._config = config or TransportConfig()
        self._global_semaphore = asyncio.Semaphore(
            max(1, self._config.max_concurrent_nodes)
        )
        self._workers: dict[str, _DeviceWorkerState] = {}
        self._last_sent_leds: dict[str, dict[int, LedCommand]] = {}
        self._in_flight_cc51: dict[str, int] = {}
        self._unavailable_devices: set[str] = set()
        self._stats = TransportStats()
        self._closed = False

    @property
    def config(self) -> TransportConfig:
        """Return active transport configuration."""
        return self._config

    @property
    def stats(self) -> TransportStats:
        """Return traffic statistics."""
        return self._stats

    @property
    def last_sent_leds(self) -> dict[str, dict[int, LedCommand]]:
        """Return read-only view of cached last-sent LED commands."""
        return self._last_sent_leds

    def update_config(self, config: TransportConfig) -> None:
        """Update transport pacing and concurrency settings live."""
        concurrency_changed = (
            config.max_concurrent_nodes != self._config.max_concurrent_nodes
        )
        self._config = config
        if concurrency_changed:
            self._global_semaphore = asyncio.Semaphore(
                max(1, config.max_concurrent_nodes)
            )

    def is_in_flight(self, device_id: str) -> bool:
        """Return True while this transport is actively invoking CC 51 on device_id."""
        return self._in_flight_cc51.get(device_id, 0) > 0

    def is_endpoint_standalone_override(self, device_id: str, endpoint: int) -> bool:
        """Return True if the last sent command on endpoint was a temporary direct override."""
        last_command = self._last_sent_leds.get(device_id, {}).get(endpoint)
        return last_command is not None and last_command.mode == LED_MODE_OVERRIDE

    def invalidate_cache(
        self,
        device_id: str,
        endpoints: list[int] | set[int] | None = None,
        *,
        external: bool = False,
    ) -> None:
        """Invalidate cached LED state for a device or subset of endpoints."""
        device_cache = self._last_sent_leds.get(device_id)
        if not device_cache:
            return
        if endpoints is None:
            if device_cache:
                device_cache.clear()
                if external:
                    self._stats.external_invalidations += 1
        else:
            removed_any = False
            for endpoint in endpoints:
                if endpoint in device_cache:
                    del device_cache[endpoint]
                    removed_any = True
            if removed_any and external:
                self._stats.external_invalidations += 1

    def cancel_pending_status(
        self,
        device_id: str,
        endpoints: set[int] | None = None,
    ) -> None:
        """Drop pending low-priority status LED updates for a device (or specific endpoints)."""
        worker = self._workers.get(device_id)
        if worker is None or not worker.pending_status:
            return
        if endpoints is None:
            self._stats.commands_coalesced += len(worker.pending_status)
            worker.pending_status.clear()
        else:
            for endpoint in endpoints:
                if endpoint in worker.pending_status:
                    del worker.pending_status[endpoint]
                    self._stats.commands_coalesced += 1

    async def async_remove_device(self, device_id: str) -> None:
        """Stop and remove worker task and caches for a removed Matrix device."""
        worker = self._workers.pop(device_id, None)
        self._last_sent_leds.pop(device_id, None)
        self._in_flight_cc51.pop(device_id, None)
        self._unavailable_devices.discard(device_id)

        if worker is None:
            return

        while worker.high_queue:
            job = worker.high_queue.popleft()
            if job.future is not None and not job.future.done():
                job.future.set_result((0, 0, 0))
        for waiter in worker.status_waiters:
            if not waiter.done():
                waiter.set_result((0, 0, 0))
        worker.status_waiters.clear()
        worker.pending_status.clear()

        if worker.task is not None and not worker.task.done():
            worker.task.cancel()
            await asyncio.gather(worker.task, return_exceptions=True)

    async def async_send_high_priority(
        self,
        device_id: str,
        commands: dict[int, LedCommand],
        *,
        force: bool = False,
        wait: bool = True,
    ) -> BatchResult:
        """Enqueue a high-priority LED update (overlay / immediate interactive feedback)."""
        if self._closed or not commands:
            return (0, 0, 0)

        # High-priority commands supersede any queued status updates for the same endpoints.
        self.cancel_pending_status(device_id, set(commands.keys()))

        worker = self._ensure_worker(device_id)
        loop = asyncio.get_running_loop()
        future: asyncio.Future[BatchResult] | None = (
            loop.create_future() if wait else None
        )
        worker.high_queue.append(
            _HighPriorityJob(commands=dict(commands), force=force, future=future)
        )
        worker.wake_event.set()
        if future is not None:
            return await future
        return (0, 0, 0)

    async def async_send_status(
        self,
        device_id: str,
        commands: dict[int, LedCommand],
        *,
        force: bool = False,
        wait: bool = True,
    ) -> BatchResult:
        """Coalesce and enqueue a normal-priority status LED update."""
        if self._closed or not commands:
            return (0, 0, 0)

        worker = self._ensure_worker(device_id)
        for endpoint, command in commands.items():
            existing = worker.pending_status.get(endpoint)
            if existing is not None:
                self._stats.commands_coalesced += 1
                existing_force = existing[1]
                worker.pending_status[endpoint] = (command, force or existing_force)
            else:
                worker.pending_status[endpoint] = (command, force)

        future: asyncio.Future[BatchResult] | None = None
        if wait:
            future = asyncio.get_running_loop().create_future()
            worker.status_waiters.append(future)

        worker.wake_event.set()
        if future is not None:
            return await future
        return (0, 0, 0)

    async def async_configure_device(
        self,
        device_id: str,
        profile: MatrixDeviceProfile,
        *,
        decouple_outputs: bool = True,
        enable_central_scene: bool = True,
        enable_enhanced_led: bool = True,
        disable_local_led_indication: bool = True,
        debounce_ms: int | None = None,
        press_threshold_ms: int | None = None,
        hold_threshold_ms: int | None = None,
    ) -> list[dict[str, int]]:
        """Apply model-safe Z-Wave configuration parameters to a Matrix controller."""
        parameters_to_set: list[tuple[int, int]] = []

        if decouple_outputs:
            # ZRB5120: Parameters 1, 2, 3, 4 = 0.
            # ZDB5100: ONLY Parameter 1 = 0 (Parameters 2-4 are dimmer timings and mode!).
            for parameter_number in profile.decouple_parameters:
                parameters_to_set.append((parameter_number, 0))

        if enable_central_scene:
            parameters_to_set.append((PARAM_CENTRAL_SCENE, 1))

        if enable_enhanced_led and profile.supports_enhanced_led:
            parameters_to_set.append((PARAM_ENHANCED_LED, 1))

        if disable_local_led_indication:
            for parameter_number in PARAM_LED_INDICATION_ENDPOINTS:
                parameters_to_set.append((parameter_number, 0))

        if debounce_ms is not None:
            parameters_to_set.append(
                (PARAM_DEBOUNCE_TIME, clamp_int(int(round(debounce_ms / 10)), 1, 255))
            )
        if press_threshold_ms is not None:
            parameters_to_set.append(
                (
                    PARAM_PRESS_THRESHOLD,
                    clamp_int(int(round(press_threshold_ms / 10)), 1, 255),
                )
            )
        if hold_threshold_ms is not None:
            parameters_to_set.append(
                (
                    PARAM_HOLD_THRESHOLD,
                    clamp_int(int(round(hold_threshold_ms / 10)), 1, 255),
                )
            )

        applied: list[dict[str, int]] = []
        pacing_seconds = max(0.0, self._config.status_pacing_ms / 1000.0)
        semaphore = self._global_semaphore
        async with semaphore:
            for index, (parameter, value) in enumerate(parameters_to_set):
                try:
                    await self._hass.services.async_call(
                        ZWAVE_JS_DOMAIN,
                        "set_config_parameter",
                        {
                            "parameter": parameter,
                            "value": value,
                        },
                        target={"device_id": device_id},
                        blocking=True,
                    )
                except Exception as err:  # noqa: BLE001
                    self._stats.commands_failed += 1
                    raise HomeAssistantError(
                        translation_domain=DOMAIN,
                        translation_key="zwave_transmission_failed",
                        translation_placeholders={
                            "device_id": device_id,
                            "error": str(err),
                        },
                    ) from err

                self._stats.config_parameters_sent += 1
                applied.append({"parameter": parameter, "value": value})
                if pacing_seconds > 0 and index < len(parameters_to_set) - 1:
                    await asyncio.sleep(pacing_seconds)

        # Invalidate LED cache after hardware reconfiguration so next update syncs cleanly.
        self.invalidate_cache(device_id)
        return applied

    async def async_set_global_rgb_level(
        self,
        device_id: str,
        red: int,
        green: int,
        blue: int,
    ) -> None:
        """Set Parameter 14 (4-byte global RGB level) in a single Z-Wave packet."""
        red_level = clamp_int(int(red), 0, 255)
        green_level = clamp_int(int(green), 0, 255)
        blue_level = clamp_int(int(blue), 0, 255)
        # Manual: Byte 1 = Red (bits 24-31), Byte 2 = Green (16-23), Byte 3 = Blue (8-15), Byte 4 = 0.
        packed_value = (red_level << 24) | (green_level << 16) | (blue_level << 8)
        semaphore = self._global_semaphore
        async with semaphore:
            try:
                await self._hass.services.async_call(
                    ZWAVE_JS_DOMAIN,
                    "invoke_cc_api",
                    {
                        "command_class": CC_CONFIGURATION,
                        "method_name": "set",
                        "parameters": [
                            {
                                "parameter": PARAM_GLOBAL_RGB_LEVEL,
                                "value": packed_value,
                                "valueSize": 4,
                                "valueFormat": 1,
                            }
                        ],
                    },
                    target={"device_id": device_id},
                    blocking=True,
                )
            except Exception as err:  # noqa: BLE001
                self._stats.commands_failed += 1
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="zwave_transmission_failed",
                    translation_placeholders={
                        "device_id": device_id,
                        "error": str(err),
                    },
                ) from err
            self._stats.config_parameters_sent += 1

    async def async_shutdown(self) -> None:
        """Cancel all device workers and resolve pending waiters cleanly."""
        self._closed = True
        tasks: list[asyncio.Task[None]] = []
        for worker in self._workers.values():
            while worker.high_queue:
                job = worker.high_queue.popleft()
                if job.future is not None and not job.future.done():
                    job.future.set_result((0, 0, 0))
            for waiter in worker.status_waiters:
                if not waiter.done():
                    waiter.set_result((0, 0, 0))
            worker.status_waiters.clear()
            worker.pending_status.clear()
            if worker.task is not None and not worker.task.done():
                worker.task.cancel()
                tasks.append(worker.task)

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self._workers.clear()

    def _ensure_worker(self, device_id: str) -> _DeviceWorkerState:
        """Get or create the background worker for a specific Matrix device."""
        worker = self._workers.get(device_id)
        if worker is None:
            worker = _DeviceWorkerState()
            self._workers[device_id] = worker
        if worker.task is None or worker.task.done():
            task_name = f"logic_group_matrix_worker_{device_id}"
            create_background = getattr(
                self._hass, "async_create_background_task", None
            )
            if callable(create_background):
                worker.task = create_background(
                    self._device_worker_loop(device_id, worker),
                    name=task_name,
                )
            else:
                worker.task = asyncio.create_task(
                    self._device_worker_loop(device_id, worker),
                    name=task_name,
                )
        return worker

    async def _device_worker_loop(
        self,
        device_id: str,
        worker: _DeviceWorkerState,
    ) -> None:
        """Process high-priority overlays first, then coalesced status LED batches."""
        try:
            while not self._closed:
                if not worker.high_queue and not worker.pending_status:
                    worker.wake_event.clear()
                    await worker.wake_event.wait()
                    continue

                if worker.high_queue:
                    job = worker.high_queue.popleft()
                    result = await self._execute_batch(
                        device_id=device_id,
                        items=[
                            (endpoint, command, job.force)
                            for endpoint, command in sorted(job.commands.items())
                        ],
                        pacing_ms=self._config.overlay_pacing_ms,
                    )
                    if job.future is not None and not job.future.done():
                        job.future.set_result(result)
                    continue

                if worker.pending_status:
                    snapshot = sorted(worker.pending_status.items())
                    worker.pending_status.clear()
                    waiters = list(worker.status_waiters)
                    worker.status_waiters.clear()
                    result = await self._execute_batch(
                        device_id=device_id,
                        items=[
                            (endpoint, pair[0], pair[1]) for endpoint, pair in snapshot
                        ],
                        pacing_ms=self._config.status_pacing_ms,
                    )
                    for waiter in waiters:
                        if not waiter.done():
                            waiter.set_result(result)
        except asyncio.CancelledError:
            return
        except Exception:  # noqa: BLE001
            _LOGGER.exception(
                "Unhandled exception in Logic Group Matrix worker for device %s",
                device_id,
            )
            while worker.high_queue:
                job = worker.high_queue.popleft()
                if job.future is not None and not job.future.done():
                    job.future.set_result((0, 0, 1))
            for waiter in worker.status_waiters:
                if not waiter.done():
                    waiter.set_result((0, 0, 1))
            worker.status_waiters.clear()

    async def _execute_batch(
        self,
        device_id: str,
        items: list[tuple[int, LedCommand, bool]],
        pacing_ms: int,
    ) -> BatchResult:
        """Transmit only changed endpoints under the global concurrency semaphore."""
        device_cache = self._last_sent_leds.setdefault(device_id, {})
        to_send: list[tuple[int, LedCommand, LedCommand | None]] = []
        skipped_count = 0

        for endpoint, command, force in items:
            previous = device_cache.get(endpoint)
            if (
                not force
                and previous is not None
                and previous.wire_signature == command.wire_signature
            ):
                skipped_count += 1
                self._stats.commands_skipped_cache += 1
                continue
            to_send.append((endpoint, command, previous))

        if not to_send:
            return (0, skipped_count, 0)

        sent_count = 0
        failed_count = 0
        pacing_seconds = max(0.0, pacing_ms / 1000.0)
        semaphore = self._global_semaphore

        async with semaphore:
            for index, (endpoint, command, previous) in enumerate(to_send):
                needs_two_step = (
                    self._config.legacy_two_step_reset
                    and command.is_permanent
                    and previous is not None
                    and (previous.mode == LED_MODE_OVERRIDE or previous.blink)
                )

                try:
                    if needs_two_step:
                        await self._invoke_cc51(
                            device_id,
                            endpoint,
                            command.to_override_reset_parameters(),
                        )
                        self._stats.commands_sent += 1
                        sent_count += 1
                        if pacing_seconds > 0:
                            await asyncio.sleep(pacing_seconds)

                    await self._invoke_cc51(
                        device_id, endpoint, command.to_cc_parameters()
                    )
                    self._stats.commands_sent += 1
                    sent_count += 1
                    device_cache[endpoint] = command

                    if device_id in self._unavailable_devices:
                        self._unavailable_devices.discard(device_id)
                        _LOGGER.info(
                            "Communication restored with Logic Group Matrix device %s",
                            device_id,
                        )
                except Exception as err:  # noqa: BLE001
                    self._stats.commands_failed += 1
                    failed_count += 1
                    # Never poison cache on failure so the next update retries cleanly.
                    device_cache.pop(endpoint, None)
                    if device_id not in self._unavailable_devices:
                        self._unavailable_devices.add(device_id)
                        _LOGGER.warning(
                            "Failed sending CC 51 LED update to Logic Group Matrix device %s endpoint %s: %s",
                            device_id,
                            endpoint,
                            err,
                        )
                    else:
                        _LOGGER.debug(
                            "Repeated CC 51 LED error on Matrix device %s endpoint %s: %s",
                            device_id,
                            endpoint,
                            err,
                        )

                if pacing_seconds > 0 and index < len(to_send) - 1:
                    await asyncio.sleep(pacing_seconds)

        return (sent_count, skipped_count, failed_count)

    async def _invoke_cc51(
        self,
        device_id: str,
        endpoint: int,
        parameters: list[dict[str, int]],
    ) -> None:
        """Invoke zwave_js.invoke_cc_api for Command Class 51 while marking device in-flight."""
        self._in_flight_cc51[device_id] = self._in_flight_cc51.get(device_id, 0) + 1
        try:
            await self._hass.services.async_call(
                ZWAVE_JS_DOMAIN,
                "invoke_cc_api",
                {
                    "command_class": CC_SWITCH_COLOR,
                    "endpoint": endpoint,
                    "method_name": "set",
                    "parameters": parameters,
                },
                target={"device_id": device_id},
                blocking=True,
            )
        finally:
            remaining = self._in_flight_cc51.get(device_id, 1) - 1
            if remaining <= 0:
                self._in_flight_cc51.pop(device_id, None)
            else:
                self._in_flight_cc51[device_id] = remaining
