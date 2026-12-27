from __future__ import annotations

import asyncio


class FramingError(ValueError):
    pass


async def read_framed_message(reader: asyncio.StreamReader, framing: str, *, max_size: int) -> bytes | None:
    """Read one framed TCP message. Returns None on clean EOF before next frame."""
    framing = (framing or "length_prefixed").lower()
    if framing == "raw":
        data = await reader.read(max_size + 1)
        if not data:
            return None
        if len(data) > max_size:
            raise FramingError("Trame TCP trop grande")
        # raw mode: one message per connection/read-until-EOF
        # drain remaining if any
        while True:
            chunk = await reader.read(max_size + 1 - len(data))
            if not chunk:
                break
            data += chunk
            if len(data) > max_size:
                raise FramingError("Trame TCP trop grande")
        return data

    if framing == "newline":
        data = await reader.readline()
        if not data:
            return None
        if len(data) > max_size:
            raise FramingError("Trame TCP trop grande")
        return data.rstrip(b"\r\n")

    if framing == "length_prefixed":
        header = await reader.readexactly(4)
        length = int.from_bytes(header, "big")
        if length <= 0 or length > max_size:
            raise FramingError("Longueur de trame TCP invalide")
        data = await reader.readexactly(length)
        return data

    raise FramingError(f"Mode de framing inconnu: {framing}")
