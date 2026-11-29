
# Model storage (S2-FM-08)

Models are static files on GitHub Pages, in the repository `zaad-assets`.
They are not served through the API (NFR-ARCH-04).

Base address: https://faizamalikfm1411-ux.github.io/zaad-assets/models/

| Item | Rule |
|---|---|
| Model file | `<dish-id>.glb`, using the same id as the dish record |
| Poster image | `<dish-id>-poster.jpg` |
| Thumbnail | `<dish-id>-thumb.jpg` |
| Size | about 2 to 3 MB per .glb (merged plan 7.6). The team still has to record agreement on this budget |
| Licence | only publish files we may publish. Write the source and licence in the pull request |
| Dish record | `glbUrl` is the base address plus the file name |
| Service worker | must never cache .glb files |
| CORS | GitHub Pages sends `Access-Control-Allow-Origin: *`, which is acceptable for public, read-only files. The API itself keeps a specific allow-list |

## How to add a model

1. Put the file in `models/` in the `zaad-assets` repository and push to `main`.
2. Wait about two minutes, then open its address on a phone.
3. Put the address in the dish's `glb_url` in the seed file.

## Limits

GitHub Pages has size and bandwidth limits. Check GitHub's current documentation before the demo.

## Changing host later

Change the base address in the seed file only. No code depends on the host.
