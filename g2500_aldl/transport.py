"""Streaming UART-sample decoder translated from WinALDL's 0x421240 worker."""
from dataclasses import dataclass
from .decoder import FRAME_LENGTH, DecoderConfig, Snapshot, decode_frame

@dataclass(frozen=True)
class FrameEvent:
    payload: bytes
    received_length: int
    valid: bool
    error: str | None = None

class UARTFrameDecoder:
    """Feed bytes as delivered by a compatible WinALDL serial adapter.

    Each UART byte contributes ONE logical bit: 1 if bit4 is clear, otherwise 0.
    This is neither a generic 160-baud serial decoder nor an 8192-baud protocol.
    Frames are emitted at the NEXT sync delimiter, never on read timeouts.
    State survives arbitrary read/chunk boundaries. No checksum exists here.
    """
    def __init__(self, max_frame_bytes: int = 1024, frame_length: int = FRAME_LENGTH):
        if type(max_frame_bytes) is not int or max_frame_bytes < FRAME_LENGTH:
            raise ValueError('max_frame_bytes must be an integer >=23')
        if type(frame_length) is not int or frame_length not in (20,23) or frame_length>max_frame_bytes:
            raise ValueError('frame_length must be 20 or 23 and fit the buffer')
        self.frame_length = frame_length
        self.max_frame_bytes = max_frame_bytes
        self.reset()

    def reset(self) -> None:
        self._state = 0
        self._ones = 0
        self._value = 0
        self._pending = bytearray()
        self._length = 0

    @property
    def pending_bytes(self) -> int:
        return self._length

    def feed(self, samples: bytes | bytearray | memoryview) -> list[FrameEvent]:
        if not isinstance(samples, (bytes, bytearray, memoryview)):
            raise TypeError('samples must be bytes-like')
        events = []
        for sample in bytes(samples):
            bit = int((sample & 0x10) == 0)
            if bit:
                # Original worker uses a signed char counter; preserve wraparound.
                self._ones = ((self._ones + 1 + 128) % 256) - 128
                if self._ones > 8:
                    self._state = 1
            else:
                self._ones = 0
            if self._state == 1:
                if self._length:
                    valid = self._length == self.frame_length
                    error = None if valid else f'Expected {self.frame_length} bytes, received {self._length}'
                    if self._length > self.max_frame_bytes:
                        error = f'Frame exceeds buffer limit ({self._length} bytes)'
                    events.append(FrameEvent(bytes(self._pending), self._length, valid, error))
                    self._pending.clear()
                    self._length = 0
                self._state = 2
            elif self._state == 2:
                if not bit:
                    self._value = 0
                    self._state = 3
                else:
                    self._state = 0
            elif 3 <= self._state <= 10:
                self._value |= bit << (10 - self._state)
                if self._state == 10:
                    self._length += 1
                    if len(self._pending) < self.max_frame_bytes:
                        self._pending.append(self._value)
                    self._state = 2
                else:
                    self._state += 1
        return events

    def decode(self, samples: bytes, config: DecoderConfig | None = None) -> list[Snapshot]:
        """Convenience path; feed() exposes invalid-length events for diagnostics."""
        return [decode_frame(e.payload, config) for e in self.feed(samples) if e.valid]
