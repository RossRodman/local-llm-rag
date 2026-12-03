import { Stack, Typography } from "@mui/material";

import { Styled } from "@/styled";

export function HeroSection() {
  return (
    <Stack spacing={2}>
      <Typography variant="overline" sx={Styled.Eyebrow}>
        Ollama · FastAPI · pgvector
      </Typography>
      <Typography variant="h1">Ask your PDFs. Offline.</Typography>
      <Typography sx={Styled.PageLead}>
        Put PDFs in a folder and ask questions about them. A language model running on this machine
        answers from the documents only, and every answer cites the file and page it came from. No
        cloud APIs and no internet connection: the documents, the questions and the answers stay
        here.
      </Typography>
    </Stack>
  );
}
