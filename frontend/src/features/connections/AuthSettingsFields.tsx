import { Field, TextInput } from "@/components/ui/Field";
import type { AuthSetting } from "@/types/connections";

/** Why this value cannot be saved, or null when it can. */
export function settingProblem(setting: AuthSetting, value: string): string | null {
  const v = value.trim();
  if (!v) return setting.required ? "Required." : null;
  if (setting.pattern && !new RegExp(`^(?:${setting.pattern})$`).test(v)) return "Not in the expected format.";
  return null;
}

export function settingsOk(settings: AuthSetting[], values: Record<string, string>): boolean {
  return settings.every((s) => settingProblem(s, values[s.key] ?? "") === null);
}

/** Only the settings that have a value, trimmed: what the API takes as auth_config. */
export function settingValues(settings: AuthSetting[], values: Record<string, string>): Record<string, string> {
  return Object.fromEntries(settings.map((s) => [s.key, (values[s.key] ?? "").trim()]).filter(([, v]) => v !== ""));
}

/** One input per adapter setting (label, required mark, description or default as hint). */
export function AuthSettingField({
  setting,
  idPrefix,
  value,
  onChange,
  disabled = false,
}: {
  setting: AuthSetting;
  idPrefix: string;
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
}) {
  const id = `${idPrefix}_${setting.key}`;
  const problem = value.trim() ? settingProblem(setting, value) : null;
  const hint = [setting.description, setting.default ? `Default: ${setting.default}.` : ""].filter(Boolean).join(" ");
  return (
    <Field
      label={`${setting.label}${setting.required ? " *" : ""}`}
      htmlFor={id}
      hint={problem ? <span className="text-err-text">{problem} {setting.description}</span> : hint || undefined}
    >
      <TextInput
        id={id}
        className="font-mono"
        value={value}
        required={setting.required}
        disabled={disabled}
        placeholder={setting.default ?? setting.key}
        onChange={(e) => onChange(e.target.value)}
      />
    </Field>
  );
}
