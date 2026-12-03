import { Alert, Card, LinearProgress, Stack, Typography } from "@mui/material";

import type { IndexerState, SyncReport } from "@/types";
import { Styled } from "@/styled";
import { formatRelative, plural } from "@/utils/format";

function summarize(report: SyncReport): string {
  const changes = [
    report.added && `${report.added} added`,
    report.updated && `${report.updated} updated`,
    report.removed && `${report.removed} removed`,
    report.failed && `${report.failed} failed`,
  ].filter(Boolean);

  return changes.length ? changes.join(", ") : "no changes";
}

function watchNote(interval: number): string {
  return interval > 0
    ? `The folder is checked every ${plural(interval, "second")}.`
    : "The folder is checked at startup and when you scan.";
}

export function IndexerStatus({ indexer }: { indexer: IndexerState }) {
  const { running, progress, last_sync: last } = indexer;

  if (running) {
    const value =
      progress && progress.chunks_total > 0
        ? Math.round((progress.chunks_done / progress.chunks_total) * 100)
        : undefined;

    return (
      <Card sx={{ p: 2.5 }} role="status" aria-label="Indexing">
        <Stack spacing={1.5}>
          <Typography variant="body2">
            {progress ? (
              <>
                Indexing{" "}
                <Typography
                  component="strong"
                  sx={[Styled.Mono, { fontWeight: 600, fontSize: "inherit" }]}
                >
                  {progress.file}
                </Typography>
                {" · "}file {progress.files_done + 1} of {progress.files_total}
                {progress.chunks_total > 0 &&
                  ` · ${progress.chunks_done} of ${plural(progress.chunks_total, "passage")} embedded`}
              </>
            ) : (
              "Checking the folder…"
            )}
          </Typography>
          <LinearProgress
            variant={value === undefined ? "indeterminate" : "determinate"}
            value={value}
          />
        </Stack>
      </Card>
    );
  }

  if (last?.error) {
    return (
      <Alert severity="error">
        Indexing stopped {formatRelative(last.finished_at)}: {last.error}. It will try again on the
        next check.
      </Alert>
    );
  }

  return (
    <Typography variant="body2" sx={{ color: "text.secondary" }} role="status">
      {last
        ? `Last checked ${formatRelative(last.finished_at)}: ${summarize(last)}. `
        : "Not checked yet. "}
      {watchNote(indexer.watch_interval)}
    </Typography>
  );
}
