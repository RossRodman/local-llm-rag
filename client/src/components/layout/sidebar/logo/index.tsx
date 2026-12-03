import AutoStoriesOutlined from "@mui/icons-material/AutoStoriesOutlined";
import { Box, Stack, Typography } from "@mui/material";
import { Link } from "react-router";

export function Logo() {
  return (
    <Stack
      component={Link}
      to="/"
      direction="row"
      spacing={1.5}
      sx={{ alignItems: "center", color: "inherit", textDecoration: "none" }}
    >
      <Box
        sx={{
          display: "grid",
          placeItems: "center",
          width: 36,
          height: 36,
          borderRadius: 2.5,
          color: "#fff",
          background: "linear-gradient(135deg, #4f46e5, #0d9488)",
        }}
      >
        <AutoStoriesOutlined fontSize="small" />
      </Box>
      <Box>
        <Typography sx={{ fontWeight: 650, lineHeight: 1.2 }}>Folio</Typography>
        <Typography variant="caption" sx={{ color: "text.secondary" }}>
          Ask your PDFs, offline
        </Typography>
      </Box>
    </Stack>
  );
}
