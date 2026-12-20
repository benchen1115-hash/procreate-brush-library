"""驗證產生的 .brush / .brushset 結構是否符合 Procreate 格式。"""
import io, plistlib, sys, zipfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
FAIL = 0


def check(cond, msg):
    global FAIL
    if not cond:
        FAIL += 1
        print(f"  [FAIL] {msg}")


def verify_brush(data: bytes, expected_name: str, label: str):
    print(f"- {label}")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        check("Brush.archive" in names, f"缺少 Brush.archive（有 {names}）")
        check("Shape.png" in names, "缺少 Shape.png")
        check("QuickLook/Thumbnail.png" in names, "缺少 QuickLook 縮圖")

        root = plistlib.loads(z.read("Brush.archive"))
        check(root.get("$archiver") == "NSKeyedArchiver", "$archiver 不是 NSKeyedArchiver")
        objs = root["$objects"]
        brush = objs[1]
        cls = objs[brush["$class"].data]
        check(cls["$classname"] == "SilicaBrush", f"類別是 {cls['$classname']}")
        got = objs[brush["name"].data]
        check(got == expected_name, f"名稱是 {got!r}，預期 {expected_name!r}")
        for key in ("plotSpacing", "maxSize", "maxOpacity", "dynamicsPressureSize"):
            check(key in brush, f"缺少參數 {key}")
        check(isinstance(brush["plotSpacing"], (int, float)), "plotSpacing 不是數值")

        shape = Image.open(io.BytesIO(z.read("Shape.png")))
        check(shape.mode == "L", f"Shape.png mode={shape.mode}")
        check(shape.size[0] == shape.size[1], f"Shape.png 非正方形 {shape.size}")
        lo, hi = shape.getextrema()
        check(hi > 0, "Shape.png 全黑（畫不出東西）")
        check(lo < 255, "Shape.png 全白（會蓋滿畫布）")

        thumb = Image.open(io.BytesIO(z.read("QuickLook/Thumbnail.png")))
        check(thumb.mode == "RGBA", f"縮圖 mode={thumb.mode}")
        check(thumb.getchannel("A").getextrema()[1] > 0, "縮圖全透明")


def main():
    brushes = sorted((ROOT / "brushes").glob("*.brush"))
    check(len(brushes) == 6, f"應有 6 個 .brush，實際 {len(brushes)}")
    expected = {
        "morning-wash": "晨霧水彩", "graphite": "石墨手稿", "halftone": "復古漫畫網點",
        "fern": "林間蕨葉", "peach-bloom": "蜜桃暈染", "paper-grain": "柔光紙紋",
    }
    for p in brushes:
        verify_brush(p.read_bytes(), expected.get(p.stem, "?"), p.name)

    print("- brushroom-collection.brushset")
    data = (ROOT / "brushes" / "brushroom-collection.brushset").read_bytes()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        check("brushset.plist" in z.namelist(), "缺少 brushset.plist")
        pl = plistlib.loads(z.read("brushset.plist"))
        check(pl.get("name") == "筆刷小室精選六款", f"合輯名稱 {pl.get('name')!r}")
        folders = pl.get("brushes", [])
        check(len(folders) == 6, f"應列 6 支，實際 {len(folders)}")
        seen_names = []
        for f in folders:
            prefix = f + "/"
            check(prefix + "Brush.archive" in z.namelist(), f"{f} 缺 Brush.archive")
            root = plistlib.loads(z.read(prefix + "Brush.archive"))
            objs = root["$objects"]
            seen_names.append(objs[objs[1]["name"].data])
        print(f"    內含：{'、'.join(seen_names)}")
        check(len(set(folders)) == 6, "UUID 重複")

    print()
    print("全部通過" if FAIL == 0 else f"{FAIL} 項失敗")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
