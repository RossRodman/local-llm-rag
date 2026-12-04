import DescriptionOutlined from "@mui/icons-material/DescriptionOutlined";
import QuestionAnswerOutlined from "@mui/icons-material/QuestionAnswerOutlined";
import SpaceDashboardOutlined from "@mui/icons-material/SpaceDashboardOutlined";
import type { SvgIconComponent } from "@mui/icons-material";

export interface NavItem {
  to: string;
  label: string;
  icon: SvgIconComponent;
}

export const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Overview", icon: SpaceDashboardOutlined },
  { to: "/ask", label: "Ask", icon: QuestionAnswerOutlined },
  { to: "/documents", label: "Documents", icon: DescriptionOutlined },
];
