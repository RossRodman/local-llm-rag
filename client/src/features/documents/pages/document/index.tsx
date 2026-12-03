import ArrowBackRounded from "@mui/icons-material/ArrowBackRounded";
import OpenInNewRounded from "@mui/icons-material/OpenInNewRounded";
import {
  Alert,
  Box,
  Button,
  Chip,
  Pagination,
  Skeleton,
  Stack,
  Tooltip,
  Typography,
} from "@mui/material";
import { Link, useParams, useSearchParams } from "react-router";

import { ApiError, documentFileUrl } from "@/api";
import { NotFoundPage } from "@/features/notFound";
import { PASSAGES_PER_PAGE, useDocument, usePassages } from "@/hooks/useDocuments";
import { Styled } from "@/styled";
import type { DocumentDetail } from "@/types";
import { documentName, formatBytes, formatDateTime, formatRelative, plural } from "@/utils/format";

import { PassageList } from "../../components";

function Passages({ document }: { document: DocumentDetail }) {
  const [params, setParams] = useSearchParams();
  const pageCount = Math.max(1, Math.ceil(document.chunk_count / PASSAGES_PER_PAGE));
  const page = Math.min(Math.max(1, Number(params.get("page")) || 1), pageCount);
  const { data, isPending, isError, error } = usePassages(document.id, page);

  const pagination = pageCount > 1 && (
    <Pagination
      count={pageCount}
      page={page}
      onChange={(_, next) => {
        setParams(next === 1 ? {} : { page: String(next) });
        window.scrollTo({ top: 0 });
      }}
    />
  );

  return (
    <Box component="section" aria-labelledby="passages-title">
      <Typography id="passages-title" variant="h3" component="h2">
        Passages
      </Typography>
      <Typography sx={Styled.SectionDescription}>
        What the model reads: the text, split into {plural(document.chunk_count, "passage")} that
        each know their pages. The page links open the PDF there.
      </Typography>

      <Stack spacing={2} sx={{ mt: 3 }}>
        {pagination}
        {isError ? (
          <Alert severity="error">Can't load the passages: {error.message}</Alert>
        ) : isPending ? (
          <Skeleton variant="rounded" height={320} />
        ) : (
          <PassageList documentId={document.id} passages={data.passages} />
        )}
        {pagination}
      </Stack>
    </Box>
  );
}

export function DocumentPage() {
  const id = Number(useParams().id);
  const { data: document, isPending, isError, error } = useDocument(id);

  if (!Number.isInteger(id) || (error instanceof ApiError && error.status === 404)) {
    return (
      <NotFoundPage
        title="Document not found"
        detail="It may have been removed from the documents folder."
      />
    );
  }

  return (
    <Stack spacing={4}>
      <Box>
        <Button component={Link} to="/documents" startIcon={<ArrowBackRounded />} size="small">
          All documents
        </Button>
      </Box>

      {isError ? (
        <Alert severity="error">Can't load the document: {error.message}</Alert>
      ) : isPending ? (
        <Skeleton variant="rounded" height={160} />
      ) : (
        <>
          <Stack spacing={1.5}>
            <Typography variant="h2" component="h1" sx={{ overflowWrap: "anywhere" }}>
              {documentName(document)}
            </Typography>
            {document.path !== documentName(document) && (
              <Typography sx={[Styled.Mono, { color: "text.secondary" }]}>
                {document.path}
              </Typography>
            )}
            <Stack direction="row" useFlexGap spacing={1} sx={{ flexWrap: "wrap", pt: 0.5 }}>
              <Chip size="small" label={plural(document.pages, "page")} />
              <Chip size="small" label={plural(document.chunk_count, "passage")} />
              <Chip size="small" label={formatBytes(document.size_bytes)} />
              <Tooltip title={formatDateTime(document.indexed_at)}>
                <Chip size="small" label={`Indexed ${formatRelative(document.indexed_at)}`} />
              </Tooltip>
              <Tooltip title={`SHA-256 ${document.sha256}`}>
                <Chip size="small" sx={Styled.Mono} label={document.sha256.slice(0, 12)} />
              </Tooltip>
            </Stack>
            <Box sx={{ pt: 1 }}>
              <Button
                variant="contained"
                href={documentFileUrl(document.id)}
                target="_blank"
                rel="noreferrer"
                endIcon={<OpenInNewRounded />}
              >
                Open PDF
              </Button>
            </Box>
          </Stack>

          {document.status === "failed" ? (
            <Alert severity="error">This file could not be indexed: {document.error}</Alert>
          ) : (
            <Passages document={document} />
          )}
        </>
      )}
    </Stack>
  );
}
