import { MenuItem, TextField, Typography } from "@mui/material";

import type { InstalledModel } from "@/types";
import { formatBytes } from "@/utils/format";

interface ModelPickerProps {
  models: InstalledModel[];
  value: string | null;
  defaultModel: string | null;
  disabled: boolean;
  onChange: (name: string) => void;
}

export function ModelPicker({ models, value, defaultModel, disabled, onChange }: ModelPickerProps) {
  if (models.length < 2 || value === null) return null;

  return (
    <TextField
      select
      size="small"
      label="Model"
      value={value}
      disabled={disabled}
      onChange={(event) => onChange(event.target.value)}
      sx={{ minWidth: 200 }}
    >
      {models.map((model) => (
        <MenuItem key={model.name} value={model.name}>
          {model.name}
          <Typography component="span" variant="caption" sx={{ color: "text.secondary", ml: 1 }}>
            {[
              model.parameter_size,
              formatBytes(model.size_bytes),
              model.name === defaultModel && "default",
            ]
              .filter(Boolean)
              .join(" · ")}
          </Typography>
        </MenuItem>
      ))}
    </TextField>
  );
}
