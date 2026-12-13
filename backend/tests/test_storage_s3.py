"""S3 / Cloudflare R2 storage (ADR 0013). No network: botocore's Stubber checks the exact
requests boto3 would send to R2."""

import io

import pytest
from botocore.response import StreamingBody
from botocore.stub import Stubber

from app.core.config import Settings
from app.storage.base import StorageKeyError
from app.storage.factory import StorageConfigError, get_storage
from app.storage.s3 import S3Storage, make_s3_client

KEY = "pdf/ab/cd/" + "ab" + "c" * 62 + ".pdf"


def r2_client():
    return make_s3_client(
        endpoint_url="https://account.r2.cloudflarestorage.com",
        region="auto",
        access_key_id="test-key-id",
        secret_access_key="test-secret",
    )


def test_roundtrip_sends_the_expected_requests():
    client = r2_client()
    storage = S3Storage(client, "study-files")
    with Stubber(client) as stub:
        stub.add_response("put_object", {}, {"Bucket": "study-files", "Key": KEY, "Body": b"%PDF"})
        stub.add_response("head_object", {}, {"Bucket": "study-files", "Key": KEY})
        stub.add_response(
            "get_object",
            {"Body": StreamingBody(io.BytesIO(b"%PDF"), 4)},
            {"Bucket": "study-files", "Key": KEY},
        )
        stub.add_response("delete_object", {}, {"Bucket": "study-files", "Key": KEY})
        stub.add_client_error("head_object", "404", http_status_code=404)
        stub.add_client_error("get_object", "NoSuchKey", http_status_code=404)

        storage.save(KEY, b"%PDF")
        assert storage.exists(KEY)
        assert storage.read(KEY) == b"%PDF"
        storage.delete(KEY)
        assert not storage.exists(KEY)
        with pytest.raises(FileNotFoundError):
            storage.read(KEY)
        stub.assert_no_pending_responses()


def test_other_errors_are_not_hidden():
    client = r2_client()
    with Stubber(client) as stub:
        stub.add_client_error("head_object", "403", http_status_code=403)
        with pytest.raises(Exception, match="403"):
            S3Storage(client, "b").exists(KEY)


@pytest.mark.parametrize(
    "key", ["../outside.pdf", "pdf/../../x.pdf", "/abs.pdf", "pdf//x.pdf", "pdf\\x.pdf", ""]
)
def test_unsafe_keys_are_rejected_before_any_request(key):
    storage = S3Storage(object(), "b")  # any call on the client would fail
    with pytest.raises(StorageKeyError):
        storage.save(key, b"x")


def test_factory_refuses_incomplete_settings_instead_of_falling_back():
    with pytest.raises(StorageConfigError, match="S3_BUCKET.*S3_SECRET_ACCESS_KEY"):
        get_storage(
            Settings(
                storage_backend="s3",
                s3_endpoint_url="https://a.r2.cloudflarestorage.com",
                s3_access_key_id="id",
            )
        )


def test_factory_builds_an_r2_client():
    storage = get_storage(
        Settings(
            storage_backend="s3",
            s3_endpoint_url="https://account.r2.cloudflarestorage.com",
            s3_bucket="study-files",
            s3_access_key_id="id",
            s3_secret_access_key="secret",
        )
    )
    assert isinstance(storage, S3Storage) and storage.bucket == "study-files"
    assert storage.client.meta.endpoint_url == "https://account.r2.cloudflarestorage.com"
    assert storage.client.meta.region_name == "auto"
