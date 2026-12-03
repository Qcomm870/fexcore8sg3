#!/usr/bin/env python3
"""
Maps Adreno 735 (chip_id=0x43030B00) in Mesa's freedreno_devices.py
to the Adreno 732 / a7xx_gen2 device profile.
"""
import re
import sys

def main() -> None:
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <path/to/freedreno_devices.py>", file=sys.stderr)
        sys.exit(1)

    path = sys.argv[1]
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()

    # 1. Locate and remove the original FD735 GPUId entry (0x43030B00)
    a735_pattern = re.compile(
        r'^[ \t]*GPUId\(\s*chip_id\s*=\s*0x43030[bB]00\s*,\s*name\s*=\s*["\'][^"\']*["\']\s*\)\s*,?\s*\n?',
        re.MULTILINE,
    )
    if not a735_pattern.search(src):
        print("ERROR: Adreno 735 (0x43030B00) not found in freedreno_devices.py", file=sys.stderr)
        sys.exit(1)

    # Check if FD735 is the sole entry in its add_gpus([...], ...) block;
    # if so, remove the whole block so add_gpus([]) isn't left empty.
    solo_block_pattern = re.compile(
        r'add_gpus\(\[\s*\n[ \t]*GPUId\(\s*chip_id\s*=\s*0x43030[bB]00[^\)]*\)\s*,?\s*\n\s*\],\s*A6xxGPUInfo\([\s\S]*?\)\)\s*\n?',
        re.MULTILINE,
    )
    if solo_block_pattern.search(src):
        src = solo_block_pattern.sub("", src, count=1)
        print("Removed standalone FD735 add_gpus() block.")
    else:
        src = a735_pattern.sub("", src, count=1)
        print("Removed FD735 GPUId from multi-GPU add_gpus() block.")

    # 2. Insert 0x43030B00 into FD732's block if present, otherwise into a7xx_gen2 (FD725)
    target_entry = '    GPUId(chip_id=0x43030B00, name="FD732"),  # Adreno 735 spoofed as 732\n'

    fd732_match = re.search(r'(add_gpus\(\[\s*\n(?:[^\]]*?FD732[^\]]*?))(\],)', src, re.DOTALL)
    if fd732_match:
        insert_pos = fd732_match.end(1)
        src = src[:insert_pos] + target_entry + src[insert_pos:]
        print("Attached 0x43030B00 to existing FD732 block.")
    else:
        # Upstream Mesa main uses a7xx_gen2 / FD725 (same 768-ALU gen2 family as A732)
        gen2_match = re.search(
            r'(add_gpus\(\[\s*\n(?:[^\]]*?FD725[^\]]*?))(\],\s*A6xxGPUInfo\(\s*\n\s*CHIP\.A7XX,\s*\n\s*\[a7xx_base,\s*a7xx_gen2[^\]]*\])',
            src,
            re.DOTALL,
        )
        if not gen2_match:
            # Fallback: any FD725 add_gpus block
            gen2_match = re.search(r'(add_gpus\(\[\s*\n(?:[^\]]*?FD725[^\]]*?))(\],)', src, re.DOTALL)
        if not gen2_match:
            print("ERROR: Neither FD732 nor FD725 (a7xx_gen2) block found.", file=sys.stderr)
            sys.exit(1)
        insert_pos = gen2_match.end(1)
        src = src[:insert_pos] + target_entry + src[insert_pos:]
        print("Attached 0x43030B00 to a7xx_gen2 (FD725) block.")

    compile(src, path, "exec")
    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    print("Successfully patched freedreno_devices.py.")

if __name__ == "__main__":
    main()