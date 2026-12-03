#!/usr/bin/env python3
"""
Patches Mesa for Adreno 735:
1. Keeps Adreno 735 (chip_id *43030b00) on its native a7xx_735 / a7xx_gen3
   magic_regs (prevents GPU hang / FPS 0), while renaming FD735 -> FD732.
2. Applies the u_gralloc UBWC detection fix (removes legacy 'gmsm' magic check
   in src/util/u_gralloc/u_gralloc_fallback.c) so Android/Winlator swapchain
   buffers render properly instead of black/distorted output.
"""
import os
import re
import sys


def patch_freedreno_devices(path: str) -> None:
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()

    gpuid_re = re.compile(
        r'GPUId\([^)]*(?:43030[bB]00|["\']FD735["\'])[^)]*\)',
        re.DOTALL,
    )
    m = gpuid_re.search(src)
    if not m:
        print("ERROR: FD735 / 43030b00 not found in freedreno_devices.py", file=sys.stderr)
        sys.exit(1)

    orig_gpuid = m.group(0)
    spoofed_gpuid = re.sub(
        r'(name\s*=\s*["\'])[^"\']*(["\'])',
        r'\g<1>FD732\g<2>',
        orig_gpuid,
    )

    if orig_gpuid != spoofed_gpuid:
        src = src[: m.start()] + spoofed_gpuid + src[m.end() :]
        print(f"Renamed in-place: {orig_gpuid.strip()} -> {spoofed_gpuid.strip()}")
    else:
        print("WARNING: name field in FD735 GPUId was not modified.")

    compile(src, path, "exec")
    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    print("Successfully patched freedreno_devices.py.")


def patch_u_gralloc_ubwc(mesa_root: str) -> None:
    gralloc_path = os.path.join(mesa_root, "src", "util", "u_gralloc", "u_gralloc_fallback.c")
    if not os.path.isfile(gralloc_path):
        print(f"WARNING: {gralloc_path} not found, skipping UBWC gralloc fix.")
        return

    with open(gralloc_path, "r", encoding="utf-8") as f:
        src = f.read()

    # Match the legacy gmsm magic check in fallback_gralloc_get_buffer_info
    gmsm_re = re.compile(
        r"if\s*\(\s*hnd->handle->numInts\s*>=\s*2\s*&&\s*hnd->handle->data\[hnd->handle->numFds\]\s*==\s*gmsm\s*\)"
    )
    if gmsm_re.search(src):
        src = gmsm_re.sub("if (hnd->handle->numInts >= 2)", src, count=1)
        with open(gralloc_path, "w", encoding="utf-8") as f:
            f.write(src)
        print("Applied u_gralloc UBWC detection fix (bypassed legacy gmsm check).")
    else:
        print("INFO: legacy gmsm check not found in u_gralloc_fallback.c (already patched or changed upstream).")


def main() -> None:
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <path/to/freedreno_devices.py>", file=sys.stderr)
        sys.exit(1)

    devices_py = os.path.abspath(sys.argv[1])
    patch_freedreno_devices(devices_py)

    # Derive Mesa root from .../src/freedreno/common/freedreno_devices.py
    mesa_root = os.path.abspath(os.path.join(os.path.dirname(devices_py), "..", "..", ".."))
    patch_u_gralloc_ubwc(mesa_root)


if __name__ == "__main__":
    main()
