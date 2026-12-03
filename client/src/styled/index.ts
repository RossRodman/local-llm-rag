import type { SxProps, Theme } from "@mui/material/styles";

import { MONO } from "@/app/theme";

export const Styled = {
  Eyebrow: { color: "primary.main", display: "block" },
  PageLead: { color: "text.secondary", fontSize: "1.125rem", maxWidth: 680, textWrap: "pretty" },
  SectionDescription: { color: "text.secondary", mt: 0.5 },
  Mono: { fontFamily: MONO, fontVariantNumeric: "tabular-nums" },
  CodeBlock: {
    display: "block",
    p: 1,
    borderRadius: 1,
    fontSize: "0.75rem",
    bgcolor: "action.hover",
    overflowWrap: "anywhere",
  },
  IconTile: {
    display: "grid",
    placeItems: "center",
    flexShrink: 0,
    width: 40,
    height: 40,
    borderRadius: 2,
    color: "primary.main",
    bgcolor: "rgb(var(--mui-palette-primary-mainChannel) / 0.1)",
  },
} satisfies Record<string, SxProps<Theme>>;
