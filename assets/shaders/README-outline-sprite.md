# outline-sprite

## Original goal

Render a sprite outline in Cocos Creator without the outline drifting in Play Mode and without breaking under Dynamic Atlas.

## Chosen approach

Use a separate copy of the sprite as an outline layer, with extra padding/size reserved for the outline.

How it works:
- the base sprite stays unchanged
- the outline is rendered on a separate layer or copy
- the outline copy gets enough extra space so the outer contour is not clipped
- the effect is only responsible for the outline appearance

Why this approach:
- avoids UV-based drift
- avoids deforming the original sprite quad
- keeps the outline visually stable
- is easier to reason about than mixing geometry extrusion and fragment sampling in one pass

Notes:
- `outlineSize` controls outline thickness
- the outline layer needs extra space, otherwise the outer contour will be clipped
- this approach is intended for UI icons and sprite-like elements where predictable outline behavior matters
