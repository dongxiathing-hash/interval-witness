---
name: markerfix
description: Redraw the plot, not the caption.
---
# markerfix: Redraw the plot, not the caption

When: The printed endpoint values or hollow/filled marks contradict the source, but the selectable caption matches.

Example: Source [1,5), ink (1,5), caption [1,5): substituting x=1 changes membership only in the printed channel.

Action: Correct the series endpoint or its fill in the drawing source. Regenerate PDF and retest; do not just rewrite the caption.

Limit: Moving a marker and changing its fill are different repairs. The recovered rational witness identifies a concrete wrong decision.
