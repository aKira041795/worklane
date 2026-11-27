---
description: "UI rules for this product. Loaded for every template and component file."
applyTo: "**/*.html **/*.twig **/*.blade.php **/*.tsx **/*.jsx **/*.vue **/*.svelte"
---
# UI conventions (binding)

- **Alignment is measured.** Labels, inputs and buttons share a baseline; verify with
  `getBoundingClientRect()`, not by eye.
- **One visual row per real record.** A record's secondary lines nest under it; two records never
  share a row.
- **Compact, never incomplete.** Never drop a column to save width — wrap it.
- **Actions sit beside the work**, at the top of the surface, in the same reading order as the data.
- **No bulk money or stock actions.** Each record completes on its own explicit click.
- **Colour comes from the design system.** If a token is missing, fix the design system rather than
  inventing a hex value.
- **Labels state the effect.** "Send the receipt by email", not "Notifications".
- **No record may be silently hidden by a derived filter.** If a filter removes rows, say so and
  offer the count.

## Verification before declaring UI work done

1. Render it in the role that actually uses the screen.
2. Measure the alignment of at least one row.
3. Load it once at the narrowest supported width.
4. Confirm the durable outcome behind any success message.
