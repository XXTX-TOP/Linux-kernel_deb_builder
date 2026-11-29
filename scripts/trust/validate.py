"""Check a real SBOM pair against pinned SPDX and CycloneDX schemas, with offline reference resolution."""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

from jsonschema import Draft7Validator
from referencing import Registry, Resource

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


def validate(spdx, cyclonedx):
    sp = json.loads(spdx.read_text())
    cd = json.loads(cyclonedx.read_text())
    version = cd["specVersion"]
    if sp.get("spdxVersion") != "SPDX-2.3" or version not in VERSIONS:
        raise ValueError("Unsupported SBOM specification")
    schema = verified_schema(
        SPDX, "spdx-schema.json", "239208b7ac287b3cf5d9a9af23f9d69863971102a5e1587a27a398b43490b89b"
    )
    Draft7Validator(schema, registry=Registry()).validate(sp)
    schemas = {
        n: verified_schema(CDX.format(version=version), n, expected)
        for n, expected in VERSIONS[version].items()
    }
    registry = Registry().with_resources(
        ("http://cyclonedx.org/schema/" + n, Resource.from_contents(s)) for n, s in schemas.items()
    )
    Draft7Validator(schemas[f"bom-{version}.schema.json"], registry=registry).validate(cd)
    print(f"Validated {spdx.name} (SPDX 2.3) and {cyclonedx.name} (CycloneDX {version})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spdx", type=Path)
    parser.add_argument("cyclonedx", type=Path)
    validate(**vars(parser.parse_args()))
