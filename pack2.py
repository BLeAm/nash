#!/usr/bin/env python3
"""
-o: ชื่อ file output
--check: แค่เช็ค ไม่ write จริง
--size-limit: กำหนดขนาดไฟล์ output ไม่เกินเท่าไหร่ (KB)
--split-part: แยกเป็นกี่ไฟล์ (ยังไม่ implement)
--config / -c: config.json (ค่าเริ่มต้นคือ pack.json)
"""

import argparse
import fnmatch
import json
import os
import subprocess
from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path
from typing import List, Set


class RunMode(Enum):
    CHECK = auto()
    SIZE_LIMIT = auto()
    SPLIT_PART = auto()
    DEFAULT = auto()


@dataclass
class Config:
    prelude: str = ""
    include: List[str] = field(default_factory=list)
    exclude: List[str] = field(default_factory=list)
    output: str = "result.txt"


@dataclass
class FileModel:
    content: str = ""
    files: List[str] = field(default_factory=list)


def is_binary_file(path: str, sample_size: int = 8192) -> bool:
    if not os.path.isfile(path):
        return True
    try:
        with open(path, "rb") as f:
            bytes_read = f.read(sample_size)
        if not bytes_read:
            return False  # ไฟล์ว่างถือเป็น text file ได้
        for b in bytes_read:
            if b == 0:
                return True
            if b < 32 and b not in (9, 10, 13):
                return True
        return False
    except OSError:
        return True


def walk_dir_rec(root: str = ".") -> List[str]:
    result = []
    for dirpath, _, filenames in os.walk(root):
        for filename in filenames:
            full_path = os.path.join(dirpath, filename)
            norm_path = full_path.replace(os.sep, "/")
            if not norm_path.startswith("./"):
                norm_path = f"./{norm_path}"
            result.append(norm_path)
    return result


def glob_match(path: str, patterns: List[str]) -> bool:
    """เช็คว่า path ตรงกับ pattern ใด pattern หนึ่งใน patterns หรือไม่"""
    if not patterns:
        return False
    clean_path = path[2:] if path.startswith("./") else path
    for pat in patterns:
        norm_pat = pat if pat.startswith("./") else f"./{pat}"
        clean_pat = pat[2:] if pat.startswith("./") else pat
        if fnmatch.fnmatch(path, norm_pat) or fnmatch.fnmatch(clean_path, clean_pat):
            return True
    return False


def glob_filter(all_files: List[str], patterns: List[str]) -> Set[str]:
    return {f for f in all_files if glob_match(f, patterns)}


def run_git_cmd(args: List[str]) -> str:
    try:
        res = subprocess.run(
            args,
            capture_output=True,
            text=True,
            check=False,
        )
        return res.stdout.strip() if res.returncode == 0 else ""
    except OSError:
        return ""


def write_header(rfile: str, config: Config) -> None:
    branch = run_git_cmd(["git", "branch", "--show-current"])
    ghash = run_git_cmd(["git", "rev-parse", "--short", "HEAD"])
    header = (
        f"{config.prelude}\n"
        "Each file's content separated by a #=========== (filename) ======== comment.\n\n"
        f"#branch: {branch}\n"
        f"#hash: {ghash}\n"
    )
    with open(rfile, "w", encoding="utf-8") as f:
        f.write(header)


def write_main_list(file_models: List[FileModel], base_rfile: str, config: Config) -> None:
    p = Path(base_rfile)
    total = len(file_models)
    for i, fm in enumerate(file_models):
        out_name = f"{p.stem}_{i + 1}of{total}{p.suffix}"
        out_path = str(p.parent / out_name) if str(p.parent) != "." else out_name

        write_header(out_path, config)
        with open(out_path, "a", encoding="utf-8") as f:
            f.write(f"\n#files: {', '.join(fm.files)}\n")
            f.write(fm.content)
        print(f"Wrote: {out_path}")


