import { Alert, Box, Link } from "@mui/material";
import { Link as RouterLink } from "react-router";

import { useDocuments } from "@/hooks/useDocuments";
import { useSystemStatus } from "@/hooks/useSystemStatus";
import { Styled } from "@/styled";

export function AskReadiness() {
  const documents = useDocuments();
  const status = useSystemStatus();

  const chat = status.data?.models.find((model) => model.role === "chat");
  const indexed = documents.data?.documents.filter((d) => d.status === "indexed").length;
  const indexing = documents.data?.indexer.running ?? false;

  return (
    <>
      {chat?.installed === false && (
        <Alert severity="warning">
          The chat model <b>{chat.name}</b> isn't downloaded, so questions can't be answered. With
          internet, once:{" "}
          <Box component="code" sx={Styled.Mono}>
            docker compose exec ollama ollama pull {chat.name}
          </Box>
        </Alert>
      )}
      {indexed === 0 && (
        <Alert severity="info">
          {indexing
            ? "The documents are being indexed. Answers can use them as soon as each file is done."
            : "No documents are indexed yet."}{" "}
          <Link component={RouterLink} to="/documents">
            Go to Documents
          </Link>
        </Alert>
      )}
    </>
  );
}
