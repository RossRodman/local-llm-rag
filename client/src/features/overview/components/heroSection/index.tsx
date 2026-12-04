import ArrowForwardRounded from "@mui/icons-material/ArrowForwardRounded";
import { Button, Stack, Typography } from "@mui/material";
import { Link as RouterLink } from "react-router";

import { Styled } from "@/styled";

export function HeroSection() {
  return (
    <Stack spacing={2}>
      <Typography variant="overline" sx={Styled.Eyebrow}>
        Ollama · FastAPI · pgvector
      </Typography>
      <Typography variant="h1">Ask your PDFs. Offline.</Typography>
      <Typography sx={Styled.PageLead}>
        Put PDFs in a folder and ask questions about them. A language model
        running on this machine answers from the documents only, and every
        answer cites the file and page it came from. No cloud APIs and no
        internet connection: the documents, the questions and the answers stay
        here.
      </Typography>
      <Stack direction="row" spacing={1.5} sx={{ pt: 1 }}>
        <Button
          component={RouterLink}
          to="/ask"
          variant="contained"
          size="large"
          endIcon={<ArrowForwardRounded />}
        >
          Ask a question
        </Button>
        <Button
          component={RouterLink}
          to="/documents"
          variant="outlined"
          size="large"
        >
          Documents
        </Button>
      </Stack>
    </Stack>
  );
}
