import { Alert, Box, Card, Chip, Skeleton, Stack, Typography } from "@mui/material";

import { useSystemStatus } from "@/hooks/useSystemStatus";
import { Styled } from "@/styled";

import { statusItems, type ItemState, type StatusItem } from "./items";

const STATES: Record<
  ItemState,
  { label: string; color: "success" | "error" | "warning" | "default" }
> = {
  ready: { label: "Ready", color: "success" },
  down: { label: "Down", color: "error" },
  missing: { label: "Not downloaded", color: "warning" },
  unknown: { label: "Unknown", color: "default" },
};

const GRID = {
  display: "grid",
  gap: 2,
  mt: 3,
  gridTemplateColumns: { xs: "1fr", sm: "repeat(2, 1fr)", lg: "repeat(4, 1fr)" },
} as const;

function StatusCard({ item }: { item: StatusItem }) {
  const state = STATES[item.state];

  return (
    <Card component="li" aria-label={item.title} sx={{ p: 2.5 }}>
      <Stack spacing={1.5} sx={{ height: "100%" }}>
        <Stack direction="row" sx={{ alignItems: "center", justifyContent: "space-between" }}>
          <Typography variant="h4" component="h3">
            {item.title}
          </Typography>
          <Chip size="small" variant="outlined" color={state.color} label={state.label} />
        </Stack>
        <Typography variant="body2" sx={[Styled.Mono, { color: "text.secondary" }]}>
          {item.detail}
        </Typography>
        {item.hint && (
          <Box sx={{ mt: "auto" }}>
            <Typography variant="caption" sx={{ color: "text.secondary" }}>
              {item.hint.text}
            </Typography>
            <Box
              component="code"
              sx={[
                Styled.Mono,
                {
                  display: "block",
                  mt: 0.5,
                  p: 1,
                  borderRadius: 1,
                  fontSize: "0.75rem",
                  bgcolor: "action.hover",
                  overflowWrap: "anywhere",
                },
              ]}
            >
              {item.hint.command}
            </Box>
          </Box>
        )}
      </Stack>
    </Card>
  );
}

function Summary({ items }: { items: StatusItem[] }) {
  const pending = items.filter((item) => item.state !== "ready").length;

  if (pending === 0) {
    return <Alert severity="success">Ready: everything runs locally, nothing is waiting.</Alert>;
  }

  return (
    <Alert severity="warning">
      Not ready yet: {pending} of {items.length} parts need attention.
    </Alert>
  );
}

export function SystemStatus() {
  const { data, isPending, isError } = useSystemStatus();
  const items = data ? statusItems(data) : [];

  return (
    <Box component="section" aria-labelledby="system-status-title">
      <Typography id="system-status-title" variant="h3" component="h2">
        System
      </Typography>
      <Typography sx={Styled.SectionDescription}>
        The parts that answer questions, all on this machine. Checked every 10 seconds.
      </Typography>

      {isError && !data ? (
        <Alert severity="error" sx={{ mt: 3 }}>
          Can't reach the API server. Is it running? Try <code>docker compose ps</code>.
        </Alert>
      ) : isPending ? (
        <Box sx={GRID}>
          {Array.from({ length: 4 }, (_, index) => (
            <Skeleton key={index} variant="rounded" height={112} />
          ))}
        </Box>
      ) : (
        <>
          <Box sx={{ mt: 3 }}>
            <Summary items={items} />
          </Box>
          <Box component="ul" sx={[GRID, { listStyle: "none", p: 0, m: 0, mt: 2 }]}>
            {items.map((item) => (
              <StatusCard key={item.key} item={item} />
            ))}
          </Box>
        </>
      )}
    </Box>
  );
}
