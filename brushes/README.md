# 筆刷檔

本站 6 支筆刷皆為可直接匯入 iPad Procreate 的真實檔案：

| 檔案 | 筆刷名稱 | 分類 |
| --- | --- | --- |
| `morning-wash.brush` | 晨霧水彩 | 水彩 |
| `graphite.brush` | 石墨手稿 | 鉛筆素描 |
| `halftone.brush` | 復古漫畫網點 | 漫畫網點 |
| `fern.brush` | 林間蕨葉 | 植物印章 |
| `peach-bloom.brush` | 蜜桃暈染 | 水彩 |
| `paper-grain.brush` | 柔光紙紋 | 其他 |
| `brushroom-collection.brushset` | 筆刷小室精選六款（6 支合輯） | — |

## 檔案格式

- `.brush`：ZIP 內含 `Brush.archive`（NSKeyedArchiver 的 SilicaBrush 參數）、`Shape.png`（筆刷尖端遮罩，白=著墨）、`QuickLook/Thumbnail.png`。
- `.brushset`：多支筆刷的資料夾 + `brushset.plist` 清單。

## 重新產生

```bash
python tools/make_brushes.py    # 產生 6 支 .brush + 1 個合輯 .brushset
python tools/verify_brushes.py  # 結構驗證
```

筆刷尖端為程序化生成（numpy + PIL），參數定義在 `tools/make_brushes.py` 的 `BRUSHES` 陣列，
改名稱、調間距／壓力感應後重跑即可。

`tools/Seed.brush` 是修改用的真實 Procreate 範本，取自 [CSP2PC](https://github.com/Leon-Schoenbrunn/CSP2PC)
（MIT License，© Leon Schönbrunn）。產生的筆刷沿用其 `Brush.archive` 結構。
