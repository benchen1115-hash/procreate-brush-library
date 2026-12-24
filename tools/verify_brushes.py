"""驗證產生的 .brush / .brushset 結構是否符合 Procreate 格式。

預期的筆刷名稱與合輯清單直接從 make_brushes.py 讀入，避免兩邊規格不同步。
"""
import io, plistlib, sys, zipfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_brushes import ATELIER, ATLAS, BRUSHES, CATS, CHRISTMAS, CHRISTMAS_STAMPS, LAB, STARTER, STUDIO  # noqa: E402

FAIL = 0
STAMP_NAMES = {b["name"] for b in BRUSHES if b["id"] in CHRISTMAS_STAMPS}


def check(cond, msg):
    global FAIL
    if not cond:
        FAIL += 1
        print(f"  [FAIL] {msg}")


def verify_stamp_spacing(name, brush):
    if name in STAMP_NAMES:
        spacing = brush.get("plotSpacing")
        check(isinstance(spacing, float) and 0 < spacing <= 1.0,
              f"{name} 的印章間距超出範圍：{spacing}")
        check(brush.get("plotJitter") == 0.0, f"{name} 的印章不應有間距抖動")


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
        verify_stamp_spacing(got, brush)

        shape = Image.open(io.BytesIO(z.read("Shape.png")))
        check(shape.mode == "L", f"Shape.png mode={shape.mode}")
        check(shape.size[0] == shape.size[1], f"Shape.png 非正方形 {shape.size}")
        lo, hi = shape.getextrema()
        check(hi > 0, "Shape.png 全黑（畫不出東西）")
        check(lo < 255, "Shape.png 全白（會蓋滿畫布）")

        thumb = Image.open(io.BytesIO(z.read("QuickLook/Thumbnail.png")))
        check(thumb.mode == "RGBA", f"縮圖 mode={thumb.mode}")
        check(thumb.getchannel("A").getextrema()[1] > 0, "縮圖全透明")


def verify_brushset(path: Path, expected_names: list[str]):
    print(f"- {path.name}")
    data = path.read_bytes()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        check("brushset.plist" in z.namelist(), "缺少 brushset.plist")
        pl = plistlib.loads(z.read("brushset.plist"))
        folders = pl.get("brushes", [])
        check(len(folders) == len(expected_names),
              f"應列 {len(expected_names)} 支，實際 {len(folders)}")
        check(len(set(folders)) == len(folders), "UUID 重複")
        seen = []
        for f in folders:
            prefix = f + "/"
            check(prefix + "Brush.archive" in z.namelist(), f"{f} 缺 Brush.archive")
            root = plistlib.loads(z.read(prefix + "Brush.archive"))
            objs = root["$objects"]
            name = objs[objs[1]["name"].data]
            seen.append(name)
            verify_stamp_spacing(name, objs[1])
        print(f"    名稱：{pl.get('name')}")
        print(f"    內含：{'、'.join(seen)}")
        check(sorted(seen) == sorted(expected_names),
              "合輯內容與預期的筆刷清單不符")
        # 每支也要檢查 Shape 存在
        for f in folders:
            check(f + "/Shape.png" in z.namelist(), f"{f} 缺 Shape.png")


def main():
    expected = {b["id"]: b["name"] for b in BRUSHES}
    brushes = sorted((ROOT / "brushes").glob("*.brush"))
    check(len(brushes) == len(BRUSHES),
          f"應有 {len(BRUSHES)} 個 .brush，實際 {len(brushes)}")
    for p in brushes:
        verify_brush(p.read_bytes(), expected.get(p.stem, "（未定義）"), p.name)

    # 全集
    verify_brushset(
        ROOT / "brushes" / "brushroom-collection.brushset",
        [b["name"] for b in BRUSHES],
    )

    # 入門合輯
    verify_brushset(
        ROOT / "brushes" / "brushroom-starter.brushset",
        [expected[i] for i in STARTER if i in expected],
    )
    verify_brushset(ROOT / "brushes" / "nib-studio.brushset",
                    [expected[i] for i in STUDIO])
    verify_brushset(ROOT / "brushes" / "nib-lab.brushset", [expected[i] for i in LAB])
    verify_brushset(ROOT / "brushes" / "nib-atelier.brushset", [expected[i] for i in ATELIER])
    verify_brushset(ROOT / "brushes" / "nib-atlas.brushset", [expected[i] for i in ATLAS])
    christmas_set = ROOT / "brushes" / "nib-christmas.brushset"
    verify_brushset(christmas_set, [expected[i] for i in CHRISTMAS])
    with zipfile.ZipFile(christmas_set) as bundle:
        folders = plistlib.loads(bundle.read("brushset.plist"))["brushes"]
        for brush_id, folder in zip(CHRISTMAS, folders):
            with zipfile.ZipFile(ROOT / "brushes" / f"{brush_id}.brush") as single:
                check(all(bundle.read(f"{folder}/{member}") == single.read(member)
                          for member in single.namelist()),
                      f"聖誕合輯與單支筆刷 {brush_id} 的內容不一致")

    # 各分類合輯
    order = ["水彩", "鉛筆素描", "漫畫網點", "植物印章", "其他"]
    slug = {"水彩": "watercolor", "鉛筆素描": "pencil", "漫畫網點": "halftone",
            "植物印章": "botanical", "其他": "misc"}
    for cat in order:
        ids = [b["id"] for b in BRUSHES if CATS.get(b["id"]) == cat]
        if not ids:
            continue
        verify_brushset(ROOT / "brushes" / f"brushroom-{slug[cat]}.brushset",
                        [expected[i] for i in ids])

    # 分類完整性：每支筆刷都要有分類
    for b in BRUSHES:
        check(b["id"] in CATS, f"{b['id']} 沒有分類")

    # 不應殘留多餘的合輯
    expected_sets = {"brushroom-collection.brushset", "brushroom-starter.brushset",
                     "nib-studio.brushset", "nib-lab.brushset", "nib-atelier.brushset",
                     "nib-atlas.brushset", "nib-christmas.brushset"}
    order = ["水彩", "鉛筆素描", "漫畫網點", "植物印章", "其他"]
    slug = {"水彩": "watercolor", "鉛筆素描": "pencil", "漫畫網點": "halftone",
            "植物印章": "botanical", "其他": "misc"}
    for cat in order:
        if any(CATS.get(b["id"]) == cat for b in BRUSHES):
            expected_sets.add(f"brushroom-{slug[cat]}.brushset")
    actual_sets = {p.name for p in (ROOT / "brushes").glob("*.brushset")}
    for extra in sorted(actual_sets - expected_sets):
        check(False, f"多餘的合輯 {extra}")

    print()
    print("全部通過" if FAIL == 0 else f"{FAIL} 項失敗")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
