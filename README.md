# hoard-covers

Collection and folder covers for Nuvio / Stremio collections: 1035 images, three shapes.

```
landscape/<collection>/<folder>.webp   (1280x720 tiles, the shape we use)
poster/<collection>/<folder>.webp      (2:3)
square/<collection>/<folder>.webp      (1:1)
index.json                             collection -> folder -> files
aiometadata-collections-template.json  collections + public catalogs, covers pointing here
```

Use a cover directly: `https://cdn.jsdelivr.net/gh/rrevanth/hoard-covers@main/<shape>/<collection>/<folder>.webp` (jsDelivr CDN, served from this repo).

## Collections template
`aiometadata-collections-template.json` has 24 collections and 581 catalogs (MDBList, TMDB discover, TVDB, MAL, AniList, Letterboxd).
Personal sources and API keys are not included. Merge the `catalogs` and `collections` arrays into your own AIOMetadata
config, then export your Nuvio collections from your own addon URL.

Covers are rendered from TMDB artwork and brand logos with a PostersPlus build; artwork belongs to its owners. This product uses the
TMDB API but is not endorsed or certified by TMDB.
