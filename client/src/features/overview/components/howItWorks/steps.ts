import FolderOpenOutlined from "@mui/icons-material/FolderOpenOutlined";
import FormatQuoteRounded from "@mui/icons-material/FormatQuoteRounded";
import HubOutlined from "@mui/icons-material/HubOutlined";
import ContentCutRounded from "@mui/icons-material/ContentCutRounded";
import TravelExploreRounded from "@mui/icons-material/TravelExploreRounded";
import type { SvgIconComponent } from "@mui/icons-material";

export interface Step {
  title: string;
  detail: string;
  icon: SvgIconComponent;
}

export const STEPS: Step[] = [
  {
    title: "Your folder",
    detail:
      "Drop PDFs into ./documents. New and changed files are picked up, the rest are skipped.",
    icon: FolderOpenOutlined,
  },
  {
    title: "Read and split",
    detail: "Text is read page by page and split into passages that remember their file and page.",
    icon: ContentCutRounded,
  },
  {
    title: "Embed",
    detail: "A local embedding model turns each passage into a vector, stored in Postgres.",
    icon: HubOutlined,
  },
  {
    title: "Retrieve",
    detail: "A question finds the closest passages by meaning and by keywords, in pgvector.",
    icon: TravelExploreRounded,
  },
  {
    title: "Answer with sources",
    detail: "The local LLM answers from those passages only and cites the file and page of each.",
    icon: FormatQuoteRounded,
  },
];
