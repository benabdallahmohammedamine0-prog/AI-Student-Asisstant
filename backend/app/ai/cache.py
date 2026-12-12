"""Cache key for AI generations (spec §8.7)."""

import hashlib
import json


def generation_cache_key(
    *, file_sha256: str, task: str, parameters: dict, prompt_version: str, model: str
) -> str:
    """SHA-256 of everything that can change the output.

    Parameters are serialised with sorted keys so {"a":1,"b":2} and {"b":2,"a":1}
    give the same key.
    """
    material = json.dumps(
        {
            "file": file_sha256,
            "task": task,
            "params": parameters,
            "prompt_version": prompt_version,
            "model": model,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(material.encode()).hexdigest()
