"""Read a source-built OpenWrt kernel's exact package ABI from the authenticated rootfs."""

import re
import tarfile
from pathlib import PurePosixPath

DATABASES = {"lib/apk/db/installed": "apk", "usr/lib/opkg/status": "opkg", "lib/opkg/status": "opkg"}


def database(rootfs):
    found = []
    with tarfile.open(rootfs, "r|gz") as archive:
        for member in archive:
            name = str(PurePosixPath(member.name))
            if name not in DATABASES:
                continue
            if not member.isfile() or not 0 < member.size <= 32 * 1024**2:
                raise ValueError("Unsafe native installed package database")
            found.append((DATABASES[name], archive.extractfile(member).read().decode()))
    if len(found) != 1:
        raise ValueError("Expected one native installed package database")
    return found[0]


def versions(kernel):
    version, release, abi = (str(kernel[key]) for key in ("version", "release", "vermagic"))
    if (
        not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}", version)
        or not re.fullmatch(r"[0-9]+", release)
        or not re.fullmatch(r"[a-f0-9]{32}", abi)
    ):
        raise ValueError("Invalid native kernel package identity")
    return {f"{version}~{abi}-r{release}", f"{version}-{release}-{abi}"}


def installed_packages(format_name, text):
    apk = format_name == "apk"
    names = ("P", "V", "A", "D") if apk else ("Package", "Version", "Architecture", "Depends")
    packages = {}
    for block in text.strip().split("\n\n"):
        values = {}
        for line in block.splitlines():
            key, _, value = line.partition(":")
            if key in names or key == "Status":
                if key in values:
                    raise ValueError("Duplicate native package field")
                values[key] = value.strip()
        if not apk and not values.get("Status", "").endswith(" installed"):
            continue
        pkg, version = (values[key] for key in names[:2])
        if (
            not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+@-]*", pkg)
            or not re.fullmatch(r"[^\s]+", version)
            or pkg in packages
        ):
            raise ValueError("Invalid or duplicate native installed package")
        packages[pkg] = (version, values.get(names[2]), values.get(names[3], ""))
    return packages


def package_evidence(format_name, text, kernel, architecture):
    packages = installed_packages(format_name, text)
    if "kernel" not in packages:
        raise ValueError("Rootfs is missing the native kernel package")
    actual, arch, _ = packages["kernel"]
    if actual not in versions(kernel) or arch != architecture:
        raise ValueError("Rootfs kernel package does not match the source ABI or architecture")
    module_packages = 0
    for name, (_, _, deps) in packages.items():
        if name.startswith("kmod-"):
            restrictions = re.findall(r"(?:^|[\s,])kernel(?:\s*\(\s*=\s*|=)([^\s,)]+)", deps)
            if restrictions and restrictions != [actual]:
                raise ValueError(f"Foreign kernel dependency in {name}")
            if restrictions:
                module_packages += 1
    if not module_packages:
        raise ValueError("No installed kernel module corroborates the package ABI")
    return (
        dict(
            format=format_name,
            name="kernel",
            version=actual,
            architecture=arch,
            bound_modules=module_packages,
        ),
        "".join(f"{name} - {packages[name][0]}\n" for name in sorted(packages)),
    )


def inspect(firmware, indexed, row, info, profile):
    prefix = row["image_prefix"]
    name = prefix + "-rootfs.tar.gz"
    if name not in indexed or not (firmware / "source.config").is_file():
        raise ValueError("Missing authenticated full rootfs or source configuration")
    commit = (firmware / "source-commit").read_text().strip()
    if not re.fullmatch("[a-f0-9]{40}", commit) or info["build"] != profile["version_code"]:
        raise ValueError("Invalid verified source build identity")
    fmt, text = database(firmware / name)
    package, manifest = package_evidence(fmt, text, info["kernel"], profile["arch_packages"])
    (firmware / "resolved-packages.txt").write_text(manifest)
    return {
        "source_commit": commit,
        "kernel_package": package,
        "rootfs_sha256": indexed[name]["sha256"],
        "upstream_kernel": profile["linux_kernel"],
        "upstream_kmod_abi_matches": info["kernel"] == profile["linux_kernel"],
    }
