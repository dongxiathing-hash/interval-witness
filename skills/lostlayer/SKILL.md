---
name: lostlayer
description: Restore the absent text layer.
---
# lostlayer: Restore the absent text layer

When: Both engines find no canonical caption, but reliable drawn endpoints agree with the source.

Example: Source [2,6) and ink [2,6) survive a raster reprint. A sighted reader can see the interval; a selectable caption is absent.

Action: Restore a real selectable Band line from the authoring source, export, and verify it with both PDF text extractors. Do not add a fake accessible promise.

Limit: The raster-only diagnostic does not establish overall PDF accessibility or tagging quality.
