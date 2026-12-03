import { Box, Card, Typography } from "@mui/material";

import { Styled } from "@/styled";

export interface Stat {
  label: string;
  value: number;
}

export function StatTiles({ stats }: { stats: Stat[] }) {
  return (
    <Box
      component="dl"
      sx={{
        m: 0,
        display: "grid",
        gap: 2,
        gridTemplateColumns: { xs: "repeat(2, 1fr)", md: `repeat(${stats.length}, 1fr)` },
      }}
    >
      {stats.map(({ label, value }) => (
        <Card key={label} sx={{ p: 2.5 }}>
          <Typography component="dt" variant="body2" sx={{ color: "text.secondary" }}>
            {label}
          </Typography>
          <Typography
            component="dd"
            sx={[Styled.Mono, { m: 0, mt: 0.5, fontSize: "1.75rem", fontWeight: 600 }]}
          >
            {value.toLocaleString("en")}
          </Typography>
        </Card>
      ))}
    </Box>
  );
}
