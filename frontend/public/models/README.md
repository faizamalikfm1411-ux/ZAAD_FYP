# Dish 3D Models (`.glb`)

All active `.glb` files live in `frontend/public/models/` (excluded from Workbox precaching so the PWA shell stays lightweight, and kept well below the SRS 3 MB mobile asset budget).

| Dish ID in PWA | File | Size | Source / Generation Pipeline | License & Attribution | Release state |
|---|---|---|---|---|---|
| `classic-cheese-burger` | `burger_classic.glb` | 1,755 KB | Generated via Stable Fast 3D (SF3D Image-to-3D) from user-supplied transparent-background cheeseburger image | Demo asset (confirm reference image license before public commercial release) | Active in Mode 1 & Mode 2 (verified upright & photorealistic) |
| `pepperoni-pizza` | `pizza_pepperoni.glb` | 178 KB | Supplied project file, repaired normals (`codex/s4-sa-26-ar-demo`) | Unknown — obtain creator & license or replace with licensed `.glb` before public release | Active in Mode 1 & Mode 2 |
| `gulab-jamun` | `gulab_jamun.glb` | 755 KB | Project-authored PBR 3D dessert bowl (ceramic katori, rose syrup pool, 8 golden khoya gulab jamuns, pistachio garnish) | Original project asset (MIT / FYP repo) | Active in Mode 1 & Mode 2 |

## Remaining Menu Dishes (No Fake or Distorted Models Policy)

- Other dishes (`chicken-biryani`, `chicken-karahi`, `green-salad-bowl`, `beef-biryani`, `chicken-malai-boti`, etc.) leave `glb_url: ""` / `modelUrl: ""` until clean, properly-proportioned `.glb` models (e.g., from Meshy AI, Tripo3D, or CC0/CC-BY Sketchfab photogrammetry) are supplied and verified in Mode 1 + Mode 2.
- Opening Mode 1 or Mode 2 on those dishes displays a truthful bilingual notice (`3D model not available yet — showing the dish photo.`) instead of showing a distorted or unrelated 3D mesh (SRS FR-MENU-12..14 & §6.2).
