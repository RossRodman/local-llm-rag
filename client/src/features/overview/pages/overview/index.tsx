import { Stack } from "@mui/material";

import { HeroSection, HowItWorks, SystemStatus } from "../../components";

export function OverviewPage() {
  return (
    <Stack spacing={{ xs: 5, md: 7 }}>
      <HeroSection />
      <SystemStatus />
      <HowItWorks />
    </Stack>
  );
}
