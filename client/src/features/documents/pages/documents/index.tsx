import RefreshRounded from "@mui/icons-material/RefreshRounded";
import { Alert, Button, Skeleton, Stack, Typography } from "@mui/material";

import { useDocuments } from "@/hooks/useDocuments";
import { Styled } from "@/styled";

import { DocumentsTable, EmptyFolder, IndexerStatus, StatTiles } from "../../components";

export function DocumentsPage() {
  const { data, isPending, isError, error, scan } = useDocuments();
  const indexed = data?.documents.filter((document) => document.status === "indexed") ?? [];

  return (
    <Stack spacing={4}>
      <Stack
        direction={{ xs: "column", sm: "row" }}
        spacing={2}
        sx={{ alignItems: { sm: "flex-end" }, justifyContent: "space-between" }}
      >
        <Stack spacing={1.5}>
          <Typography variant="overline" sx={Styled.Eyebrow}>
            Documents
          </Typography>
          <Typography variant="h2" component="h1">
            Your PDFs
          </Typography>
          <Typography sx={Styled.PageLead}>
            Everything in the documents folder. Add, replace or delete files there: new and changed
            ones are read, split into passages and embedded; unchanged ones are skipped.
          </Typography>
        </Stack>
        <Button
          variant="outlined"
          startIcon={<RefreshRounded />}
          onClick={() => scan.mutate()}
          disabled={scan.isPending || data?.indexer.running}
          sx={{ flexShrink: 0 }}
        >
          Scan now
        </Button>
      </Stack>

      {isError && !data ? (
        <Alert severity="error">Can't load the documents: {error.message}</Alert>
      ) : isPending ? (
        <Skeleton variant="rounded" height={240} />
      ) : (
        <>
          <IndexerStatus indexer={data.indexer} />
          {scan.isError && <Alert severity="error">Can't start a scan: {scan.error.message}</Alert>}
          {data.documents.length === 0 ? (
            <EmptyFolder />
          ) : (
            <>
              <StatTiles
                stats={[
                  { label: "Documents", value: indexed.length },
                  { label: "Pages", value: indexed.reduce((sum, d) => sum + d.pages, 0) },
                  { label: "Passages", value: indexed.reduce((sum, d) => sum + d.chunk_count, 0) },
                ]}
              />
              <DocumentsTable documents={data.documents} />
            </>
          )}
        </>
      )}
    </Stack>
  );
}
