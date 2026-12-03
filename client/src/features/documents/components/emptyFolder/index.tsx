import FolderOpenOutlined from "@mui/icons-material/FolderOpenOutlined";
import { Box, Card, Stack, Typography } from "@mui/material";

import { Styled } from "@/styled";

export function EmptyFolder() {
  return (
    <Card sx={{ p: { xs: 3, md: 5 } }}>
      <Stack spacing={2} sx={{ alignItems: "flex-start" }}>
        <Box sx={Styled.IconTile}>
          <FolderOpenOutlined fontSize="small" />
        </Box>
        <Typography variant="h3" component="h2">
          No PDFs yet
        </Typography>
        <Typography sx={{ color: "text.secondary", maxWidth: 560 }}>
          Copy PDFs into the <code>documents</code> folder next to <code>docker-compose.yml</code>.
          Subfolders work too. They show up here within a few seconds of the next check.
        </Typography>
        <Box component="code" sx={[Styled.Mono, Styled.CodeBlock]}>
          cp ~/Downloads/*.pdf documents/
        </Box>
      </Stack>
    </Card>
  );
}
