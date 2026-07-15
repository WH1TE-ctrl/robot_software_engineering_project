from pathlib import Path

for path in Path("scripts").glob("*.sh"):
    data = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    path.write_bytes(data)
    print("fixed", path)
