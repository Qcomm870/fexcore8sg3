#!/usr/bin/env python3
"""
Maps Adreno 735 (FD735 / *43030b00) in Mesa's freedreno_devices.py
to the Adreno 732 / a7xx_gen2 device profile.
"""
import re
import sys


def find_matching_paren(text: str, open_idx: int) -> int:
    depth = 0
    for i in range(open_idx, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return i
    return -1


def main() -> None:
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <path/to/freedreno_devices.py>", file=sys.stderr)
        sys.exit(1)

    path = sys.argv[1]
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()

    # 1. Locate FD735 GPUId(...) regardless of 0xffff prefix or extra args
    gpuid_re = re.compile(r'GPUId\([^)]*(?:43030[bB]00|["\']FD735["\'])[^)]*\)', re.DOTALL)
    m = gpuid_re.search(src)
    if not m:
        print("ERROR: FD735 / 43030b00 not found in freedreno_devices.py", file=sys.stderr)
        for idx, line in enumerate(src.splitlines(), 1):
            if "735" in line or "43030" in line.lower():
                print(f"  L{idx}: {line}", file=sys.stderr)
        sys.exit(1)

    orig_gpuid = m.group(0)
    print(f"Found A735 entry: {orig_gpuid.strip()}")

    # Keep original chip_id (e.g. 0xffff43030b00 or 0x43030b00), rename to FD732
    spoofed_gpuid = re.sub(
        r'(name\s*=\s*["\'])[^"\']*(["\'])',
        r'\g<1>FD732\g<2>',
        orig_gpuid,
    )

    # 2. Find the enclosing add_gpus([...], A6xxGPUInfo(...)) block
    add_start = src.rfind("add_gpus(", 0, m.start())
    if add_start == -1:
        print("ERROR: Enclosing add_gpus() not found for A735", file=sys.stderr)
        sys.exit(1)
    add_end = find_matching_paren(src, add_start + len("add_gpus"))
    if add_end == -1:
        print("ERROR: Unbalanced parentheses in A735 add_gpus()", file=sys.stderr)
        sys.exit(1)

    block = src[add_start : add_end + 1]
    # Count how many GPUId( entries are in this add_gpus block
    all_gpuids = list(re.finditer(r'GPUId\([^)]*\)', block, re.DOTALL))
    if len(all_gpuids) == 1:
        # Remove the entire add_gpus(...) block (plus trailing newline)
        tail = add_end + 1
        while tail < len(src) and src[tail] in " \t\r\n":
            if src[tail] == "\n":
                tail += 1
                break
            tail += 1
        src = src[:add_start] + src[tail:]
        print("Removed standalone FD735 add_gpus() block.")
    else:
        # Remove only this GPUId(...) line/entry from the list
        line_start = src.rfind("\n", 0, m.start()) + 1
        line_end = src.find("\n", m.end())
        if line_end == -1:
            line_end = len(src)
        else:
            line_end += 1
        src = src[:line_start] + src[line_end:]
        print("Removed FD735 GPUId from multi-GPU add_gpus() block.")

    # 3. Insert spoofed_gpuid into FD732 if present, otherwise FD725 / a7xx_gen2
    target_re = re.compile(
        r'(add_gpus\(\[\s*\n(?:[^\]]*?(?:FD732|FD725)[^\]]*?))(\s*\],)',
        re.DOTALL,
    )
    t = target_re.search(src)
    if not t:
        # Fallback: attach to a7xx_gen2 block even if named differently
        t = re.search(
            r'(add_gpus\(\[\s*\n[^\]]*?)(\s*\],\s*A6xxGPUInfo\([^\)]*a7xx_gen2)',
            src,
            re.DOTALL,
        )
    if not t:
        print("ERROR: Target FD732 / FD725 / a7xx_gen2 block not found.", file=sys.stderr)
        sys.exit(1)

    insert_pos = t.end(1)
    prefix = "" if src[insert_pos - 1] == "\n" else "\n"
    src = src[:insert_pos] + f"{prefix}    {spoofed_gpuid},  # A735 as A732\n" + src[insert_pos:]
    print(f"Inserted {spoofed_gpuid.strip()} into target a7xx_gen2/FD732 block.")

    compile(src, path, "exec")
    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    print("Successfully patched freedreno_devices.py.")


if __name__ == "__main__":
    main()
