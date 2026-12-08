import { Field, Select, TextInput } from "@/components/ui/Field";
import type { AuthSetting } from "@/types/connections";

/** Why this value cannot be saved, or null when it can. */
export function settingProblem(setting: AuthSetting, value: string): string | null {
  const v = value.trim();
  if (!v) return setting.required ? "Required." : null;
  const choices = setting.choices ?? [];
  if (choices.length && !choices.some((c) => c.value === v)) return "Choose one of the listed values.";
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
  const choices = setting.choices ?? [];
  if (choices.length) return <ChoiceField setting={setting} id={id} value={value} onChange={onChange} disabled={disabled} />;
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

/** A setting with a fixed list of values: a list, and the chosen value's description below it. */
function ChoiceField({
  setting,
  id,
  value,
  onChange,
  disabled,
}: {
  setting: AuthSetting;
  id: string;
  value: string;
  onChange: (value: string) => void;
  disabled: boolean;
}) {
  const choices = setting.choices ?? [];
  const current = value.trim() || setting.default || "";
  const chosen = choices.find((c) => c.value === current);
  const hint = [setting.description, chosen?.description].filter(Boolean).join(" ");
  return (
    <Field label={`${setting.label}${setting.required ? " *" : ""}`} htmlFor={id} hint={hint || undefined}>
      <Select id={id} className="font-mono" value={value.trim()} required={setting.required} disabled={disabled} onChange={(e) => onChange(e.target.value)}>
        {setting.required ? (
          <option value="" disabled>
            Choose…
          </option>
        ) : (
          <option value="">{setting.default ? `Default (${setting.default})` : "Not set"}</option>
        )}
        {choices.map((c) => (
          <option key={c.value} value={c.value}>
            {c.value}
          </option>
        ))}
      </Select>
    </Field>
  );
}
