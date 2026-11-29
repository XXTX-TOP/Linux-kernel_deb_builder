"""Check a real SBOM pair against pinned SPDX and CycloneDX schemas, with offline reference resolution."""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

from jsonschema import Draft7Validator, RefResolver

SPDX = "https://raw.githubusercontent.com/spdx/spdx-spec/v2.3/schemas/"
CDX = "https://raw.githubusercontent.com/CycloneDX/specification/{version}/schema/"
JSF = "8bae002c25e723db7ee1f26afde680ae1a2b1a8f6b4b4b0fd65dc3becb090aae"
VERSIONS = {
    "1.6": {
        "bom-1.6.schema.json": "3e92dddbc30cf7f6a02b80f0942b1a4cfd4fb1c26f1dfc4310afa9d613cafb93",
        "spdx.schema.json": "baa9d3bd1ed57b6751b0887edead6b5063ff53ff7429cf85d476c6c94af0166e",
        "jsf-0.82.schema.json": JSF,
    },
    "1.7": {
        "bom-1.7.schema.json": "df472ef4aaf593904c479293723a1a5c191d6672715c93b3c0b5c318f3914221",
        "spdx.schema.json": "54a6288292bc6c90b0d3952f5f939f17436fa76704ffe68a46e5b78539c7cc1b",
        "jsf-0.82.schema.json": JSF,
        "cryptography-defs.schema.json": "018ea7f78b5208ec647cfd10f669cc9c26aba6aceb79c4da7f9c0ef4c99b60de",
    },
}


def verified_schema(base, name, digest):
    with urlopen(base + name, timeout=30) as response:
        raw = response.read(2**20)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"Official schema checksum mismatch: {name}")
    return json.loads(raw)


def validate_offline(schema, value, store):
    def unknown_reference(uri):
        raise ValueError(f"Unregistered schema reference: {uri}")

    # Ubuntu 24.04 ships jsonschema 4.10, whose offline resolver API is RefResolver.
    resolver = RefResolver.from_schema(
        schema, store=store, handlers={"http": unknown_reference, "https": unknown_reference}
    )
    Draft7Validator(schema, resolver=resolver).validate(value)


def validate(spdx, cyclonedx):
    sp = json.loads(spdx.read_text())
    cd = json.loads(cyclonedx.read_text())
    version = cd["specVersion"]
    if sp.get("spdxVersion") != "SPDX-2.3" or version not in VERSIONS:
        raise ValueError("Unsupported SBOM specification")
    schema = verified_schema(
        SPDX, "spdx-schema.json", "239208b7ac287b3cf5d9a9af23f9d69863971102a5e1587a27a398b43490b89b"
    )
    validate_offline(schema, sp, {})
    schemas = {
        n: verified_schema(CDX.format(version=version), n, expected)
        for n, expected in VERSIONS[version].items()
    }
    store = {"http://cyclonedx.org/schema/" + name: spec for name, spec in schemas.items()}
    validate_offline(schemas[f"bom-{version}.schema.json"], cd, store)
    print(f"Validated {spdx.name} (SPDX 2.3) and {cyclonedx.name} (CycloneDX {version})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spdx", type=Path)
    parser.add_argument("cyclonedx", type=Path)
    validate(**vars(parser.parse_args()))
