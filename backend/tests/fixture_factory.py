"""Generates small valid and invalid sample files on demand (no binary fixtures in Git)."""

from __future__ import annotations

import io
import os
import struct
import wave
from typing import Literal

import av
from PIL import Image


def txt_bytes(words: int = 120, topic: str = "cats") -> bytes:
    sentence = f"The {topic} sat quietly and watched the garden. "
    text = (sentence * (words // 8 + 1)).split()[:words]
    return (" ".join(text) + "\n").encode("utf-8")


def pdf_bytes(pages: int = 3, words_per_page: int = 60) -> bytes:
    """A minimal valid PDF whose pages contain extractable text."""
    objects: list[bytes] = []
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(pages))
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {pages} >>".encode())
    for i in range(pages):
        page_obj = 3 + 2 * i
        content_obj = page_obj + 1
        objects.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                f"/Resources << /Font << /F1 {3 + 2 * pages} 0 R >> >> /Contents {content_obj} 0 R >>"
            ).encode()
        )
        text = " ".join(f"page{i + 1}word{w}" for w in range(words_per_page))
        stream = f"BT /F1 10 Tf 40 700 Td ({text}) Tj ET".encode()
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for n, body in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(f"{n} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n".encode())
    out.write(b"0000000000 65535 f \n")
    for off in offsets:
        out.write(f"{off:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return out.getvalue()


def image_only_pdf_bytes() -> bytes:
    """A valid one-page PDF with no text at all."""
    return pdf_bytes(pages=1, words_per_page=0).replace(b"( ) Tj", b"() Tj")


def encrypted_pdf_bytes() -> bytes:
    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter()
    for page in PdfReader(io.BytesIO(pdf_bytes(1))).pages:
        writer.add_page(page)
    writer.encrypt("secret", algorithm="RC4-128")
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


ImageFormat = Literal["PNG", "JPEG", "WEBP"]


def image_bytes(
    fmt: ImageFormat = "PNG", size: tuple[int, int] = (64, 64), color: tuple[int, int, int] = (200, 120, 40)
) -> bytes:
    img = Image.new("RGB", size, color)
    for x in range(0, size[0], 8):  # simple pattern so images are not blank
        for y in range(0, size[1], 8):
            if (x // 8 + y // 8) % 2:
                img.putpixel((x, y), (255 - color[0], 255 - color[1], 255 - color[2]))
    out = io.BytesIO()
    img.save(out, format=fmt)
    return out.getvalue()


def oversized_png_bytes(min_bytes: int = 5 * 1024 * 1024 + 1024) -> bytes:
    side = 1
    while side * side * 3 < min_bytes:
        side += 64
    img = Image.frombytes("RGB", (side, side), os.urandom(side * side * 3))
    out = io.BytesIO()
    img.save(out, format="PNG", compress_level=0)
    return out.getvalue()


def truncated_png_bytes() -> bytes:
    return image_bytes("PNG")[:60]


def executable_disguised_as_image() -> bytes:
    return b"MZ\x90\x00\x03\x00\x00\x00" + b"\x00" * 500


def wav_bytes(seconds: float = 2.0, rate: int = 8000) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        frames = int(seconds * rate)
        w.writeframes(struct.pack("<h", 0) * frames)
    return out.getvalue()


def mp3_bytes(seconds: float = 2.0, rate: int = 44100) -> bytes:
    out = io.BytesIO()
    with av.open(out, "w", format="mp3") as container:
        stream = container.add_stream("libmp3lame", rate=rate)
        stream.layout = "mono"
        resampler = av.AudioResampler(format=stream.format.name, layout="mono", rate=rate)
        samples = 1152
        total = int(seconds * rate)
        pts = 0
        while pts < total:
            frame = av.AudioFrame(format="s16", layout="mono", samples=samples)
            frame.planes[0].update(bytes(samples * 2))
            frame.sample_rate = rate
            frame.pts = pts
            for rf in resampler.resample(frame):
                for packet in stream.encode(rf):
                    container.mux(packet)
            pts += samples
        for packet in stream.encode(None):
            container.mux(packet)
    return out.getvalue()


def mp4_bytes(
    seconds: float = 2.0, codec: str = "libx264", fps: int = 5, size: tuple[int, int] = (64, 64)
) -> bytes:
    out = io.BytesIO()
    with av.open(out, "w", format="mp4") as container:
        stream = container.add_stream(codec, rate=fps)
        stream.width, stream.height = size
        stream.pix_fmt = "yuv420p"
        for i in range(max(1, int(seconds * fps))):
            frame = av.VideoFrame(size[0], size[1], "rgb24")
            shade = (i * 13) % 255
            frame.planes[0].update(bytes([shade, 100, 200 - shade % 100]) * (size[0] * size[1]))
            frame = frame.reformat(format="yuv420p")
            frame.pts = i
            for packet in stream.encode(frame):
                container.mux(packet)
        for packet in stream.encode(None):
            container.mux(packet)
    return out.getvalue()
