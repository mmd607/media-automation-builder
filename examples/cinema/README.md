# Example: cinematic posters and an edit

Eight posters (`recipe.yaml`, `items.yaml`) and one 16-second edit (`edit.yaml`, `edit-items.yaml`).

```bash
python ../../skill/media-automation-builder/scripts/new_project.py --kind cinema --name films --out ../../../films
cp *.yaml ../../../films/ && cp assets/* ../../../films/assets/
cd ../../../films && python -m mediakit render && python -m mediakit render --recipe edit.yaml && python -m mediakit sheet
```

All photographs are real and public domain ([CC0](https://creativecommons.org/publicdomain/zero/1.0/)), from rawpixel.com, taken from the
WordPress themes Twenty Twenty-Four and Twenty Twenty-Five, whose readme files state source and licence. Among them:
totara tree at Porirua Harbour by Leslie Adkin (13029755), Evening Breeze by Asahachi Kono (14262995), the Parthenon by Rhomaides
Frères (13759051), Cliff Palace at Mesa Verde (8802835), marshland birds at Lake Havasu (8799403), hibiscus (8799471), coral at John
Pennekamp Reef (8799931), northern buttercups (8802603), meadow in Llano, Texas (8800058). The numbers are rawpixel image ids.
