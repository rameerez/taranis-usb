#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a private USB test image. This script never opens a USB device."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "build"
REV = "a3977e14519e4cff8d1feb96445655465797908b"
ARCHIVE_HASH = "7d9c78b85f0896cbf72b03dab49c027e7a0d6770813dae9cb86fcd9dca9560ec"
URL = f"https://codeload.github.com/libopencm3/libopencm3/tar.gz/{REV}"
FLAGS = [
    "--target=arm-none-eabi", "-mcpu=cortex-m3", "-mthumb", "-ffreestanding",
    "-fno-builtin", "-mno-unaligned-access", "-Os", "-fdata-sections",
    "-ffunction-sections", "-fno-unwind-tables", "-fno-asynchronous-unwind-tables",
    "-Wall", "-DSTM32F2", "-std=gnu11",
]


def run(*cmd, **kwargs):
    subprocess.run([str(x) for x in cmd], check=True, **kwargs)


def tool(name):
    for base in ("/opt/homebrew/opt", "/usr/local/opt"):
        for package in ("llvm", "lld"):
            candidate = Path(base) / package / "bin" / name
            if candidate.is_file():
                return candidate
    if path := shutil.which(name):
        return Path(path)
    if name == "ld.lld" and shutil.which("rustc"):
        root = subprocess.check_output(["rustc", "--print", "sysroot"], text=True).strip()
        for candidate in Path(root).glob("lib/rustlib/*/bin/rust-lld"):
            return candidate
    raise SystemExit(f"Cannot locate {name}. Install LLVM, Clang and LLD as described in README.md.")


def fetch_library(work):
    archive = OUT / "library.tar.gz"
    if not archive.is_file():
        print(f"Downloading libopencm3 at {REV}…")
        with urllib.request.urlopen(URL, timeout=40) as response:
            data = response.read(8 * 1024 * 1024)
        if hashlib.sha256(data).hexdigest() != ARCHIVE_HASH:
            raise SystemExit("Unexpected libopencm3 archive. Stopping before extraction.")
        archive.write_bytes(data)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVE_HASH:
        raise SystemExit("Invalid cached library.tar.gz. Inspect it and remove it before retrying.")
    with tarfile.open(archive, "r:gz") as source:
        for member in source:
            if not (member.isfile() or member.isdir()):
                raise SystemExit("Unexpected archive member.")
            source.extract(member, work, filter="data")
    lib = work / f"libopencm3-{REV}"
    run(sys.executable, "scripts/irq2nvic_h", "./include/libopencm3/stm32/f2/irq.json", cwd=lib)
    return lib


def compile_image(work):
    cc, ld, copy = (tool(k) for k in ("clang", "ld.lld", "llvm-objcopy"))
    lib = fetch_library(work)
    inputs = [lib / "lib/usb" / f"{stem}.c" for stem in (
        "usb", "usb_standard", "usb_control", "usb_dwc_common", "usb_f107"
    )]
    inputs += [lib / "lib/stm32/common/rcc_common_all.c", ROOT / "firmware/main.c"]
    objects = []
    for src in inputs:
        obj = work / (src.stem + ".o")
        run(cc, *FLAGS, "-I", ROOT / "firmware/include", "-I", lib / "include",
            "-c", src, "-o", obj)
        objects.append(obj)
    elf = work / "pad.elf"
    extra = ["-flavor", "gnu"] if ld.name == "rust-lld" else []
    run(ld, *extra, "-m", "armelf", "-T", ROOT / "firmware/sram.ld",
        "--gc-sections", *objects, "-o", elf)
    image = work / "pad.bin"
    run(copy, "-O", "binary", elf, image)
    data = image.read_bytes()
    if not 64 < len(data) <= 16384 or len(data) % 4:
        raise SystemExit("Image size or alignment is outside the loader limits.")
    digest = hashlib.sha256(data).hexdigest()
    elf.replace(OUT / "pad.elf")
    image.replace(OUT / "pad.bin")
    (OUT / "pad.sha256").write_text(digest + "\n")
    print(f"Local build ready. {len(data)} bytes. SHA-256 {digest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-test", action="store_true", required=True,
                        help="Use 1209:0001 only for private testing on your own hardware.")
    parser.parse_args()
    if not hasattr(tarfile, "data_filter"):
        raise SystemExit("Use Python 3.12 or later.")
    os.umask(0o077)
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        compile_image(Path(tmp))
