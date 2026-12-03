import {
  Card,
  Chip,
  Link,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Tooltip,
  Typography,
} from "@mui/material";
import { Link as RouterLink } from "react-router";

import type { Document } from "@/types";
import { Styled } from "@/styled";
import { documentName, formatBytes, formatDateTime, formatRelative } from "@/utils/format";

export function DocumentsTable({ documents }: { documents: Document[] }) {
  return (
    <TableContainer component={Card}>
      <Table aria-label="Documents">
        <TableHead>
          <TableRow>
            <TableCell>Document</TableCell>
            <TableCell align="right">Pages</TableCell>
            <TableCell align="right">Passages</TableCell>
            <TableCell align="right">Size</TableCell>
            <TableCell>Status</TableCell>
            <TableCell>Indexed</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {documents.map((document) => (
            <TableRow key={document.id} hover>
              <TableCell sx={{ maxWidth: 420 }}>
                <Link
                  component={RouterLink}
                  to={`/documents/${document.id}`}
                  underline="hover"
                  sx={{ fontWeight: 600 }}
                >
                  {documentName(document)}
                </Link>
                {document.path !== documentName(document) && (
                  <Typography
                    variant="caption"
                    sx={[Styled.Mono, { display: "block", color: "text.secondary" }]}
                  >
                    {document.path}
                  </Typography>
                )}
                {document.error && (
                  <Typography variant="caption" sx={{ display: "block", color: "error.main" }}>
                    {document.error}
                  </Typography>
                )}
              </TableCell>
              <TableCell align="right" sx={Styled.Mono}>
                {document.pages}
              </TableCell>
              <TableCell align="right" sx={Styled.Mono}>
                {document.chunk_count}
              </TableCell>
              <TableCell align="right" sx={[Styled.Mono, { whiteSpace: "nowrap" }]}>
                {formatBytes(document.size_bytes)}
              </TableCell>
              <TableCell>
                {document.status === "indexed" ? (
                  <Chip size="small" variant="outlined" color="success" label="Indexed" />
                ) : (
                  <Chip size="small" variant="outlined" color="error" label="Failed" />
                )}
              </TableCell>
              <TableCell sx={{ whiteSpace: "nowrap", color: "text.secondary" }}>
                <Tooltip title={formatDateTime(document.indexed_at)}>
                  <span>{formatRelative(document.indexed_at)}</span>
                </Tooltip>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  );
}
