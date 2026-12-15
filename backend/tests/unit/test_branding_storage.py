"""Logo validation and the MinIO-or-local storage fallback."""

import asyncio
import base64

import pytest

from app.modules.branding import storage
from app.modules.branding.events import version_of

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def test_sniff_accepts_images_and_refuses_the_rest():
    assert storage.sniff(PNG) == ("image/png", "png")
    assert storage.sniff(b"\xff\xd8\xff\xe0" + b"\x00" * 10)[1] == "jpg"
    assert storage.sniff(b"RIFF\x00\x00\x00\x00WEBPVP8 ")[1] == "webp"
    for bad in (b"", b"<svg onload=alert(1)>", b"RIFF\x00\x00\x00\x00WAVE", PNG + b"\x00" * storage.MAX_BYTES):
        with pytest.raises(storage.LogoError):
            storage.sniff(bad)


def test_data_uri_is_decoded_and_validated():
    uri = "data:image/png;base64," + base64.b64encode(PNG).decode()
    assert storage.decode_data_uri(uri) == PNG
    with pytest.raises(storage.LogoError):
        storage.decode_data_uri("data:image/svg+xml;base64," + base64.b64encode(b"<svg/>").decode())
    with pytest.raises(storage.LogoError):
        storage.decode_data_uri("https://example.com/logo.png")


def test_falls_back_to_upload_folder_when_minio_is_down(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "UPLOAD_ROOT", tmp_path)

    def down(*_args):
        raise ConnectionError("minio down")

    monkeypatch.setattr(storage, "_s3_put", down)
    location = asyncio.run(storage.save_logo("schools/1", PNG))
    assert location.startswith("local:branding/schools/1/") and location.endswith(".png")
    assert asyncio.run(storage.read_logo(location)) == PNG
    asyncio.run(storage.delete_logo(location))
    assert asyncio.run(storage.read_logo(location)) is None


def test_uses_minio_when_available(monkeypatch):
    bucket = {}
    monkeypatch.setattr(storage, "_s3_put", lambda key, data, content_type: bucket.__setitem__(key, data))
    monkeypatch.setattr(storage, "_s3_get", lambda key: bucket[key])
    location = asyncio.run(storage.save_logo("platform", PNG))
    assert location.startswith("s3:branding/platform/")
    assert asyncio.run(storage.read_logo(location)) == PNG


def test_local_paths_cannot_escape_the_upload_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "UPLOAD_ROOT", tmp_path)
    assert asyncio.run(storage.read_logo("local:../../etc/passwd")) is None


def test_version_changes_with_each_upload():
    assert version_of(None) == "none"
    assert version_of("s3:branding/a.png") != version_of("s3:branding/b.png")
    assert version_of("local:branding/a.png") == version_of("s3:branding/a.png")  # sync keeps the cache valid
