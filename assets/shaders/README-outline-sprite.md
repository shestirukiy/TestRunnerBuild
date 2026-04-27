# outline-sprite-v3

Active runtime variant: `outline-sprite-v5`.

## Original goal

Render a sprite outline in Cocos Creator without Play Mode drift and without Dynamic Atlas breaking the result.

## Chosen approach

Use a separate outline copy under the original sprite, and reserve the extra outline space at the node level.

How it works:
- the top sprite stays unchanged and renders the fill
- a lower copy renders only the outline
- the lower copy gets a larger UITransform size so the outline has real room to exist
- the shader itself does not try to create padding
- apply this effect only to the outline duplicate, not to the top fill sprite

Why this approach:
- avoids UV-based drift
- avoids deforming the original icon
- keeps the outline visually predictable
- makes the reserved outline space explicit instead of hidden inside the shader

Notes:
- `outlineSize` controls outline thickness in texel space
- `outlinePadding` is handled by the controller component / node size, not by the effect
- the controller also pushes `outlineColor`, `outlineSize`, `alphaCutoff`, and `textureSize` into the outline material
- the controller component can auto-create the `outline-sprite-v5` material for the outline copy, or you can assign your own `outlineMaterial`
- `textureSize` is taken from the real sprite texture for texel-based sampling
- this is intended for UI icons and sprite-like elements where predictable outline behavior matters

Fallback note:
- if shader-based outline still clips at the alpha boundary, use `IconOutlineCopies` instead of the shader copy
- that version builds the outline from 8 real sprite copies and does not rely on sampling beyond the quad
- those copies use `outline-solid.effect`, which keeps only the source alpha and replaces RGB with a single outline color
