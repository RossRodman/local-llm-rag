import ShieldOutlined from "@mui/icons-material/ShieldOutlined";
import { Card, Stack, Typography } from "@mui/material";

export function OfflineNote() {
  return (
    <Card sx={{ p: 1.5 }}>
      <Stack direction="row" spacing={1.5} sx={{ alignItems: "center" }}>
        <ShieldOutlined fontSize="small" color="secondary" />
        <Stack sx={{ minWidth: 0 }}>
          <Typography variant="body2" sx={{ fontWeight: 600 }}>
            Runs on this machine
          </Typography>
          <Typography variant="caption" sx={{ color: "text.secondary" }}>
            No cloud APIs. Documents never leave.
          </Typography>
        </Stack>
      </Stack>
    </Card>
  );
}