def read_text_safe(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def main() -> None:
    parser = argparse.ArgumentParser(description="Pack files into a single text file.")
    parser.add_argument("-o", dest="output", help="ชื่อ file output")
    parser.add_argument("-c", "--config", dest="config", default="pack.json", help="config file (default: pack.json)")
    parser.add_argument("--check", action="store_true", help="แค่เช็ค ไม่ write จริง")
    parser.add_argument("--size-limit", dest="size_limit", type=int, default=0, help="กำหนดขนาดไฟล์ output ไม่เกินเท่าไหร่ (KB)")
    parser.add_argument("--split-part", dest="split_part", type=int, default=0, help="แยกเป็นกี่ไฟล์ (ยังไม่ implement)")
    parser.add_argument("rest", nargs="*", help="glob patterns ของไฟล์ที่ต้องการ")
    args = parser.parse_args()

    # โหลด config (พร้อมแจ้งเตือนหากไฟล์มีปัญหา)
    config = Config(output="result.txt")
    config_path = Path(args.config)
    if config_path.is_file():
        try:
            with open(config_path, "r", encoding="utf-8-sig") as f:
                raw = json.load(f)
            config = Config(
                prelude=raw.get("prelude", ""),
                include=raw.get("include", []),
                exclude=raw.get("exclude", []),
                output=raw.get("output", "result.txt"),
            )
        except json.JSONDecodeError as e:
            print(f"[warn] Invalid JSON in {config_path}: {e}")
        except OSError as e:
            print(f"[warn] Cannot read {config_path}: {e}")

    # กำหนดชื่อไฟล์ output
    if args.output:
        rfile = args.output
    elif config.output:
        rfile = config.output
    else:
        rfile = "result.txt"

    # ค้นหาไฟล์
    all_files = walk_dir_rec(".")
    if args.rest:
        pat = [p if p.startswith("./") else f"./{p}" for p in args.rest]
        master_result = glob_filter(all_files, pat)
        config = Config()  # เคลียร์ config ตามโค้ดเดิม
    elif config.include:
        pat = [p if p.startswith("./") else f"./{p}" for p in config.include]
        master_result = glob_filter(all_files, pat)
    else:
        master_result = {f for f in all_files if not f.startswith("./.")}

    # กรองเฉพาะ text file และไม่อยู่ใน config.exclude
    files = sorted(
        f for f in master_result
        if not (is_binary_file(f) or glob_match(f, config.exclude))
    )

    # คำนวณ total_size ให้เหมือนกับ pack2.nash
    total_size = 0
    for f in files:
        try:
            total_size += os.path.getsize(f)
        except OSError:
            pass

    size_limit = args.size_limit * 1024
    split_part = args.split_part

    if args.check:
        mode = RunMode.CHECK
    elif size_limit > 0:
        mode = RunMode.SIZE_LIMIT
    elif split_part > 0:
        mode = RunMode.SPLIT_PART
    else:
        mode = RunMode.DEFAULT

    if mode == RunMode.CHECK:
        if files:
            print(" - " + "\n - ".join(files))
        print(f"\n Including {len(files)} file(s) and will write to: {rfile}")

    elif mode == RunMode.SIZE_LIMIT:
        main_list: List[FileModel] = []
        curr = FileModel()
        for f in files:
            data = read_text_safe(f)
            chunk = f"\n#========== begin - {f} ============\n{data}\n#========== end - {f} ============\n"
            if curr.content and (len(curr.content) + len(chunk) > size_limit):
                main_list.append(curr)
                curr = FileModel()
            curr.content += chunk
            curr.files.append(f)

        if curr.content:
            main_list.append(curr)
        write_main_list(main_list, rfile, config)

    elif mode == RunMode.SPLIT_PART:
        pass  # ยังไม่ implement ตามโค้ดเดิม

    else:
        write_header(rfile, config)
        w_data = f"\n#files: {', '.join(files)}\n"
        for f in files:
            header = f"\n#========== begin - {f} ============\n"
            footer = f"\n#========== end - {f} ============\n"
            data = read_text_safe(f)
            w_data += f"{header}{data}{footer}"
        with open(rfile, "a", encoding="utf-8") as out:
            out.write(w_data)
        print(f"Wrote: {len(files)} file(s) into -> {rfile}")


if __name__ == "__main__":
    main()
    import sys
    sys.stdin.readline()
