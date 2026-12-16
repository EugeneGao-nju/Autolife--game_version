# Autolife V2 supplemental art

Runtime PNGs derived from the three project-owner-approved GPT image sheets:

- V2-A01: river, shore, shallows and wooden bridge furniture.
- V2-A02: settlement warehouse, field growth states and market.
- V2-A03: trees, stump, logs, rocks, fence, rose plot and cottage.

The A01–A03 originals remain in the [project art library](https://drive.google.com/drive/folders/1ui72S_vSaIov4dpPB1mKOmfDaq_6LBY8).
A04–A11 are original GPT Image outputs from this Autolife art conversation.
Their style references in that library were 03, 05, 07, 11, 02, 06+13, 13
and the newly generated A04 respectively. Originals, checksums, a
[contact sheet](../sources/contact.png) and [crop table](../sources/atlas.tsv)
are retained alongside this directory. The five columns give sheet stem,
cell geometry, output stem, class, and trim bounds relative to the cell.
The texture class uses the full crop. Rebuild from assets/world-v2 with ImageMagick 7.

```sh
sha256sum -c sources/SHA256SUMS
while read -r sheet cell name kind bounds; do
  if [ "$kind" = texture ]; then
    magick "sources/$sheet.png" -crop "$cell" +repage -resize '128x128!' -strip "gpt/$name.png"
  else
    size=176
    if [ "$kind" = icon ]; then size=80; fi
    magick "sources/$sheet.png" -crop "$cell" +repage -crop "$bounds" +repage -resize "${size}x${size}>" -strip "gpt/$name.png"
  fi
done < sources/atlas.tsv
```

## V2 coverage

The long wall with a door is reproducible in server/play-v2.mjs,
暮钟庄园 (9,16) facing (9,17). This identifies a matching scene, not the
original screenshot's launch command. The separate 19-map preview and
standalone grass sandbox are outside the tested path.

| Source | Rendering and verification |
| --- | --- |
| A04 + A11 | Fixed walls, end caps, crossings, T joins, both axes of framed open/closed doors. Screenshots check both axes. Corners, T joins and ends use directional halves of A04 walls and the A11 pillar. Prefabricated corner, T and cap images remain reserved. |
| A05 + A01 | Projected oak, grass, slate, paving, soil, wet ground, sand, rock base, field and forest. Water and banks clipped to tiles. River and bridge exercised. |
| A06 | Four player directions. Farmer and sheep use two activity poses each. Remaining poses reserved. |
| A07 | Chair, desk, shelf, carpet, lamp, chest, well, workbench, firepit, ash and flames. Lit, stocked and burning states use separate images. Third flame reserved. |
| A08 + A03 | Manor, inn, stable, workshop, mansion, ruins, cottage, trees, resources, fence and roses. Mountain rock reuses stone. |
| A09 + A02 | Flowers, bush stages, wheat and pasture growth, warehouse, modular partition and market. Early flower stages shared. |
| A10 | Bag and tool icons including both bucket states. Wood placement reuses wood. Construction previews and thumbnails reuse world art. |

![Closed and open doors, furnished room, warehouse, settlement and bridge](../review.png)

These are center crops of 1280×800 Chromium captures, in reading order.
[Inventory](../inventory.png) shows the full interface. Loading all 114 PNGs
and checking the catalog does not establish visual quality in every pose,
rotation, lighting condition or occlusion. The browser navigation test follows 走廊 from (9,9), opens the Y door
at (16,10) from (15,10), continues to (23,14), then returns to 起居书房
before testing the X door.

![Y door, rotated partitions, junctions and ends](../walls.png)

Additional Chromium crops, left to right by row:

1. Closed and open Y door in the manor.
2. Warehouse default X run (5–7,12) and edited room after removing (7,12)
   and rotating three new segments with R at (9,10–12). Reload checks r=1.
3. Manor T at (16,32), missing +Y, and cross at (16,17).
4. Opposite X ends of the warehouse wall at y=7.

The 16-mask unit test includes synthetic corners, isolated posts and other
T orientations. Those cases are not claimed as visited in live maps.
Rotatable partitions use their stored axis, independently of fixed masonry.
Every possible furniture arrangement and occlusion still needs visual review.
A decode failure displays the asset ID and stops startup. No geometric
substitute is drawn. UI highlights, text, light and grid remain procedural.

Run from prototypes/phaser-spike with Node 24, client dependencies and Chromium.

```sh
node --test tests/{art-v2,world-v2,settlement}.test.mjs
node tests/world-v2-browser.mjs
NAV_ONLY=1 node tests/world-v2-browser.mjs
TERRAIN_ONLY=1 node tests/world-v2-browser.mjs
SETTLEMENT_ONLY=1 node tests/world-v2-browser.mjs
```
