import json
from pathlib import Path
from database import init_db, add_memory, get_memories


def seed_demo():
    init_db()
    sample = json.loads(Path(__file__).with_name("data").joinpath("sample_memories.json").read_text(encoding="utf-8"))
    existing = {(m["content"], m["source"]) for m in get_memories()}
    for memory in sample:
        key = (memory["content"], memory["source"])
        if key not in existing:
            add_memory(*key)
            existing.add(key)


if __name__ == "__main__":
    seed_demo()
    print("Example memories loaded.")
