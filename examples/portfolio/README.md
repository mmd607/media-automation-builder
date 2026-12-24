# Example: posters, carousels and videos for a portfolio

The request was: a poster, a GitHub cover, a carousel and a short video for my projects, one of them also in Persian. All
numbers in `items.csv` are copied from the README of the repository they describe. `prepare_assets.py` cut one readable
panel out of each benchmark figure.

```bash
python ../../skill/media-automation-builder/scripts/new_project.py --kind both --name portfolio --out ../../../portfolio-media
cp recipe.yaml items.csv ../../../portfolio-media/ && cp assets/* ../../../portfolio-media/assets/
cd ../../../portfolio-media && python -m mediakit render && python -m mediakit sheet
```
